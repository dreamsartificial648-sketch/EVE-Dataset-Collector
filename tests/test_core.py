from __future__ import annotations

import json
import threading
import tempfile
import unittest
import sys
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

from eve.core.exporter import export_project
from eve.core.images import import_folder, run_quality_scan
from eve.core.project import DatasetProject
from eve.core.secrets import protect_secret, unprotect_secret
from eve.collectors import CollectionControl, CollectionOptions, collect_webpage, search_google
import eve.collectors.web as web_collector


class CoreWorkflowTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows Data Protection test")
    def test_api_key_is_encrypted_for_windows_user(self):
        secret = "AIza-example-key"
        encrypted = protect_secret(secret)
        self.assertNotIn(secret, encrypted)
        self.assertEqual(unprotect_secret(encrypted), secret)

    def test_import_review_caption_scan_and_export(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            Image.new("RGB", (640, 480), "#8b5cf6").save(source / "one.png")
            Image.new("RGB", (640, 480), "#8b5cf6").save(source / "duplicate.png")
            Image.new("RGBA", (320, 700), (20, 40, 80, 120)).save(source / "transparent.png")

            project = DatasetProject.create(root / "datasets", "Example")
            imported = import_folder(project, source)
            self.assertEqual(imported["imported"], 3)
            self.assertEqual(imported["duplicates"], 1)
            self.assertTrue(all(record.status == "uncertain" for record in project.records))

            scan = run_quality_scan(project, 512)
            self.assertEqual(scan["duplicates"], 1)
            self.assertGreaterEqual(scan["low_resolution"], 1)

            for record in project.records:
                record.status = "accepted"
            project.set_caption(project.records[0], "purple test image")
            project.save()

            options = {
                "name": "universal_test",
                "preset": "Universal",
                "format": "JPEG",
                "resolution_mode": "Resize longest side",
                "resolution_value": 256,
                "custom_width": 256,
                "custom_height": 256,
                "preserve_aspect": True,
                "jpeg_quality": 90,
                "jpeg_background": "#ffffff",
                "captions": True,
                "metadata": True,
                "sequential": True,
                "caption_extension": ".txt",
                "image_folder": "images",
            }
            destination, result = export_project(project, root / "exports", options)
            self.assertEqual(result["exported"], 3)
            self.assertEqual(result["failed"], 0)
            self.assertTrue((destination / "000001.jpg").exists())
            self.assertTrue((destination / "000001.txt").exists())
            manifest = json.loads((destination / "dataset.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["images"]), 3)
            self.assertTrue((project.root / "images" / project.records[0].filename).exists())

    def test_collects_images_from_webpage_and_linked_gallery(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            website = root / "website"
            website.mkdir()
            Image.new("RGB", (640, 480), "#8844ee").save(website / "first.png")
            Image.new("RGB", (720, 540), "#22aa77").save(website / "second.jpg")
            Image.new("RGB", (900, 700), "#cc6622").save(website / "third.jpg")
            (website / "index.html").write_text(
                '<html><head><title>Test gallery</title></head><body>'
                '<img src="first.png" alt="purple example"><a href="more.html">More</a>'
                '</body></html>',
                encoding="utf-8",
            )
            (website / "more.html").write_text(
                '<html><body><img data-src="second.jpg" alt="green example"><img src="third.jpg" alt="orange example"></body></html>',
                encoding="utf-8",
            )
            (website / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")

            class QuietHandler(SimpleHTTPRequestHandler):
                def log_message(self, _format, *args):
                    pass

            handler = partial(QuietHandler, directory=str(website))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                project = DatasetProject.create(root / "datasets", "WebExample")
                stop_event = threading.Event()
                pause_event = threading.Event()
                options = CollectionOptions(
                    target_usable=2,
                    minimum_resolution=100,
                    page_limit=2,
                    polite_delay=0,
                )
                result = collect_webpage(
                    project,
                    f"http://127.0.0.1:{server.server_port}/index.html",
                    options,
                    CollectionControl(stop_event, pause_event),
                )
                self.assertEqual(result["accepted"], 2)
                self.assertEqual(result["downloaded"], 2)
                self.assertEqual(len(project.records), 2)
                self.assertTrue(all(record.source_url.startswith("http://127.0.0.1:") for record in project.records))
                self.assertEqual({record.caption for record in project.records}, {"purple example", "green example"})
            finally:
                server.shutdown()
                server.server_close()

    def test_google_adapter_paginates_and_downloads_result(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image_path = root / "google-result.jpg"
            Image.new("RGB", (800, 600), "#4455aa").save(image_path)

            class GoogleFixtureHandler(BaseHTTPRequestHandler):
                def log_message(self, _format, *args):
                    pass

                def do_GET(self):
                    if self.path.startswith("/robots.txt"):
                        body = b"User-agent: *\nAllow: /\n"
                        self.send_response(200)
                        self.send_header("Content-Type", "text/plain")
                    elif self.path.startswith("/customsearch/v1"):
                        image_url = f"http://127.0.0.1:{self.server.server_port}/google-result.jpg"
                        payload = {
                            "items": [
                                {
                                    "title": "Protogen artwork",
                                    "link": image_url,
                                    "displayLink": "example.test",
                                    "image": {"contextLink": "https://example.test/gallery"},
                                }
                            ]
                        }
                        body = json.dumps(payload).encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                    elif self.path.startswith("/google-result.jpg"):
                        body = image_path.read_bytes()
                        self.send_response(200)
                        self.send_header("Content-Type", "image/jpeg")
                    else:
                        body = b"not found"
                        self.send_response(404)
                        self.send_header("Content-Type", "text/plain")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            server = ThreadingHTTPServer(("127.0.0.1", 0), GoogleFixtureHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            previous_endpoint = web_collector.GOOGLE_API_ENDPOINT
            web_collector.GOOGLE_API_ENDPOINT = f"http://127.0.0.1:{server.server_port}/customsearch/v1"
            try:
                project = DatasetProject.create(root / "datasets", "GoogleExample")
                options = CollectionOptions(target_usable=1, minimum_resolution=256, polite_delay=0)
                result = search_google(
                    project,
                    "Protogen art",
                    options,
                    CollectionControl(threading.Event(), threading.Event()),
                    "test-api-key",
                    "test-search-engine",
                )
                self.assertEqual(result["accepted"], 1)
                self.assertEqual(result["api_requests"], 1)
                self.assertEqual(project.records[0].caption, "Protogen artwork")
                self.assertEqual(project.records[0].source, "Google Images / example.test")
            finally:
                web_collector.GOOGLE_API_ENDPOINT = previous_endpoint
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import hashlib
import html
import io
import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
from typing import Any

from PIL import Image, UnidentifiedImageError

from ..core.images import difference_hash
from ..core.models import ImageRecord
from ..core.project import DatasetProject


LOGGER = logging.getLogger("eve.collectors.web")
USER_AGENT = "EVE-Dataset-Manager/0.2 (local desktop dataset tool)"
GOOGLE_API_ENDPOINT = "https://customsearch.googleapis.com/customsearch/v1"
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
FORMAT_EXTENSIONS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "BMP": ".bmp", "GIF": ".gif", "TIFF": ".tiff"}


@dataclass
class CollectionOptions:
    target_usable: int
    minimum_resolution: int = 512
    collect_captions: bool = True
    filter_duplicates: bool = True
    crawl_linked_pages: bool = True
    page_limit: int = 10
    max_file_mb: int = 25
    request_timeout: int = 20
    polite_delay: float = 0.6
    user_agent_contact: str = ""
    license_type: str = "all"
    semantic_scorer: Any = None
    acceptance_threshold: float = 0.72
    uncertain_threshold: float = 0.45
    broaden_google_queries: bool = True
    api_requests: int = 0
    browser_engine: str = "Google"
    browser_scroll_limit: int = 120

    @property
    def user_agent(self) -> str:
        contact = self.user_agent_contact.strip()
        return f"EVE-Dataset-Manager/0.2 ({contact})" if contact else USER_AGENT


class CollectionControl:
    def __init__(self, stop_event: threading.Event, pause_event: threading.Event) -> None:
        self.stop_event = stop_event
        self.pause_event = pause_event

    def wait(self) -> bool:
        while self.pause_event.is_set() and not self.stop_event.is_set():
            time.sleep(0.15)
        return not self.stop_event.is_set()


@dataclass
class ImageCandidate:
    download_url: str
    source_url: str
    source_page: str
    title: str = ""
    tags: list[str] = field(default_factory=list)
    author: str = ""
    license_name: str = ""
    license_url: str = ""
    fallback_url: str = ""
    source_name: str = "Webpage"


class _PageParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.images: list[tuple[str, str]] = []
        self.links: list[str] = []
        self.page_title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs) -> None:
        values = {key.lower(): value for key, value in attrs if key and value}
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (values.get("property") or values.get("name") or "").lower()
            if key in {"og:image", "og:image:url", "twitter:image", "twitter:image:src"} and values.get("content"):
                self.images.append((urljoin(self.base_url, values["content"]), values.get("alt", "")))
        elif tag in {"img", "source"}:
            description = values.get("alt") or values.get("title") or ""
            for key in ("src", "data-src", "data-original", "data-lazy-src"):
                if values.get(key):
                    self.images.append((urljoin(self.base_url, values[key]), description))
            srcset = values.get("srcset") or values.get("data-srcset")
            if srcset:
                choices = []
                for item in srcset.split(","):
                    parts = item.strip().split()
                    if parts:
                        score = 0
                        if len(parts) > 1:
                            score_text = parts[1].lower().rstrip("wx")
                            try:
                                score = float(score_text)
                            except ValueError:
                                pass
                        choices.append((score, urljoin(self.base_url, parts[0])))
                if choices:
                    self.images.append((max(choices, key=lambda item: item[0])[1], description))
        elif tag == "a" and values.get("href"):
            self.links.append(urljoin(self.base_url, values["href"]))

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.page_title += data.strip()


def _clean_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Enter a complete http:// or https:// URL.")
    return urlunparse((parsed.scheme.lower(), parsed.netloc, parsed.path or "/", parsed.params, parsed.query, ""))


def _request(url: str, timeout: int, accept: str = "*/*", user_agent: str = USER_AGENT):
    request = Request(url, headers={"User-Agent": user_agent, "Accept": accept})
    return urlopen(request, timeout=timeout)


def _read_limited(response, byte_limit: int) -> bytes:
    length = response.headers.get("Content-Length")
    if length and int(length) > byte_limit:
        raise ValueError(f"File is larger than the {byte_limit // (1024 * 1024)} MB safety limit.")
    data = response.read(byte_limit + 1)
    if len(data) > byte_limit:
        raise ValueError(f"File is larger than the {byte_limit // (1024 * 1024)} MB safety limit.")
    return data


def _robots_for(url: str, timeout: int, user_agent: str = USER_AGENT) -> RobotFileParser:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser(robots_url)
    try:
        with _request(robots_url, timeout, "text/plain", user_agent) as response:
            text = _read_limited(response, 1024 * 1024).decode("utf-8", "replace")
        parser.parse(text.splitlines())
    except HTTPError as exc:
        if exc.code in {401, 403, 429}:
            parser.parse(["User-agent: *", "Disallow: /"])
        else:
            parser.parse([])
    except (URLError, OSError, ValueError):
        parser.parse([])
    return parser


def _candidate_from_link(url: str, page_url: str, title: str = "") -> ImageCandidate | None:
    try:
        cleaned = _clean_url(url)
    except ValueError:
        return None
    if urlparse(cleaned).path.lower().endswith(tuple(IMAGE_EXTENSIONS)):
        return ImageCandidate(cleaned, cleaned, page_url, title=title)
    return None


def discover_webpage_images(
    start_url: str,
    options: CollectionOptions,
    control: CollectionControl,
    progress=None,
) -> list[ImageCandidate]:
    start_url = _clean_url(start_url)
    origin = urlparse(start_url).netloc.lower()
    robots = _robots_for(start_url, options.request_timeout, options.user_agent)
    queue = [start_url]
    visited: set[str] = set()
    candidates: list[ImageCandidate] = []
    seen_images: set[str] = set()
    max_candidates = max(options.target_usable * 8, 100)
    crawl_delay = robots.crawl_delay(options.user_agent) or robots.crawl_delay("*") or options.polite_delay
    while queue and len(visited) < max(1, options.page_limit) and len(candidates) < max_candidates:
        if not control.wait():
            break
        page_url = queue.pop(0)
        if page_url in visited:
            continue
        visited.add(page_url)
        if not robots.can_fetch(options.user_agent, page_url):
            LOGGER.info("robots.txt blocked page: %s", page_url)
            if progress:
                progress("discover", len(visited), options.page_limit, f"Blocked by robots.txt: {page_url}", None)
            continue
        if progress:
            progress("discover", len(visited), options.page_limit, f"Reading page {len(visited)}: {page_url}", None)
        try:
            with _request(page_url, options.request_timeout, "text/html,application/xhtml+xml,image/*", options.user_agent) as response:
                content_type = response.headers.get_content_type()
                final_url = response.geturl()
                data = _read_limited(response, options.max_file_mb * 1024 * 1024 if content_type.startswith("image/") else 4 * 1024 * 1024)
        except (HTTPError, URLError, OSError, ValueError) as exc:
            LOGGER.warning("Could not read %s: %s", page_url, exc)
            continue
        if content_type.startswith("image/"):
            candidate = ImageCandidate(final_url, final_url, page_url, title=Path(urlparse(final_url).path).stem)
            candidates.append(candidate)
            break
        parser = _PageParser(final_url)
        try:
            parser.feed(data.decode(response.headers.get_content_charset() or "utf-8", "replace"))
        except Exception as exc:
            LOGGER.warning("Could not parse %s: %s", page_url, exc)
            continue
        for image_url, description in parser.images:
            try:
                image_url = _clean_url(image_url)
            except ValueError:
                continue
            if image_url in seen_images:
                continue
            seen_images.add(image_url)
            candidates.append(ImageCandidate(image_url, image_url, final_url, title=description or parser.page_title))
            if len(candidates) >= max_candidates:
                break
        for link in parser.links:
            direct = _candidate_from_link(link, final_url, parser.page_title)
            if direct and direct.download_url not in seen_images:
                seen_images.add(direct.download_url)
                candidates.append(direct)
                continue
            if not options.crawl_linked_pages:
                continue
            parsed = urlparse(link)
            clean_link = urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, parsed.query, ""))
            if parsed.scheme in {"http", "https"} and parsed.netloc.lower() == origin and clean_link not in visited and clean_link not in queue:
                if not parsed.path.lower().endswith(tuple(IMAGE_EXTENSIONS)):
                    queue.append(clean_link)
        if queue and crawl_delay:
            time.sleep(min(float(crawl_delay), 10.0))
    return candidates


def _plain_metadata(value: dict | None) -> str:
    raw = (value or {}).get("value", "")
    return html.unescape(re.sub(r"<[^>]+>", " ", raw)).strip()


def _wikimedia_candidates(query: str, options: CollectionOptions, control: CollectionControl, progress=None):
    endpoint = "https://commons.wikimedia.org/w/api.php"
    continuation: dict[str, str] = {}
    searched = 0
    max_results = max(options.target_usable * 10, 100)
    while searched < max_results and control.wait():
        parameters = {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": "6",
            "gsrlimit": "50",
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "1024",
            "iiextmetadatafilter": "ImageDescription|Categories|LicenseShortName|LicenseUrl|Artist|Credit",
            "iiextmetadatalanguage": "en",
            **continuation,
        }
        url = f"{endpoint}?{urlencode(parameters)}"
        with _request(url, options.request_timeout, "application/json", options.user_agent) as response:
            payload = json.loads(_read_limited(response, 6 * 1024 * 1024).decode("utf-8"))
        options.api_requests += 1
        pages = payload.get("query", {}).get("pages", [])
        if not pages:
            break
        for page in pages:
            searched += 1
            info = (page.get("imageinfo") or [{}])[0]
            mime = info.get("mime", "")
            if not mime.startswith("image/") or mime == "image/svg+xml":
                continue
            metadata = info.get("extmetadata", {})
            original_url = info.get("url", "")
            download_url = info.get("thumburl") or original_url
            if not download_url:
                continue
            categories = [part.strip() for part in _plain_metadata(metadata.get("Categories")).split("|") if part.strip()]
            title = _plain_metadata(metadata.get("ImageDescription")) or page.get("title", "").removeprefix("File:")
            page_title = page.get("title", "")
            yield ImageCandidate(
                download_url=download_url,
                source_url=original_url,
                source_page=f"https://commons.wikimedia.org/wiki/{quote(page_title.replace(' ', '_'))}",
                title=title,
                tags=categories,
                author=_plain_metadata(metadata.get("Artist")) or _plain_metadata(metadata.get("Credit")),
                license_name=_plain_metadata(metadata.get("LicenseShortName")),
                license_url=_plain_metadata(metadata.get("LicenseUrl")),
                source_name="Wikimedia Commons",
            )
        if progress:
            progress("discover", searched, max_results, f"Searched {searched} Commons files", None)
        continuation = payload.get("continue", {})
        if not continuation:
            break


def _download_candidate(
    project: DatasetProject,
    candidate: ImageCandidate,
    options: CollectionOptions,
    existing_hashes: dict[str, ImageRecord],
    robots_cache: dict[str, RobotFileParser],
) -> tuple[str, ImageRecord | None]:
    byte_limit = options.max_file_mb * 1024 * 1024
    urls = [candidate.download_url] + ([candidate.fallback_url] if candidate.fallback_url else [])
    last_error = None
    downloaded = False
    for download_url in urls:
        parsed_download = urlparse(download_url)
        origin = f"{parsed_download.scheme}://{parsed_download.netloc}"
        robots = robots_cache.get(origin)
        if robots is None:
            robots = _robots_for(download_url, options.request_timeout, options.user_agent)
            robots_cache[origin] = robots
        if not robots.can_fetch(options.user_agent, download_url):
            last_error = ValueError("The image URL is blocked by the source site's robots.txt rules.")
            continue
        for attempt in range(2):
            try:
                with _request(download_url, options.request_timeout, "image/*", options.user_agent) as response:
                    content_type = response.headers.get_content_type()
                    if not content_type.startswith("image/") and content_type != "application/octet-stream":
                        raise ValueError(f"The URL returned {content_type}, not an image.")
                    data = _read_limited(response, byte_limit)
                    final_url = response.geturl()
                downloaded = True
                break
            except HTTPError as exc:
                last_error = exc
                if exc.code == 429 and attempt == 0:
                    retry_after = min(int(exc.headers.get("Retry-After", "2")), 30)
                    time.sleep(max(1, retry_after))
                    continue
                break
            except (URLError, OSError, ValueError) as exc:
                last_error = exc
                break
        else:
            continue
        if downloaded:
            break
    if not downloaded:
        raise last_error or ValueError("No downloadable image URL was available.")
    file_hash = hashlib.sha256(data).hexdigest()
    duplicate = existing_hashes.get(file_hash)
    if duplicate and options.filter_duplicates:
        return "duplicate", duplicate
    with Image.open(io.BytesIO(data)) as image:
        image.verify()
    with Image.open(io.BytesIO(data)) as image:
        width, height = image.size
        image_format = (image.format or "").upper()
        if image_format not in FORMAT_EXTENSIONS:
            raise ValueError(f"Unsupported downloaded image format: {image_format or 'unknown'}")
        perceptual_hash = difference_hash(image)
        scores = options.semantic_scorer.score(image) if options.semantic_scorer else {}
    extension = FORMAT_EXTENSIONS[image_format]
    url_name = Path(urlparse(final_url).path).name
    stem = Path(url_name).stem or "web_image"
    requested_name = f"{stem}{extension}"
    filename = project.unique_filename(requested_name)
    low_resolution = min(width, height) < options.minimum_resolution
    final_score = scores.get("final_score")
    if low_resolution:
        status = "rejected"
    elif final_score is None or final_score >= options.acceptance_threshold:
        status = "accepted"
    elif final_score >= options.uncertain_threshold:
        status = "uncertain"
    else:
        status = "rejected"
    flags = ["Low resolution"] if low_resolution else []
    if final_score is not None and status == "rejected" and not low_resolution:
        flags.append("Low semantic score")
    caption = re.sub(r"\s+", " ", candidate.title).strip()[:2000] if options.collect_captions else ""
    record = ImageRecord(
        id=project.new_record_id(),
        filename=filename,
        original_filename=url_name or requested_name,
        status=status,
        caption=caption,
        tags=candidate.tags[:100] if options.collect_captions else [],
        width=width,
        height=height,
        format=image_format,
        file_size=len(data),
        source=candidate.source_name,
        source_url=candidate.source_url,
        source_page=candidate.source_page,
        source_title=candidate.title,
        author=candidate.author,
        license_name=candidate.license_name,
        license_url=candidate.license_url,
        sha256=file_hash,
        perceptual_hash=perceptual_hash,
        eve_score=final_score,
        query_similarity=scores.get("query_similarity"),
        positive_similarity=scores.get("positive_similarity"),
        negative_similarity=scores.get("negative_similarity"),
        quality_flags=flags,
    )
    target = project.root / "images" / filename
    temporary = target.with_suffix(target.suffix + ".part")
    temporary.write_bytes(data)
    temporary.replace(target)
    if caption:
        project.caption_path(record).write_text(caption, encoding="utf-8")
    project.records.append(record)
    existing_hashes[file_hash] = record
    return status, record


def _collect_candidates(project, candidates, options, control, progress=None) -> dict[str, int]:
    result = {
        "found": 0,
        "downloaded": 0,
        "accepted": 0,
        "uncertain": 0,
        "rejected": 0,
        "duplicates": 0,
        "failed": 0,
        "api_requests": options.api_requests,
    }
    existing_hashes = {record.sha256: record for record in project.records if record.sha256}
    robots_cache: dict[str, RobotFileParser] = {}
    iterator = iter(candidates)
    unsaved = 0
    try:
        # The requested target is a hard cap on new records added during this run.
        # Failed URLs and duplicates do not consume the cap.
        while result["downloaded"] < options.target_usable and control.wait():
            try:
                candidate = next(iterator)
            except StopIteration:
                break
            result["found"] += 1
            result["api_requests"] = options.api_requests
            try:
                status, _record = _download_candidate(project, candidate, options, existing_hashes, robots_cache)
                if status == "duplicate":
                    result["duplicates"] += 1
                else:
                    result["downloaded"] += 1
                    result[status] += 1
                    unsaved += 1
            except (HTTPError, URLError, OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
                result["failed"] += 1
                LOGGER.info("Skipped %s: %s", candidate.download_url, exc)
            if unsaved >= 10:
                project.save()
                unsaved = 0
            if progress:
                progress("download", result["downloaded"], options.target_usable, candidate.title or candidate.download_url, result.copy())
            if options.polite_delay:
                time.sleep(min(options.polite_delay, 2.0))
    finally:
        if unsaved:
            project.save()
    return result


def search_wikimedia(project: DatasetProject, query: str, options: CollectionOptions, control: CollectionControl, progress=None) -> dict[str, int]:
    query = query.strip()
    if not query:
        raise ValueError("Enter what you want to search for.")
    if not options.user_agent_contact.strip():
        raise ValueError(
            "Wikimedia requires a contact identifier in automated requests. Add an email, website, or Wikimedia username under Settings → Web Collection."
        )
    return _collect_candidates(project, _wikimedia_candidates(query, options, control, progress), options, control, progress)


def collect_webpage(project: DatasetProject, url: str, options: CollectionOptions, control: CollectionControl, progress=None) -> dict[str, int]:
    candidates = discover_webpage_images(url, options, control, progress)
    return _collect_candidates(project, candidates, options, control, progress)


def _openverse_candidates(query: str, options: CollectionOptions, control: CollectionControl, progress=None):
    endpoint = "https://api.openverse.org/v1/images/"
    page = 1
    searched = 0
    max_results = max(options.target_usable * 10, 100)
    while searched < max_results and control.wait():
        parameters = {
            "q": query,
            "page": page,
            "page_size": 20,
            "mature": "false",
        }
        if options.license_type and options.license_type != "all":
            parameters["license_type"] = options.license_type
        url = f"{endpoint}?{urlencode(parameters)}"
        try:
            with _request(url, options.request_timeout, "application/json", options.user_agent) as response:
                payload = json.loads(_read_limited(response, 6 * 1024 * 1024).decode("utf-8"))
            options.api_requests += 1
        except HTTPError as exc:
            if exc.code == 429:
                retry_after = min(int(exc.headers.get("Retry-After", "2")), 30)
                time.sleep(max(1, retry_after))
                continue
            raise
        results = payload.get("results", [])
        if not results:
            break
        for item in results:
            searched += 1
            original_url = item.get("url") or ""
            thumbnail = item.get("thumbnail") or ""
            if not original_url and not thumbnail:
                continue
            raw_tags = item.get("tags") or []
            tags = [tag.get("name", "").strip() for tag in raw_tags if isinstance(tag, dict) and tag.get("name")]
            creator = item.get("creator") or ""
            provider = item.get("provider") or item.get("source") or "Openverse"
            yield ImageCandidate(
                download_url=original_url or thumbnail,
                fallback_url=thumbnail if original_url else "",
                source_url=original_url or thumbnail,
                source_page=item.get("foreign_landing_url") or item.get("detail_url") or original_url,
                title=item.get("title") or "",
                tags=tags,
                author=creator,
                license_name=(item.get("license") or "").upper(),
                license_url=item.get("license_url") or "",
                source_name=f"Openverse / {provider}",
            )
        if progress:
            progress("discover", searched, max_results, f"Searched {searched} openly licensed images", None)
        if not payload.get("next"):
            break
        page += 1
        time.sleep(max(1.1, options.polite_delay))


def search_openverse(project: DatasetProject, query: str, options: CollectionOptions, control: CollectionControl, progress=None) -> dict[str, int]:
    query = query.strip()
    if not query:
        raise ValueError("Enter what you want to search for.")
    return _collect_candidates(project, _openverse_candidates(query, options, control, progress), options, control, progress)


def _google_query_variants(query: str, broaden: bool) -> list[str]:
    base = re.sub(r"\s+", " ", query).strip()[:180]
    if not broaden:
        return [base]
    suffixes = (
        "",
        "digital art",
        "illustration",
        "artwork",
        "character design",
        "reference sheet",
        "fan art",
        "concept art",
        "drawing",
        "render",
        "wallpaper",
        "sketch",
        "painting",
        "original character",
        "commission",
        "portrait",
        "full body",
        "3d model",
        "gallery",
        "design",
    )
    variants = []
    lowered = base.lower()
    for suffix in suffixes:
        variant = base if not suffix or suffix in lowered else f"{base} {suffix}"
        if variant not in variants:
            variants.append(variant[:200])
    return variants


def _google_candidates(
    query: str,
    options: CollectionOptions,
    control: CollectionControl,
    api_key: str,
    cse_id: str,
    progress=None,
):
    endpoint = GOOGLE_API_ENDPOINT
    seen_urls: set[str] = set()
    searched = 0
    for variant_index, variant in enumerate(_google_query_variants(query, options.broaden_google_queries), 1):
        if not control.wait():
            break
        for start in range(1, 92, 10):
            if not control.wait():
                return
            parameters = {
                "key": api_key,
                "cx": cse_id,
                "q": variant,
                "searchType": "image",
                "num": 10,
                "start": start,
                "safe": "active",
                "filter": "1",
                "imgSize": "xlarge" if options.minimum_resolution >= 1024 else "large" if options.minimum_resolution >= 512 else "medium",
            }
            if options.license_type == "commercial":
                parameters["rights"] = "cc_publicdomain|cc_attribute|cc_sharealike"
            elif options.license_type == "commercial,modification":
                parameters["rights"] = "cc_publicdomain|cc_attribute|cc_sharealike"
            url = f"{endpoint}?{urlencode(parameters)}"
            try:
                with _request(url, options.request_timeout, "application/json", options.user_agent) as response:
                    payload = json.loads(_read_limited(response, 6 * 1024 * 1024).decode("utf-8"))
                options.api_requests += 1
            except HTTPError as exc:
                options.api_requests += 1
                if exc.code in {401, 403}:
                    raise RuntimeError(
                        "Google rejected the search request. Check the API key, Search Engine ID, API access, billing/quota, and whether this is an existing Custom Search JSON API account."
                    ) from exc
                if exc.code == 429:
                    raise RuntimeError("Google's search request quota or rate limit was reached. Collection can be resumed after the quota resets.") from exc
                raise RuntimeError(f"Google image search returned HTTP {exc.code}.") from exc
            error = payload.get("error")
            if error:
                raise RuntimeError(f"Google image search error: {error.get('message', 'unknown API error')}")
            items = payload.get("items", [])
            if not items:
                break
            for item in items:
                image_url = item.get("link") or ""
                if not image_url or image_url in seen_urls:
                    continue
                seen_urls.add(image_url)
                image_info = item.get("image") or {}
                page_url = image_info.get("contextLink") or ""
                labels = item.get("labels") or []
                tags = [label.get("displayName", "") for label in labels if isinstance(label, dict) and label.get("displayName")]
                searched += 1
                yield ImageCandidate(
                    download_url=image_url,
                    fallback_url=image_info.get("thumbnailLink") or "",
                    source_url=image_url,
                    source_page=page_url,
                    title=item.get("title") or item.get("snippet") or "",
                    tags=tags,
                    source_name=f"Google Images / {item.get('displayLink', 'web')}",
                )
            if progress:
                progress(
                    "discover",
                    searched,
                    max(options.target_usable, 100),
                    f"Google search call {options.api_requests} · query variant {variant_index}",
                    None,
                )
            if not payload.get("queries", {}).get("nextPage"):
                break
            time.sleep(0.15)


def search_google(
    project: DatasetProject,
    query: str,
    options: CollectionOptions,
    control: CollectionControl,
    api_key: str,
    cse_id: str,
    progress=None,
) -> dict[str, int]:
    if not query.strip():
        raise ValueError("Enter what you want to search for.")
    if not api_key.strip() or not cse_id.strip():
        raise ValueError("Google image search needs an API key and Search Engine ID under Settings → Web Collection.")
    result = _collect_candidates(
        project,
        _google_candidates(query.strip(), options, control, api_key.strip(), cse_id.strip(), progress),
        options,
        control,
        progress,
    )
    result["api_requests"] = options.api_requests
    return result


def _browser_search_candidates(query: str, options: CollectionOptions, control: CollectionControl, progress=None):
    """Discover image URLs rendered in a visible, local Chrome session.

    This deliberately has no API key and does not attempt to evade challenges or
    access controls.  Selenium is imported here so the rest of EVE remains usable
    when browser collection is not installed.
    """
    try:
        from selenium import webdriver
        from selenium.common.exceptions import WebDriverException
        from selenium.webdriver.common.by import By
    except ImportError as exc:
        raise RuntimeError(
            "Browser image search needs Selenium. Run: python -m pip install -r requirements.txt, then restart EVE."
        ) from exc
    engine = options.browser_engine.strip().lower()
    if engine not in {"google", "bing"}:
        engine = "google"
    search_url = (
        f"https://www.google.com/search?{urlencode({'tbm': 'isch', 'safe': 'active', 'q': query})}"
        if engine == "google"
        else f"https://www.bing.com/images/search?{urlencode({'q': query, 'safeSearch': 'Strict'})}"
    )
    chrome_options = webdriver.ChromeOptions()
    chrome_options.add_argument("--start-maximized")
    if os.getenv("EVE_SPACE"):
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--user-data-dir=/tmp/eve-chrome")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    driver = None
    seen: set[str] = set()
    try:
        try:
            driver = webdriver.Chrome(options=chrome_options)
        except WebDriverException as exc:
            raise RuntimeError(
                "EVE could not open Chrome for browser image search. Install or update Google Chrome, then try again."
            ) from exc
        driver.get(search_url)
        max_candidates = max(options.target_usable * 8, 100)
        stalled = 0
        for scroll_number in range(max(1, options.browser_scroll_limit)):
            if not control.wait():
                break
            image_elements = driver.find_elements(By.CSS_SELECTOR, "img")
            new_count = 0
            for element in image_elements:
                if not control.wait():
                    break
                urls: list[str] = []
                for attribute in ("data-iurl", "data-src", "data-lazy-src", "src"):
                    value = element.get_attribute(attribute)
                    if value:
                        urls.append(value)
                srcset = element.get_attribute("srcset") or ""
                for item in srcset.split(","):
                    value = item.strip().split(" ")[0] if item.strip() else ""
                    if value:
                        urls.append(value)
                for image_url in urls:
                    try:
                        image_url = _clean_url(image_url)
                    except ValueError:
                        continue
                    if image_url in seen:
                        continue
                    seen.add(image_url)
                    new_count += 1
                    title = element.get_attribute("alt") or query
                    yield ImageCandidate(
                        download_url=image_url,
                        source_url=image_url,
                        source_page=driver.current_url,
                        title=title,
                        source_name=f"{engine.title()} Images (browser search)",
                    )
                    if len(seen) >= max_candidates:
                        return
            if progress:
                progress("discover", len(seen), max_candidates, f"{engine.title()} browser search: {len(seen)} image links found", None)
            stalled = stalled + 1 if new_count == 0 else 0
            if stalled >= 4:
                break
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1.2)
    except WebDriverException as exc:
        raise RuntimeError(
            "The browser search session ended unexpectedly. If the site displayed a challenge, complete it in Chrome and retry."
        ) from exc
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass


def search_browser_images(
    project: DatasetProject,
    query: str,
    options: CollectionOptions,
    control: CollectionControl,
    progress=None,
) -> dict[str, int]:
    query = query.strip()
    if not query:
        raise ValueError("Enter what you want to search for.")
    return _collect_candidates(project, _browser_search_candidates(query, options, control, progress), options, control, progress)

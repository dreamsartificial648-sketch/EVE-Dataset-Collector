from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from PIL import Image

from .project import DatasetProject


def _safe_component(value: str, fallback: str) -> str:
    name = Path(value.strip()).name
    name = "".join(character for character in name if character not in '<>:"/\\|?*').strip(" .")
    return name or fallback


def _flatten(image: Image.Image, background: str) -> Image.Image:
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, background)
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        return canvas
    return image.convert("RGB")


def _resize(image: Image.Image, mode: str, value: int, width: int, height: int, preserve: bool) -> Image.Image:
    if mode == "Keep Original Resolution":
        return image
    if mode == "Resize longest side":
        copy = image.copy()
        copy.thumbnail((value, value), Image.Resampling.LANCZOS)
        return copy
    if mode == "Fixed square":
        if preserve:
            copy = image.copy()
            copy.thumbnail((value, value), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA" if "A" in copy.getbands() else "RGB", (value, value), (0, 0, 0, 0) if "A" in copy.getbands() else "black")
            canvas.paste(copy, ((value - copy.width) // 2, (value - copy.height) // 2))
            return canvas
        return image.resize((value, value), Image.Resampling.LANCZOS)
    target = (max(1, width), max(1, height))
    if preserve:
        copy = image.copy()
        copy.thumbnail(target, Image.Resampling.LANCZOS)
        return copy
    return image.resize(target, Image.Resampling.LANCZOS)


def export_project(project: DatasetProject, destination_parent: Path, options: dict, progress=None, stop_event=None) -> tuple[Path, dict]:
    records = [record for record in project.records if record.status == "accepted"]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    export_name = _safe_component(options.get("name", ""), f"{project.name}_{options['preset']}_{stamp}")
    destination = destination_parent / export_name
    destination.mkdir(parents=True, exist_ok=False)
    folder_name = _safe_component(options.get("image_folder", "dataset"), "images")
    image_dir = destination / folder_name if options["preset"] != "Universal" else destination
    image_dir.mkdir(parents=True, exist_ok=True)
    exported: list[dict] = []
    failures: list[dict] = []
    target_format = options["format"]
    for index, record in enumerate(records, 1):
        if stop_event and stop_event.is_set():
            break
        source = project.image_path(record)
        stem = f"{index:06d}" if options.get("sequential", True) else Path(record.filename).stem
        try:
            if target_format == "Keep Original" and options["resolution_mode"] == "Keep Original Resolution":
                output = image_dir / f"{stem}{source.suffix.lower()}"
                shutil.copy2(source, output)
            else:
                fmt = (source.suffix.lstrip(".") if target_format == "Keep Original" else target_format).upper()
                if fmt == "JPG":
                    fmt = "JPEG"
                elif fmt in ("TIF", "TIFF"):
                    fmt = "TIFF"
                extension = ".jpg" if fmt == "JPEG" else f".{fmt.lower()}"
                output = image_dir / f"{stem}{extension}"
                with Image.open(source) as image:
                    image.load()
                    converted = _resize(image, options["resolution_mode"], options["resolution_value"], options["custom_width"], options["custom_height"], options["preserve_aspect"])
                    save_args = {}
                    if fmt == "JPEG":
                        converted = _flatten(converted, options["jpeg_background"])
                        save_args = {"quality": options["jpeg_quality"], "optimize": True}
                    elif fmt == "PNG" and converted.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                        converted = converted.convert("RGBA")
                    converted.save(output, format=fmt, **save_args)
            if options.get("captions", True) and record.caption:
                output.with_suffix(options.get("caption_extension", ".txt")).write_text(record.caption, encoding="utf-8")
            item = record.to_dict()
            item["exported_filename"] = output.name
            exported.append(item)
        except (OSError, ValueError) as exc:
            failures.append({"filename": record.filename, "error": str(exc)})
        if progress:
            progress(index, len(records), record.filename, len(failures))
    manifest = {
        "eve_export_version": 1,
        "source_project": project.name,
        "preset": options["preset"],
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "options": options,
        "images": exported,
        "failures": failures,
    }
    if options.get("metadata", True):
        (destination / "dataset.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return destination, {"exported": len(exported), "failed": len(failures), "cancelled": bool(stop_event and stop_event.is_set())}

from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps, ImageStat

from .models import ImageRecord
from .project import DatasetProject


SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def difference_hash(image: Image.Image, size: int = 8) -> str:
    gray = ImageOps.grayscale(image).resize((size + 1, size), Image.Resampling.LANCZOS)
    pixels = list(gray.tobytes())
    bits = []
    for row in range(size):
        offset = row * (size + 1)
        bits.extend(pixels[offset + col] > pixels[offset + col + 1] for col in range(size))
    return f"{sum((1 << index) for index, bit in enumerate(bits) if bit):0{size * size // 4}x}"


def inspect_image(path: Path) -> tuple[int, int, str, str, str]:
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        width, height = image.size
        image_format = image.format or path.suffix.lstrip(".").upper()
        phash = difference_hash(image)
    return width, height, image_format, sha256_file(path), phash


def _quality_heuristics(path: Path) -> tuple[float, bool]:
    with Image.open(path) as image:
        gray = ImageOps.grayscale(image)
        gray.thumbnail((512, 512), Image.Resampling.LANCZOS)
        edges = gray.filter(ImageFilter.FIND_EDGES)
        blur_score = float(ImageStat.Stat(edges).var[0])
        height = edges.height
        width = edges.width
        if width < 20 or height < 20:
            return blur_score, False
        bottom = edges.crop((0, int(height * 0.78), width, height))
        center = edges.crop((int(width * 0.15), int(height * 0.2), int(width * 0.85), int(height * 0.7)))
        bottom_edges = float(ImageStat.Stat(bottom).mean[0])
        center_edges = float(ImageStat.Stat(center).mean[0])
        watermark_suspected = bottom_edges > 32 and bottom_edges > center_edges * 1.85
        return blur_score, watermark_suspected


def _hash_distance(left: str, right: str) -> int:
    try:
        return (int(left, 16) ^ int(right, 16)).bit_count()
    except (TypeError, ValueError):
        return 64


def import_folder(project: DatasetProject, folder: Path, progress=None, stop_event=None) -> dict[str, int]:
    candidates = [path for path in folder.rglob("*") if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS]
    existing_hashes = {record.sha256: record for record in project.records if record.sha256}
    result = {"found": len(candidates), "imported": 0, "duplicates": 0, "failed": 0}
    for index, path in enumerate(candidates, 1):
        if stop_event and stop_event.is_set():
            break
        try:
            width, height, image_format, file_hash, phash = inspect_image(path)
            duplicate = existing_hashes.get(file_hash)
            filename = project.unique_filename(path.name)
            record = ImageRecord(
                id=project.new_record_id(),
                filename=filename,
                original_filename=path.name,
                status="uncertain",
                width=width,
                height=height,
                format=image_format,
                file_size=path.stat().st_size,
                source="Local folder",
                source_page=str(path.parent),
                sha256=file_hash,
                perceptual_hash=phash,
                duplicate_of=duplicate.id if duplicate else "",
            )
            project.add_record(path, record)
            if duplicate:
                result["duplicates"] += 1
            else:
                existing_hashes[file_hash] = record
            result["imported"] += 1
        except (OSError, ValueError, Image.DecompressionBombError):
            result["failed"] += 1
        if progress:
            progress(index, len(candidates), path.name, result.copy())
    project.save()
    return result


def run_quality_scan(project: DatasetProject, minimum_resolution: int, duplicate_threshold: float = 0.94) -> dict[str, int]:
    hashes: dict[str, ImageRecord] = {}
    counts = {
        "duplicates": 0,
        "near_duplicates": 0,
        "low_resolution": 0,
        "extreme_ratio": 0,
        "blurry": 0,
        "watermark": 0,
        "corrupt": 0,
    }
    for record in project.records:
        record.quality_flags = [
            flag
            for flag in record.quality_flags
            if flag not in {"Low resolution", "Extreme aspect ratio", "Potentially blurry", "Possible watermark", "Near duplicate", "Corrupt file"}
        ]
        record.near_duplicate_of = ""
        path = project.image_path(record)
        try:
            width, height, image_format, file_hash, phash = inspect_image(path)
            record.width, record.height, record.format = width, height, image_format
            record.sha256, record.perceptual_hash = file_hash, phash
            if min(width, height) < minimum_resolution:
                record.quality_flags.append("Low resolution")
                counts["low_resolution"] += 1
            if max(width, height) / max(1, min(width, height)) > 3.0:
                record.quality_flags.append("Extreme aspect ratio")
                counts["extreme_ratio"] += 1
            blur_score, watermark_suspected = _quality_heuristics(path)
            if blur_score < 55:
                record.quality_flags.append("Potentially blurry")
                counts["blurry"] += 1
            if watermark_suspected:
                record.quality_flags.append("Possible watermark")
                counts["watermark"] += 1
            if file_hash in hashes:
                record.duplicate_of = hashes[file_hash].id
                counts["duplicates"] += 1
            else:
                record.duplicate_of = ""
                hashes[file_hash] = record
        except (OSError, ValueError, Image.DecompressionBombError):
            record.quality_flags.append("Corrupt file")
            counts["corrupt"] += 1
    max_distance = max(1, round(64 * (1.0 - max(0.0, min(1.0, duplicate_threshold)))))
    band_index: dict[tuple[int, str], list[ImageRecord]] = {}
    for record in project.records:
        if not record.perceptual_hash or record.duplicate_of:
            continue
        candidates: dict[str, ImageRecord] = {}
        for band in range(4):
            chunk = record.perceptual_hash[band * 4 : band * 4 + 4]
            for candidate in band_index.get((band, chunk), []):
                candidates[candidate.id] = candidate
        nearest = None
        nearest_distance = 65
        for candidate in candidates.values():
            distance = _hash_distance(record.perceptual_hash, candidate.perceptual_hash)
            if distance < nearest_distance:
                nearest, nearest_distance = candidate, distance
        if nearest and nearest_distance <= max_distance:
            record.near_duplicate_of = nearest.id
            record.quality_flags.append("Near duplicate")
            counts["near_duplicates"] += 1
        for band in range(4):
            chunk = record.perceptual_hash[band * 4 : band * 4 + 4]
            band_index.setdefault((band, chunk), []).append(record)
    project.save()
    return counts

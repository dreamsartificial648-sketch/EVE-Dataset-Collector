from __future__ import annotations

import json
import shutil
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path

from .models import ImageRecord, utc_now


PROJECT_FOLDERS = (
    "images",
    "accepted",
    "uncertain",
    "rejected",
    "references",
    "captions",
    "metadata",
    "exports",
)


class ProjectError(RuntimeError):
    pass


class DatasetProject:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.project_file = self.root / "project.json"
        self.dataset_file = self.root / "dataset.json"
        self.info: dict = {}
        self.records: list[ImageRecord] = []
        self.load()

    @classmethod
    def create(cls, parent: Path, name: str) -> "DatasetProject":
        clean_name = "".join(c for c in name.strip() if c not in '<>:"/\\|?*').strip(" .")
        if not clean_name:
            raise ProjectError("Enter a valid dataset name.")
        root = (parent / clean_name).resolve()
        if root.exists() and any(root.iterdir()):
            raise ProjectError("A non-empty folder with that name already exists.")
        root.mkdir(parents=True, exist_ok=True)
        for folder in PROJECT_FOLDERS:
            (root / folder).mkdir(exist_ok=True)
        now = utc_now()
        info = {"name": clean_name, "version": 1, "created_at": now, "updated_at": now}
        (root / "project.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        (root / "dataset.json").write_text(json.dumps({"version": 1, "images": []}, indent=2), encoding="utf-8")
        return cls(root)

    def load(self) -> None:
        if not self.project_file.exists():
            raise ProjectError("This folder is not an EVE dataset project (project.json is missing).")
        try:
            self.info = json.loads(self.project_file.read_text(encoding="utf-8"))
            payload = json.loads(self.dataset_file.read_text(encoding="utf-8")) if self.dataset_file.exists() else {"images": []}
            self.records = [ImageRecord.from_dict(item) for item in payload.get("images", [])]
        except (json.JSONDecodeError, OSError, TypeError) as exc:
            raise ProjectError(f"The project metadata could not be read: {exc}") from exc
        for folder in PROJECT_FOLDERS:
            (self.root / folder).mkdir(exist_ok=True)

    @property
    def name(self) -> str:
        return self.info.get("name", self.root.name)

    def save(self) -> None:
        self.info["updated_at"] = utc_now()
        self._atomic_json(self.project_file, self.info)
        self._atomic_json(
            self.dataset_file,
            {"version": 1, "project": self.name, "updated_at": self.info["updated_at"], "images": [record.to_dict() for record in self.records]},
        )

    @staticmethod
    def _atomic_json(path: Path, payload: dict) -> None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)

    def image_path(self, record: ImageRecord) -> Path:
        return self.root / "images" / record.filename

    def caption_path(self, record: ImageRecord) -> Path:
        return self.root / "captions" / f"{Path(record.filename).stem}.txt"

    def set_caption(self, record: ImageRecord, caption: str) -> None:
        record.caption = caption.strip()
        path = self.caption_path(record)
        if record.caption:
            path.write_text(record.caption, encoding="utf-8")
        elif path.exists():
            path.unlink()
        self.save()

    def stats(self) -> dict[str, int]:
        counts = Counter(record.status for record in self.records)
        counts["total"] = len(self.records)
        counts["duplicates"] = sum(bool(record.duplicate_of) for record in self.records)
        counts["near_duplicates"] = sum(bool(record.near_duplicate_of) for record in self.records)
        return dict(counts)

    def get(self, record_id: str) -> ImageRecord | None:
        return next((record for record in self.records if record.id == record_id), None)

    def unique_filename(self, original: str) -> str:
        source = Path(original)
        stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in source.stem)[:80] or "image"
        suffix = source.suffix.lower()
        candidate = f"{stem}{suffix}"
        used = {record.filename.lower() for record in self.records}
        index = 2
        while candidate.lower() in used or (self.root / "images" / candidate).exists():
            candidate = f"{stem}_{index}{suffix}"
            index += 1
        return candidate

    def add_record(self, source_path: Path, record: ImageRecord) -> None:
        target = self.root / "images" / record.filename
        shutil.copy2(source_path, target)
        self.records.append(record)

    def remove_records(self, record_ids: set[str]) -> int:
        targets = [record for record in self.records if record.id in record_ids]
        if not targets:
            return 0
        trash = self.root / "metadata" / "trash" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        trash.mkdir(parents=True, exist_ok=False)
        moved: list[tuple[Path, Path]] = []
        original_records = self.records[:]
        try:
            for record in targets:
                for source in (self.image_path(record), self.caption_path(record)):
                    if not source.exists():
                        continue
                    destination = trash / f"{record.id[:8]}-{source.name}"
                    shutil.move(str(source), str(destination))
                    moved.append((source, destination))
            self.records = [record for record in self.records if record.id not in record_ids]
            self.save()
        except OSError as exc:
            self.records = original_records
            for source, destination in reversed(moved):
                try:
                    if destination.exists():
                        shutil.move(str(destination), str(source))
                except OSError:
                    pass
            raise ProjectError(f"Could not remove the selected images safely: {exc}") from exc
        return len(targets)

    def rename(self, new_name: str) -> None:
        clean_name = "".join(c for c in new_name.strip() if c not in '<>:"/\\|?*').strip(" .")
        if not clean_name:
            raise ProjectError("Enter a valid dataset name.")
        self.info["name"] = clean_name
        self.save()

    def new_record_id(self) -> str:
        return uuid.uuid4().hex

    def report_filename(self) -> str:
        return f"analysis-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class ImageRecord:
    id: str
    filename: str
    original_filename: str
    status: str = "uncertain"
    caption: str = ""
    tags: list[str] = field(default_factory=list)
    width: int = 0
    height: int = 0
    format: str = ""
    file_size: int = 0
    source: str = "Local import"
    source_url: str = ""
    source_page: str = ""
    source_title: str = ""
    author: str = ""
    license_name: str = ""
    license_url: str = ""
    imported_at: str = field(default_factory=utc_now)
    sha256: str = ""
    perceptual_hash: str = ""
    duplicate_of: str = ""
    near_duplicate_of: str = ""
    eve_score: float | None = None
    positive_similarity: float | None = None
    negative_similarity: float | None = None
    query_similarity: float | None = None
    quality_flags: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ImageRecord":
        allowed = cls.__dataclass_fields__.keys()
        return cls(**{key: value for key, value in data.items() if key in allowed})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

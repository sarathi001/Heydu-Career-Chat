"""Student profile repository. JSON-backed today, swappable for a DB later."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StudentProfile:
    student_id: str
    name: str
    age: int
    education_level: str
    field_of_study: str
    institution: str | None = None
    skills: tuple[str, ...] = ()
    interests: tuple[str, ...] = ()
    target_role: str | None = None
    location: str | None = None
    years_of_experience: float = 0.0

    @classmethod
    def from_dict(cls, data: dict) -> "StudentProfile":
        return cls(
            student_id=str(data["student_id"]),
            name=data["name"],
            age=int(data["age"]),
            education_level=data["education_level"],
            field_of_study=data["field_of_study"],
            institution=data.get("institution"),
            skills=tuple(data.get("skills", [])),
            interests=tuple(data.get("interests", [])),
            target_role=data.get("target_role"),
            location=data.get("location"),
            years_of_experience=float(data.get("years_of_experience", 0)),
        )


class ProfileNotFoundError(KeyError):
    """Raised when no profile matches the supplied student_id."""


class StudentProfileRepository:
    def __init__(self, source_path: Path) -> None:
        self._path = Path(source_path)

    @lru_cache(maxsize=1)
    def _load_all(self) -> dict[str, StudentProfile]:
        if not self._path.exists():
            raise FileNotFoundError(f"Profile source not found: {self._path}")
        with self._path.open(encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, list):
            raise ValueError("Profile file must contain a JSON array")
        profiles = {p["student_id"]: StudentProfile.from_dict(p) for p in raw}
        logger.info("Loaded %d profile(s) from %s", len(profiles), self._path)
        return profiles

    def get(self, student_id: str) -> StudentProfile:
        try:
            return self._load_all()[student_id]
        except KeyError as exc:
            raise ProfileNotFoundError(student_id) from exc

    def reload(self) -> None:
        """Bust the cache if you edit the file at runtime."""
        self._load_all.cache_clear()

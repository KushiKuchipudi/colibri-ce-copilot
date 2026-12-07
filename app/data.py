"""Loads the sample rules, topics, course catalog and presets from data/*.json."""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

PROFESSIONS = {"nursing": "Nursing", "real_estate": "Real Estate"}


@dataclass(frozen=True)
class Catalog:
    topics: dict[str, str]
    rules: dict[tuple[str, str], dict]
    courses: list[dict]
    presets: list[dict]

    def states_for(self, profession: str) -> list[str]:
        return sorted(state for (prof, state) in self.rules if prof == profession)

    def topic_label(self, topic_id: str) -> str:
        return self.topics.get(topic_id, topic_id)


def _read(data_dir: Path, name: str):
    return json.loads((data_dir / name).read_text())


def load_catalog(data_dir: Path = DATA_DIR) -> Catalog:
    rules = {(r["profession"], r["state"]): r for r in _read(data_dir, "rules.json")}
    return Catalog(
        topics=_read(data_dir, "topics.json"),
        rules=rules,
        courses=_read(data_dir, "courses.json"),
        presets=_read(data_dir, "presets.json"),
    )


@lru_cache(maxsize=1)
def get_catalog() -> Catalog:
    return load_catalog()

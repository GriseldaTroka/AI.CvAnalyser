import json
from pathlib import Path


def _load_dataset():
    dataset_path = Path(__file__).resolve().parent.parent / "data" / "skills_dataset.json"
    with open(dataset_path, "r", encoding="utf-8") as dataset_file:
        return json.load(dataset_file)


_dataset = _load_dataset()

CATEGORIES = _dataset.get("categories", {})
SKILL_ALIASES = _dataset.get("aliases", {})
CATEGORY_ORDER = list(CATEGORIES.keys())

SKILLS_LIST = []
SKILL_CATEGORY_MAP = {}

for category, skills in CATEGORIES.items():
    for skill in skills:
        if skill not in SKILLS_LIST:
            SKILLS_LIST.append(skill)
        SKILL_CATEGORY_MAP[skill] = category

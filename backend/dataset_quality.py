import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

GENERIC_SKILLS = {
    "communication",
    "leadership",
    "knowledge",
    "experience",
    "ability",
    "skills",
    "other",
}


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path: Path, payload):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2, ensure_ascii=False)


def normalize_skill(skill: str) -> str:
    return " ".join(skill.strip().split()).lower()


def audit_dataset(dataset):
    categories = dataset.get("categories", {})
    aliases = dataset.get("aliases", {})

    issues = []
    warnings = []

    if not categories or not isinstance(categories, dict):
        issues.append("Dataset has no valid categories object.")
        return issues, warnings, {}, {}

    if not isinstance(aliases, dict):
        issues.append("Dataset aliases must be an object.")
        aliases = {}

    skills_by_category = {}
    all_skills = []
    category_for_skill = defaultdict(set)

    for category, skills in categories.items():
        if not isinstance(skills, list):
            issues.append(f"Category '{category}' is not a list.")
            continue

        normalized = [normalize_skill(skill) for skill in skills if isinstance(skill, str)]
        skills_by_category[category] = normalized

        dupes = [skill for skill, count in Counter(normalized).items() if count > 1]
        if dupes:
            warnings.append(f"Category '{category}' has {len(dupes)} duplicates.")

        for skill in normalized:
            if not skill:
                warnings.append(f"Category '{category}' contains empty skill entries.")
                continue
            if len(skill) < 2:
                warnings.append(f"Category '{category}' has very short skill: '{skill}'.")
            if skill in GENERIC_SKILLS:
                warnings.append(f"Category '{category}' has generic skill: '{skill}'.")
            all_skills.append(skill)
            category_for_skill[skill].add(category)

    cross_category = {skill: sorted(list(cats)) for skill, cats in category_for_skill.items() if len(cats) > 1}
    if cross_category:
        warnings.append(f"{len(cross_category)} skills appear in multiple categories.")

    normalized_aliases = {}
    for alias, target in aliases.items():
        if not isinstance(alias, str) or not isinstance(target, str):
            warnings.append("Found non-string alias entry; it will be ignored in fixes.")
            continue
        alias_key = normalize_skill(alias)
        alias_target = normalize_skill(target)
        normalized_aliases[alias_key] = alias_target

    skills_set = set(all_skills)
    missing_alias_targets = sorted([target for target in set(normalized_aliases.values()) if target not in skills_set])
    if missing_alias_targets:
        warnings.append(f"{len(missing_alias_targets)} alias targets are missing from categories.")

    return issues, warnings, skills_by_category, normalized_aliases


def audit_csv(csv_path: Path):
    if not csv_path.exists():
        return {"exists": False}

    missing_task_rows = []
    duplicate_rows = Counter()
    total_rows = 0

    with open(csv_path, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in reader:
            total_rows += 1
            skill = (row.get("SKILL") or "").strip()
            task = (row.get("TASK") or "").strip()

            if skill and not task:
                missing_task_rows.append(skill)

            duplicate_rows[(skill.lower(), task.lower())] += 1

    duplicate_count = sum(1 for count in duplicate_rows.values() if count > 1)

    return {
        "exists": True,
        "total_rows": total_rows,
        "missing_task_count": len(missing_task_rows),
        "missing_task_examples": missing_task_rows[:10],
        "duplicate_row_count": duplicate_count,
    }


def apply_fixes(dataset, skills_by_category, normalized_aliases):
    fixed_categories = {}

    for category, skills in skills_by_category.items():
        unique_sorted = sorted(set(skill for skill in skills if skill))
        fixed_categories[category] = unique_sorted

    skills_set = set(skill for skills in fixed_categories.values() for skill in skills)
    fixed_aliases = {
        alias: target
        for alias, target in normalized_aliases.items()
        if alias and target and alias != target and target in skills_set
    }

    return {
        "categories": fixed_categories,
        "aliases": dict(sorted(fixed_aliases.items())),
    }


def main():
    parser = argparse.ArgumentParser(description="Validate and optionally clean skills dataset.")
    parser.add_argument("--dataset", default="data/skills_dataset.json", help="Path to skills dataset JSON.")
    parser.add_argument("--csv", default="skill_task_dictionary.csv", help="Path to source CSV file.")
    parser.add_argument("--fix", action="store_true", help="Apply safe fixes to dataset and overwrite JSON.")
    args = parser.parse_args()

    dataset_path = Path(args.dataset)
    csv_path = Path(args.csv)

    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    dataset = load_json(dataset_path)
    issues, warnings, skills_by_category, normalized_aliases = audit_dataset(dataset)
    csv_report = audit_csv(csv_path)

    print("\n=== Dataset Quality Report ===")
    print(f"Dataset: {dataset_path}")
    print(f"Categories: {len(skills_by_category)}")
    print(f"Total skills: {sum(len(skills) for skills in skills_by_category.values())}")
    print(f"Total aliases: {len(normalized_aliases)}")

    if issues:
        print("\n[ERRORS]")
        for issue in issues:
            print(f"- {issue}")

    if warnings:
        print("\n[WARNINGS]")
        for warning in warnings[:20]:
            print(f"- {warning}")
        if len(warnings) > 20:
            print(f"- ... and {len(warnings) - 20} more warnings")

    if csv_report.get("exists"):
        print("\n=== CSV Quality Report ===")
        print(f"CSV: {csv_path}")
        print(f"Rows: {csv_report['total_rows']}")
        print(f"Rows missing TASK: {csv_report['missing_task_count']}")
        print(f"Duplicate SKILL/TASK rows: {csv_report['duplicate_row_count']}")
        if csv_report["missing_task_examples"]:
            print("Missing TASK examples:")
            for example in csv_report["missing_task_examples"]:
                print(f"- {example}")
    else:
        print("\nCSV file not found. Skipping CSV checks.")

    if args.fix:
        fixed = apply_fixes(dataset, skills_by_category, normalized_aliases)
        save_json(dataset_path, fixed)
        print("\n✅ Applied safe fixes:")
        print("- Lowercased/normalized skills and aliases")
        print("- Removed duplicates in each category")
        print("- Removed aliases with missing targets")
        print("- Sorted entries for stable diffs")


if __name__ == "__main__":
    main()

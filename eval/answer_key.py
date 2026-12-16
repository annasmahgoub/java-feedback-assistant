"""Load answer_key.json (the ground truth) and check it against the real files.

This lives in eval/, not grader/, so the code that builds prompts never touches
the answers.

Check a key from the repo root with:
    python -m eval.answer_key assignments/sorting_lab
"""

import argparse
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, TypeAdapter, ValidationError

from grader.rubric import SNAKE_CASE, load_rubric
from grader.schemas import Rubric

# Split sizes from SPEC.md section 9.3.
EXPECTED_SPLIT_SIZES = {"dev": 8, "test": 12}

# A bug with this type marks its submission as one that does not compile.
COMPILE_ERROR_TYPE = "compile_error"


class PlantedBug(BaseModel):
    """One deliberate bug and exactly where it is."""

    bug_id: str
    file: str
    line_start: int
    line_end: int
    rubric_category_id: str
    type: str
    description: str


class SubmissionKey(BaseModel):
    """The truth about one submission. A clean submission has an empty bugs list."""

    bugs: list[PlantedBug]
    ta_scores: dict[str, float]
    split: Literal["dev", "test"]


def load_answer_key(
    path: Path, rubric: Rubric, submissions_dir: Path
) -> dict[str, SubmissionKey]:
    """Read and validate the key, because a wrong key makes every metric wrong.

    Returns a dict from submission name (e.g. "sub_07") to its entry. Raises
    FileNotFoundError if a path is missing, or ValueError listing what to fix.
    """
    if not path.is_file():
        raise FileNotFoundError(f"Answer key not found: {path}")
    if not submissions_dir.is_dir():
        raise FileNotFoundError(f"Submissions folder not found: {submissions_dir}")

    # TypeAdapter lets pydantic validate a plain dict of models, which matches the
    # file: its top level is submission names, not fixed field names.
    adapter = TypeAdapter(dict[str, SubmissionKey])
    try:
        answer_key = adapter.validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as error:
        raise ValueError(f"Answer key {path} has the wrong format:\n{error}") from error

    problems = find_folder_problems(answer_key, submissions_dir)
    problems += find_duplicate_bug_ids(answer_key)
    for name, entry in answer_key.items():
        problems += find_score_problems(name, entry, rubric)
        for bug in entry.bugs:
            problems += find_bug_problems(bug, rubric, submissions_dir / name)
    problems += find_split_problems(answer_key)

    if problems:
        raise ValueError(f"Answer key {path} is invalid:\n- " + "\n- ".join(problems))
    return answer_key


def find_folder_problems(
    answer_key: dict[str, SubmissionKey], submissions_dir: Path
) -> list[str]:
    """Check that submission folders and answer key entries match one to one."""
    folder_names = {path.name for path in submissions_dir.iterdir() if path.is_dir()}
    problems: list[str] = []
    for name in sorted(folder_names - answer_key.keys()):
        problems.append(f"{name}: folder exists but has no answer key entry")
    for name in sorted(answer_key.keys() - folder_names):
        problems.append(f"{name}: in the answer key but has no submission folder")
    return problems


def find_duplicate_bug_ids(answer_key: dict[str, SubmissionKey]) -> list[str]:
    """Check that bug ids are unique across the key, since metrics count by id."""
    problems: list[str] = []
    seen_ids: set[str] = set()
    for entry in answer_key.values():
        for bug in entry.bugs:
            if bug.bug_id in seen_ids:
                problems.append(f"{bug.bug_id}: bug_id is used more than once")
            seen_ids.add(bug.bug_id)
    return problems


def find_score_problems(name: str, entry: SubmissionKey, rubric: Rubric) -> list[str]:
    """Check that every rubric category has one TA score within its range."""
    problems: list[str] = []
    max_points = {category.id: category.max_points for category in rubric.categories}

    for category_id in max_points:
        if category_id not in entry.ta_scores:
            problems.append(f"{name}: ta_scores is missing '{category_id}'")
    for category_id, score in entry.ta_scores.items():
        if category_id not in max_points:
            problems.append(f"{name}: ta_scores has unknown category '{category_id}'")
        elif not 0 <= score <= max_points[category_id]:
            problems.append(
                f"{name}: score {score:g} for '{category_id}' is outside "
                f"0 to {max_points[category_id]:g}"
            )
    return problems


def find_bug_problems(
    bug: PlantedBug, rubric: Rubric, submission_dir: Path
) -> list[str]:
    """Check that a bug uses valid labels and points at lines that exist."""
    problems: list[str] = []
    category_ids = {category.id for category in rubric.categories}
    if bug.rubric_category_id not in category_ids:
        problems.append(f"{bug.bug_id}: unknown category '{bug.rubric_category_id}'")
    if not SNAKE_CASE.fullmatch(bug.type):
        problems.append(f"{bug.bug_id}: type '{bug.type}' must be lowercase snake_case")

    # Compare with the listed names because macOS would accept "main.java" for Main.java.
    java_files = {path.name: path for path in submission_dir.glob("*.java")}
    if bug.file not in java_files:
        problems.append(f"{bug.bug_id}: file '{bug.file}' is not in {submission_dir}")
        return problems

    line_count = len(java_files[bug.file].read_text(encoding="utf-8").splitlines())
    if not 1 <= bug.line_start <= bug.line_end <= line_count:
        problems.append(
            f"{bug.bug_id}: lines {bug.line_start}-{bug.line_end} are not valid in "
            f"{bug.file}, which has {line_count} lines"
        )
    return problems


def find_split_problems(answer_key: dict[str, SubmissionKey]) -> list[str]:
    """Check split sizes, and that each split has a clean and a non-compiling one."""
    problems: list[str] = []
    for split, expected_size in EXPECTED_SPLIT_SIZES.items():
        entries = [entry for entry in answer_key.values() if entry.split == split]
        if len(entries) != expected_size:
            problems.append(
                f"{split} split has {len(entries)} submissions; expected {expected_size}"
            )

        has_clean = False
        has_compile_error = False
        for entry in entries:
            if not entry.bugs:
                has_clean = True
            for bug in entry.bugs:
                if bug.type == COMPILE_ERROR_TYPE:
                    has_compile_error = True
        if not has_clean:
            problems.append(f"{split} split needs a clean submission (empty bugs list)")
        if not has_compile_error:
            problems.append(
                f"{split} split needs a submission with a '{COMPILE_ERROR_TYPE}' bug"
            )
    return problems


def main() -> None:
    """Check one assignment's answer key from the command line."""
    parser = argparse.ArgumentParser(description="Validate an answer key.")
    parser.add_argument("assignment", type=Path, help="e.g. assignments/sorting_lab")
    folder = parser.parse_args().assignment

    try:
        rubric = load_rubric(folder / "rubric.json")
        answer_key = load_answer_key(
            folder / "answer_key.json", rubric, folder / "submissions"
        )
    except (FileNotFoundError, ValueError) as error:
        # Exit with just the message; a traceback would bury the list of fixes.
        raise SystemExit(str(error)) from error

    bug_count = sum(len(entry.bugs) for entry in answer_key.values())
    print(f"Answer key OK: {len(answer_key)} submissions, {bug_count} planted bugs.")


if __name__ == "__main__":
    main()

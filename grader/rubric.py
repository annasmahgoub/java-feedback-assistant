"""Load rubric.json and check it before anything else uses it."""

import math
import re
import warnings
from pathlib import Path

from pydantic import ValidationError

from grader.schemas import Rubric

# Lowercase words separated by single underscores, e.g. "merge_sort".
SNAKE_CASE = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*")

MIN_EXPECTED_CATEGORIES = 8
MAX_EXPECTED_CATEGORIES = 10


def load_rubric(path: Path) -> Rubric:
    """Read and validate a rubric, so mistakes surface before any API call is paid for.

    Raises FileNotFoundError if the file is missing, or ValueError listing what to fix.
    """
    if not path.is_file():
        raise FileNotFoundError(f"Rubric file not found: {path}")

    try:
        rubric = Rubric.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as error:
        # Pydantic catches bad JSON, missing fields, and wrong types.
        raise ValueError(f"Rubric {path} has the wrong format:\n{error}") from error

    problems = find_rubric_problems(rubric)
    if problems:
        raise ValueError(f"Rubric {path} is invalid:\n- " + "\n- ".join(problems))

    count = len(rubric.categories)
    if not MIN_EXPECTED_CATEGORIES <= count <= MAX_EXPECTED_CATEGORIES:
        warnings.warn(
            f"Rubric {path} has {count} categories; expected "
            f"{MIN_EXPECTED_CATEGORIES} to {MAX_EXPECTED_CATEGORIES}."
        )
    return rubric


def find_rubric_problems(rubric: Rubric) -> list[str]:
    """Return every broken rule, so the author can fix them all in one pass."""
    problems: list[str] = []
    seen_ids: set[str] = set()

    for category in rubric.categories:
        if not SNAKE_CASE.fullmatch(category.id):
            problems.append(f"category id '{category.id}' must be lowercase snake_case")
        if category.id in seen_ids:
            problems.append(f"category id '{category.id}' is used more than once")
        seen_ids.add(category.id)
        if category.max_points <= 0:
            problems.append(
                f"category '{category.id}' has max_points {category.max_points:g}; "
                "it must be positive"
            )

    points_sum = sum(category.max_points for category in rubric.categories)
    # isclose, not ==, because fractional points like 0.1 + 0.2 don't add up exactly.
    if not math.isclose(points_sum, rubric.total_points):
        problems.append(
            f"max_points add up to {points_sum:g}, "
            f"but total_points is {rubric.total_points:g}"
        )
    return problems

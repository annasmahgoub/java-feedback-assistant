"""Tests for rubric loading: one test per rule in SPEC.md section 3.3."""

import json
import warnings
from pathlib import Path

import pytest

from grader.rubric import load_rubric


def make_rubric(category_count: int = 8) -> dict:
    """Build a valid rubric that each test can then break in one way."""
    categories = []
    for number in range(1, category_count + 1):
        categories.append(
            {
                "id": f"category_{number}",
                "name": f"Category {number}",
                "max_points": 10,
                "description": "What full marks look like.",
            }
        )
    return {
        "assignment": "Example Lab",
        "total_points": 10 * category_count,
        "categories": categories,
    }


def write_rubric(folder: Path, data: dict) -> Path:
    """Save rubric data as a real file, since load_rubric takes a path."""
    path = folder / "rubric.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("category_count", [8, 10])
def test_valid_rubric_loads_without_warning(tmp_path: Path, category_count: int) -> None:
    path = write_rubric(tmp_path, make_rubric(category_count))
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # any warning fails this test
        rubric = load_rubric(path)
    assert rubric.assignment == "Example Lab"
    assert len(rubric.categories) == category_count


def test_fractional_points_can_sum_to_total(tmp_path: Path) -> None:
    data = make_rubric()
    for category in data["categories"]:
        category["max_points"] = 0.1
    data["total_points"] = 0.8
    assert load_rubric(write_rubric(tmp_path, data)).total_points == 0.8


def test_notes_are_kept(tmp_path: Path) -> None:
    data = make_rubric()
    data["notes"] = "Built-in sorts earn no credit."
    rubric = load_rubric(write_rubric(tmp_path, data))
    assert rubric.notes == "Built-in sorts earn no credit."


def test_notes_are_optional(tmp_path: Path) -> None:
    assert load_rubric(write_rubric(tmp_path, make_rubric())).notes == ""


def test_duplicate_id_is_rejected(tmp_path: Path) -> None:
    data = make_rubric()
    data["categories"][1]["id"] = "category_1"
    with pytest.raises(ValueError, match="'category_1' is used more than once"):
        load_rubric(write_rubric(tmp_path, data))


@pytest.mark.parametrize("bad_id", ["MergeSort", "merge-sort", "merge sort", "_merge", ""])
def test_non_snake_case_id_is_rejected(tmp_path: Path, bad_id: str) -> None:
    data = make_rubric()
    data["categories"][0]["id"] = bad_id
    with pytest.raises(ValueError, match="must be lowercase snake_case"):
        load_rubric(write_rubric(tmp_path, data))


@pytest.mark.parametrize("bad_points", [0, -5])
def test_non_positive_points_are_rejected(tmp_path: Path, bad_points: int) -> None:
    data = make_rubric()
    data["categories"][0]["max_points"] = bad_points
    data["total_points"] = 70 + bad_points  # keep the sum right to isolate this rule
    with pytest.raises(ValueError, match="must be positive"):
        load_rubric(write_rubric(tmp_path, data))


def test_wrong_total_is_rejected(tmp_path: Path) -> None:
    data = make_rubric()
    data["total_points"] = 100
    with pytest.raises(ValueError, match="add up to 80, but total_points is 100"):
        load_rubric(write_rubric(tmp_path, data))


def test_all_problems_are_reported_together(tmp_path: Path) -> None:
    data = make_rubric()
    data["categories"][0]["id"] = "Bad-Id"
    data["total_points"] = 100
    with pytest.raises(ValueError) as error:
        load_rubric(write_rubric(tmp_path, data))
    assert "snake_case" in str(error.value)
    assert "total_points" in str(error.value)


@pytest.mark.parametrize("category_count", [7, 11])
def test_unusual_category_count_only_warns(tmp_path: Path, category_count: int) -> None:
    path = write_rubric(tmp_path, make_rubric(category_count))
    with pytest.warns(UserWarning, match=f"has {category_count} categories"):
        rubric = load_rubric(path)
    assert len(rubric.categories) == category_count


def test_missing_field_is_rejected(tmp_path: Path) -> None:
    data = make_rubric()
    del data["categories"][0]["max_points"]
    with pytest.raises(ValueError, match="max_points"):
        load_rubric(write_rubric(tmp_path, data))


def test_malformed_json_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "rubric.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="wrong format"):
        load_rubric(path)


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Rubric file not found"):
        load_rubric(tmp_path / "rubric.json")

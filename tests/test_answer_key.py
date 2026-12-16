"""Tests for answer key validation, using made-up submissions (not the Sorting Lab)."""

import json
import sys
from pathlib import Path

import pytest

from eval.answer_key import SubmissionKey, load_answer_key, main
from grader.schemas import Rubric, RubricCategory

RUBRIC = Rubric(
    assignment="Example Lab",
    total_points=20,
    categories=[
        RubricCategory(id="loops", name="Loops", max_points=10, description="Loops."),
        RubricCategory(id="style", name="Style", max_points=10, description="Style."),
    ],
)


def make_bug(name: str, bug_type: str) -> dict:
    """Build one valid bug for a submission."""
    return {
        "bug_id": f"{name}_b1",
        "file": "Example.java",
        "line_start": 2,
        "line_end": 2,
        "rubric_category_id": "loops",
        "type": bug_type,
        "description": "A made-up bug.",
    }


def make_key() -> dict:
    """Build a valid 8 dev / 12 test key that each test can then break in one way.

    sub_01 and sub_09 are clean; sub_02 and sub_10 do not compile.
    """
    key = {}
    for number in range(1, 21):
        name = f"sub_{number:02d}"
        bugs = [make_bug(name, "off_by_one")]
        if number in (1, 9):
            bugs = []
        if number in (2, 10):
            bugs = [make_bug(name, "compile_error")]
        key[name] = {
            "bugs": bugs,
            "ta_scores": {"loops": 7, "style": 10},
            "split": "dev" if number <= 8 else "test",
        }
    return key


@pytest.fixture
def submissions_dir(tmp_path: Path) -> Path:
    """Create 20 submission folders, each with one three-line Java file."""
    folder = tmp_path / "submissions"
    for number in range(1, 21):
        submission = folder / f"sub_{number:02d}"
        submission.mkdir(parents=True)
        (submission / "Example.java").write_text("class Example {\n\n}\n")
    return folder


def load(key: dict, submissions_dir: Path) -> dict[str, SubmissionKey]:
    """Save the key next to the submissions and load it."""
    path = submissions_dir.parent / "answer_key.json"
    path.write_text(json.dumps(key), encoding="utf-8")
    return load_answer_key(path, RUBRIC, submissions_dir)


def test_valid_key_loads(submissions_dir: Path) -> None:
    answer_key = load(make_key(), submissions_dir)
    assert len(answer_key) == 20
    assert answer_key["sub_01"].bugs == []
    assert answer_key["sub_03"].bugs[0].type == "off_by_one"


def test_folder_without_entry_is_rejected(submissions_dir: Path) -> None:
    (submissions_dir / "sub_21").mkdir()
    with pytest.raises(ValueError, match="sub_21: folder exists but has no answer key"):
        load(make_key(), submissions_dir)


def test_entry_without_folder_is_rejected(submissions_dir: Path) -> None:
    key = make_key()
    key["sub_21"] = key["sub_03"]
    with pytest.raises(ValueError, match="sub_21: in the answer key but has no"):
        load(key, submissions_dir)


def test_duplicate_bug_id_is_rejected(submissions_dir: Path) -> None:
    key = make_key()
    key["sub_04"]["bugs"][0]["bug_id"] = "sub_03_b1"
    with pytest.raises(ValueError, match="sub_03_b1: bug_id is used more than once"):
        load(key, submissions_dir)


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("rubric_category_id", "unknown", "unknown category 'unknown'"),
        ("type", "Off By One", "must be lowercase snake_case"),
        ("file", "Missing.java", "'Missing.java' is not in"),
        ("file", "example.java", "'example.java' is not in"),
        ("line_start", 0, "lines 0-2 are not valid"),
        ("line_start", 3, "lines 3-2 are not valid"),
        ("line_end", 4, "lines 2-4 are not valid"),
    ],
)
def test_bad_bug_is_rejected(
    submissions_dir: Path, field: str, value: str | int, message: str
) -> None:
    key = make_key()
    key["sub_03"]["bugs"][0][field] = value
    with pytest.raises(ValueError, match=message):
        load(key, submissions_dir)


@pytest.mark.parametrize(
    "scores, message",
    [
        ({"loops": 7}, "missing 'style'"),
        ({"loops": 7, "style": 10, "extra": 1}, "unknown category 'extra'"),
        ({"loops": 11, "style": 10}, "score 11 for 'loops' is outside 0 to 10"),
        ({"loops": -1, "style": 10}, "score -1 for 'loops' is outside 0 to 10"),
    ],
)
def test_bad_scores_are_rejected(
    submissions_dir: Path, scores: dict[str, int], message: str
) -> None:
    key = make_key()
    key["sub_03"]["ta_scores"] = scores
    with pytest.raises(ValueError, match=message):
        load(key, submissions_dir)


def test_wrong_split_sizes_are_rejected(submissions_dir: Path) -> None:
    key = make_key()
    key["sub_03"]["split"] = "test"
    with pytest.raises(ValueError) as error:
        load(key, submissions_dir)
    assert "dev split has 7 submissions; expected 8" in str(error.value)
    assert "test split has 13 submissions; expected 12" in str(error.value)


def test_split_without_clean_submission_is_rejected(submissions_dir: Path) -> None:
    key = make_key()
    key["sub_01"]["bugs"] = [make_bug("sub_01", "off_by_one")]
    with pytest.raises(ValueError, match="dev split needs a clean submission"):
        load(key, submissions_dir)


def test_split_without_compile_error_is_rejected(submissions_dir: Path) -> None:
    key = make_key()
    key["sub_10"]["bugs"][0]["type"] = "off_by_one"
    with pytest.raises(ValueError, match="test split needs a submission with a"):
        load(key, submissions_dir)


def test_unknown_split_name_is_rejected(submissions_dir: Path) -> None:
    key = make_key()
    key["sub_03"]["split"] = "train"
    with pytest.raises(ValueError, match="wrong format"):
        load(key, submissions_dir)


def test_missing_paths_are_reported(submissions_dir: Path, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Answer key not found"):
        load_answer_key(tmp_path / "nope.json", RUBRIC, submissions_dir)
    path = tmp_path / "answer_key.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="Submissions folder not found"):
        load_answer_key(path, RUBRIC, tmp_path / "nope")


def test_command_line_reports_success_and_failure(
    submissions_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    folder = submissions_dir.parent
    monkeypatch.setattr(sys, "argv", ["answer_key", str(folder)])
    with pytest.raises(SystemExit, match="Rubric file not found"):
        main()

    (folder / "rubric.json").write_text(RUBRIC.model_dump_json(), encoding="utf-8")
    (folder / "answer_key.json").write_text(json.dumps(make_key()), encoding="utf-8")
    with pytest.warns(UserWarning, match="has 2 categories"):
        main()
    assert "Answer key OK: 20 submissions, 18 planted bugs." in capsys.readouterr().out

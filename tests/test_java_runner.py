"""Tests for java_runner. Parsing tests are pure Python; the rest call real javac/java."""

import shutil
from pathlib import Path

import pytest

from grader import config, java_runner
from grader.java_runner import find_missing_tests, parse_test_output, run_submission

FIXTURES = Path(__file__).parent / "fixtures" / "java"
DRIVERS = FIXTURES / "drivers"
SORTING_LAB = Path(__file__).parent.parent / "assignments" / "sorting_lab"

needs_java = pytest.mark.skipif(
    shutil.which("javac") is None or shutil.which("java") is None,
    reason="javac/java not installed (JDK 17+ needed); skipping tests that run real Java",
)


def statuses(result) -> dict[str, str]:
    """Map test name -> status, to keep assertions short."""
    return {test.name: test.status for test in result.tests}


# ---------- Parsing (no Java needed) ----------


def test_parse_reads_each_status_and_detail() -> None:
    stdout = (
        "TEST a PASS\n"
        "TEST b FAIL expected=[1, 2] actual=[2, 1]\n"
        "TEST c ERROR ArithmeticException: / by zero\n"
    )
    results = parse_test_output(stdout)
    assert [(r.name, r.status, r.detail) for r in results] == [
        ("a", "PASS", ""),
        ("b", "FAIL", "expected=[1, 2] actual=[2, 1]"),
        ("c", "ERROR", "ArithmeticException: / by zero"),
    ]


def test_parse_ignores_other_lines() -> None:
    stdout = "Read 10 people.\n\nTEST a PASSED\nTEST b MAYBE\ntest c PASS\nTEST d PASS\n"
    assert [r.name for r in parse_test_output(stdout)] == ["d"]


def test_parse_finds_result_after_text_without_newline() -> None:
    # Student code printed a prompt with print(), not println(), just before the result.
    results = parse_test_output("Pick an option (1-7): TEST a PASS\n")
    assert [(r.name, r.status) for r in results] == [("a", "PASS")]


def test_parse_keeps_first_of_duplicate_names() -> None:
    results = parse_test_output("TEST a FAIL expected=1 actual=2\nTEST a PASS\n")
    assert [(r.name, r.status) for r in results] == [("a", "FAIL")]


def test_parse_handles_windows_line_endings() -> None:
    results = parse_test_output("TEST a PASS\r\nTEST b FAIL expected=1 actual=2\r\n")
    assert [(r.name, r.detail) for r in results] == [("a", ""), ("b", "expected=1 actual=2")]


def test_missing_tests_are_timeouts_only_when_the_run_timed_out() -> None:
    reported = parse_test_output("TEST a PASS\n")
    timed_out = find_missing_tests(reported, ["a", "b"], timed_out=True, timeout=10)
    exited = find_missing_tests(reported, ["a", "b"], timed_out=False, timeout=10)
    assert [(r.name, r.status) for r in timed_out] == [("b", "TIMEOUT")]
    assert [(r.name, r.status) for r in exited] == [("b", "ERROR")]
    assert "no result line" in exited[0].detail


# ---------- Input checks ----------


def test_missing_java_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(java_runner.shutil, "which", lambda tool: None)
    with pytest.raises(RuntimeError, match="'javac' was not found on PATH"):
        run_submission(FIXTURES / "calc", DRIVERS / "CalcTests.java", [], [])


@needs_java
def test_bad_paths_are_reported(tmp_path: Path) -> None:
    driver = DRIVERS / "CalcTests.java"
    with pytest.raises(FileNotFoundError, match="Submission folder not found"):
        run_submission(tmp_path / "nope", driver, [], [])
    with pytest.raises(ValueError, match="No .java files"):
        run_submission(tmp_path, driver, [], [])
    with pytest.raises(FileNotFoundError, match="Test driver not found"):
        run_submission(FIXTURES / "calc", tmp_path / "Nope.java", [], [])
    with pytest.raises(FileNotFoundError, match="Data file not found"):
        run_submission(FIXTURES / "calc", driver, [], [tmp_path / "nope.csv"])


@needs_java
def test_submission_with_driver_file_name_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "CalcTests.java").write_text("public class CalcTests {}\n")
    with pytest.raises(ValueError, match="would overwrite"):
        run_submission(tmp_path, DRIVERS / "CalcTests.java", [], [])


# ---------- Real javac/java ----------


@needs_java
def test_pass_fail_error_and_data_file() -> None:
    names = ["add_small", "square_four", "divide_by_zero", "reads_data_file", "not_in_driver"]
    result = run_submission(
        FIXTURES / "calc", DRIVERS / "CalcTests.java", names, [FIXTURES / "data.csv"]
    )
    assert result.compiled
    assert statuses(result) == {
        "add_small": "PASS",
        "square_four": "FAIL",
        "divide_by_zero": "ERROR",
        "reads_data_file": "PASS",
        "not_in_driver": "ERROR",
    }
    details = {test.name: test.detail for test in result.tests}
    assert details["square_four"] == "expected=16 actual=12"
    assert details["divide_by_zero"] == "ArithmeticException: / by zero"
    assert "this line is not a test result" in result.stdout_tail


@needs_java
def test_data_file_is_only_there_when_passed() -> None:
    result = run_submission(FIXTURES / "calc", DRIVERS / "CalcTests.java", [], [])
    details = {test.name: test.detail for test in result.tests}
    assert details["reads_data_file"].startswith("FileNotFoundException")


@needs_java
def test_compile_error_skips_tests() -> None:
    result = run_submission(
        FIXTURES / "calc_compile_error", DRIVERS / "CalcTests.java", ["add_small"], []
    )
    assert not result.compiled
    assert "';' expected" in result.compiler_errors
    assert result.tests == []


@needs_java
def test_compile_timeout_counts_as_not_compiled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "COMPILE_TIMEOUT_SECONDS", 0.001)
    result = run_submission(FIXTURES / "calc", DRIVERS / "CalcTests.java", [], [])
    assert not result.compiled
    assert "did not finish" in result.compiler_errors


@needs_java
def test_infinite_loop_times_out_but_keeps_earlier_results() -> None:
    result = run_submission(
        FIXTURES / "calc",
        DRIVERS / "LoopTests.java",
        ["add_small", "after_loop"],
        [],
        run_timeout=2,
    )
    assert statuses(result) == {"add_small": "PASS", "after_loop": "TIMEOUT"}


@needs_java
def test_driver_crash_marks_remaining_tests_as_errors() -> None:
    result = run_submission(
        FIXTURES / "calc", DRIVERS / "CrashTests.java", ["add_small", "never_runs"], []
    )
    assert statuses(result) == {"add_small": "PASS", "never_runs": "ERROR"}
    assert "IllegalStateException: driver crashed" in result.stderr_tail


# ---------- Sorting Lab, with a hand-written fixture driver ----------

SORTING_DRIVER = FIXTURES / "sorting" / "SortingTests.java"
SORTS = ["merge", "bubble", "selection", "insertion"]
SORTING_TESTS = [
    f"{sort}_{case}" for sort in SORTS for case in ["file_order", "empty", "single", "two"]
]


def run_sorting(folder: Path):
    """Run the fixture driver on one Sorting Lab folder."""
    return run_submission(
        folder, SORTING_DRIVER, SORTING_TESTS, [SORTING_LAB / "people.csv"]
    )


@needs_java
def test_sorting_reference_passes_everything() -> None:
    result = run_sorting(SORTING_LAB / "reference")
    assert result.compiled
    assert set(statuses(result).values()) == {"PASS"}
    assert len(result.tests) == len(SORTING_TESTS)


@needs_java
def test_sorting_bubble_bug_fails_only_bubble_tests() -> None:
    # sub_03: the bubble sort inner loop stops one comparison early.
    failing = {
        name: status
        for name, status in statuses(run_sorting(SORTING_LAB / "submissions" / "sub_03")).items()
        if status != "PASS"
    }
    assert failing == {"bubble_file_order": "FAIL", "bubble_two": "FAIL"}


@needs_java
def test_sorting_infinite_recursion_is_an_error_not_a_crash() -> None:
    # sub_12: merge sort's base case never stops, so it overflows the stack.
    result = run_sorting(SORTING_LAB / "submissions" / "sub_12")
    merge = {name: s for name, s in statuses(result).items() if name.startswith("merge")}
    assert merge == {
        "merge_file_order": "ERROR",
        "merge_empty": "PASS",
        "merge_single": "ERROR",
        "merge_two": "ERROR",
    }
    assert "StackOverflowError" in result.tests[0].detail
    assert sum(status == "PASS" for status in statuses(result).values()) == 13


@needs_java
def test_sorting_compile_error_submission() -> None:
    result = run_sorting(SORTING_LAB / "submissions" / "sub_06")
    assert not result.compiled
    assert "Main.java" in result.compiler_errors


@needs_java
def test_nothing_is_written_into_the_assignment_folder() -> None:
    run_sorting(SORTING_LAB / "reference")
    assert list(SORTING_LAB.rglob("*.class")) == []
    assert not (SORTING_LAB / "reference" / "out").exists()

"""Step 1: compile a submission together with a test driver, run it, and read the results.

No LLM here. Everything runs in a fresh temp folder with timeouts, because planted
bugs include infinite loops and code that never compiles.
"""

import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from grader import config
from grader.schemas import RunResult, TestResult

logger = logging.getLogger(__name__)

# One result line from a driver (SPEC.md 4.3), e.g. "TEST merge_empty FAIL expected=[] actual=[1]".
# search, not fullmatch: student code may print without a newline right before it.
TEST_LINE = re.compile(r"TEST (\S+) (PASS|FAIL|ERROR)(?: (.*))?$")


def run_submission(
    submission_dir: Path,
    driver_file: Path,
    test_names: list[str],
    data_files: list[Path],
    run_timeout: float = config.RUN_TIMEOUT_SECONDS,
) -> RunResult:
    """Compile and run one submission against one driver, in a temp folder that is then deleted.

    test_names lists every test the driver should report, so missing ones can be recorded.
    """
    check_java_installed()
    check_inputs(submission_dir, driver_file, data_files)

    with tempfile.TemporaryDirectory() as temp:
        work_dir = Path(temp)
        copy_inputs(work_dir, submission_dir, driver_file, data_files)

        compiled, compiler_errors = compile_java(work_dir)
        if not compiled:
            # Tests can't run, but the LLM review still happens (SPEC.md section 5).
            return RunResult(
                compiled=False,
                compiler_errors=compiler_errors,
                tests=[],
                stdout_tail="",
                stderr_tail="",
            )

        # The driver's class name is its file name, e.g. GeneratedTests.java -> GeneratedTests.
        stdout, stderr, timed_out = run_driver(work_dir, driver_file.stem, run_timeout)

    tests = parse_test_output(stdout)
    tests += find_missing_tests(tests, test_names, timed_out, run_timeout)
    return RunResult(
        compiled=True,
        compiler_errors="",
        tests=tests,
        stdout_tail=stdout[-config.OUTPUT_TAIL_CHARS :],
        stderr_tail=stderr[-config.OUTPUT_TAIL_CHARS :],
    )


def check_java_installed() -> None:
    """Fail early with a clear message; otherwise every submission would look broken."""
    for tool in ("javac", "java"):
        if shutil.which(tool) is None:
            raise RuntimeError(f"'{tool}' was not found on PATH. Install JDK 17 or newer.")


def check_inputs(submission_dir: Path, driver_file: Path, data_files: list[Path]) -> None:
    """Check paths before copying, so a typo gives a clear error instead of a compile failure."""
    if not submission_dir.is_dir():
        raise FileNotFoundError(f"Submission folder not found: {submission_dir}")
    student_files = [path.name for path in submission_dir.glob("*.java")]
    if not student_files:
        raise ValueError(f"No .java files in submission folder: {submission_dir}")
    if not driver_file.is_file():
        raise FileNotFoundError(f"Test driver not found: {driver_file}")
    if driver_file.name in student_files:
        raise ValueError(
            f"{submission_dir} has its own {driver_file.name}, which the driver would overwrite."
        )
    for data_file in data_files:
        if not data_file.is_file():
            raise FileNotFoundError(f"Data file not found: {data_file}")


def copy_inputs(
    work_dir: Path, submission_dir: Path, driver_file: Path, data_files: list[Path]
) -> None:
    """Copy only what the run needs, so nothing else (like an answer key) sits next to student code."""
    for java_file in submission_dir.glob("*.java"):
        shutil.copy(java_file, work_dir)
    for data_file in data_files:
        shutil.copy(data_file, work_dir)
    shutil.copy(driver_file, work_dir)


def compile_java(work_dir: Path) -> tuple[bool, str]:
    """Compile every .java file in work_dir into work_dir/out. Returns (success, compiler errors)."""
    # No shell means no "*.java" expansion, so list the files ourselves.
    java_files = sorted(path.name for path in work_dir.glob("*.java"))
    # A list of arguments, never shell=True, so odd file names can't run shell commands.
    command = ["javac", "-encoding", "UTF-8", "-d", "out", *java_files]
    try:
        completed = subprocess.run(
            command,
            cwd=work_dir,
            capture_output=True,
            text=True,
            timeout=config.COMPILE_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return False, f"javac did not finish within {config.COMPILE_TIMEOUT_SECONDS} s."
    return completed.returncode == 0, completed.stderr


def run_driver(work_dir: Path, main_class: str, timeout: float) -> tuple[str, str, bool]:
    """Run the compiled driver. Returns (stdout, stderr, timed_out)."""
    command = ["java", "-cp", "out", main_class]
    try:
        completed = subprocess.run(
            command,
            cwd=work_dir,  # so the program finds data files like people.csv by plain name
            stdin=subprocess.DEVNULL,  # code that waits for keyboard input fails fast instead of hanging
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        # subprocess has already killed Java. Keep what it printed before that, so tests
        # that finished still count.
        return as_text(error.stdout), as_text(error.stderr), True
    return completed.stdout, completed.stderr, False


def as_text(output: str | bytes | None) -> str:
    """TimeoutExpired gives raw bytes (or None) even when text=True, so decode it here."""
    if output is None:
        return ""
    if isinstance(output, bytes):
        return output.decode("utf-8", errors="replace")
    return output


def parse_test_output(stdout: str) -> list[TestResult]:
    """Turn driver result lines into TestResults. Other lines are ignored and logged."""
    results: list[TestResult] = []
    seen_names: set[str] = set()
    for line in stdout.splitlines():
        match = TEST_LINE.search(line)
        if match is None:
            if line.strip():
                logger.debug("Ignoring driver output line: %r", line)
            continue
        name, status, detail = match.groups()
        if name in seen_names:
            logger.warning("Test %s was reported more than once; keeping the first result.", name)
            continue
        seen_names.add(name)
        results.append(TestResult(name=name, status=status, detail=(detail or "").strip()))
    return results


def find_missing_tests(
    results: list[TestResult], test_names: list[str], timed_out: bool, timeout: float
) -> list[TestResult]:
    """Record tests that never printed a line, so a crash or hang can't hide them."""
    reported = {result.name for result in results}
    for name in reported - set(test_names):
        logger.warning("Driver reported test %s, which is not in the test list.", name)

    missing: list[TestResult] = []
    for name in test_names:
        if name in reported:
            continue
        if timed_out:
            # Most likely an infinite loop in this test or an earlier one.
            detail = f"no result within the {timeout:g} s run limit"
            missing.append(TestResult(name=name, status="TIMEOUT", detail=detail))
        else:
            # The driver exited early, e.g. an error escaped its per-test catch.
            detail = "no result line: the driver stopped before reporting this test"
            missing.append(TestResult(name=name, status="ERROR", detail=detail))
    return missing

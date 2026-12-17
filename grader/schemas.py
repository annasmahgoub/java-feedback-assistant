"""Pydantic models for data that crosses a module boundary or touches JSON."""

from typing import Literal

from pydantic import BaseModel


class RubricCategory(BaseModel):
    """One graded category, e.g. "Merge sort correctness"."""

    id: str
    name: str
    max_points: float
    description: str


class Rubric(BaseModel):
    """The whole rubric.json file. Grading rules are checked in rubric.py."""

    assignment: str
    total_points: float
    categories: list[RubricCategory]
    notes: str = ""  # optional grading rules that apply to every category


class TestResult(BaseModel):
    """One test's outcome from a driver run."""

    name: str
    status: Literal["PASS", "FAIL", "ERROR", "TIMEOUT"]
    detail: str = ""


class RunResult(BaseModel):
    """Everything Step 1 learned about a submission, without any LLM."""

    compiled: bool
    compiler_errors: str
    tests: list[TestResult]
    stdout_tail: str  # last part of the output, for debugging
    stderr_tail: str

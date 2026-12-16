"""Pydantic models for data that crosses a module boundary or touches JSON."""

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

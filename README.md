# Java Code Feedback Assistant

A Python command-line tool that suggests rubric-aligned feedback on Java assignments using the Claude API. It compiles and tests a submission, then suggests a score, specific issues with line numbers, and written feedback for each rubric category.

**The tool only suggests. A human makes every grading decision.**

Status: in development. See [SPEC.md](SPEC.md) for the design and evaluation plan.

## Setup

Requires Python 3.10+ and JDK 17+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

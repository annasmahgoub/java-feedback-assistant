# CLAUDE.md

Guidance for Claude Code in this repository. Read this file and `SPEC.md` before doing anything.

## What this project is

A Python CLI that gives rubric-aligned feedback on Java assignments using the Claude API. It takes an assignment description, a student submission, and a rubric, generates and validates test cases, compiles and tests the code, then asks Claude for per-category suggested scores, issues with line numbers, and feedback. A TA reviews everything; **the human makes the final grade.**

It's a portfolio project for AI/ML job applications, built by Annas (a TA for a Java Data Structures course) as their first LLM API project. The evaluation (planted-bug test set, metrics, prompt comparison) is the main selling point. Hard deadline: **January 11, 2027.**

`SPEC.md` is the source of truth for behavior, schemas, metrics, and the week-by-week plan. If this file and SPEC.md disagree, SPEC.md wins; point out the conflict.

## Ground rules (never break these)

1. **No real student code, ever.** Only code Annas wrote goes in this repo or into any prompt. If something looks like a real student submission (names, student IDs, course headers from a real class), stop and ask.
2. **Annas writes the Java test set by hand.** The reference solution, the planted-bug submissions, and `answer_key.json` are Annas's own work. You may suggest bug ideas, review the answer key for mistakes, and check that files compile, but don't write those Java files. Never add comments that hint at a planted bug, and never put the answer key into a prompt.
3. **API key only from the environment.** The SDK reads `ANTHROPIC_API_KEY`. Never hard-code a key, never print it, never read or commit `.env`. Keep `.env` in `.gitignore`; only `.env.example` (empty value) is committed.
4. **Annas must be able to explain every line in an interview.** That shapes everything below: simple code, small steps, and explanations of why.
5. **Don't spend money silently.** Don't run commands that call the real API unless Annas asked for that run. Anything that makes API calls prints the estimated cost first. Unit tests never call the real API.

## Stack

- Python 3.10+, JDK 17+ (`javac`/`java` on PATH)
- `anthropic` (official Python SDK), `pydantic` v2, `pytest`
- Standard library for everything else: `argparse`, `subprocess`, `tempfile`, `pathlib`, `json`, `csv`, `time`
- **Ask before adding any other dependency**, and explain what it buys. No LangChain, no agent frameworks, no click/typer, no pandas unless Annas agrees.

## Commands

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...            # set in your shell, not in code

pytest                                   # all tests (no API calls)
pytest tests/test_java_runner.py -q      # one file

python -m grader generate-tests --assignment assignments/sorting_lab
python -m grader review --assignment assignments/sorting_lab --submission assignments/sorting_lab/submissions/sub_01
python -m grader review-all --assignment assignments/sorting_lab --submissions assignments/sorting_lab/submissions
python -m eval.run_eval --split dev --prompts v1
python -m eval.score results/<run_id>
```

(Commands appear as they get built; Week 1 only has `pytest`.)

## Code style

Write for a reader who is learning. Readability beats cleverness every time.

- **Plain functions first.** Use classes only for pydantic models or when state really needs to live together. No inheritance hierarchies, no metaclasses, no decorators you write yourself.
- **Small modules with one job each**, matching the layout in SPEC.md section 10. Functions under ~40 lines where reasonable.
- **Type hints on every function.** Pydantic models for anything that crosses a module boundary or touches JSON.
- **Docstrings say why, not just what.** One short docstring per function. Add a comment wherever a choice isn't obvious (e.g. "list args, not shell=True, so file names can't inject shell commands").
- **Explicit over magic.** No clever comprehensions nested three deep, no `**kwargs` pass-through, no dynamic imports. Prefer an obvious `for` loop.
- **Errors are clear and early.** Validate inputs at the edge (rubric, answer key, file paths) and raise with a message that tells Annas what to fix.
- **Constants live in `grader/config.py`**: model ids, prices, timeouts, max tokens. No magic numbers scattered in code.
- Format with the default style of `black` if it's installed; don't add it as a requirement.

## Claude API conventions

- One client: `anthropic.Anthropic()` (reads the key from the env var).
- Structured output: `client.messages.parse(..., output_format=SomePydanticModel)` and read `response.parsed_output`. Check the current Anthropic docs before writing API code, since SDK details change; don't rely on memory.
- Default model `claude-opus-5-5`, overridable with `--model`. Comparison models: `claude-sonnet-5-5`, `claude-haiku-5-5`. Use exact ids; no date suffixes.
- Set `output_config={"effort": ...}` explicitly (default `"medium"` in config).
- Always check `response.stop_reason` before using output. `"max_tokens"` or `"refusal"` → record a failed review, don't crash the batch.
- Always record `usage.input_tokens`, `usage.output_tokens`, and latency. Cost = tokens × prices in `config.py`.
- The SDK already retries transient errors; don't write your own retry loop. Catch specific SDK exceptions (`anthropic.RateLimitError`, `anthropic.APIConnectionError`, `anthropic.APIStatusError`) rather than bare `except`.
- Semantic checks (category ids, score ranges, line numbers exist) happen in Python after parsing, per SPEC.md 6.4.

## Prompts

- Prompts live in `grader/prompts/*.md`, never inline in Python.
- **Prompts are versioned and frozen.** Once a prompt version has results recorded, don't edit it; copy it to a new version (`review_v3.md`). Every result records the prompt version and model.
- Source code goes into prompts with line numbers prefixed, so the model can cite lines.
- Order the user message as SPEC.md 6.1 says (stable content first).

## Running Java

- Everything goes through `grader/java_runner.py`. Use `subprocess.run([...], capture_output=True, text=True, timeout=...)`, never `shell=True`.
- Work in a fresh `tempfile.TemporaryDirectory()`; never compile inside `assignments/`.
- Always set a timeout (compile 30 s, run 10 s by default). Planted bugs include infinite loops.

## Tests

- `pytest`, files in `tests/`, one test file per module.
- **Never call the real API in tests.** Mock the client or test the functions around the call (prompt building, validation, report writing) with fixed JSON fixtures.
- `java_runner` tests may call real `javac` on tiny Java files in `tests/fixtures/`; skip them with a clear message if `javac` isn't installed.
- After a change, run the relevant test file, then the full suite before saying a step is done.

## Evaluation discipline

This is the part interviewers will poke at, so keep it honest:

- Keep the **dev/test split** in `answer_key.json`. Tune prompts on dev only. Run the test split only for the final comparison, after prompts are frozen.
- Raw model outputs are saved for every run, and `eval/score.py` computes metrics only from saved files, so results are reproducible without re-spending money.
- Never "fix" metrics by hand. If the matching rule mislabels something, fix it through `eval/labels.json` or change the rule and say so.
- Report means and ranges across runs, not the best run.

## How to work with Annas, week by week

Annas builds this one week at a time following SPEC.md section 11. For each session:

1. **Start by restating the goal.** Read SPEC.md, check the current week's tasks and "done when" line, and look at what already exists in the repo. Say which week and task you're working on.
2. **Plan before coding.** For anything bigger than a small fix, give a short plan (files to touch, functions to add, how it'll be tested) and wait for Annas's okay.
3. **Work in small steps.** One module or one function group at a time, with its tests. Don't build ahead into next week's work.
4. **Explain as you go.** After each step, give a short summary: what you added, why it's built that way, and any alternative you rejected. Point out the 1 to 3 things Annas should be able to explain about it in an interview (e.g. "why validate generated tests against the reference").
5. **Teach the new parts.** Annas knows Python, Java, and JavaScript but this is their first LLM API project. When you use an SDK feature, structured outputs, token accounting, or an evaluation idea for the first time, explain it in plain words.
6. **Stop and ask** when a choice changes the spec, adds a dependency, costs money, or touches the Java test set.
7. **End each session with a status line:** what's done, what's next, and anything blocking.

Commit messages: short, imperative, one logical change per commit (e.g. "Add rubric loader with validation"). Only commit when Annas asks.

## Out of scope unless Annas asks

Web UI (Streamlit is a Week 4 stretch only), Docker, CI, databases, async code, support for other languages, grading real submissions, auto-sending feedback to anyone.

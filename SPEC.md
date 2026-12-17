# SPEC: Java Code Feedback Assistant

Owner: Annas Mahgoub
Status: v1 spec, written December 15, 2026
Hard deadline: **Monday, January 11, 2027** (Rebel Audio AI Engineering Intern application). Target "done" date: **Saturday, January 9, 2027**, so there are two buffer days.

---

## 1. What this tool does

A TA gives the tool three things for any Java assignment:

1. **The assignment description** (the handout, as Markdown or plain text)
2. **The student's submission** (a folder of `.java` files)
3. **The grading rubric** (a JSON file with categories and max points)

The tool returns rubric-aligned feedback that a TA can review and edit: for each rubric category, a **suggested score**, the **specific issues found** (with file and line numbers), and **feedback text** written for the student.

**The human makes the final grading decision.** The tool only suggests. Every report says so at the top.

The tool is general: nothing in the pipeline is specific to one assignment. The Sorting Lab is used only as the **evaluation test set** (section 9).

### Non-goals for v1

- No grading of real student work. The tool is only ever run on code Annas wrote.
- No web UI (Streamlit is an optional Week 4 stretch, section 11).
- No sandboxing beyond timeouts and temp directories. That's acceptable because all code is self-written; the README should say that real deployment would need a proper sandbox.
- No support for languages other than Java, and no build tools (Maven/Gradle). Submissions compile with plain `javac`.
- No LangChain or agent frameworks. Plain Anthropic SDK calls.

---

## 2. Pipeline overview

```
                 assignment description ──┐
                 (optional) reference sol ─┤
                                           ▼
 Step 0 (once per assignment)   ┌──────────────────────┐
                                │  Test generation     │  LLM writes test cases + a Java test driver
                                │  + validation        │  run against the reference solution;
                                └──────────┬───────────┘  tests that fail on the reference are dropped
                                           │  (TA reviews and saves the test suite)
                                           ▼
 Step 1 (per submission)        ┌──────────────────────┐
   student submission ────────► │  Compile and test    │  javac + java, no LLM
                                │  (subprocess)        │  → compile errors, per-test PASS/FAIL/TIMEOUT
                                └──────────┬───────────┘
                                           ▼
 Step 2 (per submission)        ┌──────────────────────┐
   description + rubric ──────► │  LLM review          │  Claude API, structured JSON output
                                │                      │  → validated with pydantic
                                └──────────┬───────────┘
                                           ▼
 Step 3                         ┌──────────────────────┐
                                │  Output              │  Markdown report per submission
                                │                      │  + CSV summary across submissions
                                └──────────────────────┘
```

Key design choice: **test cases are generated once per assignment, not once per submission.** Every student is then graded against the same tests, which is fairer, cheaper, and lets the TA review the tests before using them.

---

## 3. Inputs

### 3.1 Assignment folder convention

The CLI accepts explicit paths, but the normal layout is one folder per assignment:

```
assignments/<assignment_name>/
  description.md            # required: the handout
  rubric.json               # required: see 3.3
  *.csv                     # optional: provided data files, e.g. people.csv
  reference/                # optional: a correct solution (.java files)
  instructor_tests/         # optional: a hand-written test driver (see 4.4)
  generated_tests/          # written by `grader generate-tests`
```

### 3.2 Submission

A folder containing one or more `.java` files, compiled together with `javac *.java`. Line numbers in issues always include the file name.

### 3.3 Rubric format (`rubric.json`)

```json
{
  "assignment": "Sorting Lab",
  "total_points": 100,
  "categories": [
    {
      "id": "merge_sort",
      "name": "Merge sort correctness",
      "max_points": 15,
      "description": "Sorts correctly, including empty, single-element, and duplicate inputs. Merge step handles both halves fully."
    }
  ],
  "notes": "Built-in sorts earn no sort credit."
}
```

`notes` is optional: grading rules that apply to every category. It goes into the review prompt with the rest of the rubric.

Rules checked when loading (fail with a clear error if broken):
- `id` values are unique, lowercase, snake_case.
- `max_points` are positive and sum to `total_points`.
- 8 to 10 categories is the expected size (a warning, not an error, outside that range).

---

## 4. Step 0: test generation (once per assignment)

### 4.1 Goal

Annas wants the assistant to create test cases on its own, so a TA doesn't have to write them for every assignment. The LLM reads the assignment description and produces:

1. A list of test cases, each with a name, a kind (`normal` or `edge`), the input, the expected behavior, and which rubric category it relates to.
2. A single Java file, `GeneratedTests.java`, with a `main` method that runs every case against the submission's public methods and prints one line per test in a fixed format (4.3).

Generating a Java driver (rather than only data) is what keeps the tool general: the LLM adapts it to whatever classes and method signatures the handout specifies.

### 4.2 Structured output schema for test generation

```python
class TestCase(BaseModel):
    name: str                 # snake_case, unique; used in driver output
    kind: Literal["normal", "edge"]
    rubric_category_id: str   # must match a rubric id
    description: str          # one sentence: what it checks and why
    input_summary: str        # human-readable, e.g. "[3, 1, 2]"
    expected_summary: str     # human-readable, e.g. "[1, 2, 3]"

class GeneratedTestSuite(BaseModel):
    test_cases: list[TestCase]
    driver_java: str          # full source of GeneratedTests.java
    assumptions: list[str]    # e.g. "Assumes sort methods are static and take int[]"
```

### 4.3 Driver output format (shared by generated and instructor tests)

Each test prints exactly one line to stdout:

```
TEST <name> PASS
TEST <name> FAIL expected=<...> actual=<...>
TEST <name> ERROR <ExceptionClass>: <message>
```

The driver catches exceptions per test so one crash doesn't stop the rest. The Python side also enforces a **per-run timeout** (default 10 s) and records a status for any test whose line never appeared: `TIMEOUT` if the run hit the timeout, or `ERROR` ("no result line") if the driver exited early, for example after a crash outside the per-test catch. Lines that don't match the format are ignored and logged.

### 4.4 Validation and the instructor fallback

Generated tests can be wrong: the LLM may misread the handout, guess the wrong method signature, or compute the expected answer incorrectly. A wrong test would then unfairly penalize correct students. So:

1. **Compile check.** The driver must compile against the reference solution (if given). If it doesn't, retry generation once with the compiler error included in the prompt. If it still fails, stop and tell the TA.
2. **Reference check.** Run the driver on the reference solution. Any test that **fails on the reference is marked invalid and excluded** from grading. The number of invalid tests is saved and reported.
3. **TA review.** The suite is saved to `generated_tests/` (`tests.json`, `GeneratedTests.java`, `validation.json`) and printed as a table. The TA can edit or delete tests before grading. Grading uses the saved suite, never a fresh generation.
4. **Instructor override.** If `instructor_tests/` exists (a hand-written driver in the same output format), the CLI uses it instead, or alongside with `--tests both`. Instructor tests are always treated as valid.
5. **No reference solution.** Generation still works, but the suite is marked `unvalidated` and every report carries a warning that test results may contain wrong tests.

The evaluation (section 9) measures how good the generated tests are, so the README can state the risk with numbers instead of hand-waving.

---

## 5. Step 1: compile and test (no LLM)

Module: `grader/java_runner.py`

1. Copy the submission, the test driver, and any `*.csv` files from the top level of the assignment folder into a fresh temp directory. Copy only `*.csv`, never the whole folder, so `answer_key.json` can't end up next to student code. The provided CSV replaces a submission's own file of the same name. Run Java with this directory as its working directory so `people.csv` is found by its plain name.
2. `javac -d out *.java` with a 30 s timeout. Capture stderr.
3. If compilation fails: record the compiler errors, skip tests, and continue to the LLM review (a non-compiling submission still deserves feedback).
4. If it compiles: `java -cp out GeneratedTests` with a 10 s timeout, parse the output lines (4.3).
5. Return a `RunResult`:

```python
class TestResult(BaseModel):
    name: str
    status: Literal["PASS", "FAIL", "ERROR", "TIMEOUT"]
    detail: str = ""

class RunResult(BaseModel):
    compiled: bool
    compiler_errors: str
    tests: list[TestResult]
    stdout_tail: str   # last ~2,000 characters, for debugging
    stderr_tail: str
```

Requirements: JDK 17 or newer on PATH. Use `subprocess.run([...], capture_output=True, text=True, timeout=...)` with a list of arguments (never `shell=True`).

---

## 6. Step 2: LLM review

Module: `grader/reviewer.py`

### 6.1 What goes into the prompt

- System prompt: the reviewer's role and rules, loaded from `grader/prompts/review_<version>.md`.
- User message, in this order (stable content first so prompt caching can help):
  1. Assignment description
  2. Rubric (JSON)
  3. Test results (compiler errors or the PASS/FAIL table, with the test descriptions from `tests.json`)
  4. The submission source, **with line numbers prefixed** (`  12 | for (int i = 0; ...`) so the model can cite lines accurately

Rules the prompt must state:
- Score every rubric category, using the exact category ids.
- Only report an issue if it can point to a specific file and line range and say what is wrong there. No vague issues.
- A failing test is evidence, but explain the cause in the code, not just "test X failed."
- If a category has no problems, give full points and say what was done well.
- Feedback is addressed to the student, constructive, and doesn't give away a full corrected solution.

### 6.2 Output schema (pydantic, sent as structured output)

```python
class Issue(BaseModel):
    file: str                     # e.g. "SortingLab.java"
    line_start: int
    line_end: int
    severity: Literal["major", "minor"]
    description: str              # what is wrong and why
    evidence: str                 # quoted code and/or failing test name

class CategoryReview(BaseModel):
    category_id: str              # must match rubric ids exactly
    suggested_score: float
    issues: list[Issue]
    feedback: str                 # 1-4 sentences to the student

class Review(BaseModel):
    categories: list[CategoryReview]
    overall_feedback: str
    needs_ta_attention: bool      # true if the model is unsure or the code is unusual
```

### 6.3 API call

Use the Anthropic Python SDK's structured outputs helper with the pydantic model (check the current docs before writing the code; the pattern as of December 2026 is):

```python
response = client.messages.parse(
    model=config.MODEL,                       # default "claude-opus-5-5"
    max_tokens=16000,
    output_config={"effort": "medium"},
    system=system_prompt,
    messages=[{"role": "user", "content": user_message}],
    output_format=Review,
)
review = response.parsed_output              # a validated Review instance
```

- Model ids live in one place (`grader/config.py`) and can be overridden with `--model`. Default: `claude-opus-5-5`. The evaluation also tries `claude-sonnet-5-5` and `claude-haiku-5-5` to compare quality against cost.
- Check `response.stop_reason` before using the result. `"max_tokens"` or `"refusal"` means the review failed: record it as an error for that submission and move on.
- Record `response.usage.input_tokens`, `response.usage.output_tokens`, and wall-clock latency for every call. These feed the cost metric.
- The API key comes from the `ANTHROPIC_API_KEY` environment variable (the SDK reads it automatically). Never hard-code it.

### 6.4 Checks after parsing (in Python, not in the schema)

Structured output guarantees the JSON shape. These rules are checked in code after parsing:

- Every rubric category appears exactly once, and no unknown ids.
- `0 <= suggested_score <= max_points` for each category. Out-of-range scores are clamped and logged.
- Line numbers exist in the named file. Issues pointing at lines that don't exist are flagged `invalid_location` (and counted in the evaluation).

---

## 7. Step 3: output

Module: `grader/report.py`

- **Per submission:** `results/<run_id>/<submission>.md` with: the "suggested only, TA decides" notice, compile/test summary, a score table (category, suggested, max), issues grouped by category with file:line, feedback text, and token cost/latency at the bottom. Also save the raw `Review` JSON next to it.
- **Across submissions:** `results/<run_id>/summary.csv` with one row per submission: submission name, compiled, tests passed/total, one column per category score, total, input tokens, output tokens, cost in USD, latency in seconds, error (if any).
- `run_id` = timestamp + prompt version + model, e.g. `2026-12-28T14-05_review-v1_claude-opus-5-5`.

---

## 8. CLI

`argparse`, one entry point `python -m grader`:

```bash
# Step 0: generate and validate tests for an assignment (once)
python -m grader generate-tests --assignment assignments/sorting_lab

# Review one submission
python -m grader review --assignment assignments/sorting_lab \
    --submission assignments/sorting_lab/submissions/sub_07 \
    [--prompt v1] [--model claude-opus-5-5] [--tests generated|instructor|both]

# Review every submission in a folder → reports + summary.csv
python -m grader review-all --assignment assignments/sorting_lab \
    --submissions assignments/sorting_lab/submissions [--prompt v1]
```

Explicit-path form for assignments that don't follow the folder layout:
`python -m grader review --description d.md --rubric r.json --submission dir/ --tests-dir tests/`

Any command that calls the API prints an estimated cost and the number of calls first. `review-all` and the eval script ask for confirmation (`--yes` skips it).

---

## 9. Evaluation (the main selling point)

### 9.1 Test set: the Sorting Lab

Annas writes, by hand:

- `reference/`: one correct Sorting Lab solution (merge, bubble, selection, insertion sort).
- `rubric.json`: an 8 to 10 category rubric, modeled on the real course rubric.
- `submissions/sub_01` … `sub_20`: about 20 copies of the reference, each with **1 to 3 deliberately planted bugs**. Bug types to cover: off-by-one errors, null/empty-array handling, broken comparisons (`<` vs `<=`, stability), missed edge cases (single element, duplicates, already sorted), infinite loops, and at least two non-compiling versions. Include **2 to 3 versions with no bugs at all** (copies of the reference with harmless style changes) to measure made-up issues on clean code.
- `answer_key.json`: the ground truth, written **before** the tool is run on anything.

Leakage rules (the same evaluation discipline as the flight-delay review):
- Folder names are neutral (`sub_07`, never `offbyone_merge`).
- No comments in submissions that hint at the bug.
- The answer key is never included in any prompt.
- Annas's own scores in the answer key are written in Week 1, before seeing any tool output.

### 9.2 Answer key format

```json
{
  "sub_07": {
    "bugs": [
      {
        "bug_id": "sub_07_b1",
        "file": "SortingLab.java",
        "line_start": 42,
        "line_end": 42,
        "rubric_category_id": "merge_sort",
        "type": "off_by_one",
        "description": "Merge loop uses i < mid instead of i <= mid, dropping the last element of the left half."
      }
    ],
    "ta_scores": { "merge_sort": 9, "bubble_sort": 15, "...": 0 },
    "split": "dev"
  }
}
```

### 9.3 Dev/test split

Prompt tuning on the same submissions you report results on inflates the numbers. So:
- **Dev set (8 submissions):** used freely while writing and tuning prompts.
- **Test set (12 submissions):** run only for the final comparison in Week 3, once per configuration. Prompts are frozen before the test set is run.
- Each split includes at least one clean (no-bug) submission and one non-compiling submission.

### 9.4 Metrics

| Metric | How it's computed |
|---|---|
| **Bug detection rate** (recall) | A planted bug counts as detected if the tool reports an issue in the same file whose line range overlaps the bug's lines ±2. Detected bugs ÷ total planted bugs. Also report it by bug type. |
| **Made-up issues** | Reported issues that match no planted bug. These are candidates: Annas labels each one once as `false_positive` or `real_but_unplanted` (e.g. a genuine style problem) in `eval/labels.json`. Report false positives per submission, and separately on the clean submissions. |
| **Invalid locations** | Issues pointing at lines that don't exist (from 6.4). |
| **Score agreement** | Per category: mean absolute error between suggested and TA scores. Per submission: total-score MAE, and % of submissions within ±5 points of the TA total. |
| **Cost per submission** | From recorded tokens and the current price table in `grader/config.py` (December 2026 list prices per million tokens: Opus 5.5 $4 in / $20 out, Sonnet 5.5 $2 / $10, Haiku 5.5 $0.10 / $0.50; check before reporting). |
| **Response time** | Median and max wall-clock seconds per review call. |
| **Generated test validity** | % of generated tests that pass on the reference solution. |
| **Test bug-catching rate** | % of planted bugs (in compiling submissions) where at least one valid generated test fails. Compared with the instructor test driver if Annas writes one. |

The matching rule (±2 lines, same file) is a simplification and the README should say so; the manual labels in `labels.json` correct its mistakes for made-up issues.

### 9.5 Comparisons

Required:
- **Prompt v1 vs prompt v2** on the test set, same model. Suggested difference to test: v2 adds a short "check each sort's loop bounds and edge cases step by step, and only report issues you can point to" instruction plus one worked example. The real v2 should come from looking at v1's mistakes on the dev set.

Optional if time allows (in this order):
- Same prompt across models: `claude-opus-5-5` vs `claude-sonnet-5-5` vs `claude-haiku-5-5` (quality vs cost).
- With vs without test results in the prompt (shows whether the compile-and-test step helps).

Because outputs vary between runs, run each configuration **3 times** on the test set and report the mean and the range. Rough budget: about 5k input and 2k output tokens per review is roughly $0.06 on Opus 5.5, so 12 submissions × 3 runs × 2 prompts ≈ $4. The model comparison adds a few dollars more.

### 9.6 Results table (goes in the README)

| Config | Detection rate | False positives / sub | Score MAE (total) | Within ±5 pts | Cost / sub | Median latency |
|---|---|---|---|---|---|---|
| review-v1, Opus 5.5 | | | | | | |
| review-v2, Opus 5.5 | | | | | | |

Plus a short paragraph on the generated tests (validity and bug-catching rate) and an honest "limitations" list: small synthetic test set, one assignment, self-written bugs, the line-matching rule.

---

## 10. Repository layout

```
java-feedback-assistant/
  README.md
  SPEC.md
  CLAUDE.md
  requirements.txt            # anthropic, pydantic, pytest
  .env.example                # ANTHROPIC_API_KEY=  (the real .env is gitignored)
  .gitignore
  grader/
    __init__.py
    __main__.py               # CLI (argparse)
    config.py                 # model ids, prices, timeouts
    schemas.py                # all pydantic models
    rubric.py                 # load + validate rubric.json
    java_runner.py            # Step 1
    test_generator.py         # Step 0
    reviewer.py               # Step 2
    report.py                 # Step 3
    prompts/
      generate_tests_v1.md
      review_v1.md
      review_v2.md
  assignments/
    sorting_lab/
      description.md
      rubric.json
      reference/
      instructor_tests/       # optional
      generated_tests/
      submissions/sub_01 … sub_20/
      answer_key.json
  eval/
    run_eval.py               # runs configs over a split, saves raw outputs
    score.py                  # computes metrics from saved outputs + answer key
    labels.json               # Annas's labels for unmatched issues
  results/                    # gitignored except the final tables
  tests/                      # pytest; never calls the real API
```

---

## 11. Four-week plan

Weeks run Tuesday to Monday. Week 2 includes Christmas, so it is planned lighter on new ideas and heavier on straightforward code.

### Week 1 (Dec 15 to Dec 21): test set and foundations
- Create the repo, `README.md` stub, `.gitignore`, `.env.example`, `requirements.txt`, this SPEC and CLAUDE.md.
- Annas writes `description.md` and `rubric.json` for the Sorting Lab.
- Annas writes the correct solution in `reference/`.
- Annas writes `sub_01` … `sub_20` (planted bugs, 2 to 3 clean, 2 non-compiling) and `answer_key.json` with bug locations, TA scores, and the dev/test split.
- Code: `schemas.py` and `rubric.py` with tests (rubric loading and validation).

Done when: every submission folder exists, the answer key validates against its pydantic model, and `pytest` passes.

### Week 2 (Dec 22 to Dec 28): the pipeline
- `java_runner.py`: compile, run a driver, parse output, timeouts. Tested on the reference and two submissions using a tiny hand-written driver.
- `test_generator.py`: generate, compile check, reference check, save suite. Run it once on the Sorting Lab and review the suite.
- `reviewer.py` with `review_v1.md`, plus the checks in 6.4.
- `report.py` and the CLI commands `generate-tests`, `review`, `review-all`.

Done when: `review-all` on the dev set produces 8 reports and a `summary.csv` end to end.

### Week 3 (Dec 29 to Jan 4): evaluation
- `eval/run_eval.py` and `eval/score.py` (matching, metrics, results table as Markdown).
- Look at v1's mistakes on the dev set and write `review_v2.md`. Freeze both prompts.
- Label unmatched issues in `labels.json`.
- Run the test set: v1 and v2, 3 runs each. Then the optional comparisons if time allows.
- Measure generated-test validity and bug-catching rate.

Done when: the final results table exists, generated from saved outputs by `score.py`.

### Week 4 (Jan 5 to Jan 11): write-up and ship
- README: problem, pipeline diagram, how to run, results table, what the numbers mean, limitations, and a short demo (a terminal recording or a sample report).
- Clean up code and comments; make sure `pytest` passes from a fresh clone.
- Add the project to the resume (2 to 3 bullets with real numbers from the results table).
- **Stretch only if everything above is done by Jan 8:** a minimal Streamlit page that wraps `review`.
- Target: repo public and resume updated by **Saturday, Jan 9**. Apply by **Monday, Jan 11**.

### If behind schedule, cut in this order
1. Streamlit UI
2. Model comparison and with/without-tests comparison
3. Runs per config: 3 → 2
4. Number of buggy submissions: 20 → 14 (keep at least 2 clean and 1 non-compiling)

Never cut: the dev/test split, prompt v1 vs v2, the answer key written before running the tool, and the README results table.

"""Settings that other modules share, kept in one place so none are scattered in code."""

# Java (SPEC.md section 5)
COMPILE_TIMEOUT_SECONDS = 30
RUN_TIMEOUT_SECONDS = 10  # planted bugs include infinite loops, so every run needs a limit
OUTPUT_TAIL_CHARS = 2000  # how much of stdout/stderr to keep for debugging

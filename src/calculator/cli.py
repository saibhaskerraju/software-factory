"""The calculator's interactive prompt loop."""

from calculator.evaluator import (
    DivisionByZeroError,
    InvalidInputError,
    evaluate,
    format_result,
)

PROMPT: str = "> "
INVALID_INPUT_MESSAGE: str = "Error: invalid input"
DIVISION_BY_ZERO_MESSAGE: str = "Error: division by zero"
QUIT_COMMAND: str = "quit"


def _handle_line(line: str) -> None:
    """Print the result of one non-blank line, or its error message."""
    try:
        print(format_result(evaluate(line)))
    except InvalidInputError:
        print(INVALID_INPUT_MESSAGE)
    except DivisionByZeroError:
        print(DIVISION_BY_ZERO_MESSAGE)


def main() -> int:
    """Run the prompt loop and return the exit code 0."""
    try:
        while True:
            line = input(PROMPT)
            if line == QUIT_COMMAND:
                return 0
            if line.strip(" \t") == "":
                continue
            _handle_line(line)
    except (EOFError, KeyboardInterrupt):
        print()
        return 0

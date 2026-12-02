"""Tests for calculator.evaluator: AC1 to AC9 (direct evaluate/format_result)."""

import pytest

from calculator.evaluator import (
    DivisionByZeroError,
    InvalidInputError,
    evaluate,
    format_result,
)


@pytest.mark.parametrize(
    ("line", "output"),
    [
        ("2 + 3 * 4", "14.00"),
        ("(2 + 3) * 4", "20.00"),
        ("8 - 4 - 2", "2.00"),
        ("8 / 4 / 2", "1.00"),
        ("2 * (3 + (4 - 1))", "12.00"),
        ("5", "5.00"),
        ("(5)", "5.00"),
    ],
)
def test_evaluate_precedence_and_associativity_gives_expected_output(
    line: str, output: str
) -> None:
    """AC1: precedence, left associativity and brackets give the table output."""
    assert format_result(evaluate(line)) == output


@pytest.mark.parametrize(
    ("line", "output"),
    [
        ("007", "7.00"),
        ("2.5", "2.50"),
        ("2.50", "2.50"),
        ("0.05", "0.05"),
        ("2+3", "5.00"),
        ("\t2 *\t3 ", "6.00"),
    ],
)
def test_evaluate_valid_number_and_spacing_gives_expected_output(
    line: str, output: str
) -> None:
    """AC2: valid numbers and space/tab spacing give the table output."""
    assert format_result(evaluate(line)) == output


@pytest.mark.parametrize(
    "line",
    ["2.500", ".5", "5.", "1e3", "1_000", "0x10", "inf", "nan", "١٢", "²"],
)
def test_evaluate_invalid_number_raises_invalid_input(line: str) -> None:
    """AC3: an invalid number form raises InvalidInputError."""
    with pytest.raises(InvalidInputError):
        evaluate(line)


@pytest.mark.parametrize("line", ["-3", "+3", "2 * -3", "2 * +3", "-(1)"])
def test_evaluate_signed_operand_raises_invalid_input(line: str) -> None:
    """AC4: a sign in front of a number or bracket raises InvalidInputError."""
    with pytest.raises(InvalidInputError):
        evaluate(line)


@pytest.mark.parametrize(
    "line",
    [
        "2 3",
        "2(3)",
        "(2)(3)",
        "()",
        "(1 + 2",
        "1 + 2)",
        "2 +",
        "* 2",
        "2 ++ 3",
        "2 ** 3",
        "7 % 2",
        "7 // 2",
        "abc",
        "2 = 2",
    ],
)
def test_evaluate_malformed_expression_raises_invalid_input(line: str) -> None:
    """AC5: a malformed expression raises InvalidInputError."""
    with pytest.raises(InvalidInputError):
        evaluate(line)


@pytest.mark.parametrize("line", ["1+1\r", "\r", "1 +1"])
def test_evaluate_other_whitespace_raises_invalid_input(line: str) -> None:
    """AC5: whitespace other than space and tab raises InvalidInputError."""
    with pytest.raises(InvalidInputError):
        evaluate(line)


@pytest.mark.parametrize(
    "line",
    [
        "1 / 0",
        "1 / 0.00",
        "0 / 0",
        "1 / (2 - 2)",
        "5 / (0.1 - 0.1)",
        "1 / ((0 - 1) * 0)",
    ],
)
def test_evaluate_zero_divisor_raises_division_by_zero(line: str) -> None:
    """AC6: a divisor that works out to zero (incl. -0.0) raises DivisionByZeroError."""
    with pytest.raises(DivisionByZeroError):
        evaluate(line)


@pytest.mark.parametrize("line", ["1 / 0 +", "(1 / 0"])
def test_evaluate_malformed_line_with_zero_divisor_raises_invalid_input(
    line: str,
) -> None:
    """AC7: a malformed line that also divides by zero raises InvalidInputError."""
    with pytest.raises(InvalidInputError):
        evaluate(line)


@pytest.mark.parametrize(
    ("line", "output"),
    [
        ("4 / 2", "2.00"),
        ("1 / 3", "0.33"),
        ("2 / 3", "0.67"),
        ("0.1 + 0.2", "0.30"),
        ("2 - 5", "-3.00"),
        ("1 / 8", "0.12"),
        ("3 / 8", "0.38"),
        ("5.35 / 2", "2.67"),
        ("(0 - 1) / 300", "0.00"),
        ("(0 - 1) * 0", "0.00"),
    ],
)
def test_evaluate_rounding_and_display_gives_expected_output(
    line: str, output: str
) -> None:
    """AC8: the result is rounded once and shown with exactly two decimals."""
    assert format_result(evaluate(line)) == output


def test_format_result_negative_zero_returns_positive_zero_text() -> None:
    """AC8: format_result(-0.0) returns "0.00"."""
    assert format_result(-0.0) == "0.00"


def test_format_result_whole_number_returns_two_decimals() -> None:
    """AC8: format_result(2.0) returns "2.00"."""
    assert format_result(2.0) == "2.00"


def test_evaluate_line_at_max_length_gives_expected_output() -> None:
    """AC9: a 200-character line is evaluated."""
    line = "0" * 199 + "1"
    assert len(line) == 200
    assert format_result(evaluate(line)) == "1.00"


def test_evaluate_deeply_nested_brackets_gives_expected_output() -> None:
    """AC9: 99 nested brackets (199 characters) evaluate normally."""
    line = "(" * 99 + "1" + ")" * 99
    assert len(line) == 199
    assert format_result(evaluate(line)) == "1.00"


def test_evaluate_line_over_max_length_raises_invalid_input() -> None:
    """AC9: a 201-character line raises InvalidInputError."""
    line = "0" * 200 + "1"
    assert len(line) == 201
    with pytest.raises(InvalidInputError):
        evaluate(line)

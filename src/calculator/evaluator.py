"""Tokenize, parse and compute one calculator line."""

import re
from dataclasses import dataclass

MAX_LINE_LENGTH: int = 200

_NUMBER_PATTERN = r"[0-9]+(?:\.[0-9]{1,2})?"
_OPERATORS = frozenset("+-*/()")
_SKIPPED = frozenset(" \t")


class InvalidInputError(Exception):
    """The line is not a valid expression."""


class DivisionByZeroError(Exception):
    """A divisor works out to zero."""


@dataclass(frozen=True)
class _BinaryOp:
    """An operator applied to a left and a right subtree."""

    op: str
    left: "_Node"
    right: "_Node"


_Node = float | _BinaryOp


def _tokenize(text: str) -> list[str]:
    """Split text into number and operator tokens, skipping spaces and tabs."""
    tokens: list[str] = []
    pos = 0
    while pos < len(text):
        char = text[pos]
        number = re.match(_NUMBER_PATTERN, text[pos:])
        if number:
            tokens.append(number.group())
            pos += number.end()
            continue
        if char in _OPERATORS:
            tokens.append(char)
        elif char not in _SKIPPED:
            raise InvalidInputError(f"unexpected character {char!r}")
        pos += 1
    return tokens


class _Parser:
    """Recursive-descent parser that builds a tree without doing arithmetic."""

    def __init__(self, tokens: list[str]) -> None:
        """Start parsing at the first token."""
        self._tokens = tokens
        self._pos = 0

    def parse(self) -> _Node:
        """Parse the whole token list as exactly one expression."""
        node = self._expr()
        if self._pos != len(self._tokens):
            raise InvalidInputError("unexpected trailing tokens")
        return node

    def _peek(self) -> str | None:
        """Return the current token, or None at the end."""
        if self._pos < len(self._tokens):
            return self._tokens[self._pos]
        return None

    def _next(self) -> str:
        """Consume and return the current token."""
        token = self._peek()
        if token is None:
            raise InvalidInputError("unexpected end of input")
        self._pos += 1
        return token

    def _expr(self) -> _Node:
        """Parse expr = term { ("+" | "-") term }."""
        node = self._term()
        while self._peek() in ("+", "-"):
            op = self._next()
            node = _BinaryOp(op, node, self._term())
        return node

    def _term(self) -> _Node:
        """Parse term = factor { ("*" | "/") factor }."""
        node = self._factor()
        while self._peek() in ("*", "/"):
            op = self._next()
            node = _BinaryOp(op, node, self._factor())
        return node

    def _factor(self) -> _Node:
        """Parse factor = NUMBER | "(" expr ")"."""
        token = self._next()
        if token == "(":
            node = self._expr()
            if self._next() != ")":
                raise InvalidInputError("expected ')'")
            return node
        if token[0].isdigit():
            return float(token)
        raise InvalidInputError(f"unexpected token {token!r}")


def _compute(node: _Node) -> float:
    """Work out the value of a parsed tree."""
    if isinstance(node, float):
        return node
    left = _compute(node.left)
    right = _compute(node.right)
    if node.op == "+":
        return left + right
    if node.op == "-":
        return left - right
    if node.op == "*":
        return left * right
    if right == 0.0:
        raise DivisionByZeroError("division by zero")
    return left / right


def evaluate(text: str) -> float:
    """Return the unrounded result of one line."""
    if len(text) > MAX_LINE_LENGTH:
        raise InvalidInputError("line too long")
    return _compute(_Parser(_tokenize(text)).parse())


def format_result(value: float) -> str:
    """Return the value rounded and shown with exactly two decimals."""
    text = f"{round(value, 2):.2f}"
    if text == "-0.00":
        return "0.00"
    return text

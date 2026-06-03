"""Tests for the safe calculator and unit conversion in friday.tools.skills."""

import math

import pytest

from friday.tools.skills import _eval_node, _to_celsius, _from_celsius, _LENGTH, _MASS
import ast


def _calc(expr):
    return _eval_node(ast.parse(expr, mode="eval").body)


def test_calculator_basic():
    assert _calc("12.5 * (3 + 4) / 2") == 43.75
    assert _calc("2 ** 10") == 1024
    assert _calc("-5 + 3") == -2
    assert _calc("17 % 5") == 2


def test_calculator_rejects_huge_exponent():
    with pytest.raises(ValueError):
        _eval_node(ast.parse("2 ** 100000", mode="eval").body)


def test_calculator_rejects_names_and_calls():
    for bad in ["__import__('os')", "x + 1", "abs(-3)"]:
        with pytest.raises(Exception):
            _eval_node(ast.parse(bad, mode="eval").body)


def test_length_conversion():
    # 1 mile in metres
    metres = 1 * _LENGTH["mile"] / _LENGTH["m"]
    assert math.isclose(metres, 1609.344)


def test_mass_conversion():
    # 1 kg in pounds
    pounds = 1 * _MASS["kg"] / _MASS["lb"]
    assert math.isclose(pounds, 2.20462, rel_tol=1e-4)


def test_temperature_conversion():
    assert math.isclose(_from_celsius(_to_celsius(32, "f"), "c"), 0.0, abs_tol=1e-9)
    assert math.isclose(_from_celsius(_to_celsius(100, "c"), "f"), 212.0, abs_tol=1e-9)
    assert math.isclose(_from_celsius(_to_celsius(0, "c"), "k"), 273.15, abs_tol=1e-9)

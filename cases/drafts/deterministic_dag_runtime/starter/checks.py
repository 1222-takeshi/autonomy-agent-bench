"""読み取り専用の基本入力検証。"""
import math


def obj(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError("invalid object fields")
    return value


def array(value):
    if not isinstance(value, list):
        raise ValueError("expected list")
    return value


def integer(value, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ValueError("invalid integer")
    return value


def number(value, minimum=None, positive=False):
    if type(value) not in (int, float):
        raise ValueError("invalid number")
    try:
        valid = math.isfinite(value)
    except OverflowError:
        valid = False
    if not valid or (minimum is not None and value < minimum) or (positive and value <= 0):
        raise ValueError("invalid finite number")
    return float(value)


def name(value):
    if not isinstance(value, str) or not value or not value.isascii() or not all(
        c.isalnum() or c == "_" for c in value
    ):
        raise ValueError("invalid identifier")
    return value


def choice(value, values):
    if not isinstance(value, str) or value not in values:
        raise ValueError("invalid choice")
    return value


def point(value):
    array(value)
    if len(value) != 2:
        raise ValueError("expected 2D point")
    return tuple(number(x) for x in value)

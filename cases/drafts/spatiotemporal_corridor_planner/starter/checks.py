"""入力検証用の汎用部品。読み取り専用。"""
from fractions import Fraction
import math
import re


def obj(value, fields):
    if not isinstance(value, dict) or not set(fields.split()) <= value.keys():
        raise ValueError("object fields")
    return value


def array(value, low=0, high=10000):
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise ValueError("list length")
    return value


def integer(value, low=0, high=10**20):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer range")
    return value


def real(value, low=-10**6, high=10**6):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError("real range")
    if not math.isfinite(value):
        raise ValueError("finite real")
    return value


def name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", value):
        raise ValueError("name")
    return value


def vector(value, length, low=-10**6, high=10**6):
    array(value, length, length)
    for item in value:
        real(item, low, high)
    return value


def accel_cost(speeds, dt):
    """開始速度を含む速度列の abs(v1-v0)/dt の和を、丸めなしの有理数で返す。"""
    total = sum((abs(Fraction(v1) - Fraction(v0)) for v0, v1 in zip(speeds, speeds[1:])), Fraction(0))
    return total / Fraction(dt)

"""溢价率公式测试。

@author jiaolin
"""

from __future__ import annotations

import pytest

from app.premium import compute_premium_percent


def test_premium_formula_positive() -> None:
    assert compute_premium_percent(1.05, 1.0) == pytest.approx(5.0)


def test_premium_formula_discount() -> None:
    assert compute_premium_percent(0.97, 1.0) == pytest.approx(-3.0)


def test_premium_formula_zero_iopv_raises() -> None:
    with pytest.raises(ValueError):
        compute_premium_percent(1.0, 0.0)


def test_premium_percent_from_price_and_iopv_rounding() -> None:
    price = 1.2345
    iopv = 1.2300
    expected = (price - iopv) / iopv * 100
    assert compute_premium_percent(price, iopv) == pytest.approx(expected)

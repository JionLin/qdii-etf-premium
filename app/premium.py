"""溢价率计算。

@author jiaolin
"""

from __future__ import annotations


def compute_premium_percent(price: float, iopv: float) -> float:
    """根据最新价与 IOPV 计算溢价率（百分比）。

    公式：premium_percent = (price - IOPV) / IOPV * 100

    @param price: 交易所最新价
    @param iopv: 实时 IOPV
    @return: 溢价率百分比；IOPV 无效时抛出 ValueError
    """
    if iopv is None or price is None:
        raise ValueError("price and iopv are required")
    if iopv == 0:
        raise ValueError("iopv must be non-zero")
    return (price - iopv) / iopv * 100.0

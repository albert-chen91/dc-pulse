"""检查数据质量问题是不是按要求制造出来的。"""

import numpy as np
from dc_sim.quality import add_duplicates

EVENT = {"event_id": "abc"}


def test_no_duplicates_when_probability_is_zero():
    rng = np.random.default_rng(42)
    assert add_duplicates(EVENT, 0, rng) == [EVENT]


def test_always_duplicates_when_probability_is_one():
    rng = np.random.default_rng(42)
    assert add_duplicates(EVENT, 1, rng) == [EVENT, EVENT]


def test_about_one_percent_are_duplicated():
    rng = np.random.default_rng(42)
    total = sum(len(add_duplicates(EVENT, 0.01, rng)) for _ in range(10_000))
    assert 10_050 < total < 10_150  # 大约多出 100 条

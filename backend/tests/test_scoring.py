import pytest

from app.scoring import assess, classify_severity


@pytest.mark.parametrize(("score", "label"), [(0, "Low"), (25, "Low"), (26, "Medium"), (50, "Medium"),
                                             (51, "High"), (75, "High"), (76, "Critical"), (100, "Critical")])
def test_boundaries(score, label):
    assert classify_severity(score) == label


def test_score_components_and_caps():
    assert assess(0, 0, 0, 0, 0)[:2] == (0, "Low")
    score, severity, factors = assess(200, 100, 5, 5, 5)
    assert (score, severity) == (100, "Critical")
    assert sum(factors.values()) == 100

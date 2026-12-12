def classify_severity(score: int) -> str:
    if score <= 25:
        return "Low"
    if score <= 50:
        return "Medium"
    if score <= 75:
        return "High"
    return "Critical"


def assess(people: int, injuries: int, location_risk: int, weather: int, damage: int):
    """Convert reported factors to explainable points. Risk ratings are 0–5."""
    factors = {
        "People affected": min(people, 100) * 0.25,
        "Reported injuries": min(injuries, 20) * 1.75,
        "Location risk": location_risk * 3,
        "Weather": weather * 2,
        "Infrastructure damage": damage * 3,
    }
    score = round(sum(factors.values()))
    return score, classify_severity(score), factors

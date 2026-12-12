from types import SimpleNamespace

from app import workflow

INPUT = {
    "incident": {"title": "Warehouse fire", "description": "Smoke reported.", "location": "Pune",
                 "people": 25, "injuries": 3, "damage": 4, "location_risk": 3, "weather": 1, "simulated": False},
    "image": (b"example", "image/jpeg"),
}


def test_structured_image_observation(monkeypatch):
    monkeypatch.setattr(workflow, "ENABLE_OPENAI", True)
    observation = workflow.Observation(category="Fire", visible_damage="moderate", visible_people_estimate=None,
                                       evidence="Visible smoke", recommended_review="Verify source")

    def parse(**kwargs):
        assert not kwargs["store"]
        assert kwargs["input"][1]["content"][1]["image_url"].startswith("data:image/jpeg;base64,")
        return SimpleNamespace(output_parsed=observation)

    monkeypatch.setattr(workflow, "OpenAI", lambda **kwargs: SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    result = workflow.run_workflow(INPUT)
    assert result["provider"] == "OpenAI"
    assert result["report"]["observation"]["visible_people_estimate"] is None
    assert result["report"]["resources"] == ["Fire Truck", "Ambulance"]
    assert len(result["logs"]) == 5


def test_provider_failure_falls_back(monkeypatch):
    monkeypatch.setattr(workflow, "ENABLE_OPENAI", True)

    def missing_key(**_kwargs):
        raise workflow.OpenAIError("API key required")

    monkeypatch.setattr(workflow, "OpenAI", missing_key)
    result = workflow.run_workflow(INPUT)
    assert result["provider"] == "rules fallback"
    assert result["category"] == "Fire"

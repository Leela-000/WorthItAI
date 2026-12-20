import json
from types import SimpleNamespace

import pytest

import agents.mvp_feature_recommendation as mvp_agent


# ============================================================
# TEST FIXTURES
# ============================================================

@pytest.fixture
def sample_idea():
    return {
        "startup_name": "CampusSpend",
        "industry": "FinTech",
        "problem": "College students struggle to track daily expenses.",
        "solution": "An expense tracking platform for college students.",
        "target_audience": "College students living in hostels",
        "summary": "An expense management platform for students",
        "idea_text": (
            "A platform that helps college students track expenses, "
            "set budgets, and understand spending."
        ),
    }


@pytest.fixture
def valid_ai_response():
    features = []

    for number in range(1, 6):
        features.append({
            "feature_name": f"Feature {number}",
            "description": f"Description of feature {number}.",
            "category": "Core",
            "priority": "Must-have",
            "customer_value": "Helps students manage expenses.",
            "reason": "Supports the main startup objective.",
            "estimated_complexity": "Medium",
            "mvp_inclusion": True,
            "differentiation_value": "Improves the student experience.",
            "implementation_considerations": "Requires basic development.",
        })

    return {
        "status": "completed",
        "startup_name": "CampusSpend",
        "industry": "FinTech",
        "mvp_objective": "Help students track and manage expenses.",
        "core_problem": "Students struggle to manage daily expenses.",
        "value_proposition": "Simple expense management for students.",
        "target_customer": "College students living in hostels",
        "features": features,
        "prioritization_summary": (
            "All five essential features are included in Phase 1 of the MVP."
        ),
        "excluded_features": [
            "Advanced investment tracking",
            "Complex financial forecasting",
        ],
        "development_roadmap": {
            "phase_1": {
                "features": [
                    f"Feature {number}" for number in range(1, 6)
                ],
            },
            "phase_2": {
                "features": [],
            },
            "phase_3": {
                "features": [],
            },
        },
        "customer_validation_plan": {
            "target_testers": ["College students"],
            "testing_activities": ["Test expense tracking"],
            "feedback_to_collect": ["Ease of use"],
            "success_indicators": ["Regular usage"],
        },
        "assumptions": [
            "Students have access to smartphones."
        ],
        "limitations": [
            "Initial version has limited features."
        ],
        "dependencies": [
            "Database",
            "Backend API",
        ],
    }


@pytest.fixture
def mock_groq(monkeypatch, valid_ai_response):
    calls = []

    def mock_create(**kwargs):
        calls.append(kwargs)

        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(valid_ai_response)
                    )
                )
            ]
        )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=mock_create
            )
        )
    )

    monkeypatch.setattr(mvp_agent, "client", fake_client)

    return calls


# ============================================================
# EXISTING FUNCTIONALITY TESTS
# ============================================================

def test_agent_returns_completed_status(sample_idea, mock_groq):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    assert result["status"] == "completed"


def test_agent_returns_startup_details(sample_idea, mock_groq):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    assert result["startup_name"] == "CampusSpend"
    assert result["industry"] == "FinTech"


def test_agent_returns_between_five_and_ten_features(
    sample_idea, mock_groq
):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    assert 5 <= len(result["features"]) <= 10


def test_all_required_feature_fields_are_present(
    sample_idea, mock_groq
):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    required_fields = [
        "feature_name",
        "description",
        "category",
        "priority",
        "customer_value",
        "reason",
        "estimated_complexity",
        "mvp_inclusion",
        "differentiation_value",
        "implementation_considerations",
    ]

    for feature in result["features"]:
        for field in required_fields:
            assert field in feature


def test_feature_priorities_are_valid(sample_idea, mock_groq):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    valid_priorities = {
        "Must-have",
        "Should-have",
        "Nice-to-have",
    }

    for feature in result["features"]:
        assert feature["priority"] in valid_priorities


def test_feature_complexities_are_valid(sample_idea, mock_groq):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    valid_complexities = {
        "Low",
        "Medium",
        "High",
    }

    for feature in result["features"]:
        assert feature["estimated_complexity"] in valid_complexities


def test_agent_returns_three_roadmap_phases(
    sample_idea, mock_groq
):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    roadmap = result["development_roadmap"]

    for phase in ["phase_1", "phase_2", "phase_3"]:
        assert phase in roadmap
        assert isinstance(roadmap[phase], dict)
        assert isinstance(roadmap[phase]["features"], list)


def test_agent_returns_customer_validation_plan(
    sample_idea, mock_groq
):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    validation_plan = result["customer_validation_plan"]

    required_fields = [
        "target_testers",
        "testing_activities",
        "feedback_to_collect",
        "success_indicators",
    ]

    for field in required_fields:
        assert field in validation_plan


def test_agent_returns_assumptions_limitations_and_dependencies(
    sample_idea, mock_groq
):
    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    assert isinstance(result["assumptions"], list)
    assert isinstance(result["limitations"], list)
    assert isinstance(result["dependencies"], list)


def test_groq_is_called_once(sample_idea, mock_groq):
    mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    assert len(mock_groq) == 1


# ============================================================
# VALIDATION TESTS
# ============================================================

def test_invalid_json_is_rejected():
    with pytest.raises(ValueError, match="invalid JSON"):
        mvp_agent._parse_response("This is not valid JSON")


def test_missing_required_field_is_rejected(valid_ai_response):
    del valid_ai_response["assumptions"]

    with pytest.raises(
        ValueError,
        match="Missing required response field",
    ):
        mvp_agent._validate_result(valid_ai_response)


def test_less_than_five_features_are_rejected(valid_ai_response):
    valid_ai_response["features"] = (
        valid_ai_response["features"][:4]
    )

    with pytest.raises(
        ValueError,
        match="between 5 and 10 features",
    ):
        mvp_agent._validate_result(valid_ai_response)


def test_invalid_feature_priority_is_rejected(valid_ai_response):
    valid_ai_response["features"][0]["priority"] = "Urgent"

    with pytest.raises(
        ValueError,
        match="invalid priority",
    ):
        mvp_agent._validate_result(valid_ai_response)


def test_invalid_roadmap_phase_is_rejected(valid_ai_response):
    del valid_ai_response["development_roadmap"]["phase_3"]

    with pytest.raises(
        ValueError,
        match="missing phase_3",
    ):
        mvp_agent._validate_result(valid_ai_response)


# ============================================================
# RETRY MECHANISM TESTS
# ============================================================

def test_agent_retries_and_succeeds(
    sample_idea,
    valid_ai_response,
    monkeypatch,
):
    calls = []

    # First response is invalid because the validation plan is missing.
    invalid_response = json.loads(json.dumps(valid_ai_response))
    del invalid_response["customer_validation_plan"]

    responses = [
        json.dumps(invalid_response),
        json.dumps(valid_ai_response),
    ]

    def mock_create(**kwargs):
        calls.append(kwargs)

        response_text = responses[len(calls) - 1]

        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=response_text
                    )
                )
            ]
        )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=mock_create
            )
        )
    )

    monkeypatch.setattr(mvp_agent, "client", fake_client)

    result = mvp_agent.recommend_mvp_features(
        extracted_details=sample_idea
    )

    assert result["status"] == "completed"
    assert len(calls) == 2
    assert "customer_validation_plan" in result


def test_agent_raises_error_when_retry_also_fails(
    sample_idea,
    valid_ai_response,
    monkeypatch,
):
    calls = []

    # Both responses are invalid.
    invalid_response = json.loads(json.dumps(valid_ai_response))
    del invalid_response["customer_validation_plan"]

    def mock_create(**kwargs):
        calls.append(kwargs)

        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(invalid_response)
                    )
                )
            ]
        )

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=mock_create
            )
        )
    )

    monkeypatch.setattr(mvp_agent, "client", fake_client)

    with pytest.raises(
        ValueError,
        match="failed validation after 2 attempts",
    ):
        mvp_agent.recommend_mvp_features(
            extracted_details=sample_idea
        )

    assert len(calls) == 2


# ============================================================
# ROADMAP AND FEATURE CONSISTENCY TESTS
# ============================================================

def test_all_mvp_features_must_appear_in_phase_1(valid_ai_response):
    valid_ai_response["development_roadmap"]["phase_1"]["features"].remove(
        "Feature 1"
    )

    with pytest.raises(ValueError):
        mvp_agent._validate_result(valid_ai_response)


def test_duplicate_roadmap_features_are_rejected(valid_ai_response):
    valid_ai_response["development_roadmap"]["phase_2"]["features"] = [
        "Feature 1"
    ]

    with pytest.raises(ValueError):
        mvp_agent._validate_result(valid_ai_response)


def test_mvp_features_cannot_be_in_excluded_features(valid_ai_response):
    valid_ai_response["excluded_features"].append("Feature 1")

    with pytest.raises(ValueError):
        mvp_agent._validate_result(valid_ai_response)
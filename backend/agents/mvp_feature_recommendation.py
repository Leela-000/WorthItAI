import json
import os
import time
from typing import Any

from dotenv import load_dotenv
from groq import Groq


load_dotenv()

MAX_RETRIES = 2
MAX_COMPLETION_TOKENS = 4000

# Maximum characters allowed for additional context.
MAX_CONTEXT_CHARS = 1200
MAX_IDEA_CHARS = 3500

ROADMAP_PHASES = ["phase_1", "phase_2", "phase_3"]

VALID_PRIORITIES = {
    "Must-have",
    "Should-have",
    "Nice-to-have",
}

VALID_COMPLEXITIES = {
    "Low",
    "Medium",
    "High",
}

api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key) if api_key else None


def _compact_context(value: Any, max_chars: int = MAX_CONTEXT_CHARS) -> str:
    """
    Convert context into compact JSON and limit its size.
    """

    if value is None:
        return "Not provided"

    try:
        serialized = json.dumps(
            value,
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )
    except (TypeError, ValueError):
        serialized = str(value)

    if len(serialized) > max_chars:
        serialized = serialized[:max_chars] + "...[truncated]"

    return serialized


def _build_prompt(
    extracted_details: dict[str, Any],
    customer_segments: Any = None,
    recommended_target_segment: Any = None,
    market_opportunity: Any = None,
    market_demand: Any = None,
    competitor_analysis: Any = None,
) -> str:

    startup_information = _compact_context(
        extracted_details,
        MAX_IDEA_CHARS,
    )

    additional_information = {
        "customer_segments": customer_segments,
        "recommended_target_segment": recommended_target_segment,
        "market_opportunity": market_opportunity,
        "market_demand": market_demand,
        "competitor_analysis": competitor_analysis,
    }

    # Exclude empty context instead of sending unnecessary tokens.
    additional_information = {
        key: value
        for key, value in additional_information.items()
        if value is not None and value != "" and value != [] and value != {}
    }

    compact_additional_information = {
        key: _compact_context(value)
        for key, value in additional_information.items()
    }

    return f"""
You are an experienced startup product strategist.

Analyze the startup idea and recommend practical MVP features.

STARTUP INFORMATION:
{startup_information}

ADDITIONAL INFORMATION:
{json.dumps(compact_additional_information, ensure_ascii=False)}

REQUIREMENTS:

1. Return ONLY valid JSON.
2. Status must be "completed".
3. Recommend between 5 and 10 practical features.
4. Include every required field shown in the JSON structure.
5. Keep descriptions concise and useful.
6. Do not invent unsupported market facts.
7. Priority must be Must-have, Should-have, or Nice-to-have.
8. Complexity must be Low, Medium, or High.
9. Every feature with mvp_inclusion=true must appear in phase_1.
10. Do not repeat features across roadmap phases.
11. Do not include MVP features in excluded_features.
12. Include exactly three roadmap phases.
13. Every roadmap feature must match a recommended feature name.

REQUIRED JSON STRUCTURE:

{{
    "status": "completed",
    "startup_name": "Startup name",
    "industry": "Industry",
    "mvp_objective": "Main MVP objective",
    "core_problem": "Core problem",
    "value_proposition": "Value proposition",
    "target_customer": "Target customer",
    "features": [
        {{
            "feature_name": "Feature name",
            "description": "Feature description",
            "category": "Feature category",
            "priority": "Must-have",
            "customer_value": "Customer benefit",
            "reason": "Reason for recommendation",
            "estimated_complexity": "Low",
            "mvp_inclusion": true,
            "differentiation_value": "Differentiation value",
            "implementation_considerations": "Implementation notes"
        }}
    ],
    "prioritization_summary": "Prioritization explanation",
    "excluded_features": [
        {{
            "feature_name": "Feature name",
            "reason": "Reason for exclusion"
        }}
    ],
    "development_roadmap": {{
        "phase_1": {{
            "name": "Core MVP",
            "description": "Initial development",
            "features": ["Feature 1"]
        }},
        "phase_2": {{
            "name": "Improvement",
            "description": "Second development phase",
            "features": ["Feature 2"]
        }},
        "phase_3": {{
            "name": "Expansion",
            "description": "Third development phase",
            "features": ["Feature 3"]
        }}
    }},
    "customer_validation_plan": {{
        "target_testers": ["Target tester"],
        "testing_activities": ["Testing activity"],
        "feedback_to_collect": ["Feedback item"],
        "success_indicators": ["Success indicator"]
    }},
    "assumptions": ["Assumption"],
    "limitations": ["Limitation"],
    "dependencies": ["Dependency"]
}}

Keep all output concise while satisfying every requirement.
"""


def _validate_result(result: dict[str, Any]) -> dict[str, Any]:

    required_fields = [
        "status",
        "startup_name",
        "industry",
        "mvp_objective",
        "core_problem",
        "value_proposition",
        "target_customer",
        "features",
        "prioritization_summary",
        "excluded_features",
        "development_roadmap",
        "customer_validation_plan",
        "assumptions",
        "limitations",
        "dependencies",
    ]

    for field in required_fields:
        if field not in result:
            raise ValueError(
                f"Missing required response field: {field}"
            )

    if result["status"] != "completed":
        raise ValueError(
            "Recommendation status must be completed."
        )

    features = result["features"]

    if not isinstance(features, list) or not 5 <= len(features) <= 10:
        raise ValueError(
            "Recommendation must contain between 5 and 10 features."
        )

    feature_required_fields = [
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

    feature_names = set()
    mvp_feature_names = set()

    for index, feature in enumerate(features):

        if not isinstance(feature, dict):
            raise ValueError(
                f"Feature {index + 1} must be a JSON object."
            )

        for field in feature_required_fields:
            if field not in feature:
                raise ValueError(
                    f"Feature {index + 1} is missing field: {field}"
                )

        name = feature["feature_name"]

        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                f"Feature {index + 1} has an invalid name."
            )

        if name in feature_names:
            raise ValueError(
                f"Duplicate recommended feature: {name}"
            )

        feature_names.add(name)

        if feature["priority"] not in VALID_PRIORITIES:
            raise ValueError(
                f"invalid priority for {name}."
            )

        if feature["estimated_complexity"] not in VALID_COMPLEXITIES:
            raise ValueError(
                f"Invalid complexity for {name}."
            )

        if not isinstance(feature["mvp_inclusion"], bool):
            raise ValueError(
                f"Invalid MVP inclusion value for {name}."
            )

        if feature["mvp_inclusion"]:
            mvp_feature_names.add(name)

    roadmap = result["development_roadmap"]

    if not isinstance(roadmap, dict):
        raise ValueError(
            "Development roadmap must be a JSON object."
        )

    missing_phases = [
        phase for phase in ROADMAP_PHASES
        if phase not in roadmap
    ]

    if missing_phases:
        raise ValueError(
            "missing " + ", ".join(missing_phases)
        )

    if set(roadmap.keys()) != set(ROADMAP_PHASES):
        raise ValueError(
            "Roadmap must contain exactly three phases."
        )

    roadmap_feature_names = []

    for phase in ROADMAP_PHASES:

        phase_data = roadmap[phase]

        if not isinstance(phase_data, dict):
            raise ValueError(
                f"{phase} must be a JSON object."
            )

        if "features" not in phase_data:
            raise ValueError(
                f"{phase} is missing features."
            )

        phase_features = phase_data["features"]

        if not isinstance(phase_features, list):
            raise ValueError(
                f"{phase} features must be a list."
            )

        for roadmap_feature in phase_features:

            if not isinstance(roadmap_feature, str):
                raise ValueError(
                    f"Invalid feature in {phase}."
                )

            roadmap_feature_names.append(roadmap_feature)

    # Every MVP feature must appear in phase 1.
    phase_1_features = set(
        roadmap["phase_1"]["features"]
    )

    if not mvp_feature_names.issubset(phase_1_features):
        raise ValueError(
            "All MVP features must appear in phase_1."
        )

    # Reject duplicate roadmap features.
    if len(roadmap_feature_names) != len(set(roadmap_feature_names)):
        raise ValueError(
            "Duplicate roadmap features are not allowed."
        )

    # Reject unknown roadmap features.
    for roadmap_feature in roadmap_feature_names:
        if roadmap_feature not in feature_names:
            raise ValueError(
                f"Unknown roadmap feature: {roadmap_feature}"
            )

    # Validate excluded features.
    excluded_features = result["excluded_features"]

    if not isinstance(excluded_features, list):
        raise ValueError(
            "excluded_features must be a list."
        )

    excluded_names = set()

    for excluded in excluded_features:

        if isinstance(excluded, dict):
            excluded_name = excluded.get("feature_name")

        elif isinstance(excluded, str):
            excluded_name = excluded

        else:
            raise ValueError(
                "Invalid excluded feature format."
            )

        if not isinstance(excluded_name, str):
            raise ValueError(
                "Excluded feature must have a valid name."
            )

        excluded_names.add(excluded_name)

    if excluded_names.intersection(mvp_feature_names):
        raise ValueError(
            "MVP features cannot appear in excluded_features."
        )

    # Validate customer validation plan.
    validation_plan = result["customer_validation_plan"]

    if not isinstance(validation_plan, dict):
        raise ValueError(
            "Customer validation plan must be a JSON object."
        )

    validation_fields = [
        "target_testers",
        "testing_activities",
        "feedback_to_collect",
        "success_indicators",
    ]

    for field in validation_fields:

        if field not in validation_plan:
            raise ValueError(
                f"Customer validation plan is missing: {field}"
            )

        if not isinstance(validation_plan[field], list):
            raise ValueError(
                f"Customer validation plan field {field} must be a list."
            )

    # Validate remaining list fields.
    list_fields = [
        "assumptions",
        "limitations",
        "dependencies",
    ]

    for field in list_fields:

        if not isinstance(result[field], list):
            raise ValueError(
                f"{field} must be a list."
            )

    return result


def _parse_response(response: str) -> dict[str, Any]:

    try:
        result = json.loads(response)

    except json.JSONDecodeError as exc:
        raise ValueError(
            f"invalid JSON response: {exc}"
        ) from exc

    if not isinstance(result, dict):
        raise ValueError(
            "Response must be a JSON object."
        )

    return _validate_result(result)


def _is_retryable_error(error: Exception) -> bool:

    error_message = str(error).lower()

    non_retryable_messages = [
        "authentication",
        "invalid api key",
        "permission denied",
        "insufficient_quota",
        "rate_limit_exceeded",
        "rate limit reached",
        "tokens per day",
        "tokens per minute",
    ]

    if any(
        message in error_message
        for message in non_retryable_messages
    ):
        return False

    return True


def recommend_mvp_features(
    extracted_details: dict[str, Any],
    customer_segments: Any = None,
    recommended_target_segment: Any = None,
    market_opportunity: Any = None,
    market_demand: Any = None,
    competitor_analysis: Any = None,
) -> dict[str, Any]:

    global client

    if not isinstance(extracted_details, dict):
        raise ValueError(
            "extracted_details must be a dictionary."
        )

    if client is None:

        current_api_key = os.getenv("GROQ_API_KEY")

        if not current_api_key:
            raise ValueError(
                "GROQ_API_KEY is missing. "
                "Please configure it in your .env file."
            )

        client = Groq(api_key=current_api_key)

    prompt = _build_prompt(
        extracted_details=extracted_details,
        customer_segments=customer_segments,
        recommended_target_segment=recommended_target_segment,
        market_opportunity=market_opportunity,
        market_demand=market_demand,
        competitor_analysis=competitor_analysis,
    )

    last_error = None

    for attempt in range(MAX_RETRIES):

        try:

            response = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a startup MVP product strategist. "
                            "Return only valid JSON matching the requested schema."
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                temperature=0.2,
                max_completion_tokens=MAX_COMPLETION_TOKENS,
                response_format={
                    "type": "json_object"
                },
            )

            content = response.choices[0].message.content

            if not content:
                raise ValueError(
                    "The AI returned an empty response."
                )

            return _parse_response(content)

        except Exception as exc:

            last_error = exc

            if attempt == MAX_RETRIES - 1:
                break

            if not _is_retryable_error(exc):
                break

            time.sleep(1)

    if isinstance(last_error, ValueError):
        raise ValueError(
            f"MVP recommendation failed validation after "
            f"{MAX_RETRIES} attempts: {last_error}"
        ) from last_error

    raise ValueError(
        f"MVP feature recommendation failed after "
        f"{MAX_RETRIES} attempts: {last_error}"
    ) from last_error
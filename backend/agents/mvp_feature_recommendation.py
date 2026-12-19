import json
import os
import re
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from groq import Groq


env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()
GROQ_TIMEOUT_SECONDS = 60.0

MAX_RETRIES = 2
MAX_COMPLETION_TOKENS = 3200

# Maximum characters allowed for additional context.
MAX_CONTEXT_CHARS = 750
MAX_IDEA_CHARS = 2000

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

_raw_api_key = (os.getenv("GROQ_API_KEY") or "").strip()
client = Groq(api_key=_raw_api_key, timeout=GROQ_TIMEOUT_SECONDS) if _raw_api_key else None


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


def _summarize_customer_segments(segments: Any) -> Any:
    if not isinstance(segments, list):
        return segments
    return [
        {
            "segment_name": seg.get("segment_name"),
            "business_model_type": seg.get("business_model_type"),
            "needs": (seg.get("needs") or [])[:3],
            "pain_points": (seg.get("pain_points") or [])[:3],
            "willingness_to_pay": (seg.get("willingness_to_pay") or {}).get("assessment")
            if isinstance(seg.get("willingness_to_pay"), dict)
            else None,
            "estimated_attractiveness": seg.get("estimated_attractiveness"),
        }
        for seg in segments[:4]
        if isinstance(seg, dict)
    ]


def _summarize_market_opportunity(market_opportunity: Any) -> Any:
    if not isinstance(market_opportunity, dict):
        return market_opportunity
    overview = market_opportunity.get("market_overview") or {}
    ms = market_opportunity.get("market_size") or {}
    return {
        "market_category": overview.get("market_category"),
        "geographic_scope": overview.get("geographic_scope"),
        "market_size": {
            tier: (ms.get(tier) or {}).get("display_value")
            for tier in ("tam", "sam", "som")
            if isinstance(ms.get(tier), dict)
        },
        "market_opportunities": [
            {"title": o.get("title"), "description": o.get("description")}
            for o in (market_opportunity.get("market_opportunities") or [])[:3]
            if isinstance(o, dict)
        ],
        "market_barriers": [
            {"title": b.get("title"), "description": b.get("description")}
            for b in (market_opportunity.get("market_barriers") or [])[:3]
            if isinstance(b, dict)
        ],
        "recommendations": [
            {"title": r.get("title"), "action": r.get("action")}
            for r in (market_opportunity.get("recommendations") or [])[:3]
            if isinstance(r, dict)
        ],
    }


def _summarize_market_demand(market_demand: Any) -> Any:
    if not isinstance(market_demand, dict):
        return market_demand
    return {
        "demand_summary": market_demand.get("demand_summary"),
        "existing_customer_problems": (market_demand.get("existing_customer_problems") or [])[:4],
        "demand_drivers": (market_demand.get("demand_drivers") or [])[:3],
        "adoption_barriers": (market_demand.get("adoption_barriers") or [])[:3],
    }


def _summarize_competitor_analysis(competitor_analysis: Any) -> Any:
    if not isinstance(competitor_analysis, dict):
        return competitor_analysis
    return {
        "competitors": [
            {
                "company": c.get("company"),
                "type": c.get("competitor_type"),
                "features": (c.get("features") or [])[:4],
                "strengths": (c.get("strengths") or [])[:2],
                "weaknesses": (c.get("weaknesses") or [])[:2],
            }
            for c in (competitor_analysis.get("competitors") or [])[:5]
            if isinstance(c, dict)
        ],
        "market_gaps": [
            {"gap": g.get("gap"), "affected_customers": g.get("affected_customers")}
            for g in (competitor_analysis.get("market_gaps") or [])[:3]
            if isinstance(g, dict)
        ],
        "differentiation_opportunities": [
            {
                "opportunity": d.get("opportunity"),
                "explanation": d.get("explanation"),
                "future_extension": d.get("future_extension"),
            }
            for d in (competitor_analysis.get("differentiation_opportunities") or [])[:3]
            if isinstance(d, dict)
        ],
    }


def _summarize_recommended_segment(recommended_target_segment: Any) -> Any:
    if not isinstance(recommended_target_segment, dict):
        return recommended_target_segment
    return {
        "segment_name": recommended_target_segment.get("segment_name"),
        "rationale": recommended_target_segment.get("rationale"),
        "initial_go_to_market_focus": recommended_target_segment.get("initial_go_to_market_focus"),
    }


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
        "customer_segments": _summarize_customer_segments(customer_segments),
        "recommended_target_segment": _summarize_recommended_segment(recommended_target_segment),
        "market_opportunity": _summarize_market_opportunity(market_opportunity),
        "market_demand": _summarize_market_demand(market_demand),
        "competitor_analysis": _summarize_competitor_analysis(competitor_analysis),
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


def _normalize_parsed_mvp(result: dict[str, Any]) -> dict[str, Any]:
    """Normalize minor LLM casing/whitespace quirks without masking missing required fields."""
    data = dict(result)

    if isinstance(data.get("status"), str):
        if data["status"].strip().lower() == "completed":
            data["status"] = "completed"

    priority_map = {p.lower(): p for p in VALID_PRIORITIES}
    complexity_map = {c.lower(): c for c in VALID_COMPLEXITIES}

    if isinstance(data.get("features"), list):
        canonical_names = {}
        norm_features = []
        for feat in data["features"]:
            if not isinstance(feat, dict):
                norm_features.append(feat)
                continue
            item = dict(feat)
            if isinstance(item.get("feature_name"), str):
                item["feature_name"] = item["feature_name"].strip()
                canonical_names[item["feature_name"].lower()] = item["feature_name"]
            if isinstance(item.get("priority"), str):
                p_norm = priority_map.get(item["priority"].strip().lower())
                if p_norm:
                    item["priority"] = p_norm
            if isinstance(item.get("estimated_complexity"), str):
                c_norm = complexity_map.get(item["estimated_complexity"].strip().lower())
                if c_norm:
                    item["estimated_complexity"] = c_norm
            norm_features.append(item)
        data["features"] = norm_features

        if isinstance(data.get("development_roadmap"), dict):
            raw_roadmap = data["development_roadmap"]
            if all(p in raw_roadmap for p in ROADMAP_PHASES):
                clean_roadmap = {}
                seen_roadmap = set()
                for phase in ROADMAP_PHASES:
                    pdata = raw_roadmap.get(phase)
                    if isinstance(pdata, dict) and isinstance(pdata.get("features"), list):
                        p_copy = dict(pdata)
                        mapped_feats = []
                        for fname in pdata["features"]:
                            if not isinstance(fname, str):
                                mapped_feats.append(fname)
                                continue
                            matched = canonical_names.get(fname.strip().lower(), fname.strip())
                            if matched not in seen_roadmap:
                                mapped_feats.append(matched)
                                seen_roadmap.add(matched)
                        p_copy["features"] = mapped_feats
                        clean_roadmap[phase] = p_copy
                    else:
                        clean_roadmap[phase] = pdata
                data["development_roadmap"] = clean_roadmap

    return data


def _parse_response(response: str) -> dict[str, Any]:
    cleaned = (response or "").strip()
    result = None

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError:
        fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
        candidate = fenced.group(1) if fenced else None
        if not candidate:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                candidate = cleaned[start : end + 1]
        if candidate:
            try:
                result = json.loads(candidate)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON response: {exc}") from exc
        else:
            raise ValueError("invalid JSON response: no JSON object found.")

    if not isinstance(result, dict):
        raise ValueError(
            "Response must be a JSON object."
        )

    return _validate_result(_normalize_parsed_mvp(result))


def _is_retryable_error(error: Exception) -> bool:

    error_message = str(error).lower()

    non_retryable_messages = [
        "authentication",
        "invalid api key",
        "permission denied",
        "insufficient_quota",
        "tokens per day",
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

        current_api_key = (os.getenv("GROQ_API_KEY") or "").strip()

        if not current_api_key:
            raise ValueError(
                "GROQ_API_KEY is missing. "
                "Please configure it in backend/.env."
            )

        client = Groq(api_key=current_api_key, timeout=GROQ_TIMEOUT_SECONDS)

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
            groq_kwargs: dict[str, Any] = {
                "model": GROQ_MODEL,
                "messages": [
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
                "temperature": 0.2,
                "max_completion_tokens": MAX_COMPLETION_TOKENS,
                "response_format": {
                    "type": "json_object"
                },
            }
            if "gpt-oss" in GROQ_MODEL.lower():
                groq_kwargs["reasoning_effort"] = "low"

            response = client.chat.completions.create(**groq_kwargs)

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

            err_lower = str(exc).lower()
            is_tpm = "tokens per minute" in err_lower or "rate_limit" in err_lower or "429" in err_lower
            time.sleep(5.0 if is_tpm else 1.0)

    if isinstance(last_error, ValueError):
        raise ValueError(
            f"MVP recommendation failed validation after "
            f"{MAX_RETRIES} attempts: {last_error}"
        ) from last_error

    raise ValueError(
        f"MVP feature recommendation failed after "
        f"{MAX_RETRIES} attempts: {last_error}"
    ) from last_error
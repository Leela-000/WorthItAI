import pytest

from agents.market_opportunity import (
    InvalidIdeaInputError,
    MarketAnalysisGenerationError,
    MarketResearchUnavailableError,
    _get_groq_client,
    build_market_research_queries,
    gather_market_research,
    normalize_extracted_idea,
)


VALID_IDEA = {
    "startup_name": "CampusSpend",
    "industry": "Education technology",
    "problem": "Students struggle to manage their daily expenses",
    "solution": "An AI-powered budgeting platform for students",
    "target_audience": "University students",
}


def test_normalize_rejects_non_dictionary_input():
    with pytest.raises(InvalidIdeaInputError):
        normalize_extracted_idea("invalid input")


def test_normalize_rejects_incomplete_idea():
    with pytest.raises(InvalidIdeaInputError):
        normalize_extracted_idea({
            "startup_name": "Test Startup",
            "industry": "IT",
        })


def test_normalize_accepts_valid_idea():
    result = normalize_extracted_idea(VALID_IDEA)

    assert result.industry == "Education technology"
    assert result.target_audience == "University students"


def test_build_market_research_queries():
    idea = normalize_extracted_idea(VALID_IDEA)

    queries = build_market_research_queries(idea)

    assert len(queries) == 4
    assert any("market size" in query.lower() for query in queries)
    assert any("customer demand" in query.lower() for query in queries)
    assert all(isinstance(query, str) and query.strip() for query in queries)


def test_gather_market_research_raises_when_all_searches_fail():
    idea = normalize_extracted_idea(VALID_IDEA)

    def failing_search(query, max_results=5, search_depth="advanced"):
        raise RuntimeError("Simulated search failure")

    with pytest.raises(MarketResearchUnavailableError):
        gather_market_research(
            idea,
            search_fn=failing_search,
        )


def test_get_groq_client_uses_injected_client():
    mock_client = object()

    result = _get_groq_client(llm_client=mock_client)

    assert result is mock_client


def test_get_groq_client_raises_without_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(MarketAnalysisGenerationError):
        _get_groq_client()

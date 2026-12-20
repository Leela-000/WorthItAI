
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "");

export async function submitIdea(ideaText) {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured.");
  }

  const response = await fetch(`${API_BASE_URL}/api/ideas/submit`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      idea_text: ideaText,
    }),
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || data.message || "Unable to analyse your idea."
    );
  }

  return data;
}

export async function runMarketOpportunity({
  ideaId = null,
  extractedDetails,
  existingWebResults = null,
}) {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured.");
  }

  const response = await fetch(`${API_BASE_URL}/api/ideas/market-opportunity`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      idea_id: ideaId,
      extracted_details: extractedDetails,
      existing_web_results: existingWebResults,
    }),
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || data.message || "Market opportunity analysis failed."
    );
  }

  return data;
}
export async function runCompetitorAnalysis(ideaId) {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured.");
  }

  if (!ideaId) {
    throw new Error("Idea ID is required for competitor analysis.");
  }

  const response = await fetch(
    `${API_BASE_URL}/api/ideas/${ideaId}/competitor-analysis`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
    }
  );

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || "Competitor analysis failed."
    );
  }

  return data;
}
// =====================================================
// MVP FEATURE RECOMMENDATION API CONFIGURATION
// =====================================================

const MVP_API_BASE_URL =
  import.meta.env.VITE_MVP_API_BASE_URL?.replace(/\/$/, "") ||
  "http://127.0.0.1:8001";


// =====================================================
// GENERATE MVP FEATURE RECOMMENDATIONS
// =====================================================

export async function runMVPRecommendation({
  extractedDetails,
  marketOpportunity = null,
  competitorAnalysis = null,
}) {
  if (!extractedDetails) {
    throw new Error("Extracted startup details are required.");
  }

  const response = await fetch(
    `${MVP_API_BASE_URL}/api/mvp/recommendations`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        extracted_details: extractedDetails,
        customer_segments:
          marketOpportunity?.customer_segments || null,
        recommended_target_segment:
          marketOpportunity?.recommended_target_segment || null,
        market_opportunity: marketOpportunity,
        market_demand:
          marketOpportunity?.market_demand || null,
        competitor_analysis: competitorAnalysis,
      }),
    }
  );

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const detail = data.detail;

    const errorMessage = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(", ")
      : typeof detail === "object" && detail !== null
        ? detail.message || "MVP recommendation failed."
        : detail || data.message || "MVP recommendation failed.";

    throw new Error(errorMessage);
  }

  return data;
}
export async function runSwotRiskAnalysis({
  ideaId = null,
  extractedDetails,
  marketOpportunity = null,
  competitorAnalysis = null,
  existingSources = null,
  existingWebResults = null,
}) {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured.");
  }

  const response = await fetch(
    `${API_BASE_URL}/api/ideas/swot-risk-analysis`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        idea_id: ideaId,
        extracted_details: extractedDetails,
        market_opportunity: marketOpportunity,
        competitor_analysis: competitorAnalysis,
        existing_sources: existingSources,
        existing_web_results: existingWebResults,
      }),
    }
  );

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || data.message || "SWOT and risk analysis failed."
    );
  }

  return data;
}
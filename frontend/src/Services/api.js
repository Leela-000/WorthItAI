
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

  const response = await fetch(`${API_BASE_URL}/api/ideas/swot-risk-analysis`, {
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
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || data.message || "SWOT and risk analysis failed."
    );
  }

  return data;
}

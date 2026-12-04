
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

function composeIdeaText(details) {
  return [
    details.startup_name && `Startup Name: ${details.startup_name}`,
    details.summary && `Summary: ${details.summary}`,
    details.industry && `Industry: ${details.industry}`,
    details.problem && `Problem: ${details.problem}`,
    details.solution && `Solution: ${details.solution}`,
    details.target_audience && `Target Audience: ${details.target_audience}`,
  ]
    .filter(Boolean)
    .join("\n\n");
}

export function buildCompetitorAnalysisPayload({
  ideaId = null,
  extractedDetails,
  marketOpportunity = null,
  existingWebResults = null,
}) {
  const details = { ...(extractedDetails || {}) };
  if (!details.idea_text) {
    const composed = composeIdeaText(details);
    if (composed) {
      details.idea_text = composed;
    }
  }

  const hasOpportunity =
    Boolean(marketOpportunity) && typeof marketOpportunity === "object";

  return {
    idea_id: ideaId,
    extracted_details: details,
    customer_segments: hasOpportunity
      ? marketOpportunity.customer_segments ?? null
      : null,
    recommended_target_segment: hasOpportunity
      ? marketOpportunity.recommended_target_segment ?? null
      : null,
    existing_sources: hasOpportunity ? marketOpportunity.sources ?? null : null,
    existing_web_results: existingWebResults,
  };
}

export async function runCompetitorAnalysis({
  ideaId = null,
  extractedDetails,
  marketOpportunity = null,
  existingWebResults = null,
}) {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured.");
  }

  const response = await fetch(`${API_BASE_URL}/api/ideas/competitor-analysis`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(
      buildCompetitorAnalysisPayload({
        ideaId,
        extractedDetails,
        marketOpportunity,
        existingWebResults,
      })
    ),
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail || data.message || "Competitor analysis failed."
    );
  }

  return data;
}

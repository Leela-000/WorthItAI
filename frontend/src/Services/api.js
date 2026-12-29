const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message, { type = "unknown", status = null, detail = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.type = type;
    this.status = status;
    this.detail = detail;
  }
}

function formatErrorDetail(detail, fallbackMessage) {
  if (!detail) return fallbackMessage;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) => (typeof item === "string" ? item : item?.msg))
      .filter(Boolean);
    return msgs.length > 0 ? msgs.join("; ") : fallbackMessage;
  }
  if (typeof detail === "object") {
    const base = detail.message || detail.detail || detail.error;
    if (Array.isArray(detail.missing_fields) && detail.missing_fields.length > 0) {
      return `${base || "Missing required fields"}: ${detail.missing_fields.join(", ")}`;
    }
    if (typeof base === "string") return base;
  }
  return fallbackMessage;
}

async function requestJson(path, options, fallbackMessage) {
  if (!API_BASE_URL) {
    throw new ApiError("Backend API URL is not configured.", { type: "config" });
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${normalizedPath}`, options);
  } catch (err) {
    throw new ApiError(
      "Unable to connect to the backend server (network or CORS error). If the server is starting up, please wait a few seconds and retry.",
      { type: "network", detail: err?.message || String(err) }
    );
  }

  let rawText = "";
  try {
    rawText = await response.text();
  } catch {
    throw new ApiError(
      `${fallbackMessage} (Failed to read server response, HTTP ${response.status}).`,
      { type: "network", status: response.status }
    );
  }

  let data = null;
  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch {
      if (!response.ok) {
        throw new ApiError(
          `${fallbackMessage} (Server returned HTTP ${response.status}).`,
          { type: "http", status: response.status }
        );
      }
      throw new ApiError(
        "The backend returned an unexpected non-JSON response. Please try again.",
        { type: "invalid_json", status: response.status }
      );
    }
  }

  if (!response.ok) {
    const rawDetail = data && (data.detail ?? data.message ?? data.error);
    const serverMessage = formatErrorDetail(
      rawDetail,
      `${fallbackMessage} (HTTP ${response.status}).`
    );
    throw new ApiError(serverMessage, {
      type: "http",
      status: response.status,
      detail: data,
    });
  }

  if (!data || typeof data !== "object") {
    throw new ApiError(
      "The backend returned an empty or invalid JSON payload.",
      { type: "invalid_json", status: response.status }
    );
  }

  return data;
}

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
  if (!ideaId) {
    throw new ApiError("Idea ID is required for competitor analysis.", {
      type: "config",
    });
  }

  return requestJson(
    `/api/ideas/${ideaId}/competitor-analysis`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
    },
    "Competitor analysis failed."
  );
}

export async function generateMVPRecommendations({
  extractedDetails,
  customerSegments = null,
  recommendedTargetSegment = null,
  marketOpportunity = null,
  marketDemand = null,
  competitorAnalysis = null,
}) {
  if (!extractedDetails || typeof extractedDetails !== "object") {
    throw new ApiError(
      "Startup idea details are required for MVP recommendations.",
      { type: "validation" }
    );
  }

  return requestJson(
    "/api/mvp/recommendations",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        extracted_details: extractedDetails,
        customer_segments: customerSegments,
        recommended_target_segment: recommendedTargetSegment,
        market_opportunity: marketOpportunity,
        market_demand: marketDemand,
        competitor_analysis: competitorAnalysis,
      }),
    },
    "MVP feature recommendation generation failed."
  );
}

export async function generateGTMStrategy({
  ideaId = null,
  extractedDetails,
  marketOverview = null,
  marketDemand = null,
  marketSize = null,
  marketOpportunity = null,
  customerSegments = null,
  recommendedTargetSegment = null,
  competitorAnalysis = null,
  mvpRecommendations = null,
  swotAnalysis = null,
  existingSources = null,
}) {
  if (!extractedDetails || typeof extractedDetails !== "object") {
    throw new ApiError(
      "Startup idea details are required for Go-To-Market strategy.",
      { type: "validation" }
    );
  }

  return requestJson(
    "/api/gtm/generate",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        idea_id: ideaId,
        extracted_details: extractedDetails,
        market_overview: marketOverview,
        market_demand: marketDemand,
        market_size: marketSize,
        market_opportunity: marketOpportunity,
        customer_segments: customerSegments,
        recommended_target_segment: recommendedTargetSegment,
        competitor_analysis: competitorAnalysis,
        mvp_recommendations: mvpRecommendations,
        swot_analysis: swotAnalysis,
        existing_sources: existingSources,
      }),
    },
    "Go-To-Market strategy generation failed."
  );

  // const data = await response.json().catch(() => ({}));

  // if (!response.ok) {
  //   const detail = data.detail;

  //   const errorMessage = Array.isArray(detail)
  //     ? detail.map((item) => item.msg).join(", ")
  //     : typeof detail === "object" && detail !== null
  //       ? detail.message || "MVP recommendation failed."
  //       : detail || data.message || "MVP recommendation failed.";

  //   throw new Error(errorMessage);
  // }

  // return data;
}

export async function runSwotRiskAnalysis({
  ideaId = null,
  extractedDetails,
  marketOpportunity = null,
  competitorAnalysis = null,
  existingSources = null,
  existingWebResults = null,
}) {
  if (!extractedDetails || typeof extractedDetails !== "object") {
    throw new ApiError(
      "Startup idea details are required for SWOT and risk analysis.",
      { type: "validation" }
    );
  }

  return requestJson(
    "/api/ideas/swot-risk-analysis",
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
    },
    "SWOT and risk analysis failed."
  );
}

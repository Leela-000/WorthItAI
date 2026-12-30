
const DEFAULT_API_BASE_URL = import.meta.env.DEV
  ? "http://127.0.0.1:8000"
  : "https://worthitai.onrender.com";

function normalizeBaseUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== "string") return "";

  return rawUrl
    .trim()
    .replace(/\/+$/, "")
    .replace(/\/api(?:\/ideas)?$/i, "");
}

const API_BASE_URL =
  normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL) ||
  DEFAULT_API_BASE_URL;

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
    const messages = detail
      .map((item) => (typeof item === "string" ? item : item?.msg))
      .filter(Boolean);

    return messages.length > 0 ? messages.join("; ") : fallbackMessage;
  }

  if (typeof detail === "object") {
    const base = detail.message || detail.detail || detail.error;

    if (
      Array.isArray(detail.missing_fields) &&
      detail.missing_fields.length > 0
    ) {
      return `${base || "Missing required fields"}: ${detail.missing_fields.join(", ")}`;
    }

    if (typeof base === "string") return base;
  }

  return fallbackMessage;
}

// Shared API request handler
async function requestJson(path, options = {}, fallbackMessage) {
  if (!API_BASE_URL) {
    throw new ApiError("Backend API URL is not configured.", {
      type: "config",
    });
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${normalizedPath}`, options);
  } catch (err) {
    throw new ApiError(
      "Unable to connect to the backend server. Please check the connection and try again.",
      {
        type: "network",
        detail: err?.message || String(err),
      }
    );
  }

  let rawText = "";

  try {
    rawText = await response.text();
  } catch {
    throw new ApiError(
      `${fallbackMessage} (Failed to read server response, HTTP ${response.status}).`,
      {
        type: "network",
        status: response.status,
      }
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
          {
            type: "http",
            status: response.status,
          }
        );
      }

      throw new ApiError(
        "The backend returned an unexpected non-JSON response.",
        {
          type: "invalid_json",
          status: response.status,
        }
      );
    }
  }

  if (!response.ok) {
    const rawDetail =
      data && (data.detail ?? data.message ?? data.error);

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
      {
        type: "invalid_json",
        status: response.status,
      }
    );
  }

  return data;
}

// 1. Submit startup idea
export async function submitIdea(ideaText) {
  return requestJson(
    "/api/ideas/submit",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        idea_text: ideaText,
      }),
    },
    "Unable to analyse your idea."
  );
}

// 2. Market opportunity analysis
export async function runMarketOpportunity({
  ideaId = null,
  extractedDetails,
  existingWebResults = null,
}) {
  return requestJson(
    "/api/ideas/market-opportunity",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        idea_id: ideaId,
        extracted_details: extractedDetails,
        existing_web_results: existingWebResults,
      }),
    },
    "Market opportunity analysis failed."
  );
}

// 3. Competitor analysis
export async function runCompetitorAnalysis(ideaId) {
  if (!ideaId) {
    throw new ApiError(
      "Idea ID is required for competitor analysis.",
      { type: "config" }
    );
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

// 4. MVP recommendations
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

// 5. Go-To-Market strategy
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
}

const SWOT_RATE_LIMIT_MESSAGE =
  "SWOT and Risk Analysis is temporarily unavailable because the AI service has reached its usage limit. Please try again later.";

function sanitizeClientSwotError(message) {
  if (!message || typeof message !== "string") {
    return "SWOT and Risk Analysis could not be generated right now. Please try again later.";
  }
  const lower = message.toLowerCase();
  if (
    lower.includes("429") ||
    lower.includes("rate limit") ||
    lower.includes("rate_limit") ||
    lower.includes("tokens per day") ||
    lower.includes("tokens per minute") ||
    lower.includes("too many requests") ||
    lower.includes("quota") ||
    lower.includes("org_")
  ) {
    return SWOT_RATE_LIMIT_MESSAGE;
  }
  return message;
}

export async function runSwotRiskAnalysis({
  ideaId = null,
  extractedDetails,
  marketOpportunity = null,
  competitorAnalysis = null,
  existingSources = null,
  existingWebResults = null,
  forceRefresh = false,
}) {
  if (!extractedDetails || typeof extractedDetails !== "object") {
    throw new ApiError(
      "Startup idea details are required for SWOT and Risk Analysis.",
      { type: "validation" }
    );
  }

  try {
    return await requestJson(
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
          force_refresh: forceRefresh,
        }),
      },
      "SWOT and Risk Analysis failed."
    );
  } catch (err) {
    if (err?.status === 429) {
      throw new ApiError(SWOT_RATE_LIMIT_MESSAGE, {
        type: "rate_limit",
        status: 429,
      });
    }
    throw new ApiError(sanitizeClientSwotError(err?.message), {
      type: err?.type || "http",
      status: err?.status || null,
    });
  }
}

export async function generateValidationReport({
  ideaId = null,
  extractedDetails = null,
  marketOpportunity = null,
  marketOpportunityStatus = null,
  marketOpportunityError = null,
  competitorAnalysis = null,
  competitorAnalysisStatus = null,
  competitorAnalysisError = null,
  swotRiskAnalysis = null,
  swotRiskAnalysisStatus = null,
  swotRiskAnalysisError = null,
  mvpRecommendation = null,
  gtmStrategy = null,
  webSearchResults = null,
}) {
  return requestJson(
    "/api/reports/generate",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        idea_id: ideaId,
        extracted_details: extractedDetails,
        market_opportunity: marketOpportunity,
        market_opportunity_status: marketOpportunityStatus,
        market_opportunity_error: marketOpportunityError,
        competitor_analysis: competitorAnalysis,
        competitor_analysis_status: competitorAnalysisStatus,
        competitor_analysis_error: competitorAnalysisError,
        swot_risk_analysis: swotRiskAnalysis,
        swot_risk_analysis_status: swotRiskAnalysisStatus,
        swot_risk_analysis_error: swotRiskAnalysisError,
        mvp_recommendation: mvpRecommendation,
        gtm_strategy: gtmStrategy,
        web_search_results: webSearchResults,
      }),
    },
    "Startup validation report generation failed."
  );
}

export function getReportPdfUrl(pdfDownloadPath) {
  if (!pdfDownloadPath) return "";
  if (/^https?:\/\//i.test(pdfDownloadPath)) return pdfDownloadPath;
  const normalized = pdfDownloadPath.startsWith("/")
    ? pdfDownloadPath
    : `/${pdfDownloadPath}`;
  return `${API_BASE_URL}${normalized}`;
}

export async function downloadValidationReportPdf(pdfDownloadPath, fallbackFilename = "WorthItAI_Validation_Report.pdf") {
  const url = getReportPdfUrl(pdfDownloadPath);
  if (!url) {
    throw new ApiError("PDF download link is unavailable.", { type: "validation" });
  }
  let response;
  try {
    response = await fetch(url);
  } catch {
    throw new ApiError(
      "Unable to reach the backend to download the PDF. Please try again.",
      { type: "network" }
    );
  }
  if (!response.ok) {
    throw new ApiError(
      `PDF download failed (HTTP ${response.status}). Please regenerate the report and try again.`,
      { type: "http", status: response.status }
    );
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : fallbackFilename;

  const objectUrl = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(objectUrl);
  return filename;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "")

export async function askConversationalAdvisor({
  question,
  ideaId,
  startupIdea,
  researchContext,
  sessionId,
  conversationHistory,
}) {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured.")
  }

  const response = await fetch(`${API_BASE_URL}/api/conversations/advisor`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      question,
      idea_id: ideaId,
      startup_idea: startupIdea,
      research_context: researchContext,
      session_id: sessionId,
      conversation_history: conversationHistory,
    }),
  })

  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    const detail = data.detail
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(", ")
      : typeof detail === "object" && detail !== null
        ? detail.message || "Conversational Advisor request failed."
        : detail || data.message || "Conversational Advisor request failed."

    throw new Error(message)
  }

  return data
}

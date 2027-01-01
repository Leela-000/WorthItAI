import { useEffect, useRef, useState } from "react"
import {
  AlertCircle,
  Bot,
  LoaderCircle,
  MessageCircle,
  Send,
  Sparkles,
  UserRound,
} from "lucide-react"
import { askConversationalAdvisor } from "../Services/conversationalAdvisor"
import "./ConversationalAdvisorSection.css"

const SUGGESTED_QUESTIONS = [
  "Explain my overall startup opportunity.",
  "Who should be my target customers?",
  "How can I differentiate from competitors?",
  "What should my MVP include?",
  "What are my biggest business risks?",
  "Explain my GTM strategy.",
  "Summarize my complete startup analysis.",
]

export default function ConversationalAdvisorSection({
  ideaId,
  startupIdea,
  researchContext,
}) {
  const [question, setQuestion] = useState("")
  const [messages, setMessages] = useState([])
  const [sessionId, setSessionId] = useState(null)
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState("")
  const messagesEndRef = useRef(null)

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages, isSending])

  async function sendQuestion(rawQuestion) {
    const trimmedQuestion = rawQuestion.trim()
    if (!trimmedQuestion || isSending) return

    setError("")
    setIsSending(true)

    try {
      const response = await askConversationalAdvisor({
        question: trimmedQuestion,
        ideaId,
        startupIdea,
        researchContext,
        sessionId,
        conversationHistory: messages.slice(-10),
      })

      setSessionId(response.session_id)
      setMessages((current) => [
        ...current,
        { role: "user", content: trimmedQuestion },
        { role: "assistant", content: response.answer },
      ])
      setQuestion("")
    } catch (requestError) {
      setError(
        requestError.message ||
          "Unable to reach the Conversational Advisor. Please try again."
      )
    } finally {
      setIsSending(false)
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    sendQuestion(question)
  }

  return (
    <section id="conversational-advisor" className="advisor-section">
      <div className="advisor-heading">
        <div className="advisor-heading__icon" aria-hidden="true">
          <MessageCircle size={22} />
        </div>
        <div>
          <h2>Conversational Advisor</h2>
          <p>
            Explore your startup analysis with your AI-powered business
            advisor.
          </p>
        </div>
      </div>

      <div className="card advisor-card">
        <div className="advisor-intro">
          <Sparkles size={18} aria-hidden="true" />
          <p>
            Ask follow-up questions about the results above. The advisor uses
            the research available for this idea and treats missing analyses as
            unavailable.
          </p>
        </div>

        {messages.length > 0 && (
          <div className="advisor-messages" aria-live="polite">
            {messages.map((message, index) => {
              const isAssistant = message.role === "assistant"
              const Icon = isAssistant ? Bot : UserRound

              return (
                <div
                  className={`advisor-message ${
                    isAssistant
                      ? "advisor-message--assistant"
                      : "advisor-message--user"
                  }`}
                  key={`${message.role}-${index}`}
                >
                  <span className="advisor-message__icon" aria-hidden="true">
                    <Icon size={16} />
                  </span>
                  <p>{message.content}</p>
                </div>
              )
            })}
            <div ref={messagesEndRef} />
          </div>
        )}

        {isSending && (
          <div className="advisor-loading" role="status">
            <LoaderCircle size={17} />
            <span>Reviewing your available analysis...</span>
          </div>
        )}

        {error && (
          <div className="advisor-error" role="alert">
            <AlertCircle size={17} aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        <div className="advisor-suggestions">
          <span className="advisor-suggestions__label">Try asking</span>
          <div className="advisor-suggestions__list">
            {SUGGESTED_QUESTIONS.map((suggestedQuestion) => (
              <button
                className="advisor-suggestion"
                disabled={isSending}
                key={suggestedQuestion}
                onClick={() => sendQuestion(suggestedQuestion)}
                type="button"
              >
                {suggestedQuestion}
              </button>
            ))}
          </div>
        </div>

        <form className="advisor-form" onSubmit={handleSubmit}>
          <label className="advisor-form__label" htmlFor="advisor-question">
            Ask a question about your startup
          </label>
          <div className="advisor-form__controls">
            <textarea
              id="advisor-question"
              disabled={isSending}
              maxLength={4000}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask about your market, customers, competitors, MVP, or risks..."
              rows={2}
              value={question}
            />
            <button
              className="btn btn--primary advisor-send"
              disabled={!question.trim() || isSending}
              type="submit"
            >
              {isSending ? (
                <LoaderCircle size={17} />
              ) : (
                <Send size={16} />
              )}
              Send
            </button>
          </div>
        </form>
      </div>
    </section>
  )
}

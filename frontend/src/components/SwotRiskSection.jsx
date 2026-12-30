import {
  AlertCircle,
  AlertTriangle,
  ExternalLink,
  LayoutGrid,
  ListChecks,
  RefreshCw,
  Shield,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from 'lucide-react'

const RATE_LIMIT_FRIENDLY_MSG =
  'SWOT and Risk Analysis is temporarily unavailable because the AI service has reached its usage limit. Please try again later.'

const QUADRANTS = [
  {
    key: 'strengths',
    title: 'Strengths',
    id: 'swot-strengths',
    tone: 'strength',
    icon: ThumbsUp,
    iconColor: 'var(--color-success)',
    emptyText: 'No grounded strengths were returned. None were added.',
  },
  {
    key: 'weaknesses',
    title: 'Weaknesses',
    id: 'swot-weaknesses',
    tone: 'weakness',
    icon: ThumbsDown,
    iconColor: 'var(--color-amber)',
    emptyText: 'No grounded weaknesses were returned. None were added.',
  },
  {
    key: 'opportunities',
    title: 'Opportunities',
    id: 'swot-opportunities',
    tone: 'opportunity',
    icon: Sparkles,
    iconColor: 'var(--color-info)',
    emptyText: 'No grounded opportunities were returned. None were added.',
  },
  {
    key: 'threats',
    title: 'Threats',
    id: 'swot-threats',
    tone: 'threat',
    icon: AlertTriangle,
    iconColor: 'var(--color-error)',
    emptyText: 'No grounded threats were returned. None were added.',
  },
]

const CATEGORY_LABELS = {
  market: 'Market',
  competitive: 'Competitive',
  financial: 'Financial',
  operational: 'Operational',
  technical: 'Technical',
  regulatory: 'Regulatory',
  execution: 'Execution',
}

function asList(value) {
  return Array.isArray(value) ? value : []
}

function sanitizeDisplayError(message) {
  if (!message || typeof message !== 'string') {
    return 'SWOT and Risk Analysis could not be generated right now. Please try again later.'
  }
  const lower = message.toLowerCase()
  if (
    lower.includes('429') ||
    lower.includes('rate limit') ||
    lower.includes('rate_limit') ||
    lower.includes('tokens per day') ||
    lower.includes('tokens per minute') ||
    lower.includes('too many requests') ||
    lower.includes('quota') ||
    lower.includes('org_') ||
    lower.includes('service tier')
  ) {
    return RATE_LIMIT_FRIENDLY_MSG
  }
  return message
}

function levelBadgeClass(level) {
  if (level === 'High') return 'badge badge--teal'
  if (level === 'Low') return 'badge badge--sample'
  return 'badge badge--amber'
}

function categoryLabel(category) {
  if (!category) return null
  const key = String(category).trim().toLowerCase()
  return CATEGORY_LABELS[key] || String(category)
}

function severityTone(level) {
  if (level === 'High' || level === 'Medium' || level === 'Low') return level.toLowerCase()
  return null
}

function reportedLevel(level) {
  if (level === 'High' || level === 'Medium' || level === 'Low') return level
  return 'Not reported'
}

function ActionButton({ onClick, disabled, label }) {
  if (!onClick) return null
  return (
    <button type="button" className="btn btn--primary" onClick={onClick} disabled={disabled}>
      <RefreshCw size={15} />
      {label}
    </button>
  )
}

function EvidenceLinks({ sources }) {
  const items = asList(sources).filter(source => {
    if (!source) return false
    if (typeof source === 'string') return source.trim().length > 0
    return Boolean(source.url || source.title)
  })
  if (items.length === 0) return null

  return (
    <div style={{ marginTop: 10 }}>
      <div className="swot-evidence-label">Supporting evidence</div>
      <div className="mo-source-pills">
        {items.map((source, index) => {
          const url = typeof source === 'string' ? source : source.url
          const label = typeof source === 'string' ? 'Source' : source.title || 'Source'
          if (!url) {
            return (
              <span key={`${label}-${index}`} className="tag">
                {label}
              </span>
            )
          }
          return (
            <a
              key={`${url}-${index}`}
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className="mo-source-pill"
            >
              {label}
              <ExternalLink size={11} />
            </a>
          )
        })}
      </div>
    </div>
  )
}

function FindingCard({ item }) {
  const title = typeof item?.finding === 'string' ? item.finding.trim() : ''
  const description = typeof item?.explanation === 'string' ? item.explanation.trim() : ''
  if (!title) return null

  return (
    <article className="mo-factor-item">
      <h4 style={{ marginBottom: 6 }}>{title}</h4>
      {description && description !== title && (
        <p style={{ fontSize: '0.9rem', marginBottom: 0 }}>{description}</p>
      )}
      <EvidenceLinks sources={item.evidence_sources} />
    </article>
  )
}

function SeverityBadge({ level }) {
  const tone = severityTone(level)
  if (!tone) return <span className="tag">Severity not reported</span>
  return (
    <span className={`swot-severity swot-severity--${tone}`}>
      <span className="swot-severity__dot" aria-hidden="true" />
      {level} severity
    </span>
  )
}

function RiskCard({ risk }) {
  const title = typeof risk?.risk === 'string' ? risk.risk.trim() : ''
  if (!title) return null
  const tone = severityTone(risk.severity)
  const category = categoryLabel(risk.category)
  const mitigation = typeof risk.mitigation === 'string' ? risk.mitigation.trim() : ''

  return (
    <article className={`card swot-risk ${tone ? `swot-risk--${tone}` : ''}`}>
      <div className="swot-risk__top">
        {category && <span className="badge badge--navy">{category}</span>}
        <SeverityBadge level={risk.severity} />
      </div>
      <h3 style={{ marginTop: 12, marginBottom: 8 }}>{title}</h3>
      <dl className="swot-risk__metrics">
        <div>
          <dt>Likelihood</dt>
          <dd>{reportedLevel(risk.likelihood)}</dd>
        </div>
        <div>
          <dt>Impact</dt>
          <dd>{reportedLevel(risk.impact)}</dd>
        </div>
        <div>
          <dt>Severity</dt>
          <dd>{reportedLevel(risk.severity)}</dd>
        </div>
      </dl>
      <div className="mo-note-box">
        <strong>Mitigation strategy</strong>
        <p style={{ margin: '6px 0 0' }}>
          {mitigation || 'No mitigation strategy was returned.'}
        </p>
      </div>
      <EvidenceLinks sources={risk.evidence_sources} />
    </article>
  )
}

export default function SwotRiskSection({
  swotRiskAnalysis,
  status,
  errorMessage,
  isLoading,
  onRun,
  onRetry,
}) {
  if (isLoading) {
    return (
      <section className="mo-container" id="swot-analysis" style={{ marginTop: 40, marginBottom: 40 }}>
        <div className="card mo-state-card">
          <div className="loading-spinner" />
          <h3>Analysing SWOT and risks</h3>
          <p>Reviewing deduplicated research sources and preparing grounded findings.</p>
        </div>
      </section>
    )
  }

  if (status === 'error' || (!swotRiskAnalysis && errorMessage)) {
    const cleanMessage = sanitizeDisplayError(errorMessage)
    return (
      <section className="mo-container" id="swot-analysis" style={{ marginTop: 40, marginBottom: 40 }}>
        <div className="card mo-state-card mo-state-card--error">
          <AlertCircle size={32} color="var(--color-error)" />
          <h3>SWOT and Risk Analysis Unavailable</h3>
          <p style={{ maxWidth: 600 }}>{cleanMessage}</p>
          <ActionButton
            onClick={onRetry || onRun}
            disabled={isLoading}
            label="Try Again"
          />
        </div>
      </section>
    )
  }

  if (!swotRiskAnalysis) {
    return (
      <section className="mo-container" id="swot-analysis" style={{ marginTop: 40, marginBottom: 40 }}>
        <div className="card mo-state-card">
          <LayoutGrid size={32} color="var(--color-teal)" />
          <h3>SWOT and Risk Analysis</h3>
          <p style={{ maxWidth: 560 }}>
            Generate an evidence-grounded Strengths, Weaknesses, Opportunities, Threats, and Risk analysis reusing your completed market and competitor research.
          </p>
          <ActionButton
            onClick={onRun || onRetry}
            disabled={isLoading}
            label="Generate SWOT and Risk Analysis"
          />
        </div>
      </section>
    )
  }

  const effectiveStatus = swotRiskAnalysis.status || status
  const limitations = asList(swotRiskAnalysis.limitations).filter(item => typeof item === 'string' && item.trim())
  const visibleRisks = asList(swotRiskAnalysis.risks).filter(item => typeof item?.risk === 'string' && item.risk.trim())
  const visibleRecommendations = asList(swotRiskAnalysis.recommendations).filter(item => item?.title || item?.action)

  return (
    <div className="mo-container" id="swot-analysis" style={{ marginTop: 40, marginBottom: 40 }}>
      {(effectiveStatus === 'insufficient_data' || effectiveStatus === 'partial') && (
        <div className={`mo-banner ${effectiveStatus === 'insufficient_data' ? 'mo-banner--warn' : 'mo-banner--info'}`}>
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>
              {effectiveStatus === 'insufficient_data'
                ? 'Insufficient evidence for SWOT and risk analysis'
                : 'Partial SWOT and risk coverage'}
            </strong>
            <p style={{ margin: '6px 0 0' }}>
              {effectiveStatus === 'insufficient_data'
                ? 'Only evidence returned by the analysis is shown. Missing findings were not fabricated.'
                : 'Some upstream research was incomplete. Only grounded findings are shown.'}
            </p>
          </div>
        </div>
      )}

      <section className="mo-section" id="swot-overview">
        <div
          className="mo-section-header"
          style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}
        >
          <div>
            <div className="mo-section-eyebrow">
              <LayoutGrid size={14} />
              SWOT Analysis
            </div>
            <h2>Strengths, Weaknesses, Opportunities and Threats</h2>
          </div>
          <ActionButton onClick={onRetry || onRun} disabled={isLoading} label="Refresh SWOT Analysis" />
        </div>

        <div className="swot-grid">
          {QUADRANTS.map(quadrant => {
            const Icon = quadrant.icon
            const findings = asList(swotRiskAnalysis[quadrant.key]).filter(
              item => typeof item?.finding === 'string' && item.finding.trim()
            )
            return (
              <section
                key={quadrant.key}
                id={quadrant.id}
                className={`card swot-quadrant swot-quadrant--${quadrant.tone}`}
              >
                <div className="swot-quadrant__head">
                  <h3 className="swot-quadrant__title">
                    <Icon size={18} color={quadrant.iconColor} />
                    {quadrant.title}
                  </h3>
                  <span className="tag">{findings.length}</span>
                </div>
                {findings.length === 0 ? (
                  <div className="data-unavailable-notice">{quadrant.emptyText}</div>
                ) : (
                  <div className="swot-finding-list">
                    {findings.map((item, index) => (
                      <FindingCard key={`${quadrant.key}-${index}`} item={item} />
                    ))}
                  </div>
                )}
              </section>
            )
          })}
        </div>
      </section>

      <section className="mo-section" id="swot-risks">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Shield size={14} />
            Risk Analysis
          </div>
          <h2>Risks and Mitigations</h2>
        </div>
        {visibleRisks.length === 0 ? (
          <div className="data-unavailable-notice">No grounded risks were returned. No risks were added.</div>
        ) : (
          <div className="results-two-col">
            {visibleRisks.map((risk, index) => (
              <RiskCard key={`${risk.risk}-${index}`} risk={risk} />
            ))}
          </div>
        )}
      </section>

      <section className="mo-section" id="swot-recommendations">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <ListChecks size={14} />
            Recommendations
          </div>
          <h2>Actionable Next Steps</h2>
        </div>
        {visibleRecommendations.length === 0 ? (
          <div className="data-unavailable-notice">
            No recommendations were returned for this analysis.
          </div>
        ) : (
          <div className="mo-stack">
            {visibleRecommendations.map((item, index) => (
              <div key={`${item.title || 'rec'}-${index}`} className="next-step-item">
                <div className="next-step-item__num">{index + 1}</div>
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 6, flexWrap: 'wrap' }}>
                    <h4 style={{ margin: 0 }}>{item.title || 'Recommendation'}</h4>
                    {item.priority && (
                      <span className={levelBadgeClass(item.priority)}>{item.priority} Priority</span>
                    )}
                  </div>
                  {item.action && (
                    <p style={{ margin: 0, fontWeight: 500, color: 'var(--color-navy)' }}>{item.action}</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="mo-section" id="swot-limitations">
        <div className="card">
          <h4 style={{ marginTop: 0, marginBottom: 8 }}>Limitations and Evidence Notes</h4>
          {limitations.length === 0 ? (
            <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--color-muted)' }}>
              No limitations or missing-evidence notes were recorded for this analysis.
            </p>
          ) : (
            <ul className="mo-banner__list" style={{ margin: 0 }}>
              {limitations.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  )
}

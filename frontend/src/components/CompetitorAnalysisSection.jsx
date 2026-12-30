import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  ExternalLink,
  Layers,
  ListChecks,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
} from 'lucide-react'

const toArray = (value) => (Array.isArray(value) ? value : [])

const displayValue = (value, fallback = 'Not available') => {
  if (value === null || value === undefined || value === '') {
    return fallback
  }
  return value
}

const parseAnalysis = (input) => {
  if (!input) return null

  let data = input

  if (typeof data === 'string') {
    try {
      data = JSON.parse(data)
    } catch {
      return null
    }
  }

  if (data?.result_json) data = data.result_json

  if (typeof data === 'string') {
    try {
      data = JSON.parse(data)
    } catch {
      return null
    }
  }

  if (data?.result && typeof data.result === 'object') {
    data = data.result
  }

  if (data?.analysis && typeof data.analysis === 'object') {
    data = data.analysis
  }

  return data
}

const getStatusLabel = (status) => {
  const labels = {
    completed: 'Completed',
    partial: 'Partially Completed',
    insufficient_data: 'Limited Evidence',
  }
  return labels[status] || 'Not available'
}

function getStatusChipStyle(status) {
  if (status === 'completed') {
    return { background: 'var(--color-success-bg)', color: 'var(--color-success)' }
  }
  if (status === 'partial' || status === 'insufficient_data') {
    return { background: 'var(--color-amber-light)', color: 'var(--color-amber)' }
  }
  return { background: 'var(--color-surface-alt)', color: 'var(--color-muted)' }
}

function getCategoryBadgeClass(category) {
  if (category === 'direct') return 'badge badge--teal'
  if (category === 'indirect') return 'badge badge--navy'
  if (category === 'substitute') return 'badge badge--amber'
  return 'badge badge--sample'
}

function getCategoryLabel(category) {
  const labels = {
    direct: 'Direct Competitor',
    indirect: 'Indirect Competitor',
    substitute: 'Substitute',
  }
  return labels[category] || 'Competitor'
}

function getPriorityBadgeClass(priority) {
  if (priority === 'High') return 'badge badge--teal'
  if (priority === 'Low') return 'badge badge--sample'
  return 'badge badge--amber'
}

function scrollToSources(e) {
  const target = document.getElementById('src-competitor') || document.getElementById('mo-sources')
  if (target) {
    e.preventDefault()
    target.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

function DetailList({ title, items, emptyMessage = 'No information available.' }) {
  const values = toArray(items).filter(
    (item) => item !== null && item !== undefined && item !== ''
  )

  return (
    <div className="comp-list-block">
      {title && <strong className="comp-list-block__title">{title}</strong>}
      {values.length > 0 ? (
        <ul>
          {values.map((item, index) => (
            <li key={index}>
              {typeof item === 'string'
                ? item
                : displayValue(item?.title || item?.description)}
            </li>
          ))}
        </ul>
      ) : (
        <p style={{ margin: '4px 0 0', fontSize: '0.84rem', color: 'var(--color-muted)' }}>
          {emptyMessage}
        </p>
      )}
    </div>
  )
}

function EvidencePills({ sources }) {
  const validSources = toArray(sources).filter(
    (source) => source && typeof source.url === 'string' && source.url.trim()
  )

  if (!validSources.length) return null

  return (
    <div style={{ marginTop: 8 }}>
      <div className="swot-evidence-label">Supporting evidence</div>
      <div className="mo-source-pills">
        {validSources.map((source, index) => (
          <a
            key={`${source.url}-${index}`}
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="mo-source-pill"
          >
            {displayValue(source.title, 'Source')}
            <ExternalLink size={11} />
          </a>
        ))}
      </div>
    </div>
  )
}

function CompetitorCard({ competitor, index }) {
  const pricing = competitor.pricing || {}

  const evidenceLabels = {
    supported: 'Supported',
    partial: 'Partially supported',
    insufficient_data: 'Limited evidence',
  }

  return (
    <article className="card comp-card">
      <div className="comp-card__top">
        <div style={{ minWidth: 0, flex: 1 }}>
          <h3 style={{ margin: 0, fontSize: '1.15rem' }}>
            {index + 1}. {displayValue(competitor.name, 'Unnamed competitor')}
          </h3>
          {competitor.website && (
            <a
              href={competitor.website}
              target="_blank"
              rel="noopener noreferrer"
              className="mo-source-link"
              style={{ marginTop: 4 }}
            >
              Visit website
              <ExternalLink size={12} />
            </a>
          )}
        </div>

        <span className={getCategoryBadgeClass(competitor.category)}>
          {getCategoryLabel(competitor.category)}
        </span>
      </div>

      <p style={{ margin: 0, fontSize: '0.92rem' }}>
        {displayValue(competitor.description)}
      </p>

      <div className="mo-two-col">
        <div className="comp-pricing-box" style={{ marginTop: 0 }}>
          <strong style={{ color: 'var(--color-navy)', display: 'block', marginBottom: 4 }}>
            Target Customers
          </strong>
          <p style={{ margin: 0, fontSize: '0.85rem' }}>
            {displayValue(competitor.target_customers)}
          </p>
        </div>

        <div className="comp-pricing-box" style={{ marginTop: 0 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 8,
              flexWrap: 'wrap',
              marginBottom: 4,
            }}
          >
            <strong style={{ color: 'var(--color-navy)' }}>Pricing Information</strong>
            <span className="tag">
              {evidenceLabels[pricing.evidence_status] || 'Status unavailable'}
            </span>
          </div>
          <p style={{ margin: 0, fontSize: '0.85rem' }}>
            {displayValue(pricing.summary)}
          </p>
          {pricing.source_url && (
            <a
              href={pricing.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mo-source-link"
              style={{ marginTop: 6 }}
            >
              Pricing source
              <ExternalLink size={12} />
            </a>
          )}
        </div>
      </div>

      <div className="mo-two-col">
        <DetailList title="Key Features" items={competitor.key_features} />
        <DetailList title="Strengths" items={competitor.strengths} />
        <DetailList title="Weaknesses" items={competitor.weaknesses} />

        <div className="mo-note-box" style={{ marginTop: 0 }}>
          <strong style={{ color: 'var(--color-navy)' }}>
            Differentiation vs. Your Idea
          </strong>
          <p style={{ margin: '6px 0 0', fontSize: '0.86rem' }}>
            {displayValue(competitor.differentiation_vs_idea)}
          </p>
        </div>
      </div>

      {toArray(competitor.evidence_sources).length > 0 && (
        <div
          style={{
            paddingTop: 10,
            borderTop: '1px solid var(--color-border)',
          }}
        >
          <EvidencePills sources={competitor.evidence_sources} />
        </div>
      )}
    </article>
  )
}

function ComparisonTable({ rows }) {
  const validRows = toArray(rows)

  if (!validRows.length) {
    return (
      <div className="data-unavailable-notice">
        No supported competitor comparison matrix is available yet.
      </div>
    )
  }

  const competitorNames = [
    ...new Set(
      validRows.flatMap((row) =>
        toArray(row.cells).map((cell) => cell.competitor_name)
      )
    ),
  ]

  return (
    <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
      <div className="comp-table-wrap">
        <table className="mo-table comp-table">
          <thead>
            <tr>
              <th>Comparison Dimension</th>
              {competitorNames.map((name, index) => (
                <th key={`${name}-${index}`}>{name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {validRows.map((row, rowIndex) => {
              const cellMap = new Map(
                toArray(row.cells).map((cell) => [cell.competitor_name, cell.value])
              )

              return (
                <tr key={`${row.dimension}-${rowIndex}`}>
                  <td style={{ fontWeight: 600, color: 'var(--color-navy)' }}>
                    {row.dimension}
                  </td>
                  {competitorNames.map((name, cellIndex) => (
                    <td key={`${name}-${cellIndex}`}>
                      {displayValue(cellMap.get(name))}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function RecommendationItem({ recommendation, index }) {
  return (
    <div className="next-step-item">
      <div className="next-step-item__num">{index + 1}</div>
      <div style={{ flex: 1 }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 8,
            marginBottom: 6,
            flexWrap: 'wrap',
          }}
        >
          <h4 style={{ margin: 0 }}>{recommendation.title}</h4>
          <span className={getPriorityBadgeClass(recommendation.priority)}>
            {recommendation.priority || 'Medium'} Priority
          </span>
        </div>
        <p style={{ margin: 0, fontSize: '0.9rem' }}>
          {displayValue(recommendation.action)}
        </p>
      </div>
    </div>
  )
}

export default function CompetitorAnalysisSection({
  analysis,
  status,
  error,
  loading = false,
  onRerun,
}) {
  const result = parseAnalysis(analysis)
  const effectiveStatus = status || result?.status

  if (loading) {
    return (
      <div className="mo-container">
        <div className="card mo-state-card">
          <div className="loading-spinner" />
          <h3>Researching Competitors</h3>
          <p>Analysing direct, indirect, and substitute alternatives from retrieved evidence.</p>
        </div>
      </div>
    )
  }

  if (effectiveStatus === 'error' || (!result && error)) {
    return (
      <div className="mo-container">
        <div className="card mo-state-card mo-state-card--error">
          <AlertCircle size={28} color="var(--color-error)" />
          <h3>Competitor Analysis Unavailable</h3>
          <p>
            {typeof error === 'string'
              ? error
              : error?.message || 'An unexpected error occurred while analysing competitors.'}
          </p>
          {onRerun && (
            <button type="button" className="btn btn--primary" onClick={onRerun}>
              <RefreshCw size={15} />
              Retry Analysis
            </button>
          )}
        </div>
      </div>
    )
  }

  if (!result) {
    return (
      <div className="mo-container">
        <div className="card mo-state-card">
          <Target size={28} color="var(--color-teal)" />
          <h3>Competitor Analysis Not Run Yet</h3>
          <p>Discover direct competitors, indirect alternatives, pricing signals, and competitive gaps.</p>
          {onRerun && (
            <button type="button" className="btn btn--primary" onClick={onRerun}>
              <RefreshCw size={15} />
              Run Competitor Analysis
            </button>
          )}
        </div>
      </div>
    )
  }

  const competitors = toArray(result.competitors)
  const recommendations = toArray(result.recommendations)
  const gaps = toArray(result.competitive_gaps)
  const threats = toArray(result.threats)
  const sources = toArray(result.sources).filter(
    (source) => source && typeof source.url === 'string' && source.url.trim()
  )
  const limitations = toArray(result.limitations)
  const queries = toArray(result.research_queries_used)

  const directCount = competitors.filter((item) => item.category === 'direct').length
  const indirectCount = competitors.filter((item) => item.category === 'indirect').length
  const substituteCount = competitors.filter((item) => item.category === 'substitute').length

  return (
    <div className="mo-container">
      {/* Header & Overview Stats Card */}
      <div className="card comp-hero-card">
        <div className="comp-section-header" style={{ marginBottom: 18 }}>
          <div>
            <div className="mo-section-eyebrow" style={{ marginBottom: 6 }}>
              <Target size={14} />
              Competitive Landscape
            </div>
            <h2 style={{ margin: '0 0 6px' }}>Competitor Analysis</h2>
            <p style={{ margin: 0, color: 'var(--color-muted)' }}>
              Competitor discovery, evidence review, pricing context, and competitive positioning.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <span className="mo-status-chip" style={getStatusChipStyle(effectiveStatus)}>
              {getStatusLabel(effectiveStatus)}
            </span>
            {onRerun && (
              <button type="button" className="btn btn--outline btn--sm" onClick={onRerun}>
                <RefreshCw size={14} />
                Rerun Analysis
              </button>
            )}
          </div>
        </div>

        <div className="comp-stats-grid">
          {[
            ['Total Competitors', competitors.length],
            ['Direct Competitors', directCount],
            ['Indirect Competitors', indirectCount],
            ['Substitutes', substituteCount],
          ].map(([label, value]) => (
            <div key={label} className="comp-stat-tile overview-stat">
              <span className="overview-stat__value">{value}</span>
              <span className="overview-stat__label">{label}</span>
            </div>
          ))}
        </div>

        {effectiveStatus === 'partial' && (
          <div className="mo-banner mo-banner--warn" style={{ marginTop: 16 }}>
            <AlertTriangle size={17} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>
              Some competitor details (such as pricing or feature specs) were limited in the retrieved sources. Only verified findings are displayed.
            </span>
          </div>
        )}
      </div>

      {/* Identified Competitors */}
      <section className="mo-section">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Target size={14} />
            Market Players
          </div>
          <h2>Identified Competitors</h2>
          <p style={{ color: 'var(--color-muted)', marginTop: 4 }}>
            Companies and alternatives verified through available web research.
          </p>
        </div>

        {competitors.length > 0 ? (
          <div className="mo-stack">
            {competitors.map((competitor, index) => (
              <CompetitorCard
                key={`${competitor.name}-${index}`}
                competitor={competitor}
                index={index}
              />
            ))}
          </div>
        ) : (
          <div className="data-unavailable-notice">
            No sufficiently supported competitors were identified in the retrieved research.
          </div>
        )}
      </section>

      {/* Competitor Comparison Matrix */}
      <section className="mo-section">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Layers size={14} />
            Side-by-Side Comparison
          </div>
          <h2>Competitor Comparison</h2>
          <p style={{ color: 'var(--color-muted)', marginTop: 4 }}>
            Comparison across key product, market, and positioning dimensions.
          </p>
        </div>
        <ComparisonTable rows={result.comparison_rows} />
      </section>

      {/* Gaps & Threats Two-Column Layout */}
      <section className="mo-section">
        <div className="mo-two-col">
          <div className="card">
            <div className="mo-section-eyebrow" style={{ marginBottom: 8 }}>
              <Sparkles size={14} />
              Opportunities
            </div>
            <h3 style={{ marginBottom: 12 }}>Competitive Gaps</h3>
            <DetailList
              items={gaps}
              emptyMessage="No sufficiently supported competitive gaps were identified."
            />
          </div>

          <div className="card">
            <div className="mo-section-eyebrow" style={{ marginBottom: 8, color: 'var(--color-amber)' }}>
              <ShieldAlert size={14} />
              Watchlist
            </div>
            <h3 style={{ marginBottom: 12 }}>Competitive Threats</h3>
            <DetailList
              items={threats}
              emptyMessage="No specific competitive threats were returned."
            />
          </div>
        </div>
      </section>

      {/* Differentiation Recommendations */}
      <section className="mo-section">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <ListChecks size={14} />
            Positioning
          </div>
          <h2>Differentiation Recommendations</h2>
          <p style={{ color: 'var(--color-muted)', marginTop: 4 }}>
            Suggested actions to sharpen your startup&apos;s competitive advantage.
          </p>
        </div>

        {recommendations.length > 0 ? (
          <div className="mo-stack">
            {recommendations.map((recommendation, index) => (
              <RecommendationItem
                key={`${recommendation.title}-${index}`}
                recommendation={recommendation}
                index={index}
              />
            ))}
          </div>
        ) : (
          <div className="data-unavailable-notice">
            No differentiation recommendations are currently available.
          </div>
        )}
      </section>

      {/* Compact Pointer to Organized Research Sources */}
      <section className="mo-section">
        <div className="card" style={{ padding: 20 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 12,
              flexWrap: 'wrap',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <BookOpen size={18} color="var(--color-teal)" />
              <div>
                <strong style={{ color: 'var(--color-navy)', display: 'block' }}>
                  Competitor Research Sources ({sources.length})
                </strong>
                <span style={{ fontSize: '0.84rem', color: 'var(--color-muted)' }}>
                  Full source titles, concise summaries, and clickable links are grouped under Organized Research Sources.
                </span>
              </div>
            </div>
            <a
              href="#src-competitor"
              onClick={scrollToSources}
              className="btn btn--outline btn--sm"
            >
              View Sources
              <ExternalLink size={13} />
            </a>
          </div>
        </div>
      </section>

      {/* Research Notes (Limitations / Queries) */}
      {(limitations.length > 0 || queries.length > 0) && (
        <section className="mo-section">
          <div className="card">
            <h4 style={{ marginTop: 0, marginBottom: 12 }}>Research Notes &amp; Limitations</h4>
            <div className="mo-stack">
              {limitations.length > 0 && (
                <DetailList title="Limitations" items={limitations} />
              )}
              {queries.length > 0 && (
                <DetailList title="Research Queries Used" items={queries} />
              )}
            </div>
          </div>
        </section>
      )}
    </div>
  )
}

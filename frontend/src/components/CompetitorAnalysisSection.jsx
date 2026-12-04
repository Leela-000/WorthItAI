import {
  AlertCircle,
  AlertTriangle,
  ExternalLink,
  RefreshCw,
  Scale,
  ShieldAlert,
  Swords,
  Target,
} from 'lucide-react'

function asList(value) {
  return Array.isArray(value) ? value : []
}

function categoryLabel(category) {
  if (category === 'indirect') return 'Indirect'
  if (category === 'substitute') return 'Substitute'
  return 'Direct'
}

function SourceLink({ url, label }) {
  if (!url) return null
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" className="mo-source-link">
      {label}
      <ExternalLink size={12} />
    </a>
  )
}

function PricingEvidence({ pricing }) {
  const status = pricing?.evidence_status || 'insufficient_data'
  const summary = pricing?.summary || 'Insufficient reliable pricing evidence in retrieved sources.'

  if (status === 'supported') {
    return (
      <div className="ca-price">
        <span className="ca-price-label ca-price-label--supported">Source-supported</span>
        <p>{summary}</p>
        <SourceLink url={pricing?.source_url} label="View pricing source" />
      </div>
    )
  }

  if (status === 'partial') {
    return (
      <div className="ca-price">
        <span className="ca-price-label ca-price-label--partial">Partially supported</span>
        <p>{summary}</p>
        <SourceLink url={pricing?.source_url} label="View pricing source" />
      </div>
    )
  }

  return (
    <div className="ca-price">
      <span className="ca-price-label ca-price-label--unverified">Unverified</span>
      <p>{summary}</p>
    </div>
  )
}

function RerunButton({ onRerun, disabled, label }) {
  if (!onRerun) return null
  return (
    <button type="button" className="btn btn--primary" onClick={onRerun} disabled={disabled}>
      <RefreshCw size={15} />
      {label}
    </button>
  )
}

function comparisonNames(rows) {
  const names = []
  rows.forEach(row => {
    asList(row.cells).forEach(cell => {
      if (cell?.competitor_name && !names.includes(cell.competitor_name)) {
        names.push(cell.competitor_name)
      }
    })
  })
  return names
}

const PRICING_DIMENSION_RE = /\b(pric\w*|subscription|fee|cost)\b/i
const PRICE_AMOUNT_RE = /[$€£₹]\s?\d|\b(?:usd|eur|inr|gbp)\s?\d|\b\d[\d,]*(?:\.\d+)?\s*(?:\/\s*|\bper\s+)(?:mo|month|yr|year)\b/i

function pricingEvidenceStatus(name, competitors) {
  const match = competitors.find(
    competitor => competitor?.name && competitor.name.trim().toLowerCase() === String(name).trim().toLowerCase()
  )
  const status = match?.pricing?.evidence_status
  if (status === 'supported' || status === 'partial') return status
  return 'insufficient_data'
}

function ComparisonPriceCell({ row, name, cell, competitors }) {
  const value = cell?.value
  if (!value) return '—'
  const isPricingCell = PRICING_DIMENSION_RE.test(row?.dimension || '') || PRICE_AMOUNT_RE.test(value)
  if (!isPricingCell) return value

  const status = pricingEvidenceStatus(name, competitors)
  if (status === 'supported') {
    return (
      <span className="ca-compare-price">
        {value}
        <span className="ca-price-label ca-price-label--supported">Source-supported</span>
      </span>
    )
  }
  if (status === 'partial') {
    return (
      <span className="ca-compare-price">
        {value}
        <span className="ca-price-label ca-price-label--partial">Partially supported</span>
      </span>
    )
  }
  return <span className="ca-price-label ca-price-label--unverified">Unverified</span>
}

export default function CompetitorAnalysisSection({
  competitorAnalysis,
  status,
  errorMessage,
  isLoading,
  isStale,
  onRerun,
  rerunDisabled,
}) {
  if (isLoading) {
    return (
      <section className="mo-container" id="ca-overview">
        <div className="card mo-state-card">
          <div className="loading-spinner" />
          <h3>Analysing competitors…</h3>
          <p>Searching current competitor sources and updating the comparison.</p>
        </div>
      </section>
    )
  }

  if (status === 'error' || (!competitorAnalysis && errorMessage)) {
    return (
      <section className="mo-container" id="ca-overview">
        <div className="card mo-state-card mo-state-card--error">
          <AlertCircle size={32} color="var(--color-error)" />
          <h3>Competitor Analysis Unavailable</h3>
          <p>{errorMessage || 'Competitor analysis failed.'}</p>
          <RerunButton
            onRerun={onRerun}
            disabled={rerunDisabled}
            label="Rerun competitor analysis"
          />
        </div>
      </section>
    )
  }

  if (!competitorAnalysis) {
    return (
      <section className="mo-container" id="ca-overview">
        <div className="card mo-state-card">
          <Swords size={32} color="var(--color-teal)" />
          <h3>Competitor Analysis</h3>
          <p>No competitor analysis is available for this idea yet.</p>
          <RerunButton
            onRerun={onRerun}
            disabled={rerunDisabled}
            label="Run competitor analysis"
          />
        </div>
      </section>
    )
  }

  const effectiveStatus = competitorAnalysis.status || status
  const competitors = asList(competitorAnalysis.competitors)
  const rows = asList(competitorAnalysis.comparison_rows)
  const gaps = asList(competitorAnalysis.competitive_gaps)
  const threats = asList(competitorAnalysis.threats)
  const recommendations = asList(competitorAnalysis.recommendations)
  const sources = asList(competitorAnalysis.sources)
  const limitations = asList(competitorAnalysis.limitations)
  const names = comparisonNames(rows)

  return (
    <div className="mo-container" id="ca-overview">
      {isStale && (
        <div className="mo-banner mo-banner--warn">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Competitor analysis may reflect an earlier Market Opportunity result.</strong>
            <p style={{ margin: '6px 0 0' }}>
              Rerun competitor analysis to use the latest market context.
            </p>
          </div>
        </div>
      )}

      {(effectiveStatus === 'insufficient_data' || effectiveStatus === 'partial' || limitations.length > 0) && (
        <div className={`mo-banner ${effectiveStatus === 'insufficient_data' ? 'mo-banner--warn' : 'mo-banner--info'}`}>
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>
              {effectiveStatus === 'insufficient_data'
                ? 'Insufficient competitor evidence'
                : effectiveStatus === 'partial'
                ? 'Partial competitor coverage'
                : 'Competitor research notes'}
            </strong>
            {limitations.length > 0 && (
              <ul className="mo-banner__list">
                {limitations.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      <section className="mo-section" id="ca-landscape">
        <div className="mo-section-header" style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
          <div>
            <div className="mo-section-eyebrow">
              <Swords size={14} />
              Competitor Analysis
            </div>
            <h2>Competitor Landscape</h2>
          </div>
          <RerunButton
            onRerun={onRerun}
            disabled={rerunDisabled}
            label="Rerun competitor analysis"
          />
        </div>

        {competitors.length === 0 ? (
          <div className="data-unavailable-notice">
            No grounded competitors were returned for this run.
          </div>
        ) : (
          <div className="results-two-col">
            {competitors.map((competitor, index) => (
              <article key={`${competitor.name || 'competitor'}-${index}`} className="card mo-segment-card">
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <span className="badge badge--navy">{categoryLabel(competitor.category)}</span>
                </div>
                <h3 style={{ marginTop: 10, marginBottom: 8 }}>{competitor.name || 'Unnamed competitor'}</h3>
                <p>{competitor.description || 'No description was returned.'}</p>
                {competitor.website && (
                  <SourceLink url={competitor.website} label="Visit website" />
                )}
                {competitor.target_customers && (
                  <p><strong>Target customers: </strong>{competitor.target_customers}</p>
                )}
                {asList(competitor.key_features).length > 0 && (
                  <div>
                    <strong>Key features</strong>
                    <ul>
                      {competitor.key_features.map((feature, featureIndex) => (
                        <li key={featureIndex}>{feature}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <PricingEvidence pricing={competitor.pricing} />
                {asList(competitor.strengths).length > 0 && (
                  <p><strong>Strengths: </strong>{competitor.strengths.join('; ')}</p>
                )}
                {asList(competitor.weaknesses).length > 0 && (
                  <p><strong>Weaknesses: </strong>{competitor.weaknesses.join('; ')}</p>
                )}
                {competitor.differentiation_vs_idea && (
                  <p><strong>Differentiation: </strong>{competitor.differentiation_vs_idea}</p>
                )}
                {asList(competitor.evidence_sources).length > 0 && (
                  <div className="mo-source-pills">
                    {competitor.evidence_sources.map((source, sourceIndex) => (
                      <a
                        key={`${source.url}-${sourceIndex}`}
                        href={source.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mo-source-pill"
                      >
                        {source.title || `Evidence ${sourceIndex + 1}`}
                        <ExternalLink size={11} />
                      </a>
                    ))}
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="mo-section" id="ca-comparison">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Scale size={14} />
            Comparison
          </div>
          <h2>Competitor Comparison</h2>
        </div>
        {rows.length === 0 ? (
          <div className="data-unavailable-notice">
            No grounded comparison is available.
          </div>
        ) : (
          <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
            <table className="mo-table">
              <thead>
                <tr>
                  <th>Dimension</th>
                  {names.map(name => (
                    <th key={name}>{name}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, rowIndex) => (
                  <tr key={`${row.dimension || 'row'}-${rowIndex}`}>
                    <td><strong>{row.dimension || 'Comparison'}</strong></td>
                    {names.map(name => {
                      const cell = asList(row.cells).find(item => item?.competitor_name === name)
                      return (
                        <td key={name}>
                          <ComparisonPriceCell
                            row={row}
                            name={name}
                            cell={cell}
                            competitors={competitors}
                          />
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="mo-section" id="ca-gaps">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <ShieldAlert size={14} />
            Gaps and threats
          </div>
          <h2>Competitive Gaps</h2>
        </div>
        <div className="mo-two-col">
          <div className="card">
            <h3>Gaps</h3>
            {gaps.length === 0 ? (
              <p>No competitive gaps were returned.</p>
            ) : (
              <ul>{gaps.map((gap, index) => <li key={index}>{gap}</li>)}</ul>
            )}
          </div>
          <div className="card">
            <h3>Threats</h3>
            {threats.length === 0 ? (
              <p>No threats were returned.</p>
            ) : (
              <ul>{threats.map((threat, index) => <li key={index}>{threat}</li>)}</ul>
            )}
          </div>
        </div>
        <div className="mo-section" id="ca-recommendations" style={{ marginTop: 16 }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Target size={18} color="var(--color-teal)" />
            Competitor recommendations
          </h3>
          {recommendations.length === 0 ? (
            <div className="data-unavailable-notice">No competitor recommendations were returned.</div>
          ) : (
            <div className="mo-stack">
              {recommendations.map((item, index) => (
                <div key={`${item.title || 'recommendation'}-${index}`} className="next-step-item">
                  <div className="next-step-item__num">{index + 1}</div>
                  <div>
                    <h4 style={{ marginTop: 0 }}>{item.title || 'Recommendation'}</h4>
                    <p style={{ marginBottom: 6 }}>{item.action}</p>
                    {item.priority && <span className="badge badge--amber">{item.priority} priority</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="mo-section" id="ca-sources">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Scale size={14} />
            Sources
          </div>
          <h2>Competitor Sources ({sources.length})</h2>
        </div>
        {sources.length === 0 ? (
          <div className="data-unavailable-notice">No competitor sources were preserved for this run.</div>
        ) : (
          <div className="results-two-col">
            {sources.map((source, index) => (
              <article key={`${source.url || 'source'}-${index}`} className="search-result-card">
                <div className="search-result-card__title">{source.title || 'Untitled source'}</div>
                <p className="search-result-card__desc">
                  {source.content ? source.content.slice(0, 260) : 'No source excerpt was returned.'}
                </p>
                <div className="search-result-card__footer">
                  <SourceLink url={source.url} label="Visit source" />
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

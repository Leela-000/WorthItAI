import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  DollarSign,
  ExternalLink,
  Layers,
  Lightbulb,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
} from 'lucide-react'

function getDomain(url) {
  if (!url) return null
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return null
  }
}

function pricingStatusLabel(status) {
  if (status === 'verified') return { label: 'Verified by source', bg: 'var(--color-success-bg)', color: 'var(--color-success)' }
  if (status === 'unverified') return { label: 'Unverified', bg: 'var(--color-amber-light)', color: 'var(--color-amber)' }
  return { label: 'Not available', bg: 'var(--color-surface-alt)', color: 'var(--color-muted)' }
}

function competitorTypeBadge(type) {
  if (type === 'Direct') return 'badge badge--teal'
  if (type === 'Adjacent') return 'badge badge--amber'
  return 'badge badge--navy'
}

function SourceLinks({ urls = [], sourceLookup = {} }) {
  const validUrls = (urls || []).filter(Boolean)
  if (validUrls.length === 0) return null

  return (
    <div className="mo-source-pills">
      {validUrls.map((url, idx) => {
        const meta = sourceLookup[url.replace(/\/+$/, '')] || {}
        const label = meta.title || getDomain(url) || `Source ${idx + 1}`
        return (
          <a
            key={`${url}-${idx}`}
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="mo-source-pill"
            title={meta.title || url}
          >
            {label.length > 36 ? `${label.slice(0, 36)}…` : label}
            <ExternalLink size={11} />
          </a>
        )
      })}
    </div>
  )
}

export default function CompetitorAnalysisSection({
  analysis,
  status,
  error,
  loading,
  onRerun,
}) {
  if (loading) {
    return (
      <div className="card mo-state-card">
        <div className="loading-spinner" />
        <h3>Analysing Competitors & Market Gaps…</h3>
        <p>
          Searching for direct, indirect, and adjacent competitors, pricing evidence, and differentiation opportunities.
        </p>
      </div>
    )
  }

  if (status === 'error' && !analysis) {
    return (
      <div className="card mo-state-card mo-state-card--error">
        <AlertCircle size={32} color="var(--color-error)" />
        <h3>Competitor Analysis Unavailable</h3>
        <p>
          {error || 'Competitor discovery failed. No fabricated competitor profiles or pricing have been generated.'}
        </p>
        {onRerun && (
          <button type="button" className="btn btn--primary" onClick={onRerun}>
            <RefreshCw size={15} />
            Retry Competitor Analysis
          </button>
        )}
      </div>
    )
  }

  const competitors = analysis?.competitors || []
  const comparison = analysis?.comparison || []
  const marketGaps = analysis?.market_gaps || []
  const opportunities = analysis?.differentiation_opportunities || []
  const limitations = analysis?.limitations || []
  const sources = analysis?.sources || []

  const sourceLookup = {}
  sources.forEach((src) => {
    if (src?.url) {
      sourceLookup[src.url.replace(/\/+$/, '')] = src
    }
  })

  const effectiveStatus = status || analysis?.status

  const comparisonRows =
    comparison.length > 0
      ? comparison
      : competitors.map((comp) => ({
          competitor: comp.company,
          competitor_type: comp.competitor_type,
          products: comp.products,
          features: comp.features,
          target_customers: comp.target_customers,
          positioning: comp.description,
          comparison_with_idea: 'Detailed comparison requires further product evaluation.',
        }))

  return (
    <div className="mo-container">
      {/* Header & Rerun Control */}
      <div className="card">
        <div className="comp-section-header" style={{ marginBottom: error ? 14 : 0 }}>
          <div>
            <div className="mo-section-eyebrow">
              <Target size={14} />
              Competitor Discovery & Comparison
            </div>
            <h2 style={{ marginBottom: 6 }}>Competitive Landscape</h2>
            <p style={{ margin: 0, fontSize: '0.92rem' }}>
              Evidence-based competitor profiles, pricing verification, market gaps, and differentiation opportunities.
            </p>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            {effectiveStatus && (
              <span
                className="mo-status-chip"
                style={
                  effectiveStatus === 'completed'
                    ? { background: 'var(--color-success-bg)', color: 'var(--color-success)' }
                    : effectiveStatus === 'error'
                    ? { background: 'var(--color-error-bg)', color: 'var(--color-error)' }
                    : { background: 'var(--color-amber-light)', color: 'var(--color-amber)' }
                }
              >
                {effectiveStatus === 'completed'
                  ? 'Completed'
                  : effectiveStatus === 'error'
                  ? 'Error'
                  : 'Partial / Needs Validation'}
              </span>
            )}

            {onRerun && (
              <button
                type="button"
                onClick={onRerun}
                disabled={loading}
                className="btn btn--outline btn--sm"
              >
                <RefreshCw size={14} />
                Run Again
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="submit-error-box" style={{ marginTop: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <AlertCircle size={16} color="var(--color-error)" />
              <span style={{ fontSize: '0.875rem', color: 'var(--color-error)', fontWeight: 600 }}>
                {error}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* A. Competitor Overview */}
      <section className="mo-section" id="comp-overview">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Target size={14} />
            A. Competitor Overview
          </div>
          <h3>Identified Competitors ({competitors.length})</h3>
        </div>

        {competitors.length === 0 ? (
          <div className="data-unavailable-notice">
            No competitors passed source verification for this run. Try re-running competitor analysis or refining the startup details.
          </div>
        ) : (
          <div className="results-two-col">
            {competitors.map((comp, index) => {
              const pStatus = pricingStatusLabel(comp.pricing?.verification_status)
              const hasSources = (comp.source_urls || []).length > 0

              return (
                <div key={`${comp.company || 'comp'}-${index}`} className="card comp-card">
                  <div className="comp-card__top">
                    <div>
                      <h4 style={{ marginBottom: 4 }}>{comp.company || 'Unnamed Competitor'}</h4>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <span className={competitorTypeBadge(comp.competitor_type)}>
                          {comp.competitor_type || 'Indirect'}
                        </span>
                        <span
                          className="mo-status-chip"
                          style={
                            hasSources
                              ? { background: 'var(--color-teal-pale)', color: 'var(--color-teal)' }
                              : { background: 'var(--color-amber-light)', color: 'var(--color-amber)' }
                          }
                        >
                          {hasSources ? 'Source-backed' : 'Unverified'}
                        </span>
                      </div>
                    </div>
                  </div>

                  <p style={{ margin: 0, fontSize: '0.9rem' }}>
                    {comp.description || 'No description established by available sources.'}
                  </p>

                  {comp.target_customers && (
                    <div className="comp-list-block">
                      <strong>Target Customers:</strong> {comp.target_customers}
                    </div>
                  )}

                  {comp.products?.length > 0 && (
                    <div className="comp-list-block">
                      <strong>Products:</strong> {comp.products.join(', ')}
                    </div>
                  )}

                  {comp.features?.length > 0 && (
                    <div className="comp-list-block">
                      <strong>Documented Features:</strong>
                      <div className="comp-tags" style={{ marginTop: 6 }}>
                        {comp.features.map((feat, i) => (
                          <span key={i} className="tag" style={{ fontSize: '0.76rem' }}>
                            {feat}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="mo-two-col" style={{ gap: 12 }}>
                    <div className="comp-list-block">
                      <strong>Strengths:</strong>
                      {comp.strengths?.length > 0 ? (
                        <ul>
                          {comp.strengths.map((item, i) => (
                            <li key={i}>{item}</li>
                          ))}
                        </ul>
                      ) : (
                        <p style={{ margin: '4px 0 0', fontSize: '0.82rem', color: 'var(--color-muted)' }}>
                          Not established in retrieved sources.
                        </p>
                      )}
                    </div>

                    <div className="comp-list-block">
                      <strong>Weaknesses:</strong>
                      {comp.weaknesses?.length > 0 ? (
                        <ul>
                          {comp.weaknesses.map((item, i) => (
                            <li key={i}>{item}</li>
                          ))}
                        </ul>
                      ) : (
                        <p style={{ margin: '4px 0 0', fontSize: '0.82rem', color: 'var(--color-muted)' }}>
                          Not established in retrieved sources.
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="comp-pricing-box">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                      <strong>Pricing</strong>
                      <span className="mo-status-chip" style={{ background: pStatus.bg, color: pStatus.color }}>
                        {pStatus.label}
                      </span>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.83rem' }}>
                      {comp.pricing?.starting_price !== null && comp.pricing?.starting_price !== undefined
                        ? `${comp.pricing.currency || ''} ${comp.pricing.starting_price} (${comp.pricing.pricing_model || 'Plan'}) — `
                        : ''}
                      {comp.pricing?.pricing_details || 'Pricing not available in retrieved sources.'}
                    </p>
                    {comp.pricing?.pricing_source_url && (
                      <a
                        href={comp.pricing.pricing_source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mo-source-link"
                        style={{ marginTop: 6 }}
                      >
                        Pricing Source <ExternalLink size={11} />
                      </a>
                    )}
                  </div>

                  {hasSources && (
                    <div>
                      <strong style={{ fontSize: '0.78rem', color: 'var(--color-muted)', display: 'block', marginBottom: 6 }}>
                        Supporting Sources
                      </strong>
                      <SourceLinks urls={comp.source_urls} sourceLookup={sourceLookup} />
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </section>

      {/* B. Competitor Comparison Table */}
      {comparisonRows.length > 0 && (
        <section className="mo-section" id="comp-comparison">
          <div className="mo-section-header">
            <div className="mo-section-eyebrow">
              <Layers size={14} />
              B. Competitor Comparison
            </div>
            <h3>Side-by-Side Feature & Positioning Matrix</h3>
            <p style={{ margin: '4px 0 0', fontSize: '0.85rem', color: 'var(--color-muted)' }}>
              Distinguishes documented competitor capabilities from your startup&apos;s proposed solution. Undocumented features are not assumed absent.
            </p>
          </div>

          <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
            <table className="mo-table">
              <thead>
                <tr>
                  <th>Competitor</th>
                  <th>Type</th>
                  <th>Products</th>
                  <th>Documented Features</th>
                  <th>Target Customers</th>
                  <th>Positioning</th>
                  <th>Comparison with Your Idea</th>
                </tr>
              </thead>
              <tbody>
                {comparisonRows.map((row, idx) => {
                  const matchedComp = competitors.find(
                    (c) => c.company?.toLowerCase() === row.competitor?.toLowerCase()
                  )
                  const compType = row.competitor_type || matchedComp?.competitor_type || 'Indirect'
                  const products = row.products?.length ? row.products : matchedComp?.products || []

                  return (
                    <tr key={`${row.competitor || 'row'}-${idx}`}>
                      <td><strong>{row.competitor || 'Unknown'}</strong></td>
                      <td>
                        <span className={competitorTypeBadge(compType)}>{compType}</span>
                      </td>
                      <td>{products.length > 0 ? products.join(', ') : 'Not specified'}</td>
                      <td>
                        {row.features?.length > 0
                          ? row.features.join(', ')
                          : 'Not established in available sources'}
                      </td>
                      <td>{row.target_customers || 'Not established'}</td>
                      <td>{row.positioning || 'Not established'}</td>
                      <td>{row.comparison_with_idea || 'Further testing required.'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* C. Competitor Pricing Breakdown */}
      {competitors.length > 0 && (
        <section className="mo-section" id="comp-pricing">
          <div className="mo-section-header">
            <div className="mo-section-eyebrow">
              <DollarSign size={14} />
              C. Competitor Pricing
            </div>
            <h3>Pricing & Verification Summary</h3>
          </div>

          <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
            <table className="mo-table">
              <thead>
                <tr>
                  <th>Competitor</th>
                  <th>Starting Price</th>
                  <th>Currency</th>
                  <th>Pricing Model</th>
                  <th>Pricing Details</th>
                  <th>Verification Status</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {competitors.map((comp, idx) => {
                  const p = comp.pricing || {}
                  const pStatus = pricingStatusLabel(p.verification_status)
                  return (
                    <tr key={`${comp.company}-price-${idx}`}>
                      <td><strong>{comp.company}</strong></td>
                      <td>
                        {p.starting_price !== null && p.starting_price !== undefined
                          ? p.starting_price
                          : 'Not available'}
                      </td>
                      <td>{p.currency || '—'}</td>
                      <td>{p.pricing_model || 'Unknown'}</td>
                      <td>{p.pricing_details || 'No pricing source available.'}</td>
                      <td>
                        <span className="mo-status-chip" style={{ background: pStatus.bg, color: pStatus.color }}>
                          {pStatus.label}
                        </span>
                      </td>
                      <td>
                        {p.pricing_source_url ? (
                          <a
                            href={p.pricing_source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mo-source-link"
                          >
                            Source <ExternalLink size={11} />
                          </a>
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* D. Market Gaps */}
      <section className="mo-section" id="comp-gaps">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <AlertTriangle size={14} />
            D. Market Gaps
          </div>
          <h3>Evidence-Supported Market Gaps</h3>
        </div>

        {marketGaps.length === 0 ? (
          <div className="data-unavailable-notice">
            No sufficiently supported market gaps were identified from the retrieved competitor sources.
          </div>
        ) : (
          <div className="mo-stack">
            {marketGaps.map((gap, index) => (
              <div key={index} className="insight-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
                  <h4 style={{ margin: 0 }}>{gap.gap}</h4>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {gap.confidence && (
                      <span className="badge badge--amber">{gap.confidence} confidence</span>
                    )}
                    <span className="badge badge--sample">Hypothesis · Requires Validation</span>
                  </div>
                </div>
                <p style={{ margin: '0 0 8px', fontSize: '0.9rem' }}>
                  <strong>Supporting Evidence:</strong> {gap.evidence || 'No direct evidence summary provided.'}
                </p>
                <p style={{ margin: '0 0 10px', fontSize: '0.85rem', color: 'var(--color-muted)' }}>
                  <strong>Affected Customers:</strong> {gap.affected_customers || 'Not specified'}
                </p>
                <SourceLinks urls={gap.source_urls} sourceLookup={sourceLookup} />
              </div>
            ))}
          </div>
        )}
      </section>

      {/* E. Differentiation Opportunities */}
      <section className="mo-section" id="comp-opportunities">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Sparkles size={14} />
            E. Differentiation Opportunities
          </div>
          <h3>How Your Idea Can Differentiate</h3>
        </div>

        {opportunities.length === 0 ? (
          <div className="data-unavailable-notice">
            No specific differentiation opportunities passed validation against the retrieved competitor evidence.
          </div>
        ) : (
          <div className="results-two-col">
            {opportunities.map((item, index) => (
              <div key={index} className="card comp-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8, flexWrap: 'wrap' }}>
                  <h4 style={{ margin: 0 }}>{item.opportunity}</h4>
                  {item.future_extension && (
                    <span className="badge badge--amber">Proposed Future Extension</span>
                  )}
                </div>
                <p style={{ margin: 0, fontSize: '0.9rem' }}>{item.explanation}</p>
                {item.target_customers && (
                  <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--color-text-light)' }}>
                    <strong>Target Customers:</strong> {item.target_customers}
                  </p>
                )}
                {item.rationale && (
                  <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--color-text-light)' }}>
                    <strong>Connection to Your Idea:</strong> {item.rationale}
                  </p>
                )}
                {item.supporting_gap && (
                  <div className="mo-note-box" style={{ marginBottom: 0, marginTop: 'auto' }}>
                    <strong>Related Market Gap:</strong> {item.supporting_gap}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* F. Competitor Research Sources */}
      <section className="mo-section" id="comp-sources">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <BookOpen size={14} />
            F. Competitor Research Sources
          </div>
          <h3>Competitor Evidence Sources ({sources.length})</h3>
        </div>

        {sources.length === 0 ? (
          <div className="data-unavailable-notice">
            No competitor research sources were returned for this run.
          </div>
        ) : (
          <div className="results-two-col">
            {sources.map((src, idx) => (
              <div key={`${src.url}-${idx}`} className="search-result-card">
                <div className="search-result-card__header">
                  <span className="tag">{src.source || getDomain(src.url) || 'Web Source'}</span>
                  {src.published_date && (
                    <span style={{ fontSize: '0.75rem', color: 'var(--color-muted)' }}>
                      {src.published_date}
                    </span>
                  )}
                </div>
                <div className="search-result-card__title">{src.title || 'Research Source'}</div>
                {src.content && (
                  <p className="search-result-card__desc">
                    {src.content.slice(0, 220)}
                    {src.content.length > 220 ? '…' : ''}
                  </p>
                )}
                <div className="search-result-card__footer">
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn btn--outline btn--sm"
                  >
                    Visit Original Source
                    <ExternalLink size={13} />
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* G. Limitations */}
      {limitations.length > 0 && (
        <div className="mo-banner mo-banner--info" id="comp-limitations">
          <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Competitor Research Limitations & Verification Notes</strong>
            <ul className="mo-banner__list">
              {limitations.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  )
}

import {
  AlertCircle,
  AlertTriangle,
  Award,
  BarChart3,
  BookOpen,
  CheckCircle,
  Compass,
  ExternalLink,
  Globe,
  Layers,
  Lightbulb,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
  TrendingUp,
  Users,
} from 'lucide-react'

function credibilityLabel(tier) {
  const map = {
    government_official: 'Government / Official',
    research_org: 'Research Org',
    academic: 'Academic',
    industry_association: 'Industry Assoc.',
    business_publication: 'Business Press',
    web_source: 'Web Source',
  }
  return map[tier] || 'Web Source'
}

function trendCategoryLabel(cat) {
  const map = {
    industry_trend: 'Industry Trend',
    growth_indicator: 'Growth Indicator',
    technology_change: 'Technology Shift',
    consumer_behaviour: 'Consumer Behaviour',
    new_entrant_opportunity: 'New Entrant Opportunity',
  }
  return map[cat] || 'Market Trend'
}

function impactBadgeStyle(impact) {
  if (impact === 'positive') {
    return { background: 'var(--color-success-bg)', color: 'var(--color-success)' }
  }
  if (impact === 'negative') {
    return { background: 'var(--color-error-bg)', color: 'var(--color-error)' }
  }
  if (impact === 'mixed') {
    return { background: 'var(--color-amber-light)', color: 'var(--color-amber)' }
  }
  return { background: 'var(--color-surface-alt)', color: 'var(--color-muted)' }
}

function levelBadgeClass(level) {
  if (level === 'High') return 'badge badge--teal'
  if (level === 'Low') return 'badge badge--sample'
  return 'badge badge--amber'
}

/**
 * Normalize TAM/SAM/SOM values into USD millions ONLY when units and currency
 * explicitly match and can be compared faithfully without fabrication.
 */
function toComparableNumber(metric) {
  if (!metric || metric.value === null || metric.value === undefined) return null
  const num = Number(metric.value)
  if (!Number.isFinite(num) || num <= 0) return null

  const unit = (metric.unit || '').toLowerCase()
  if (unit.includes('trillion')) return num * 1_000_000
  if (unit.includes('billion')) return num * 1_000
  if (unit.includes('million')) return num
  if (unit.includes('thousand')) return num / 1_000
  return num
}

function SourceLinksList({ sources, urlsOnly = false }) {
  if (!sources || sources.length === 0) return null

  if (urlsOnly) {
    return (
      <div className="mo-source-pills">
        {sources.map((url, idx) => (
          <a
            key={`${url}-${idx}`}
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="mo-source-pill"
          >
            Source {idx + 1}
            <ExternalLink size={11} />
          </a>
        ))}
      </div>
    )
  }

  return (
    <div className="mo-source-pills">
      {sources.map((ref, idx) => (
        <a
          key={`${ref.url}-${idx}`}
          href={ref.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mo-source-pill"
          title={ref.title || ref.url}
        >
          {ref.title ? ref.title.slice(0, 40) + (ref.title.length > 40 ? '…' : '') : `Source ${idx + 1}`}
          <ExternalLink size={11} />
        </a>
      ))}
    </div>
  )
}

function MarketSizeCard({ label, fullLabel, metric }) {
  const hasValue = metric && (metric.display_value || (metric.value !== null && metric.value !== undefined))

  return (
    <div className={`mo-metric-card ${hasValue ? '' : 'mo-metric-card--empty'}`}>
      <div className="mo-metric-card__header">
        <span className="badge badge--teal">{label}</span>
        {metric?.evidence_status && (
          <span
            className="mo-status-chip"
            style={
              metric.evidence_status === 'supported'
                ? { background: 'var(--color-success-bg)', color: 'var(--color-success)' }
                : { background: 'var(--color-amber-light)', color: 'var(--color-amber)' }
            }
          >
            {metric.evidence_status === 'supported' ? 'Evidence-backed' : 'Partial evidence'}
          </span>
        )}
      </div>

      <div className="mo-metric-card__title">{fullLabel}</div>

      {hasValue ? (
        <>
          <div className="mo-metric-card__value">
            {metric.display_value || `${metric.currency || ''} ${metric.value} ${metric.unit || ''}`.trim()}
          </div>
          <div className="mo-metric-card__meta">
            {[metric.currency, metric.geographic_scope, metric.year].filter(Boolean).join(' · ')}
          </div>
          {metric.assumptions && (
            <p className="mo-metric-card__assumptions">
              <strong>Basis / Assumptions:</strong> {metric.assumptions}
            </p>
          )}
          {metric.source_url && (
            <a
              href={metric.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mo-source-link"
            >
              {metric.source_title || 'View supporting source'}
              {metric.source_date ? ` (${metric.source_date})` : ''}
              <ExternalLink size={12} />
            </a>
          )}
        </>
      ) : (
        <div className="mo-metric-card__insufficient">
          Insufficient reliable evidence to quantify {label}.
        </div>
      )}
    </div>
  )
}

function MarketSizeChart({ marketSize }) {
  const rawMetrics = [
    { key: 'TAM', label: 'Total Addressable Market', data: marketSize?.tam },
    { key: 'SAM', label: 'Serviceable Available Market', data: marketSize?.sam },
    { key: 'SOM', label: 'Serviceable Obtainable Market', data: marketSize?.som },
  ]

  const numericMetrics = rawMetrics
    .map(m => ({ ...m, comparable: toComparableNumber(m.data) }))
    .filter(m => m.comparable !== null)

  // Only render a chart when at least 2 real numeric estimates with matching currency exist
  if (numericMetrics.length < 2) return null

  const currencies = new Set(
    numericMetrics.map(m => (m.data?.currency || marketSize?.currency || '').toUpperCase()).filter(Boolean)
  )
  if (currencies.size > 1) return null

  const maxVal = Math.max(...numericMetrics.map(m => m.comparable))
  if (!Number.isFinite(maxVal) || maxVal <= 0) return null

  return (
    <div className="card mo-chart-card">
      <div className="mo-section-subhead">
        <BarChart3 size={16} color="var(--color-teal)" />
        <span>Evidence-Backed Market Size Comparison</span>
      </div>
      <div className="mo-bars">
        {numericMetrics.map(item => {
          const widthPct = Math.max(8, Math.round((item.comparable / maxVal) * 100))
          return (
            <div key={item.key} className="mo-bar-row">
              <div className="mo-bar-row__label">
                <strong>{item.key}</strong>
                <span>{item.data.display_value || item.data.value}</span>
              </div>
              <div className="mo-bar-track">
                <div
                  className="mo-bar-fill"
                  style={{ width: `${widthPct}%` }}
                />
              </div>
            </div>
          )
        })}
      </div>
      <p className="mo-chart-note">
        Chart plotted strictly from retrieved evidence values (no synthetic estimates).
      </p>
    </div>
  )
}

export default function MarketOpportunitySection({
  marketOpportunity,
  status,
  errorMessage,
  isLoading,
  onRetry,
}) {
  if (isLoading) {
    return (
      <section className="mo-container" id="market-opportunity">
        <div className="card mo-state-card">
          <div className="loading-spinner" />
          <h3>Analysing Market Opportunity & Customer Segments…</h3>
          <p>
            Gathering live external research via Tavily and synthesising evidence-backed market sizing and customer segments with Groq.
          </p>
        </div>
      </section>
    )
  }

  if (status === 'error' || (!marketOpportunity && errorMessage)) {
    return (
      <section className="mo-container" id="market-opportunity">
        <div className="card mo-state-card mo-state-card--error">
          <AlertCircle size={32} color="var(--color-error)" />
          <h3>Market Opportunity Analysis Unavailable</h3>
          <p>
            {errorMessage || 'External market research or AI analysis failed. We do not display fabricated market estimates when live services fail.'}
          </p>
          {onRetry && (
            <button type="button" className="btn btn--primary" onClick={onRetry}>
              <RefreshCw size={15} />
              Retry Market Opportunity Analysis
            </button>
          )}
        </div>
      </section>
    )
  }

  if (!marketOpportunity) {
    return (
      <section className="mo-container" id="market-opportunity">
        <div className="card mo-state-card">
          <Compass size={32} color="var(--color-teal)" />
          <h3>Market Opportunity & Customer Segmentation</h3>
          <p>
            No market opportunity analysis is available for this idea yet.
          </p>
          {onRetry && (
            <button type="button" className="btn btn--primary" onClick={onRetry}>
              <Sparkles size={15} />
              Run Market Opportunity Analysis
            </button>
          )}
        </div>
      </section>
    )
  }

  const overview = marketOpportunity.market_overview || {}
  const demand = marketOpportunity.market_demand || {}
  const marketSize = marketOpportunity.market_size || {}
  const trends = marketOpportunity.market_trends || []
  const segments = marketOpportunity.customer_segments || []
  const recommended = marketOpportunity.recommended_target_segment
  const opportunities = marketOpportunity.market_opportunities || []
  const barriers = marketOpportunity.market_barriers || []
  const entryAssessment = marketOpportunity.market_entry_assessment || {}
  const recommendations = marketOpportunity.recommendations || []
  const sources = marketOpportunity.sources || []
  const limitations = marketOpportunity.limitations || []

  const effectiveStatus = marketOpportunity.status || status
  const hasAnyNumericSize =
    (marketSize.tam && (marketSize.tam.value !== null || marketSize.tam.display_value)) ||
    (marketSize.sam && (marketSize.sam.value !== null || marketSize.sam.display_value)) ||
    (marketSize.som && (marketSize.som.value !== null || marketSize.som.display_value))

  return (
    <div className="mo-container" id="market-opportunity">
      {/* Status / Insufficient Evidence Notice */}
      {(effectiveStatus === 'insufficient_data' || effectiveStatus === 'partial' || limitations.length > 0) && (
        <div
          className={`mo-banner ${
            effectiveStatus === 'insufficient_data' ? 'mo-banner--warn' : 'mo-banner--info'
          }`}
        >
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>
              {effectiveStatus === 'insufficient_data'
                ? 'Insufficient External Evidence Retrieved'
                : effectiveStatus === 'partial'
                ? 'Partial Research Coverage'
                : 'Research Notes & Limitations'}
            </strong>
            {limitations.length > 0 && (
              <ul className="mo-banner__list">
                {limitations.map((lim, idx) => (
                  <li key={idx}>{lim}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {/* 1. Market Overview */}
      <section className="mo-section" id="mo-overview">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Globe size={14} />
            1. Market Overview
          </div>
          <h2>Industry & Market Landscape</h2>
        </div>

        <div className="card">
          <div className="mo-overview-badges">
            <span className="badge badge--teal">{overview.industry || 'Industry N/A'}</span>
            <span className="badge badge--navy">{overview.market_category || 'Category N/A'}</span>
            <span className="badge badge--amber">{overview.geographic_scope || 'Scope N/A'}</span>
          </div>

          <div className="mo-two-col" style={{ marginTop: 18 }}>
            <div>
              <h4 style={{ marginBottom: 8 }}>Current Market Conditions</h4>
              <p>{overview.current_market_conditions || 'No verified market condition summary available.'}</p>
            </div>
            <div>
              <h4 style={{ marginBottom: 8 }}>Key Trends Summary</h4>
              <p>{overview.relevant_trends_summary || 'No verified trends summary available.'}</p>
            </div>
          </div>

          {overview.supporting_sources?.length > 0 && (
            <div style={{ marginTop: 14 }}>
              <SourceLinksList sources={overview.supporting_sources} urlsOnly />
            </div>
          )}
        </div>
      </section>

      {/* 2. Market Demand Analysis */}
      <section className="mo-section" id="mo-demand">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <ActivityIcon />
            2. Market Demand
          </div>
          <h2>Demand Evidence & Customer Pain Points</h2>
        </div>

        <div className="card">
          {demand.demand_summary && (
            <p style={{ marginBottom: 20, fontWeight: 500, color: 'var(--color-navy)' }}>
              {demand.demand_summary}
            </p>
          )}

          {demand.evidence_of_demand?.length > 0 ? (
            <div style={{ marginBottom: 22 }}>
              <h4 style={{ marginBottom: 10 }}>Evidence of Demand</h4>
              <div className="mo-evidence-list">
                {demand.evidence_of_demand.map((ev, idx) => (
                  <div key={idx} className="insight-card">
                    <p style={{ margin: 0, fontSize: '0.9375rem' }}>{ev.claim}</p>
                    {ev.source_url && (
                      <a
                        href={ev.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mo-source-link"
                        style={{ marginTop: 8 }}
                      >
                        {ev.source_title || 'Supporting Source'}
                        <ExternalLink size={12} />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="data-unavailable-notice" style={{ marginBottom: 20 }}>
              Insufficient direct demand evidence was found in retrieved external sources.
            </div>
          )}

          <div className="mo-two-col">
            <BulletCard title="Existing Customer Problems" items={demand.existing_customer_problems} emptyText="None verified in sources." />
            <BulletCard title="Demand Drivers" items={demand.demand_drivers} emptyText="None verified in sources." />
            <BulletCard title="Adoption Barriers" items={demand.adoption_barriers} emptyText="None identified in sources." />
            <BulletCard title="Emerging Opportunities" items={demand.emerging_opportunities} emptyText="None identified in sources." />
          </div>
        </div>
      </section>

      {/* 3. TAM / SAM / SOM Market Potential */}
      <section className="mo-section" id="mo-size">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <BarChart3 size={14} />
            3. Market Potential
          </div>
          <h2>TAM, SAM & SOM Assessment</h2>
        </div>

        {!hasAnyNumericSize || marketSize.evidence_status === 'insufficient_data' ? (
          <div className="data-unavailable-notice">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
              <AlertTriangle size={18} color="var(--color-amber)" />
              <strong style={{ color: 'var(--color-navy)' }}>
                Insufficient Reliable Data for Numerical Market Sizing
              </strong>
            </div>
            <p style={{ margin: 0 }}>
              {marketSize.explanation ||
                'Retrieved sources did not provide verified numerical TAM, SAM, or SOM estimates. No figures or charts have been fabricated.'}
            </p>
          </div>
        ) : (
          <>
            <div className="mo-three-col">
              <MarketSizeCard label="TAM" fullLabel="Total Addressable Market" metric={marketSize.tam} />
              <MarketSizeCard label="SAM" fullLabel="Serviceable Available Market" metric={marketSize.sam} />
              <MarketSizeCard label="SOM" fullLabel="Serviceable Obtainable Market" metric={marketSize.som} />
            </div>

            {(marketSize.methodology || marketSize.explanation) && (
              <div className="card" style={{ marginTop: 16, padding: '18px 22px' }}>
                {marketSize.methodology && (
                  <p style={{ marginBottom: marketSize.explanation ? 8 : 0, fontSize: '0.9rem' }}>
                    <strong>Methodology:</strong> {marketSize.methodology}
                  </p>
                )}
                {marketSize.explanation && (
                  <p style={{ margin: 0, fontSize: '0.9rem' }}>
                    <strong>Evidence Notes:</strong> {marketSize.explanation}
                  </p>
                )}
              </div>
            )}

            <MarketSizeChart marketSize={marketSize} />
          </>
        )}
      </section>

      {/* 4. Recommended Target Customer Segment */}
      {recommended && recommended.segment_name && (
        <section className="mo-section" id="mo-recommended">
          <div className="mo-section-header">
            <div className="mo-section-eyebrow">
              <Award size={14} />
              Recommended Beachhead Segment
            </div>
            <h2>Who to Target First</h2>
          </div>

          <div className="card card--navy mo-recommended-card">
            <div className="mo-recommended-card__top">
              <span className="badge badge--teal">Primary Target Segment</span>
              <h3>{recommended.segment_name}</h3>
            </div>
            <p style={{ marginBottom: 16 }}>{recommended.rationale}</p>

            {recommended.initial_go_to_market_focus && (
              <div className="mo-gtm-box">
                <strong>Initial Entry Focus:</strong> {recommended.initial_go_to_market_focus}
              </div>
            )}

            {recommended.key_advantages?.length > 0 && (
              <ul className="mo-check-list" style={{ marginTop: 14 }}>
                {recommended.key_advantages.map((adv, i) => (
                  <li key={i}>
                    <CheckCircle size={14} color="var(--color-teal-light)" />
                    <span>{adv}</span>
                  </li>
                ))}
              </ul>
            )}

            {recommended.evidence_sources?.length > 0 && (
              <div style={{ marginTop: 14 }}>
                <SourceLinksList sources={recommended.evidence_sources} />
              </div>
            )}
          </div>
        </section>
      )}

      {/* 5. Customer Segment Cards */}
      <section className="mo-section" id="mo-segments">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Users size={14} />
            4. Customer Segmentation
          </div>
          <h2>Identified Customer Segments</h2>
        </div>

        {segments.length === 0 ? (
          <div className="data-unavailable-notice">
            No distinct customer segments could be verified from the retrieved external research.
          </div>
        ) : (
          <div className="results-two-col">
            {segments.map((seg, idx) => (
              <div key={`${seg.segment_name}-${idx}`} className="card mo-segment-card">
                <div className="mo-segment-card__head">
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <span className="badge badge--navy">{seg.business_model_type}</span>
                    <span className={levelBadgeClass(seg.estimated_attractiveness)}>
                      {seg.estimated_attractiveness} Attractiveness
                    </span>
                  </div>
                </div>

                <h3 style={{ marginTop: 10, marginBottom: 8 }}>{seg.segment_name}</h3>
                <p style={{ fontSize: '0.92rem', marginBottom: 14 }}>{seg.segment_description}</p>

                {seg.attractiveness_explanation && (
                  <div className="mo-note-box">
                    <strong>Attractiveness:</strong> {seg.attractiveness_explanation}
                  </div>
                )}

                {seg.customer_profile && (
                  <div className="mo-profile-grid">
                    {seg.customer_profile.demographics && (
                      <div><strong>Demographics:</strong> {seg.customer_profile.demographics}</div>
                    )}
                    {seg.customer_profile.geography && (
                      <div><strong>Geography:</strong> {seg.customer_profile.geography}</div>
                    )}
                    {seg.customer_profile.psychographics && (
                      <div><strong>Psychographics:</strong> {seg.customer_profile.psychographics}</div>
                    )}
                    {seg.customer_profile.behaviours && (
                      <div><strong>Behaviours:</strong> {seg.customer_profile.behaviours}</div>
                    )}
                    {seg.customer_profile.industry_and_org_size && (
                      <div><strong>Industry & Org Size:</strong> {seg.customer_profile.industry_and_org_size}</div>
                    )}
                  </div>
                )}

                <div className="mo-segment-lists">
                  {seg.needs?.length > 0 && (
                    <div>
                      <strong>Needs:</strong>
                      <ul>{seg.needs.map((n, i) => <li key={i}>{n}</li>)}</ul>
                    </div>
                  )}
                  {seg.pain_points?.length > 0 && (
                    <div>
                      <strong>Pain Points:</strong>
                      <ul>{seg.pain_points.map((p, i) => <li key={i}>{p}</li>)}</ul>
                    </div>
                  )}
                  {seg.buying_motivations?.length > 0 && (
                    <div>
                      <strong>Buying Motivations:</strong>
                      <ul>{seg.buying_motivations.map((m, i) => <li key={i}>{m}</li>)}</ul>
                    </div>
                  )}
                  {seg.existing_alternatives?.length > 0 && (
                    <div>
                      <strong>Existing Alternatives:</strong> {seg.existing_alternatives.join(', ')}
                    </div>
                  )}
                </div>

                <div className="mo-wtp-box">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <strong>Willingness to Pay</strong>
                    <span className="tag">
                      {seg.willingness_to_pay?.evidence_status === 'supported'
                        ? 'Supported'
                        : seg.willingness_to_pay?.evidence_status === 'partial'
                        ? 'Partial'
                        : 'Unverified'}
                    </span>
                  </div>
                  <p style={{ margin: '6px 0 0', fontSize: '0.85rem' }}>
                    {seg.willingness_to_pay?.assessment || 'Insufficient pricing evidence.'}
                  </p>
                  {seg.willingness_to_pay?.source_url && (
                    <a
                      href={seg.willingness_to_pay.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mo-source-link"
                      style={{ marginTop: 4 }}
                    >
                      Pricing Source <ExternalLink size={11} />
                    </a>
                  )}
                </div>

                {seg.evidence_sources?.length > 0 && (
                  <div style={{ marginTop: 12 }}>
                    <SourceLinksList sources={seg.evidence_sources} />
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 6. Comparison of Customer Segments */}
      {segments.length > 1 && (
        <section className="mo-section" id="mo-comparison">
          <div className="mo-section-header">
            <div className="mo-section-eyebrow">
              <Layers size={14} />
              5. Segment Comparison
            </div>
            <h2>Side-by-Side Customer Segment Matrix</h2>
          </div>

          <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
            <table className="mo-table">
              <thead>
                <tr>
                  <th>Segment</th>
                  <th>Model</th>
                  <th>Attractiveness</th>
                  <th>Top Pain Point</th>
                  <th>Primary Motivation</th>
                  <th>Willingness to Pay</th>
                </tr>
              </thead>
              <tbody>
                {segments.map((seg, idx) => (
                  <tr
                    key={`${seg.segment_name}-row-${idx}`}
                    className={
                      recommended?.segment_name === seg.segment_name ? 'mo-table__row--recommended' : ''
                    }
                  >
                    <td>
                      <strong>{seg.segment_name}</strong>
                      {recommended?.segment_name === seg.segment_name && (
                        <span className="badge badge--teal" style={{ marginLeft: 8 }}>Recommended</span>
                      )}
                    </td>
                    <td>{seg.business_model_type}</td>
                    <td>
                      <span className={levelBadgeClass(seg.estimated_attractiveness)}>
                        {seg.estimated_attractiveness}
                      </span>
                    </td>
                    <td>{seg.pain_points?.[0] || '—'}</td>
                    <td>{seg.buying_motivations?.[0] || '—'}</td>
                    <td>{seg.willingness_to_pay?.assessment || 'Insufficient evidence'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* 7. Market Trends */}
      <section className="mo-section" id="mo-trends">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <TrendingUp size={14} />
            6. Growth & Trends
          </div>
          <h2>Industry, Technology & Behaviour Trends</h2>
        </div>

        {trends.length === 0 ? (
          <div className="data-unavailable-notice">
            No verified market trends were extracted from the retrieved sources.
          </div>
        ) : (
          <div className="results-two-col">
            {trends.map((trend, idx) => (
              <div key={idx} className="signal-tile">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 10 }}>
                  <span className="badge badge--teal">{trendCategoryLabel(trend.category)}</span>
                  <span className="mo-status-chip" style={impactBadgeStyle(trend.impact)}>
                    {trend.impact} impact
                  </span>
                </div>
                <h4 style={{ marginBottom: 8 }}>{trend.title}</h4>
                <p style={{ fontSize: '0.9rem', marginBottom: 10 }}>{trend.description}</p>
                <SourceLinksList sources={trend.supporting_sources} urlsOnly />
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 8. Opportunities & Entry Barriers */}
      <section className="mo-section" id="mo-entry">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <ShieldAlert size={14} />
            7. Market Entry Assessment
          </div>
          <h2>Opportunities & Entry Barriers</h2>
        </div>

        <div className="mo-two-col">
          <div className="card">
            <h3 style={{ marginBottom: 14, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Lightbulb size={18} color="var(--color-teal)" />
              Attractive Opportunities
            </h3>
            {opportunities.length === 0 ? (
              <p style={{ color: 'var(--color-muted)' }}>No specific entry opportunities verified.</p>
            ) : (
              <div className="mo-stack">
                {opportunities.map((op, idx) => (
                  <div key={idx} className="mo-factor-item">
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 4 }}>
                      <strong>{op.title}</strong>
                      <span className={levelBadgeClass(op.level)}>{op.level}</span>
                    </div>
                    <p style={{ fontSize: '0.875rem', marginBottom: 6 }}>{op.description}</p>
                    <SourceLinksList sources={op.supporting_sources} urlsOnly />
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 14, display: 'flex', alignItems: 'center', gap: 8 }}>
              <ShieldAlert size={18} color="var(--color-amber)" />
              Entry Barriers & Risks
            </h3>
            {barriers.length === 0 ? (
              <p style={{ color: 'var(--color-muted)' }}>No specific entry barriers verified.</p>
            ) : (
              <div className="mo-stack">
                {barriers.map((bar, idx) => (
                  <div key={idx} className="mo-factor-item">
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 4, flexWrap: 'wrap' }}>
                      <strong>{bar.title}</strong>
                      <div style={{ display: 'flex', gap: 6 }}>
                        {bar.regulatory_concern && (
                          <span className="badge badge--sample">Regulatory</span>
                        )}
                        <span className={levelBadgeClass(bar.level)}>{bar.level}</span>
                      </div>
                    </div>
                    <p style={{ fontSize: '0.875rem', marginBottom: 6 }}>{bar.description}</p>
                    <SourceLinksList sources={bar.supporting_sources} urlsOnly />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {(entryAssessment.recommended_entry_approach ||
          entryAssessment.regulatory_concerns?.length > 0 ||
          entryAssessment.market_uncertainties?.length > 0) && (
          <div className="card" style={{ marginTop: 16 }}>
            {entryAssessment.recommended_entry_approach && (
              <div style={{ marginBottom: 14 }}>
                <h4 style={{ marginBottom: 6 }}>Recommended Entry Approach</h4>
                <p style={{ margin: 0 }}>{entryAssessment.recommended_entry_approach}</p>
              </div>
            )}
            <div className="mo-two-col">
              {entryAssessment.regulatory_concerns?.length > 0 && (
                <BulletCard title="Regulatory Considerations" items={entryAssessment.regulatory_concerns} />
              )}
              {entryAssessment.market_uncertainties?.length > 0 && (
                <BulletCard title="Market Uncertainties" items={entryAssessment.market_uncertainties} />
              )}
            </div>
          </div>
        )}
      </section>

      {/* 9. Recommendations */}
      <section className="mo-section" id="mo-recommendations">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <Target size={14} />
            8. Recommendations
          </div>
          <h2>Actionable Next Steps</h2>
        </div>

        {recommendations.length === 0 ? (
          <div className="data-unavailable-notice">
            No recommendations generated due to insufficient evidence.
          </div>
        ) : (
          <div className="mo-stack">
            {recommendations.map((rec, idx) => (
              <div key={idx} className="next-step-item">
                <div className="next-step-item__num">{idx + 1}</div>
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 6, flexWrap: 'wrap' }}>
                    <h4 style={{ margin: 0 }}>{rec.title}</h4>
                    <span className={levelBadgeClass(rec.priority)}>{rec.priority} Priority</span>
                  </div>
                  <p style={{ marginBottom: 6, fontWeight: 500, color: 'var(--color-navy)' }}>
                    {rec.action}
                  </p>
                  <p style={{ margin: 0, fontSize: '0.875rem' }}>{rec.rationale}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 10. Research Source Links */}
      <section className="mo-section" id="mo-sources">
        <div className="mo-section-header">
          <div className="mo-section-eyebrow">
            <BookOpen size={14} />
            9. Research Sources & Evidence Log
          </div>
          <h2>Verified External Sources ({sources.length})</h2>
        </div>

        {sources.length === 0 ? (
          <div className="data-unavailable-notice">
            No external research sources were preserved for this run.
          </div>
        ) : (
          <div className="results-two-col">
            {sources.map((src, idx) => (
              <div key={`${src.url}-${idx}`} className="search-result-card">
                <div className="search-result-card__header">
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <span className="badge badge--teal">{credibilityLabel(src.credibility_tier)}</span>
                    {src.source && <span className="tag">{src.source}</span>}
                  </div>
                  {src.published_date && (
                    <span style={{ fontSize: '0.75rem', color: 'var(--color-muted)' }}>
                      {src.published_date}
                    </span>
                  )}
                </div>
                <div className="search-result-card__title">{src.title}</div>
                <p className="search-result-card__desc">
                  {src.content?.slice(0, 260)}
                  {src.content && src.content.length > 260 ? '…' : ''}
                </p>
                <div className="search-result-card__footer">
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn btn--outline btn--sm"
                  >
                    Visit Source
                    <ExternalLink size={13} />
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

function ActivityIcon() {
  return <TrendingUp size={14} />
}

function BulletCard({ title, items = [], emptyText }) {
  return (
    <div className="mo-bullet-card">
      <h4 style={{ marginBottom: 8 }}>{title}</h4>
      {items.length > 0 ? (
        <ul>
          {items.map((item, idx) => (
            <li key={idx}>{item}</li>
          ))}
        </ul>
      ) : (
        <p style={{ margin: 0, fontSize: '0.875rem', color: 'var(--color-muted)' }}>
          {emptyText || 'Not specified in retrieved sources.'}
        </p>
      )}
    </div>
  )
}

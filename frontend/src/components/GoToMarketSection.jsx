import {
  AlertCircle,
  AlertTriangle,
  BarChart3,
  BookOpen,
  Calendar,
  Compass,
  DollarSign,
  ExternalLink,
  Megaphone,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Target,
  Users,
} from 'lucide-react'

function priorityBadge(level) {
  if (level === 'High') return 'badge badge--teal'
  if (level === 'Low') return 'badge badge--sample'
  return 'badge badge--amber'
}

function BulletList({ items = [], emptyText = 'Not specified.' }) {
  if (!Array.isArray(items) || items.length === 0) {
    return (
      <p style={{ margin: 0, fontSize: '0.875rem', color: 'var(--color-muted)' }}>
        {emptyText}
      </p>
    )
  }

  return (
    <ul style={{ margin: '6px 0 0 18px', fontSize: '0.875rem', lineHeight: 1.65, color: 'var(--color-text-light)' }}>
      {items.map((item, idx) => (
        <li key={idx}>{item}</li>
      ))}
    </ul>
  )
}

export default function GoToMarketSection({
  gtmData,
  loading = false,
  error = null,
  onGenerate,
  canGenerate = true,
}) {
  const strategy = gtmData?.gtm_strategy || gtmData
  const hasResult = Boolean(
    strategy &&
      typeof strategy === 'object' &&
      (strategy.market_positioning?.positioning_statement ||
        strategy.customer_acquisition_channels?.length > 0)
  )

  const positioning = strategy?.market_positioning || {}
  const firstCustomer = strategy?.first_customer_acquisition || {}
  const channels = Array.isArray(strategy?.customer_acquisition_channels)
    ? strategy.customer_acquisition_channels
    : []
  const marketing = strategy?.marketing_strategy || {}
  const roadmap = strategy?.launch_roadmap || {}
  const budget = strategy?.budget_and_resources || {}
  const kpis = Array.isArray(strategy?.kpis_and_measurement)
    ? strategy.kpis_and_measurement
    : []
  const risks = Array.isArray(strategy?.risks_and_contingency)
    ? strategy.risks_and_contingency
    : []
  const sources = Array.isArray(strategy?.sources) ? strategy.sources : []
  const assumptions = Array.isArray(strategy?.assumptions) ? strategy.assumptions : []
  const limitations = Array.isArray(strategy?.limitations) ? strategy.limitations : []

  const roadmapPhases = [
    { key: 'pre_launch', fallbackLabel: 'Pre-Launch (Days 1–30)' },
    { key: 'launch', fallbackLabel: 'Launch (Days 31–60)' },
    { key: 'post_launch', fallbackLabel: 'Post-Launch (Days 61–90)' },
  ]

  return (
    <section id="gtm-strategy" className="mo-container" style={{ marginTop: 40, marginBottom: 40, scrollMarginTop: 84 }}>
      {/* Header */}
      <div className="card">
        <div className="comp-section-header" style={{ marginBottom: 0 }}>
          <div>
            <div className="mo-section-eyebrow">
              <Compass size={14} />
              Launch & Growth Plan
            </div>
            <h2 style={{ marginBottom: 6 }}>Go-To-Market (GTM) Strategy</h2>
            <p style={{ margin: 0, fontSize: '0.92rem' }}>
              A practical, step-by-step plan for positioning your product, reaching your first customers, and measuring early traction.
            </p>
          </div>

          {hasResult && !loading && onGenerate && (
            <button
              type="button"
              onClick={onGenerate}
              disabled={!canGenerate || loading}
              className="btn btn--outline btn--sm"
            >
              <RefreshCw size={14} />
              Regenerate GTM Plan
            </button>
          )}
        </div>
      </div>

      {/* Initial CTA */}
      {!hasResult && !loading && !error && (
        <div className="card mo-state-card">
          <Compass size={34} color="var(--color-teal)" />
          <h3 style={{ margin: 0 }}>Ready to build your launch plan?</h3>
          <p style={{ maxWidth: 540, margin: 0 }}>
            Generate a clear 30/60/90-day Go-To-Market plan tailored to your target customers, competitors, and MVP features.
          </p>
          <button
            type="button"
            className="btn btn--primary"
            onClick={onGenerate}
            disabled={!canGenerate || loading}
          >
            <Sparkles size={16} />
            Generate Go-To-Market Strategy
          </button>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="card mo-state-card">
          <div className="loading-spinner" />
          <h3 style={{ margin: 0 }}>Building Your Go-To-Market Strategy…</h3>
          <p style={{ margin: 0 }}>
            Combining your startup idea, target segment, competitor insights, and MVP plan into a practical launch roadmap.
          </p>
        </div>
      )}

      {/* Error */}
      {error && !loading && (
        <div className="card mo-state-card mo-state-card--error">
          <AlertCircle size={32} color="var(--color-error)" />
          <h3 style={{ margin: 0 }}>Go-To-Market Strategy Unavailable</h3>
          <p style={{ margin: 0 }}>{error}</p>
          {onGenerate && (
            <button
              type="button"
              className="btn btn--primary"
              onClick={onGenerate}
              disabled={!canGenerate}
            >
              <RefreshCw size={15} />
              Try Again
            </button>
          )}
        </div>
      )}

      {/* Results */}
      {hasResult && !loading && (
        <>
          {strategy.status === 'partial' && (
            <div className="mo-banner mo-banner--warn">
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>Partial GTM Plan Generated</strong>
                <p style={{ margin: '4px 0 0', fontSize: '0.85rem' }}>
                  Core positioning and channels are ready, but some execution sections could not be completed. Click Regenerate GTM Plan to retry.
                </p>
              </div>
            </div>
          )}

          {/* 1. Market Positioning */}
          <div className="card">
            <div className="mo-section-eyebrow">
              <Target size={14} />
              1. Market Positioning
            </div>
            <h3 style={{ marginBottom: 12 }}>How Your Product Stands Out</h3>

            {positioning.positioning_statement && (
              <div className="mo-note-box" style={{ marginBottom: 16 }}>
                <strong>Positioning Statement:</strong> {positioning.positioning_statement}
              </div>
            )}

            <div className="mo-two-col">
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 6 }}>Unique Value Proposition</h4>
                <p style={{ margin: 0, fontSize: '0.875rem' }}>
                  {positioning.unique_value_proposition || 'Not specified.'}
                </p>
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 6 }}>Customer Problem Solved</h4>
                <p style={{ margin: 0, fontSize: '0.875rem' }}>
                  {positioning.customer_problem || 'Not specified.'}
                </p>
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 6 }}>Competitive Positioning</h4>
                <p style={{ margin: 0, fontSize: '0.875rem' }}>
                  {positioning.competitive_positioning || positioning.product_positioning || 'Not specified.'}
                </p>
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 6 }}>Brand Messaging</h4>
                <p style={{ margin: 0, fontSize: '0.875rem' }}>
                  {positioning.brand_messaging || 'Not specified.'}
                </p>
              </div>
            </div>

            {positioning.main_differentiators?.length > 0 && (
              <div style={{ marginTop: 14 }}>
                <strong style={{ fontSize: '0.875rem' }}>Key Differentiators</strong>
                <BulletList items={positioning.main_differentiators} />
              </div>
            )}
          </div>

          {/* 2. First Customer Acquisition */}
          <div className="card">
            <div className="mo-section-eyebrow">
              <Users size={14} />
              2. First Customer Acquisition
            </div>
            <h3 style={{ marginBottom: 12 }}>Who to Win First & How to Reach Them</h3>

            <div className="card card--navy" style={{ padding: 20, marginBottom: 16 }}>
              <span className="badge badge--teal" style={{ marginBottom: 8 }}>Recommended First Target</span>
              <h4 style={{ marginBottom: 6 }}>
                {firstCustomer.recommended_initial_segment || 'Primary Early Adopter Segment'}
              </h4>
              <p style={{ margin: 0, fontSize: '0.9rem' }}>
                {firstCustomer.why_target_first || firstCustomer.ideal_early_adopter_profile}
              </p>
            </div>

            <div className="mo-two-col">
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Early Adopter Profile</h4>
                <p style={{ margin: '0 0 8px', fontSize: '0.875rem' }}>
                  {firstCustomer.ideal_early_adopter_profile || 'Not specified.'}
                </p>
                <strong style={{ fontSize: '0.82rem' }}>Key Traits</strong>
                <BulletList items={firstCustomer.customer_characteristics} />
              </div>

              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Pain Points & Validation</h4>
                <strong style={{ fontSize: '0.82rem' }}>Urgent Pain Points</strong>
                <BulletList items={firstCustomer.customer_pain_points} />
                {firstCustomer.initial_validation_approach && (
                  <p style={{ margin: '10px 0 0', fontSize: '0.85rem' }}>
                    <strong>First Validation Step:</strong> {firstCustomer.initial_validation_approach}
                  </p>
                )}
              </div>
            </div>

            {firstCustomer.where_and_how_to_reach?.length > 0 && (
              <div className="mo-bullet-card" style={{ marginTop: 14 }}>
                <h4 style={{ marginBottom: 4 }}>Where & How to Reach Them</h4>
                <BulletList items={firstCustomer.where_and_how_to_reach} />
              </div>
            )}
          </div>

          {/* 3. Customer Acquisition Channels */}
          <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
            <div style={{ padding: '22px 24px 12px' }}>
              <div className="mo-section-eyebrow">
                <Megaphone size={14} />
                3. Customer Acquisition Channels
              </div>
              <h3 style={{ margin: 0 }}>Best Channels to Start With</h3>
            </div>

            {channels.length === 0 ? (
              <p style={{ padding: '0 24px 22px', margin: 0, color: 'var(--color-muted)' }}>
                No acquisition channels generated.
              </p>
            ) : (
              <table className="mo-table">
                <thead>
                  <tr>
                    <th>Channel</th>
                    <th>Priority</th>
                    <th>Cost</th>
                    <th>Why It Fits & How to Start</th>
                    <th>Success Metric</th>
                  </tr>
                </thead>
                <tbody>
                  {channels.map((ch, idx) => (
                    <tr key={`${ch.channel}-${idx}`}>
                      <td>
                        <strong>{ch.channel}</strong>
                        {ch.target_audience && (
                          <div style={{ fontSize: '0.78rem', color: 'var(--color-muted)', marginTop: 2 }}>
                            {ch.target_audience}
                          </div>
                        )}
                      </td>
                      <td>
                        <span className={priorityBadge(ch.priority)}>{ch.priority}</span>
                      </td>
                      <td>
                        <span className="tag" style={{ fontSize: '0.75rem' }}>{ch.cost_level}</span>
                      </td>
                      <td>
                        <div style={{ fontSize: '0.85rem', marginBottom: 4 }}>{ch.suitability_reason}</div>
                        {ch.implementation_approach && (
                          <div style={{ fontSize: '0.8rem', color: 'var(--color-muted)' }}>
                            <strong>How to execute:</strong> {ch.implementation_approach}
                          </div>
                        )}
                      </td>
                      <td style={{ fontSize: '0.83rem' }}>{ch.success_metric || ch.expected_benefits || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {/* 4. Marketing Strategy */}
          <div className="card">
            <div className="mo-section-eyebrow">
              <Megaphone size={14} />
              4. Marketing Strategy
            </div>
            <h3 style={{ marginBottom: 12 }}>Messaging & Launch Campaigns</h3>

            {marketing.initial_launch_campaign && (
              <div className="mo-note-box" style={{ marginBottom: 16 }}>
                <strong>Initial Launch Campaign:</strong> {marketing.initial_launch_campaign}
              </div>
            )}

            {marketing.core_messaging && (
              <p style={{ fontSize: '0.92rem', marginBottom: 16 }}>
                <strong>Core Message:</strong> {marketing.core_messaging}
              </p>
            )}

            <div className="mo-two-col">
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Marketing Objectives</h4>
                <BulletList items={marketing.marketing_objectives} />
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Top Marketing Priorities</h4>
                <BulletList items={marketing.marketing_priorities} />
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Content Themes</h4>
                <BulletList items={marketing.content_themes} />
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Campaign Ideas</h4>
                <BulletList items={marketing.campaign_ideas} />
              </div>
            </div>

            {marketing.customer_engagement_approach && (
              <p style={{ marginTop: 14, marginBottom: 0, fontSize: '0.875rem' }}>
                <strong>Customer Engagement Approach:</strong> {marketing.customer_engagement_approach}
              </p>
            )}
          </div>

          {/* 5. 30 / 60 / 90-Day Launch Roadmap */}
          <div className="card">
            <div className="mo-section-eyebrow">
              <Calendar size={14} />
              5. Launch Roadmap
            </div>
            <h3 style={{ marginBottom: 16 }}>30 / 60 / 90-Day Launch Plan</h3>

            <div className="mo-three-col">
              {roadmapPhases.map(({ key, fallbackLabel }) => {
                const phase = roadmap[key] || {}
                return (
                  <div key={key} className="mo-metric-card">
                    <div className="mo-metric-card__header">
                      <span className="badge badge--teal">{phase.timeline || fallbackLabel}</span>
                      {phase.priority && (
                        <span className={priorityBadge(phase.priority)}>{phase.priority}</span>
                      )}
                    </div>
                    <h4 style={{ margin: '4px 0' }}>{phase.phase_label || fallbackLabel}</h4>

                    {phase.objectives?.length > 0 && (
                      <div>
                        <strong style={{ fontSize: '0.8rem' }}>Objectives</strong>
                        <BulletList items={phase.objectives} />
                      </div>
                    )}
                    {phase.tasks?.length > 0 && (
                      <div>
                        <strong style={{ fontSize: '0.8rem' }}>Key Tasks</strong>
                        <BulletList items={phase.tasks} />
                      </div>
                    )}
                    {phase.deliverables?.length > 0 && (
                      <div>
                        <strong style={{ fontSize: '0.8rem' }}>Deliverables</strong>
                        <BulletList items={phase.deliverables} />
                      </div>
                    )}
                    {phase.success_criteria?.length > 0 && (
                      <div className="mo-wtp-box" style={{ marginTop: 'auto' }}>
                        <strong style={{ fontSize: '0.78rem' }}>Success Criteria</strong>
                        <BulletList items={phase.success_criteria} />
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>

          {/* 6. Budget & Resource Planning */}
          <div className="card">
            <div className="mo-section-eyebrow">
              <DollarSign size={14} />
              6. Budget & Resource Planning
            </div>
            <h3 style={{ marginBottom: 8 }}>Resources & Estimated Effort</h3>

            <div className="mo-banner mo-banner--info" style={{ marginBottom: 16 }}>
              <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <span style={{ fontSize: '0.84rem' }}>
                {budget.estimate_disclaimer ||
                  'Planning estimates and assumptions only — not verified market cost quotes.'}
              </span>
            </div>

            {budget.budget_categories?.length > 0 && (
              <div style={{ overflowX: 'auto', marginBottom: 16 }}>
                <table className="mo-table">
                  <thead>
                    <tr>
                      <th>Budget Area</th>
                      <th>Suggested Allocation (Estimate)</th>
                      <th>Why It Is Needed</th>
                    </tr>
                  </thead>
                  <tbody>
                    {budget.budget_categories.map((cat, idx) => (
                      <tr key={`${cat.category}-${idx}`}>
                        <td><strong>{cat.category}</strong></td>
                        <td><span className="tag">{cat.suggested_allocation || 'Estimate'}</span></td>
                        <td style={{ fontSize: '0.85rem' }}>{cat.rationale || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="mo-two-col">
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Team / Human Resources</h4>
                <BulletList items={budget.human_resources} />
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Technical Resources</h4>
                <BulletList items={budget.technical_resources} />
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Low-Cost Bootstrap Alternatives</h4>
                <BulletList items={budget.low_cost_alternatives} />
              </div>
              <div className="mo-bullet-card">
                <h4 style={{ marginBottom: 4 }}>Planning Assumptions</h4>
                <BulletList items={budget.assumptions} />
              </div>
            </div>
          </div>

          {/* 7. KPIs & Success Measurement */}
          <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
            <div style={{ padding: '22px 24px 12px' }}>
              <div className="mo-section-eyebrow">
                <BarChart3 size={14} />
                7. KPIs & Success Measurement
              </div>
              <h3 style={{ margin: 0 }}>What to Track After Launch</h3>
            </div>

            {kpis.length === 0 ? (
              <p style={{ padding: '0 24px 22px', margin: 0, color: 'var(--color-muted)' }}>
                No KPI definitions generated.
              </p>
            ) : (
              <table className="mo-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>What It Means</th>
                    <th>Why It Matters</th>
                    <th>How to Measure</th>
                    <th>Frequency</th>
                  </tr>
                </thead>
                <tbody>
                  {kpis.map((kpi, idx) => (
                    <tr key={`${kpi.metric}-${idx}`}>
                      <td><strong>{kpi.metric}</strong></td>
                      <td style={{ fontSize: '0.84rem' }}>{kpi.meaning}</td>
                      <td style={{ fontSize: '0.84rem' }}>{kpi.why_it_matters}</td>
                      <td style={{ fontSize: '0.84rem' }}>{kpi.how_to_measure}</td>
                      <td><span className="tag" style={{ fontSize: '0.75rem' }}>{kpi.monitoring_frequency || 'Monthly'}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {/* 8. Risks & Contingency Planning */}
          <div className="card">
            <div className="mo-section-eyebrow">
              <ShieldAlert size={14} />
              8. Risks & Contingency Planning
            </div>
            <h3 style={{ marginBottom: 14 }}>Key Launch Risks & Backup Plans</h3>

            {risks.length === 0 ? (
              <p style={{ margin: 0, color: 'var(--color-muted)' }}>No risks identified.</p>
            ) : (
              <div className="mo-stack">
                {risks.map((item, idx) => (
                  <div key={idx} className="mo-factor-item">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 6 }}>
                      <strong>{item.risk}</strong>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <span className="badge badge--navy">{item.category}</span>
                        <span className="badge badge--sample">{item.evidence_basis}</span>
                      </div>
                    </div>
                    <p style={{ margin: '0 0 4px', fontSize: '0.85rem' }}>
                      <strong>Mitigation:</strong> {item.mitigation_strategy}
                    </p>
                    <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--color-muted)' }}>
                      <strong>Backup Plan:</strong> {item.contingency_action}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Sources & Notes */}
          {(sources.length > 0 || assumptions.length > 0 || limitations.length > 0) && (
            <div className="card">
              <div className="mo-section-eyebrow">
                <BookOpen size={14} />
                Evidence & Planning Notes
              </div>
              {sources.length > 0 && (
                <div style={{ marginBottom: 14 }}>
                  <strong style={{ fontSize: '0.85rem', display: 'block', marginBottom: 8 }}>
                    Supporting Research Sources ({sources.length})
                  </strong>
                  <div className="mo-source-pills">
                    {sources.map((src, idx) => (
                      <a
                        key={`${src.url}-${idx}`}
                        href={src.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mo-source-pill"
                        title={src.title || src.url}
                      >
                        {src.title ? `${src.title.slice(0, 42)}${src.title.length > 42 ? '…' : ''}` : src.source || 'Source'}
                        <ExternalLink size={11} />
                      </a>
                    ))}
                  </div>
                </div>
              )}

              {(assumptions.length > 0 || limitations.length > 0) && (
                <div className="mo-two-col">
                  {assumptions.length > 0 && (
                    <div className="mo-bullet-card">
                      <h4 style={{ marginBottom: 4 }}>Strategy Assumptions</h4>
                      <BulletList items={assumptions} />
                    </div>
                  )}
                  {limitations.length > 0 && (
                    <div className="mo-bullet-card">
                      <h4 style={{ marginBottom: 4 }}>Research Limitations</h4>
                      <BulletList items={limitations} />
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </section>
  )
}

import { Compass, ExternalLink, Layers, Lightbulb } from 'lucide-react'

function asList(value) {
  if (!Array.isArray(value)) return []
  return value.filter(item => item && typeof item === 'object')
}

function SourceLink({ url, label }) {
  if (!url) return null
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="mo-source-link"
    >
      {label || 'View source'}
      <ExternalLink size={12} />
    </a>
  )
}

export default function MarketAnalysisSection({ marketAnalysis, isStale }) {
  const analysis = marketAnalysis && typeof marketAnalysis === 'object' ? marketAnalysis : null
  const insights = asList(analysis?.market_insights)
  const solutions = asList(analysis?.existing_solutions)
  const signals = asList(analysis?.research_signals)
  const hasEvidence = insights.length > 0 || solutions.length > 0 || signals.length > 0

  return (
    <div className="mo-container" id="market-analysis">
      {isStale && (
        <div className="mo-banner mo-banner--info">
          <Lightbulb size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            This market analysis reflects the original submission. Editing idea details refreshes Market Opportunity and Competitor Analysis only.
          </div>
        </div>
      )}

      {!analysis ? (
        <section className="mo-section" id="ma-insights">
          <div className="data-unavailable-notice">
            No market analysis is available for this submission.
          </div>
        </section>
      ) : !hasEvidence ? (
        <section className="mo-section" id="ma-insights">
          <div className="data-unavailable-notice">
            No market analysis evidence was returned for this submission.
          </div>
        </section>
      ) : (
        <>
          <section className="mo-section" id="ma-insights">
            <div className="mo-section-header">
              <div className="mo-section-eyebrow">
                <Lightbulb size={14} />
                Market Analysis
              </div>
              <h2>Market Insights</h2>
            </div>
            {insights.length === 0 ? (
              <div className="data-unavailable-notice">No market insights were returned.</div>
            ) : (
              <div className="mo-stack">
                {insights.map((item, index) => (
                  <article key={`${item.title || 'insight'}-${index}`} className="insight-card">
                    {item.category && <span className="badge badge--teal">{item.category}</span>}
                    <h3 className="insight-card__title">{item.title || 'Untitled insight'}</h3>
                    <p className="insight-card__snippet">{item.snippet || 'No insight summary was returned.'}</p>
                    <div className="insight-card__footer">
                      <span>{item.source || 'Source not named'}</span>
                      <SourceLink url={item.sourceUrl || item.source_url} label="View source" />
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          <section className="mo-section" id="ma-solutions">
            <div className="mo-section-header">
              <div className="mo-section-eyebrow">
                <Layers size={14} />
                Market Analysis
              </div>
              <h2>Existing Solutions</h2>
            </div>
            {solutions.length === 0 ? (
              <div className="data-unavailable-notice">No existing solutions were returned.</div>
            ) : (
              <div className="results-two-col">
                {solutions.map((item, index) => (
                  <article key={`${item.company || 'solution'}-${index}`} className="search-result-card">
                    <div className="search-result-card__title">
                      {item.company || 'Unnamed solution'}
                    </div>
                    <h3 style={{ margin: 0 }}>{item.title || 'Untitled solution'}</h3>
                    <p className="search-result-card__desc">
                      {item.description || 'No description was returned.'}
                    </p>
                    {item.whyMatters && (
                      <div className="search-result-card__why">
                        <strong>Why it matters: </strong>
                        {item.whyMatters}
                      </div>
                    )}
                    <div className="search-result-card__footer">
                      <SourceLink url={item.sourceUrl || item.source_url} label="View source" />
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          <section className="mo-section" id="ma-signals">
            <div className="mo-section-header">
              <div className="mo-section-eyebrow">
                <Compass size={14} />
                Market Analysis
              </div>
              <h2>Research Signals</h2>
            </div>
            {signals.length === 0 ? (
              <div className="data-unavailable-notice">No research signals were returned.</div>
            ) : (
              <div className="results-two-col">
                {signals.map((item, index) => (
                  <article key={`${item.label || 'signal'}-${index}`} className="signal-tile">
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 8 }}>
                      <h3 style={{ margin: 0 }}>{item.label || 'Untitled signal'}</h3>
                      {item.strength && <span className="badge badge--amber">{item.strength}</span>}
                    </div>
                    <p style={{ margin: 0 }}>{item.desc || item.description || 'No signal description was returned.'}</p>
                  </article>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}

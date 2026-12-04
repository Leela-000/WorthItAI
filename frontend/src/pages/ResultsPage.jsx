import { Link, useNavigate } from 'react-router-dom'
import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Award,
  BarChart3,
  BookOpen,
  Compass,
  ExternalLink,
  Globe,
  Layers,
  Lightbulb,
  RefreshCw,
  Scale,
  Search,
  ShieldAlert,
  Swords,
  Target,
  TrendingUp,
  Users,
} from 'lucide-react'

import { useIdea } from '../data/IdeaContext'
import { runCompetitorAnalysis, runMarketOpportunity } from '../Services/api'
import MarketOpportunitySection from '../components/MarketOpportunitySection'
import MarketAnalysisSection from '../components/MarketAnalysisSection'
import CompetitorAnalysisSection from '../components/CompetitorAnalysisSection'

const NAV_SECTIONS = [
  { id: 'idea-overview', label: 'Startup Idea Overview', icon: Lightbulb },
  { id: 'mo-overview', label: 'Market Overview', icon: Globe },
  { id: 'mo-demand', label: 'Market Demand', icon: TrendingUp },
  { id: 'mo-size', label: 'TAM / SAM / SOM', icon: BarChart3 },
  { id: 'mo-recommended', label: 'Target Segment Pick', icon: Award },
  { id: 'mo-segments', label: 'Customer Segments', icon: Users },
  { id: 'mo-comparison', label: 'Segment Comparison', icon: Layers },
  { id: 'mo-trends', label: 'Market Trends', icon: Compass },
  { id: 'mo-entry', label: 'Opportunities & Barriers', icon: ShieldAlert },
  { id: 'mo-recommendations', label: 'Recommendations', icon: Target },
  { id: 'mo-sources', label: 'Research Sources', icon: BookOpen },
  { id: 'ca-overview', label: 'Competitor Landscape', icon: Swords },
  { id: 'ca-comparison', label: 'Competitor Comparison', icon: Scale },
  { id: 'ca-gaps', label: 'Competitive Gaps', icon: ShieldAlert },
  { id: 'ca-sources', label: 'Competitor Sources', icon: BookOpen },
  { id: 'raw-search', label: 'Initial Tavily Search', icon: Search },
]

function hasMarketAnalysisItems(marketAnalysis, key) {
  const analysis = marketAnalysis && typeof marketAnalysis === 'object' && !Array.isArray(marketAnalysis)
    ? marketAnalysis
    : null
  return Array.isArray(analysis?.[key]) && analysis[key].some(item => item && typeof item === 'object')
}

function marketAnalysisNav(marketAnalysis) {
  const sections = [
    { id: 'ma-insights', label: 'Market Insights', icon: Lightbulb },
  ]
  if (!hasMarketAnalysisItems(marketAnalysis, 'market_insights')
    && !hasMarketAnalysisItems(marketAnalysis, 'existing_solutions')
    && !hasMarketAnalysisItems(marketAnalysis, 'research_signals')) {
    return sections
  }
  sections.push(
    { id: 'ma-solutions', label: 'Existing Solutions', icon: Layers },
    { id: 'ma-signals', label: 'Research Signals', icon: Compass },
  )
  return sections
}

export default function ResultsPage() {
  const { idea, analysisResult, updateAnalysisResult } = useIdea()
  const navigate = useNavigate()
  const [isRetrying, setIsRetrying] = useState(false)
  const [isRerunningCompetitor, setIsRerunningCompetitor] = useState(false)
  const mountedRef = useRef(true)
  const marketRequestRef = useRef(0)
  const competitorRequestRef = useRef(0)
  const analysisInFlightRef = useRef(false)
  const marketRefreshGenerationRef = useRef(0)

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
    }
  }, [])

  useEffect(() => {
    if (!analysisResult) {
      navigate('/submit')
    }
  }, [analysisResult, navigate])

  if (!analysisResult) return null

  const extracted = analysisResult.extracted_details || {}
  const results = analysisResult.web_search_results || []
  const marketOpportunity = analysisResult.market_opportunity || null
  const marketOpportunityStatus = analysisResult.market_opportunity_status || null
  const marketOpportunityError = analysisResult.market_opportunity_error || null

  const startupName =
    extracted.startup_name || idea.name || 'Your Startup Idea'

  const industry = extracted.industry || 'Not specified'

  function releaseAnalysisRequest(requestRef, requestId, setBusy) {
    if (requestId !== requestRef.current) return
    analysisInFlightRef.current = false
    if (mountedRef.current) setBusy(false)
  }

  async function handleRetryMarketOpportunity() {
    if (analysisInFlightRef.current || isRetrying || isRerunningCompetitor) return

    analysisInFlightRef.current = true
    const requestId = ++marketRequestRef.current
    setIsRetrying(true)
    updateAnalysisResult({ market_opportunity_error: null })

    try {
      const response = await runMarketOpportunity({
        ideaId: analysisResult.idea_id || null,
        extractedDetails: extracted,
        existingWebResults: results,
      })
      if (!mountedRef.current || requestId !== marketRequestRef.current) return
      marketRefreshGenerationRef.current += 1
      updateAnalysisResult({
        market_opportunity: response.market_opportunity,
        market_opportunity_status: response.market_opportunity_status,
        market_opportunity_error: response.error || null,
        competitor_analysis_stale: true,
      })
    } catch (error) {
      if (!mountedRef.current || requestId !== marketRequestRef.current) return
      marketRefreshGenerationRef.current += 1
      updateAnalysisResult({
        market_opportunity: null,
        market_opportunity_status: 'error',
        market_opportunity_error:
          error.message || 'Unable to complete market opportunity analysis.',
        competitor_analysis_stale: true,
      })
    } finally {
      releaseAnalysisRequest(marketRequestRef, requestId, setIsRetrying)
    }
  }

  async function handleRerunCompetitor() {
    if (analysisInFlightRef.current || isRetrying || isRerunningCompetitor) return

    analysisInFlightRef.current = true
    const requestId = ++competitorRequestRef.current
    const marketGeneration = marketRefreshGenerationRef.current
    setIsRerunningCompetitor(true)
    updateAnalysisResult({ competitor_analysis_error: null })

    try {
      const response = await runCompetitorAnalysis({
        ideaId: analysisResult.idea_id || null,
        extractedDetails: extracted,
        marketOpportunity,
        existingWebResults: results,
      })
      if (!mountedRef.current || requestId !== competitorRequestRef.current) return
      updateAnalysisResult({
        competitor_analysis: response.competitor_analysis,
        competitor_analysis_status: response.competitor_analysis_status,
        competitor_analysis_error: response.error || null,
        competitor_analysis_stale: marketGeneration !== marketRefreshGenerationRef.current,
      })
    } catch (error) {
      if (!mountedRef.current || requestId !== competitorRequestRef.current) return
      updateAnalysisResult({
        competitor_analysis: null,
        competitor_analysis_status: 'error',
        competitor_analysis_error:
          error.message || 'Unable to complete competitor analysis.',
        competitor_analysis_stale: marketGeneration !== marketRefreshGenerationRef.current,
      })
    } finally {
      releaseAnalysisRequest(competitorRequestRef, requestId, setIsRerunningCompetitor)
    }
  }

  return (
    <>
      <div className="page-header">
        <div className="container" style={{ textAlign: 'center' }}>
          <span className="badge badge--teal">
            Step 3 of 3
          </span>

          <h1 style={{ color: 'white', marginBottom: 10 }}>
            Market & Competitor Research Results
          </h1>

          <p style={{ color: 'rgba(255,255,255,0.65)' }}>
            Market analysis, market opportunity, competitor research, and the initial Tavily search for {startupName}.
          </p>
        </div>
      </div>

      <div className="section section--sm">
        <div className="container">
          <div className="results-layout">
            {/* Sticky Sidebar Navigation */}
            <aside className="results-sidebar">
              <div className="card" style={{ padding: 16 }}>
                <div
                  style={{
                    fontSize: '0.75rem',
                    fontWeight: 700,
                    letterSpacing: '0.08em',
                    textTransform: 'uppercase',
                    color: 'var(--color-muted)',
                    padding: '4px 10px 10px',
                  }}
                >
                  Analysis Sections
                </div>
                <nav className="results-nav" aria-label="Results sections">
                  {[
                    NAV_SECTIONS[0],
                    ...marketAnalysisNav(analysisResult.market_analysis),
                    ...NAV_SECTIONS.slice(1),
                  ].map(sec => {
                    const Icon = sec.icon
                    return (
                      <a
                        key={sec.id}
                        href={`#${sec.id}`}
                        className="results-nav__item"
                      >
                        <Icon size={15} />
                        <span>{sec.label}</span>
                      </a>
                    )
                  })}
                </nav>

                <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid var(--color-border)' }}>
                  <button
                    type="button"
                    className="btn btn--outline btn--sm w-full"
                    onClick={handleRetryMarketOpportunity}
                    disabled={isRetrying || isRerunningCompetitor}
                  >
                    <RefreshCw size={14} />
                    {isRetrying ? 'Refreshing…' : 'Refresh Analysis'}
                  </button>
                  <button
                    type="button"
                    className="btn btn--outline btn--sm w-full"
                    style={{ marginTop: 8 }}
                    onClick={handleRerunCompetitor}
                    disabled={isRetrying || isRerunningCompetitor}
                  >
                    <Swords size={14} />
                    {isRerunningCompetitor ? 'Rerunning…' : 'Rerun competitor analysis'}
                  </button>
                </div>
              </div>
            </aside>

            {/* Main Analysis Content */}
            <div>
              {/* Idea overview */}
              <section id="idea-overview" style={{ marginBottom: 32 }}>
                <div className="card" style={{ padding: 28 }}>
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 10,
                      marginBottom: 16,
                      flexWrap: 'wrap',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <Lightbulb color="var(--color-teal)" />
                      <h2 style={{ margin: 0 }}>Your Startup Idea</h2>
                    </div>
                    <span className="badge badge--teal">{industry}</span>
                  </div>

                  <h3 style={{ marginBottom: 12 }}>{startupName}</h3>

                  <p style={{ marginBottom: 12 }}>
                    {extracted.summary || idea.description}
                  </p>

                  <div className="mo-two-col">
                    <p style={{ margin: 0 }}>
                      <strong>Problem:</strong>{' '}
                      {extracted.problem || 'Not available'}
                    </p>
                    <p style={{ margin: 0 }}>
                      <strong>Solution:</strong>{' '}
                      {extracted.solution || 'Not available'}
                    </p>
                  </div>

                  <p style={{ marginTop: 10, marginBottom: 0 }}>
                    <strong>Target Audience:</strong>{' '}
                    {extracted.target_audience || 'Not available'}
                  </p>
                </div>
              </section>

              <MarketAnalysisSection
                marketAnalysis={analysisResult.market_analysis}
                isStale={Boolean(analysisResult.market_analysis_stale)}
              />

              {/* Milestone 2: Market Opportunity & Customer Segmentation */}
              <MarketOpportunitySection
                marketOpportunity={marketOpportunity}
                status={marketOpportunityStatus}
                errorMessage={marketOpportunityError}
                isLoading={isRetrying}
                onRetry={handleRetryMarketOpportunity}
              />

              <CompetitorAnalysisSection
                competitorAnalysis={analysisResult.competitor_analysis || null}
                status={analysisResult.competitor_analysis_status || null}
                errorMessage={analysisResult.competitor_analysis_error || null}
                isLoading={isRerunningCompetitor}
                isStale={Boolean(analysisResult.competitor_analysis_stale)}
                onRerun={handleRerunCompetitor}
                rerunDisabled={isRetrying || isRerunningCompetitor}
              />

              {/* Initial Tavily search results */}
              <section id="raw-search" style={{ marginTop: 40, marginBottom: 40 }}>
                <div style={{ marginBottom: 20 }}>
                  <h2>
                    <Search
                      size={22}
                      style={{ verticalAlign: 'middle', marginRight: 8 }}
                    />
                    Initial Web Discovery Results
                  </h2>

                  <p style={{ color: 'var(--color-muted)' }}>
                    Initial discovery results retrieved by the Tavily Web Search Agent.
                  </p>
                </div>

                <div className="card" style={{ padding: 20, marginBottom: 20 }}>
                  <strong>{results.length}</strong>
                  {' '}initial search results returned by Tavily
                </div>

                {results.length === 0 ? (
                  <div className="sample-notice">
                    <AlertCircle size={18} />
                    <span>
                      No initial web search results were returned. Check the Market Opportunity sources above or retry analysis.
                    </span>
                  </div>
                ) : (
                  <div
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 16,
                    }}
                  >
                    {results.map((item, index) => (
                      <div
                        className="card"
                        key={item.url || index}
                        style={{ padding: 24 }}
                      >
                        <h3 style={{ marginBottom: 10 }}>
                          {item.title || 'Untitled search result'}
                        </h3>

                        <p
                          style={{
                            color: 'var(--color-text-light)',
                            lineHeight: 1.7,
                          }}
                        >
                          {item.content || 'No description available.'}
                        </p>

                        {item.url && (
                          <a
                            href={item.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="btn btn--outline btn--sm"
                            style={{ gap: 6 }}
                          >
                            Visit Source
                            <ExternalLink size={13} />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <div
                className="card card--navy"
                style={{
                  padding: 28,
                  textAlign: 'center',
                }}
              >
                <h3 style={{ color: 'white', marginBottom: 14 }}>
                  Want to validate another idea?
                </h3>

                <Link to="/submit" className="btn btn--primary">
                  Validate a New Idea
                  <ArrowRight size={16} />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}

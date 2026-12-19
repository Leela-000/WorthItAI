
import { Link, useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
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
  Rocket,
  Search,
  ShieldAlert,
  Target,
  TrendingUp,
  Users,
} from 'lucide-react'

import { useIdea } from '../data/IdeaContext'
import {
  runMarketOpportunity,
  runCompetitorAnalysis,
  runMVPRecommendation,
  runSwotRiskAnalysis,
} from '../Services/api'

import MarketOpportunitySection from '../components/MarketOpportunitySection'
import CompetitorAnalysisSection from '../components/CompetitorAnalysisSection'
import MVPRecommendationSection from '../components/MVPRecommendationSection'
import SwotRiskSection from '../components/SwotRiskSection'

const NAV_SECTIONS = [
  { id: 'idea-overview', label: 'Startup Idea Overview', icon: Lightbulb },
  { id: 'mo-overview', label: 'Market Overview', icon: Globe },
  { id: 'mo-demand', label: 'Market Demand', icon: TrendingUp },
  { id: 'mo-size', label: 'TAM / SAM / SOM', icon: BarChart3 },
  { id: 'mo-recommended', label: 'Target Segment Pick', icon: Award },
  { id: 'mo-segments', label: 'Customer Segments', icon: Users },
  { id: 'mo-comparison', label: 'Segment Comparison', icon: Layers },
  { id: 'competitor-analysis', label: 'Competitor Analysis', icon: Target },
  { id: 'mvp-recommendations', label: 'MVP Recommendations', icon: Rocket },
  { id: 'swot-analysis', label: 'SWOT & Risk Analysis', icon: ShieldAlert },
  { id: 'mo-trends', label: 'Market Trends', icon: Compass },
  { id: 'mo-entry', label: 'Opportunities & Barriers', icon: ShieldAlert },
  { id: 'mo-recommendations', label: 'Recommendations', icon: Target },
  { id: 'mo-sources', label: 'Research Sources', icon: BookOpen },
  { id: 'raw-search', label: 'Initial Tavily Search', icon: Search },
]

export default function ResultsPage() {
  const { idea, analysisResult, updateAnalysisResult } = useIdea()
  const navigate = useNavigate()

  const [isRetrying, setIsRetrying] = useState(false)
  const [isRetryingSwot, setIsRetryingSwot] = useState(false)

  const [competitorAnalysis, setCompetitorAnalysis] = useState(
    analysisResult?.competitor_analysis || null
  )

  const [competitorStatus, setCompetitorStatus] = useState(
    analysisResult?.competitor_analysis_status || null
  )

  const [competitorError, setCompetitorError] = useState(
    analysisResult?.competitor_analysis_error || null
  )

  const [isRetryingCompetitors, setIsRetryingCompetitors] = useState(false)

  const [mvpRecommendation, setMvpRecommendation] = useState(
    analysisResult?.mvp_recommendation || null
  )

  const [isGeneratingMVP, setIsGeneratingMVP] = useState(false)
  const [mvpError, setMvpError] = useState(null)

  useEffect(() => {
    if (!analysisResult) {
      navigate('/submit')
    }
  }, [analysisResult, navigate])

  useEffect(() => {
    setCompetitorAnalysis(analysisResult?.competitor_analysis || null)
    setCompetitorStatus(analysisResult?.competitor_analysis_status || null)
    setCompetitorError(analysisResult?.competitor_analysis_error || null)
    setMvpRecommendation(analysisResult?.mvp_recommendation || null)
  }, [analysisResult])

  if (!analysisResult) return null

  const extracted = analysisResult.extracted_details || {}
  const results = analysisResult.web_search_results || []

  const marketOpportunity = analysisResult.market_opportunity || null
  const marketOpportunityStatus =
    analysisResult.market_opportunity_status || null
  const marketOpportunityError =
    analysisResult.market_opportunity_error || null

  const swotRiskAnalysis = analysisResult.swot_risk_analysis || null
  const swotRiskAnalysisStatus =
    analysisResult.swot_risk_analysis_status || null
  const swotRiskAnalysisError =
    analysisResult.swot_risk_analysis_error || null

  const startupName =
    extracted.startup_name || idea.name || 'Your Startup Idea'

  const industry = extracted.industry || 'Not specified'

  async function handleRetryMarketOpportunity() {
    setIsRetrying(true)
    updateAnalysisResult({ market_opportunity_error: null })

    try {
      const response = await runMarketOpportunity({
        ideaId: analysisResult.idea_id || null,
        extractedDetails: extracted,
        existingWebResults: results,
      })

      updateAnalysisResult({
        market_opportunity: response.market_opportunity,
        market_opportunity_status: response.market_opportunity_status,
        market_opportunity_error: response.error || null,
      })
    } catch (error) {
      updateAnalysisResult({
        market_opportunity: null,
        market_opportunity_status: 'error',
        market_opportunity_error:
          error.message || 'Unable to complete market opportunity analysis.',
      })
    } finally {
      setIsRetrying(false)
    }
  }

  async function handleRetryCompetitorAnalysis() {
    if (!analysisResult.idea_id) {
      setCompetitorError('Idea ID is missing. Please submit your idea again.')
      return
    }

    setIsRetryingCompetitors(true)
    setCompetitorError(null)

    try {
      const response = await runCompetitorAnalysis(analysisResult.idea_id)

      const newCompetitorAnalysis = response.competitor_analysis || null
      const newCompetitorStatus =
        response.competitor_analysis_status || 'completed'

      setCompetitorAnalysis(newCompetitorAnalysis)
      setCompetitorStatus(newCompetitorStatus)
      setCompetitorError(null)

      updateAnalysisResult({
        competitor_analysis: newCompetitorAnalysis,
        competitor_analysis_status: newCompetitorStatus,
        competitor_analysis_error: null,
      })
    } catch (error) {
      setCompetitorStatus('error')
      setCompetitorError(
        error.message || 'Unable to complete competitor analysis.'
      )

      updateAnalysisResult({
        competitor_analysis_status: 'error',
        competitor_analysis_error:
          error.message || 'Unable to complete competitor analysis.',
      })
    } finally {
      setIsRetryingCompetitors(false)
    }
  }

  async function handleGenerateMVP() {
    if (!extracted || Object.keys(extracted).length === 0) {
      setMvpError(
        'Startup idea details are missing. Please submit your idea again.'
      )
      return
    }

    setIsGeneratingMVP(true)
    setMvpError(null)

    try {
      const response = await runMVPRecommendation({
        extractedDetails: extracted,
        marketOpportunity,
        competitorAnalysis,
      })

      setMvpRecommendation(response)

      updateAnalysisResult({
        mvp_recommendation: response,
      })
    } catch (error) {
      console.error('MVP recommendation error:', error)
      setMvpError(
        error.message || 'Unable to generate MVP recommendations.'
      )
    } finally {
      setIsGeneratingMVP(false)
    }
  }

  async function handleRetrySwot() {
    setIsRetryingSwot(true)

    updateAnalysisResult({
      swot_risk_analysis_error: null,
    })

    try {
      const response = await runSwotRiskAnalysis({
        ideaId: analysisResult.idea_id || null,
        extractedDetails: extracted,
        marketOpportunity,
        competitorAnalysis,
        existingSources: [],
        existingWebResults: results,
      })

      updateAnalysisResult({
        swot_risk_analysis: response.swot_risk_analysis,
        swot_risk_analysis_status: response.swot_risk_analysis_status,
        swot_risk_analysis_error: response.error || null,
      })
    } catch (error) {
      updateAnalysisResult({
        swot_risk_analysis: null,
        swot_risk_analysis_status: 'error',
        swot_risk_analysis_error:
          error.message || 'Unable to complete SWOT and risk analysis.',
      })
    } finally {
      setIsRetryingSwot(false)
    }
  }

  return (
    <>
      <div className="page-header">
        <div className="container" style={{ textAlign: 'center' }}>
          <span className="badge badge--teal">Step 3 of 3</span>

          <h1 style={{ color: 'white', marginBottom: 10 }}>
            Market Opportunity & Research Results
          </h1>

          <p style={{ color: 'rgba(255,255,255,0.65)' }}>
            Evidence-based market opportunity analysis, customer segmentation,
            competitor analysis, SWOT analysis, and live Tavily research for{' '}
            {startupName}.
          </p>
        </div>
      </div>

      <div className="section section--sm">
        <div className="container">
          <div className="results-layout">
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
                  {NAV_SECTIONS.map(sec => {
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

                <div
                  style={{
                    marginTop: 14,
                    paddingTop: 14,
                    borderTop: '1px solid var(--color-border)',
                  }}
                >
                  <button
                    type="button"
                    className="btn btn--outline btn--sm w-full"
                    onClick={handleRetryMarketOpportunity}
                    disabled={isRetrying}
                  >
                    <RefreshCw size={14} />
                    {isRetrying ? 'Refreshing…' : 'Refresh Analysis'}
                  </button>
                </div>
              </div>
            </aside>

            <div>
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
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 10,
                      }}
                    >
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

              <MarketOpportunitySection
                marketOpportunity={marketOpportunity}
                status={marketOpportunityStatus}
                errorMessage={marketOpportunityError}
                isLoading={isRetrying}
                onRetry={handleRetryMarketOpportunity}
              />

              <section
                id="competitor-analysis"
                style={{ marginTop: 40, marginBottom: 40 }}
              >
                <CompetitorAnalysisSection
                  analysis={competitorAnalysis}
                  status={competitorStatus}
                  error={competitorError}
                  loading={isRetryingCompetitors}
                  onRerun={handleRetryCompetitorAnalysis}
                />
              </section>

              <section
                id="mvp-recommendations"
                style={{ marginTop: 40, marginBottom: 40 }}
              >
                <MVPRecommendationSection
                  recommendation={mvpRecommendation}
                  loading={isGeneratingMVP}
                  error={mvpError}
                  onGenerate={handleGenerateMVP}
                  canGenerate={Boolean(
                    extracted && Object.keys(extracted).length > 0
                  )}
                />
              </section>

              <section
                id="swot-analysis"
                style={{ marginTop: 40, marginBottom: 40 }}
              >
                <SwotRiskSection
                  swotRiskAnalysis={swotRiskAnalysis}
                  status={swotRiskAnalysisStatus}
                  errorMessage={swotRiskAnalysisError}
                  isLoading={isRetryingSwot}
                  onRetry={handleRetrySwot}
                />
              </section>

              <section
                id="raw-search"
                style={{ marginTop: 40, marginBottom: 40 }}
              >
                <div style={{ marginBottom: 20 }}>
                  <h2>
                    <Search
                      size={22}
                      style={{
                        verticalAlign: 'middle',
                        marginRight: 8,
                      }}
                    />
                    Initial Web Discovery Results
                  </h2>

                  <p style={{ color: 'var(--color-muted)' }}>
                    Initial discovery results retrieved by the Tavily Web
                    Search Agent.
                  </p>
                </div>

                <div
                  className="card"
                  style={{ padding: 20, marginBottom: 20 }}
                >
                  <strong>{results.length}</strong>{' '}
                  initial search results returned by Tavily
                </div>

                {results.length === 0 ? (
                  <div className="sample-notice">
                    <AlertCircle size={18} />
                    <span>
                      No initial web search results were returned. Check the
                      Market Opportunity sources above or retry analysis.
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

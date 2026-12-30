import { Link, useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Award,
  BarChart3,
  BookOpen,
  Compass,
  ExternalLink,
  FileText,
  Globe,
  Layers,
  LayoutGrid,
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
  runSwotRiskAnalysis,
  generateMVPRecommendations,
  generateGTMStrategy,
  generateValidationReport,
} from '../Services/api'

import MarketOpportunitySection from '../components/MarketOpportunitySection'
import CompetitorAnalysisSection from '../components/CompetitorAnalysisSection'
import MVPRecommendationSection from '../components/MVPRecommendationSection'
import GoToMarketSection from '../components/GoToMarketSection'
import SwotRiskSection from '../components/SwotRiskSection'
import ValidationReportSection from '../components/ValidationReportSection'

const NAV_SECTIONS = [
  { id: 'idea-overview', label: 'Startup Idea Overview', icon: Lightbulb },
  { id: 'mo-overview', label: 'Market Overview', icon: Globe },
  { id: 'mo-demand', label: 'Market Demand', icon: TrendingUp },
  { id: 'mo-size', label: 'TAM / SAM / SOM', icon: BarChart3 },
  { id: 'mo-recommended', label: 'Target Segment Pick', icon: Award },
  { id: 'mo-segments', label: 'Customer Segments', icon: Users },
  { id: 'mo-comparison', label: 'Segment Comparison', icon: Layers },
  { id: 'competitor-analysis', label: 'Competitor Analysis', icon: Target },
  { id: 'mo-trends', label: 'Market Trends', icon: Compass },
  { id: 'mo-entry', label: 'Opportunities & Barriers', icon: ShieldAlert },
  { id: 'mo-recommendations', label: 'Recommendations', icon: Target },
  { id: 'mvp-recommendations', label: 'MVP Feature Plan', icon: Rocket },
  { id: 'gtm-strategy', label: 'Go-To-Market Plan', icon: Compass },
  { id: 'swot-analysis', label: 'SWOT & Risk Analysis', icon: LayoutGrid },
  { id: 'validation-report', label: 'Validation Report', icon: FileText },
  { id: 'mo-sources', label: 'Research Sources', icon: BookOpen },
  { id: 'raw-search', label: 'Initial Tavily Search', icon: Search },
]

function canonicalSourceKey(url) {
  if (!url || typeof url !== 'string') return ''
  try {
    const parsed = new URL(url.trim())
    const host = parsed.hostname.toLowerCase().replace(/^www\./, '')
    const path = parsed.pathname.replace(/\/+$/, '')
    return `${host}${path}${parsed.search}`
  } catch {
    return url.trim().replace(/\/+$/, '')
  }
}

function getSourceDomain(url, fallback) {
  if (fallback) return fallback
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return null
  }
}

function conciseSnippet(text, maxLen = 150) {
  if (!text || typeof text !== 'string') return ''
  const cleaned = text
    .replace(/[#*_`>|]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
  if (!cleaned) return ''
  return cleaned.length > maxLen ? `${cleaned.slice(0, maxLen).trimEnd()}…` : cleaned
}

function buildOrganizedSources(marketOpportunity, competitorAnalysis, swotAnalysis) {
  const moSources = marketOpportunity?.sources || []
  const compSources = competitorAnalysis?.sources || []
  const swotRawSources = swotAnalysis?.sources || []

  const metaByUrl = {}
  ;[...moSources, ...compSources, ...swotRawSources].forEach((src) => {
    const key = canonicalSourceKey(src?.url)
    if (key && !metaByUrl[key]) {
      metaByUrl[key] = src
    }
  })

  const collectGroup = (urls, fallbackItems = []) => {
    const seen = new Set()
    const list = []

    const pushItem = (raw) => {
      if (!raw) return
      const url = typeof raw === 'string' ? raw : raw.url
      if (!url) return
      const key = canonicalSourceKey(url)
      if (!key || seen.has(key)) return
      seen.add(key)

      const meta = metaByUrl[key] || {}
      list.push({
        url,
        title: (typeof raw === 'object' && raw.title) || meta.title || getSourceDomain(url) || 'External Source',
        domain: getSourceDomain(url, (typeof raw === 'object' && raw.source) || meta.source),
        content: (typeof raw === 'object' && raw.content) || meta.content || '',
        published_date: (typeof raw === 'object' && raw.published_date) || meta.published_date || null,
        credibility_tier: (typeof raw === 'object' && raw.credibility_tier) || meta.credibility_tier || null,
      })
    }

    urls.forEach(pushItem)
    fallbackItems.forEach(pushItem)
    return list
  }

  // 1. TAM/SAM/SOM Sources
  const marketSize = marketOpportunity?.market_size || {}
  const tamSamSomRefs = []
  ;['tam', 'sam', 'som'].forEach((tier) => {
    const metric = marketSize[tier]
    if (!metric) return
    if (metric.source_url) {
      tamSamSomRefs.push({ url: metric.source_url, title: metric.source_title })
    }
    ;(metric.input_sources || []).forEach((ref) => tamSamSomRefs.push(ref))
  })
  const tamSamSomSources = collectGroup(tamSamSomRefs)

  // 2. Customer Segmentation Evidence
  const segRefs = []
  ;(marketOpportunity?.customer_segments || []).forEach((seg) => {
    if (seg?.willingness_to_pay?.source_url) {
      segRefs.push({ url: seg.willingness_to_pay.source_url })
    }
    ;(seg?.evidence_sources || []).forEach((ref) => segRefs.push(ref))
  })
  ;(marketOpportunity?.recommended_target_segment?.evidence_sources || []).forEach((ref) => segRefs.push(ref))
  const segmentationSources = collectGroup(segRefs)

  // 3. Market Opportunity Research (remaining & overview/demand/trend/entry sources)
  const moRefs = [
    ...(marketOpportunity?.market_overview?.supporting_sources || []),
    ...(marketOpportunity?.market_demand?.evidence_of_demand || []).map((ev) => ({
      url: ev.source_url,
      title: ev.source_title,
      content: ev.claim,
    })),
    ...(marketOpportunity?.market_trends || []).flatMap((t) => t.supporting_sources || []),
    ...(marketOpportunity?.market_opportunities || []).flatMap((f) => f.supporting_sources || []),
    ...(marketOpportunity?.market_barriers || []).flatMap((f) => f.supporting_sources || []),
    ...(marketOpportunity?.recommendations || []).flatMap((r) => r.supporting_sources || []),
  ]
  const marketOpportunitySources = collectGroup(moRefs, moSources)

  // 4. Competitor Research
  const compRefs = [
    ...(competitorAnalysis?.competitors || []).flatMap((c) => [
      ...(c.source_urls || []),
      ...(c.evidence_sources || []),
      c.pricing?.pricing_source_url,
      c.pricing?.source_url,
    ]),
    ...(competitorAnalysis?.market_gaps || []).flatMap((g) => g.source_urls || []),
  ]
  const competitorSources = collectGroup(compRefs, compSources)

  // 5. SWOT & Risk Analysis Research
  const swotRefs = [
    ...(swotAnalysis?.strengths || []).flatMap((item) => item?.evidence_sources || []),
    ...(swotAnalysis?.weaknesses || []).flatMap((item) => item?.evidence_sources || []),
    ...(swotAnalysis?.opportunities || []).flatMap((item) => item?.evidence_sources || []),
    ...(swotAnalysis?.threats || []).flatMap((item) => item?.evidence_sources || []),
    ...(swotAnalysis?.risks || []).flatMap((risk) => risk?.evidence_sources || []),
  ]
  const swotSources = collectGroup(swotRefs, swotRawSources)

  return [
    {
      id: 'src-market-opportunity',
      title: '1. Market Opportunity Research',
      subtitle: 'Industry landscape, demand signals, trends, opportunities, and entry barriers.',
      items: marketOpportunitySources,
    },
    {
      id: 'src-customer-segmentation',
      title: '2. Customer Segmentation Evidence',
      subtitle: 'Sources supporting target customer profiles, needs, and willingness to pay.',
      items: segmentationSources,
    },
    {
      id: 'src-tam-sam-som',
      title: '3. TAM / SAM / SOM Sources',
      subtitle: 'Market reports, population figures, and pricing inputs used for sizing.',
      items: tamSamSomSources,
    },
    {
      id: 'src-competitor',
      title: '4. Competitor Research',
      subtitle: 'Sources verifying competitor products, pricing, and market gaps.',
      items: competitorSources,
    },
    {
      id: 'src-swot',
      title: '5. SWOT & Risk Analysis Research',
      subtitle: 'External evidence supporting strengths, weaknesses, opportunities, threats, and risk findings.',
      items: swotSources,
    },
  ]
}

export default function ResultsPage() {
  const { idea, analysisResult, updateAnalysisResult } = useIdea()
  const navigate = useNavigate()

  const [isRetrying, setIsRetrying] = useState(false)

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
  const [mvpLoading, setMvpLoading] = useState(false)
  const [mvpError, setMvpError] = useState(
    analysisResult?.mvp_recommendation_error || null
  )

  const [gtmData, setGtmData] = useState(
    analysisResult?.gtm_strategy_response || null
  )
  const [gtmLoading, setGtmLoading] = useState(false)
  const [gtmError, setGtmError] = useState(
    analysisResult?.gtm_strategy_error || null
  )

  const [swotAnalysis, setSwotAnalysis] = useState(
    analysisResult?.swot_risk_analysis || null
  )
  const [swotStatus, setSwotStatus] = useState(
    analysisResult?.swot_risk_analysis_status || null
  )
  const [swotError, setSwotError] = useState(
    analysisResult?.swot_risk_analysis_error || null
  )
  const [swotLoading, setSwotLoading] = useState(false)

  const [reportResponse, setReportResponse] = useState(
    analysisResult?.validation_report_response || null
  )
  const [reportLoading, setReportLoading] = useState(false)
  const [reportError, setReportError] = useState(null)
  const [activeSection, setActiveSection] = useState('idea-overview')

  useEffect(() => {
    if (!analysisResult) {
      navigate('/submit')
    }
  }, [analysisResult, navigate])

  useEffect(() => {
    const ids = NAV_SECTIONS.map(s => s.id)
    const elements = ids.map(id => document.getElementById(id)).filter(Boolean)
    if (elements.length === 0 || typeof IntersectionObserver === 'undefined') return

    const visibleMap = new Map()
    const observer = new IntersectionObserver(
      entries => {
        entries.forEach(entry => {
          if (entry.isIntersecting) {
            visibleMap.set(entry.target.id, entry.boundingClientRect.top)
          } else {
            visibleMap.delete(entry.target.id)
          }
        })
        if (visibleMap.size > 0) {
          const ordered = [...visibleMap.entries()].sort((a, b) => Math.abs(a[1]) - Math.abs(b[1]))
          setActiveSection(ordered[0][0])
        }
      },
      { rootMargin: '-90px 0px -55% 0px', threshold: [0, 0.1, 0.25] }
    )

    elements.forEach(el => observer.observe(el))
    return () => observer.disconnect()
  }, [analysisResult, swotAnalysis, reportResponse])

  useEffect(() => {
    setCompetitorAnalysis(analysisResult?.competitor_analysis || null)
    setCompetitorStatus(analysisResult?.competitor_analysis_status || null)
    setCompetitorError(analysisResult?.competitor_analysis_error || null)
    setMvpRecommendation(analysisResult?.mvp_recommendation || null)
    setMvpError(analysisResult?.mvp_recommendation_error || null)
    setGtmData(analysisResult?.gtm_strategy_response || null)
    setGtmError(analysisResult?.gtm_strategy_error || null)
    setSwotAnalysis(analysisResult?.swot_risk_analysis || null)
    setSwotStatus(analysisResult?.swot_risk_analysis_status || null)
    setSwotError(analysisResult?.swot_risk_analysis_error || null)
    setReportResponse(analysisResult?.validation_report_response || null)
  }, [analysisResult])

  if (!analysisResult) return null

  const extracted = analysisResult.extracted_details || {}
  const results = analysisResult.web_search_results || []

  const marketOpportunity = analysisResult.market_opportunity || null
  const marketOpportunityStatus =
    analysisResult.market_opportunity_status || null
  const marketOpportunityError =
    analysisResult.market_opportunity_error || null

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

  const mvpDetailsForRequest = {
    ...extracted,
    startup_name: extracted.startup_name || idea.name || '',
    industry: extracted.industry || idea.industry || '',
    problem: extracted.problem || idea.problem || '',
    solution: extracted.solution || idea.solution || '',
    target_audience: extracted.target_audience || idea.audience || '',
    summary: extracted.summary || idea.description || '',
  }

  const hasValidMVPInputs = Boolean(
    mvpDetailsForRequest.problem?.trim() &&
      mvpDetailsForRequest.solution?.trim() &&
      (mvpDetailsForRequest.target_audience?.trim() ||
        mvpDetailsForRequest.target_customer?.trim()) &&
      (mvpDetailsForRequest.summary?.trim() ||
        mvpDetailsForRequest.idea_text?.trim())
  )

  async function handleGenerateMVPRecommendations() {
    if (mvpLoading) return

    if (!hasValidMVPInputs) {
      setMvpError(
        'Startup idea details (problem, solution, target audience, and summary) are incomplete. Please review or edit your idea details first.'
      )
      return
    }

    setMvpLoading(true)
    setMvpError(null)
    updateAnalysisResult({ mvp_recommendation_error: null })

    try {
      const response = await generateMVPRecommendations({
        extractedDetails: mvpDetailsForRequest,
        customerSegments: marketOpportunity?.customer_segments || null,
        recommendedTargetSegment:
          marketOpportunity?.recommended_target_segment || null,
        marketOpportunity,
        marketDemand: marketOpportunity?.market_demand || null,
        competitorAnalysis,
      })

      setMvpRecommendation(response)
      setMvpError(null)
      updateAnalysisResult({
        mvp_recommendation: response,
        mvp_recommendation_error: null,
      })
    } catch (error) {
      const message =
        error?.message || 'Unable to generate MVP feature recommendations.'
      setMvpError(message)
      updateAnalysisResult({
        mvp_recommendation_error: message,
      })
    } finally {
      setMvpLoading(false)
    }
  }

  async function handleGenerateGTMStrategy() {
    if (gtmLoading) return

    if (!hasValidMVPInputs) {
      setGtmError(
        'Startup idea details (problem, solution, target audience, and summary) are incomplete. Please review or edit your idea details first.'
      )
      return
    }

    setGtmLoading(true)
    setGtmError(null)
    updateAnalysisResult({ gtm_strategy_error: null })

    try {
      const mergedSources = [
        ...(marketOpportunity?.sources || []),
        ...(competitorAnalysis?.sources || []),
        ...(results || []),
      ]

      const response = await generateGTMStrategy({
        ideaId: analysisResult?.idea_id || null,
        extractedDetails: mvpDetailsForRequest,
        marketOverview: marketOpportunity?.market_overview || null,
        marketDemand: marketOpportunity?.market_demand || null,
        marketSize: marketOpportunity?.market_size || null,
        marketOpportunity,
        customerSegments: marketOpportunity?.customer_segments || null,
        recommendedTargetSegment:
          marketOpportunity?.recommended_target_segment || null,
        competitorAnalysis,
        mvpRecommendations: mvpRecommendation?.recommendation_result || mvpRecommendation || null,
        swotAnalysis: swotAnalysis || analysisResult?.swot_analysis || null,
        existingSources: mergedSources.length > 0 ? mergedSources : null,
      })

      setGtmData(response)
      setGtmError(null)
      updateAnalysisResult({
        gtm_strategy_response: response,
        gtm_strategy_error: null,
      })
    } catch (error) {
      const message =
        error?.message || 'Unable to generate Go-To-Market strategy.'
      setGtmError(message)
      updateAnalysisResult({
        gtm_strategy_error: message,
      })
    } finally {
      setGtmLoading(false)
    }
  }

  async function handleRunSwotAnalysis(forceRefresh = false) {
    if (swotLoading) return

    setSwotLoading(true)
    setSwotError(null)
    updateAnalysisResult({ swot_risk_analysis_error: null })

    try {
      const mergedSources = [
        ...(marketOpportunity?.sources || []),
        ...(competitorAnalysis?.sources || []),
      ]

      const response = await runSwotRiskAnalysis({
        ideaId: analysisResult?.idea_id || null,
        extractedDetails: mvpDetailsForRequest,
        marketOpportunity,
        competitorAnalysis,
        existingSources: mergedSources.length > 0 ? mergedSources : null,
        existingWebResults: results.length > 0 ? results : null,
        forceRefresh,
      })

      setSwotAnalysis(response.swot_risk_analysis || null)
      setSwotStatus(response.swot_risk_analysis_status || 'completed')
      setSwotError(null)
      updateAnalysisResult({
        swot_risk_analysis: response.swot_risk_analysis || null,
        swot_risk_analysis_status: response.swot_risk_analysis_status || 'completed',
        swot_risk_analysis_error: null,
      })
    } catch (error) {
      const message =
        error?.message ||
        'SWOT and Risk Analysis is temporarily unavailable. Please try again later.'
      setSwotStatus('error')
      setSwotError(message)
      updateAnalysisResult({
        swot_risk_analysis_status: 'error',
        swot_risk_analysis_error: message,
      })
    } finally {
      setSwotLoading(false)
    }
  }

  async function handleGenerateValidationReport() {
    if (reportLoading) return

    setReportLoading(true)
    setReportError(null)

    try {
      const response = await generateValidationReport({
        ideaId: analysisResult?.idea_id || null,
        extractedDetails: mvpDetailsForRequest,
        marketOpportunity,
        marketOpportunityStatus,
        marketOpportunityError,
        competitorAnalysis,
        competitorAnalysisStatus: competitorStatus,
        competitorAnalysisError: competitorError,
        swotRiskAnalysis: swotAnalysis,
        swotRiskAnalysisStatus: swotStatus,
        swotRiskAnalysisError: swotError,
        mvpRecommendation,
        gtmStrategy: gtmData,
        webSearchResults: results.length > 0 ? results : null,
      })

      setReportResponse(response)
      updateAnalysisResult({ validation_report_response: response })
    } catch (error) {
      setReportError(
        error?.message || 'Unable to generate the startup validation report right now.'
      )
    } finally {
      setReportLoading(false)
    }
  }

  const organizedSourceGroups = buildOrganizedSources(
    marketOpportunity,
    competitorAnalysis,
    swotAnalysis
  )

  return (
    <>
      <div className="page-header">
        <div className="container" style={{ textAlign: 'center' }}>
          <span className="badge badge--teal">
            Step 3 of 3
          </span>

          <h1 style={{ color: 'white', marginBottom: 10 }}>
            Market Opportunity & Research Results
          </h1>

          <p style={{ color: 'rgba(255,255,255,0.65)' }}>
            Evidence-based market opportunity analysis, customer segmentation,
            competitor analysis, and live Tavily research for {startupName}.
          </p>
        </div>
      </div>

      <div className="section section--sm">
        <div className="container">
          <div className="results-layout">

            {/* Sidebar Navigation */}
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
                    const isActive = activeSection === sec.id

                    return (
                      <a
                        key={sec.id}
                        href={`#${sec.id}`}
                        className={`results-nav__item${isActive ? ' active' : ''}`}
                        aria-current={isActive ? 'location' : undefined}
                        onClick={e => {
                          const target = document.getElementById(sec.id)
                          if (target) {
                            e.preventDefault()
                            setActiveSection(sec.id)
                            target.scrollIntoView({ behavior: 'smooth', block: 'start' })
                            window.history.replaceState(null, '', `#${sec.id}`)
                          }
                        }}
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

            {/* Main Analysis Content */}
            <div>

              {/* Startup Idea Overview */}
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

                    <span className="badge badge--teal">
                      {industry}
                    </span>
                  </div>

                  <h3 style={{ marginBottom: 12 }}>
                    {startupName}
                  </h3>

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

              {/* Market Opportunity Analysis */}
              <MarketOpportunitySection
                marketOpportunity={marketOpportunity}
                status={marketOpportunityStatus}
                errorMessage={marketOpportunityError}
                isLoading={isRetrying}
                onRetry={handleRetryMarketOpportunity}
                showSourcesSection={false}
              />

              {/* Competitor Analysis */}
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

              {/* MVP Feature Recommendations */}
              <MVPRecommendationSection
                recommendation={mvpRecommendation}
                loading={mvpLoading}
                error={mvpError}
                onGenerate={handleGenerateMVPRecommendations}
                canGenerate={hasValidMVPInputs}
              />

              {/* Go-To-Market Strategy */}
              <GoToMarketSection
                gtmData={gtmData}
                loading={gtmLoading}
                error={gtmError}
                onGenerate={handleGenerateGTMStrategy}
                canGenerate={hasValidMVPInputs}
              />

              {/* SWOT and Risk Analysis (Milestone 3 / Milestone 4 optimized) */}
              <SwotRiskSection
                swotRiskAnalysis={swotAnalysis}
                status={swotStatus}
                errorMessage={swotError}
                isLoading={swotLoading}
                onRun={() => handleRunSwotAnalysis(false)}
                onRetry={() => handleRunSwotAnalysis(Boolean(swotAnalysis))}
              />

              {/* Dedicated Report Generation Agent (Milestone 4) */}
              <ValidationReportSection
                reportResponse={reportResponse}
                loading={reportLoading}
                error={reportError}
                onGenerate={handleGenerateValidationReport}
                canGenerate={Boolean(mvpDetailsForRequest.startup_name || mvpDetailsForRequest.summary || mvpDetailsForRequest.problem)}
              />

              {/* Organized Evidence & References */}
              <section
                id="mo-sources"
                style={{ marginTop: 40, marginBottom: 40 }}
              >
                <div className="mo-section-header">
                  <div className="mo-section-eyebrow">
                    <BookOpen size={14} />
                    Evidence & References
                  </div>
                  <h2>Organized Research Sources</h2>
                  <p style={{ color: 'var(--color-muted)', marginTop: 4 }}>
                    Verified external sources retrieved during analysis, grouped by research area so you can inspect every claim directly.
                  </p>
                </div>

                <div className="mo-stack" style={{ gap: 24 }}>
                  {organizedSourceGroups.map((group) => (
                    <div key={group.id} id={group.id} className="card sources-category-group">
                      <div className="sources-category-title">
                        <div>
                          <h3 style={{ marginBottom: 2 }}>{group.title}</h3>
                          <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--color-muted)' }}>
                            {group.subtitle}
                          </p>
                        </div>
                        <span className="badge badge--teal">{group.items.length} sources</span>
                      </div>

                      {group.items.length === 0 ? (
                        <p style={{ margin: 0, fontSize: '0.875rem', color: 'var(--color-muted)' }}>
                          No verified external sources were recorded specifically for this category.
                        </p>
                      ) : (
                        <div className="results-two-col">
                          {group.items.map((src, idx) => (
                            <div key={`${src.url}-${idx}`} className="search-result-card">
                              <div className="search-result-card__header">
                                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                                  {src.domain && <span className="tag">{src.domain}</span>}
                                </div>
                                {src.published_date && (
                                  <span style={{ fontSize: '0.75rem', color: 'var(--color-muted)' }}>
                                    {src.published_date}
                                  </span>
                                )}
                              </div>
                              <div className="search-result-card__title">{src.title}</div>
                              {src.content && (
                                <p className="search-result-card__desc">
                                  {conciseSnippet(src.content, 150)}
                                </p>
                              )}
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
                    </div>
                  ))}
                </div>
              </section>

              {/* Initial Tavily Search Results */}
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
                  <strong>{results.length}</strong>
                  {' '}initial search results returned by Tavily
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

              {/* Validate Another Idea */}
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

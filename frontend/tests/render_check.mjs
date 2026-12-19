import assert from 'node:assert/strict'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createRequire } from 'node:module'
import fs from 'node:fs'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const frontendDir = path.resolve(__dirname, '..')
const require = createRequire(path.join(frontendDir, 'package.json'))

const esbuild = require('esbuild')
const React = require('react')
const ReactDOMServer = require('react-dom/server')

const tempBundle = path.join(__dirname, '.tmp_mo_section.mjs')
const tempCompBundle = path.join(__dirname, '.tmp_comp_section.mjs')
const tempMvpBundle = path.join(__dirname, '.tmp_mvp_section.mjs')
const tempGtmBundle = path.join(__dirname, '.tmp_gtm_section.mjs')

try {
  await esbuild.build({
    entryPoints: [path.join(frontendDir, 'src', 'components', 'MarketOpportunitySection.jsx')],
    bundle: true,
    platform: 'node',
    format: 'esm',
    outfile: tempBundle,
    external: ['react', 'react-dom', 'lucide-react'],
    jsx: 'automatic',
  })

  await esbuild.build({
    entryPoints: [path.join(frontendDir, 'src', 'components', 'CompetitorAnalysisSection.jsx')],
    bundle: true,
    platform: 'node',
    format: 'esm',
    outfile: tempCompBundle,
    external: ['react', 'react-dom', 'lucide-react'],
    jsx: 'automatic',
  })

  await esbuild.build({
    entryPoints: [path.join(frontendDir, 'src', 'components', 'MVPRecommendationSection.jsx')],
    bundle: true,
    platform: 'node',
    format: 'esm',
    outfile: tempMvpBundle,
    external: ['react', 'react-dom', 'lucide-react'],
    jsx: 'automatic',
  })

  await esbuild.build({
    entryPoints: [path.join(frontendDir, 'src', 'components', 'GoToMarketSection.jsx')],
    bundle: true,
    platform: 'node',
    format: 'esm',
    outfile: tempGtmBundle,
    external: ['react', 'react-dom', 'lucide-react'],
    jsx: 'automatic',
  })

  const { default: MarketOpportunitySection } = await import(pathToFileURL(tempBundle).href)
  const { default: CompetitorAnalysisSection } = await import(pathToFileURL(tempCompBundle).href)
  const { default: MVPRecommendationSection } = await import(pathToFileURL(tempMvpBundle).href)
  const { default: GoToMarketSection } = await import(pathToFileURL(tempGtmBundle).href)

  // 1. Loading state
  const loadingHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketOpportunitySection, { isLoading: true })
  )
  assert.match(loadingHtml, /Analysing Market Opportunity/)

  // 2. Error state
  const errorHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketOpportunitySection, {
      status: 'error',
      errorMessage: 'Tavily API unavailable',
      onRetry: () => {},
    })
  )
  assert.match(errorHtml, /Market Opportunity Analysis Unavailable/)
  assert.match(errorHtml, /Tavily API unavailable/)
  assert.match(errorHtml, /Retry Market Opportunity Analysis/)

  // 3. Empty state
  const emptyHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketOpportunitySection, {
      marketOpportunity: null,
      onRetry: () => {},
    })
  )
  assert.match(emptyHtml, /Run Market Opportunity Analysis/)

  // 4. Insufficient TAM/SAM/SOM state (no fake chart)
  const insufficientHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketOpportunitySection, {
      status: 'insufficient_data',
      marketOpportunity: {
        status: 'insufficient_data',
        market_overview: { industry: 'AgriTech', market_category: 'Precision Farming', geographic_scope: 'India' },
        market_demand: { evidence_of_demand: [], existing_customer_problems: [], demand_drivers: [], adoption_barriers: [], emerging_opportunities: [] },
        market_size: { tam: null, sam: null, som: null, evidence_status: 'insufficient_data', explanation: 'No reliable numerical sources retrieved.' },
        market_trends: [],
        customer_segments: [],
        market_opportunities: [],
        market_barriers: [],
        recommendations: [],
        sources: [],
        limitations: ['Tavily returned insufficient numerical reports.'],
      },
    })
  )
  assert.match(insufficientHtml, /Insufficient Reliable Data for Numerical Market Sizing/)
  assert.doesNotMatch(insufficientHtml, /Evidence-Backed Market Size Comparison/)

  // 5. Full B2B state with 2 real numeric tiers (renders chart + B2B table + sources)
  const b2bHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketOpportunitySection, {
      status: 'completed',
      marketOpportunity: {
        status: 'completed',
        market_overview: {
          industry: 'FinTech & Compliance',
          market_category: 'Audit Automation SaaS',
          geographic_scope: 'North America',
          current_market_conditions: 'Strong enterprise compliance spend.',
          relevant_trends_summary: 'Automation replacing manual spreadsheets.',
          supporting_sources: ['https://www.gartner.com/en/research/compliance-saas'],
        },
        market_demand: {
          demand_summary: 'Mid-market finance teams spend 18 hrs/week on manual audit prep.',
          evidence_of_demand: [
            {
              claim: '18 hours weekly spent on manual audit evidence.',
              source_title: 'Gartner Compliance SaaS Report',
              source_url: 'https://www.gartner.com/en/research/compliance-saas',
            },
          ],
          existing_customer_problems: ['Manual evidence gathering'],
          demand_drivers: ['SOC2 requirements'],
          adoption_barriers: ['Security review cycles'],
          emerging_opportunities: ['Automated ERP connectors'],
        },
        market_size: {
          tam: {
            value: 12.0,
            display_value: '$12B',
            unit: 'USD billions',
            currency: 'USD',
            year: '2025',
            geographic_scope: 'Global',
            source_title: 'Gartner',
            source_url: 'https://www.gartner.com/en/research/compliance-saas',
            assumptions: 'Global GRC SaaS spend',
            evidence_status: 'supported',
          },
          sam: {
            value: 3.2,
            display_value: '$3.2B',
            unit: 'USD billions',
            currency: 'USD',
            year: '2025',
            geographic_scope: 'North America',
            source_title: 'Gartner',
            source_url: 'https://www.gartner.com/en/research/compliance-saas',
            assumptions: 'North America mid-market slice',
            evidence_status: 'partial',
          },
          som: null,
          currency: 'USD',
          evidence_status: 'partial',
          explanation: 'TAM & SAM grounded in Gartner; SOM omitted.',
        },
        market_trends: [
          {
            title: 'Continuous Compliance Monitoring',
            category: 'technology_change',
            description: 'Shift from annual spreadsheets to automated checks.',
            impact: 'positive',
            supporting_sources: ['https://www.gartner.com/en/research/compliance-saas'],
          },
        ],
        customer_segments: [
          {
            segment_name: 'Mid-Market SaaS Controllers',
            business_model_type: 'B2B',
            segment_description: 'Finance leaders at 50-500 employee SaaS firms.',
            customer_profile: { industry_and_org_size: 'SaaS, 50-500 employees' },
            needs: ['Automated audit trails'],
            pain_points: ['Manual evidence spreadsheets'],
            existing_alternatives: ['Spreadsheets'],
            buying_motivations: ['Faster SOC2 sign-off'],
            willingness_to_pay: { assessment: '$500-$1,500/mo', evidence_status: 'supported', source_url: 'https://www.gartner.com/en/research/compliance-saas' },
            estimated_attractiveness: 'High',
            attractiveness_explanation: 'Strong ROI',
            evidence_sources: [{ title: 'Gartner', url: 'https://www.gartner.com/en/research/compliance-saas' }],
          },
          {
            segment_name: 'Boutique Accounting Firms',
            business_model_type: 'B2B',
            segment_description: 'External audit advisors serving startups.',
            customer_profile: { industry_and_org_size: 'Accounting, 10-50 employees' },
            needs: ['Client portal'],
            pain_points: ['Chasing client documents'],
            existing_alternatives: ['Email & Drive'],
            buying_motivations: ['Higher client capacity'],
            willingness_to_pay: { assessment: 'Insufficient evidence', evidence_status: 'insufficient_data' },
            estimated_attractiveness: 'Medium',
            attractiveness_explanation: 'Channel partner potential',
            evidence_sources: [],
          },
        ],
        recommended_target_segment: {
          segment_name: 'Mid-Market SaaS Controllers',
          rationale: 'Direct budget owner with acute weekly pain.',
          key_advantages: ['Short procurement cycle'],
          initial_go_to_market_focus: 'Series A-C SaaS companies',
          evidence_sources: [],
        },
        market_opportunities: [{ title: 'ERP API Integrations', description: 'Direct accounting sync.', level: 'High', regulatory_concern: false, supporting_sources: [] }],
        market_barriers: [{ title: 'SOC2 Security Scrutiny', description: 'Vendors must pass security reviews.', level: 'Medium', regulatory_concern: true, supporting_sources: [] }],
        market_entry_assessment: { regulatory_concerns: ['Data residency'], market_uncertainties: ['Enterprise sales cycle'], recommended_entry_approach: 'Start with Series A SaaS firms.' },
        recommendations: [{ title: 'Build NetSuite & QuickBooks sync first', action: 'Prioritize ERP connectors', rationale: 'Eliminates manual CSV exports', priority: 'High' }],
        sources: [{ title: 'Gartner Compliance SaaS Report', url: 'https://www.gartner.com/en/research/compliance-saas', content: 'Mid-market finance teams spend 18 hours weekly.', source: 'gartner.com', published_date: '2025-02-10', credibility_tier: 'research_org' }],
        limitations: [],
      },
    })
  )

  assert.match(b2bHtml, /Market Size Comparison/)
  assert.match(b2bHtml, /\$12B/)
  assert.match(b2bHtml, /\$3\.2B/)
  assert.match(b2bHtml, /Mid-Market SaaS Controllers/)
  assert.match(b2bHtml, /Side-by-Side Customer Segment Matrix/)
  assert.match(b2bHtml, /Regulatory/)
  assert.match(b2bHtml, /Research Org/)

  // 6. CompetitorAnalysisSection loading, error, and full render checks
  const compLoadingHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, { loading: true })
  )
  assert.match(compLoadingHtml, /Analysing Competitors/)

  const compErrorHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, {
      status: 'error',
      error: 'Groq API timeout',
      onRerun: () => {},
    })
  )
  assert.match(compErrorHtml, /Competitor Analysis Unavailable/)
  assert.match(compErrorHtml, /Groq API timeout/)
  assert.match(compErrorHtml, /Retry Competitor Analysis/)

  const compFullHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, {
      status: 'partial',
      onRerun: () => {},
      analysis: {
        status: 'partial',
        competitors: [
          {
            company: 'Vanta',
            competitor_type: 'Direct',
            description: 'Automated security compliance platform.',
            products: ['Vanta Compliance'],
            features: ['SOC2 Monitoring', 'ERP Integrations'],
            target_customers: 'Mid-market SaaS teams',
            strengths: ['Large integration catalog'],
            weaknesses: ['Higher annual pricing'],
            pricing: {
              starting_price: 10000,
              currency: 'USD',
              pricing_model: 'Annual subscription',
              pricing_details: 'Reported starting at $10,000/year',
              pricing_source_url: 'https://www.gartner.com/en/research/compliance-saas',
              verification_status: 'unverified',
            },
            source_urls: ['https://www.gartner.com/en/research/compliance-saas'],
          },
        ],
        comparison: [
          {
            competitor: 'Vanta',
            competitor_type: 'Direct',
            products: ['Vanta Compliance'],
            features: ['SOC2 Monitoring', 'ERP Integrations'],
            target_customers: 'Mid-market SaaS teams',
            positioning: 'Enterprise-ready security compliance automation.',
            comparison_with_idea: 'Vanta focuses on SOC2 security while AuditPulse targets finance teams.',
          },
        ],
        market_gaps: [
          {
            gap: 'Lack of native accounting ledger reconciliation in compliance tools',
            affected_customers: 'Mid-market controllers',
            evidence: 'Controllers spend 18 hours/week reconciling evidence manually.',
            confidence: 'low',
            source_urls: ['https://www.gartner.com/en/research/compliance-saas'],
          },
        ],
        differentiation_opportunities: [
          {
            opportunity: 'Direct ERP-to-Audit Evidence Sync',
            explanation: 'Automate financial evidence directly from ERP ledgers.',
            target_customers: 'Mid-market SaaS Controllers',
            rationale: 'Directly addresses manual spreadsheet prep.',
            supporting_gap: 'Lack of native accounting ledger reconciliation in compliance tools',
            future_extension: false,
          },
        ],
        sources: [
          {
            title: 'Gartner Compliance SaaS Report',
            url: 'https://www.gartner.com/en/research/compliance-saas',
            content: 'Mid-market compliance pricing and workflows.',
            source: 'gartner.com',
          },
        ],
        limitations: ['Third-party pricing remains unverified.'],
      },
    })
  )

  assert.match(compFullHtml, /Vanta/)
  assert.match(compFullHtml, /Side-by-Side Feature &amp; Positioning Matrix/)
  assert.match(compFullHtml, /Pricing &amp; Verification Summary/)
  assert.match(compFullHtml, /Unverified/)
  assert.match(compFullHtml, /Hypothesis · Requires Validation/)
  assert.match(compFullHtml, /Direct ERP-to-Audit Evidence Sync/)
  assert.match(compFullHtml, /Competitor Evidence Sources/)
  assert.match(compFullHtml, /Third-party pricing remains unverified/)

  // 7. MVPRecommendationSection initial, error+retry, and result checks
  const mvpReadyHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MVPRecommendationSection, { onGenerate: () => {}, canGenerate: true })
  )
  assert.match(mvpReadyHtml, /Generate MVP Recommendations/)

  const mvpErrorHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MVPRecommendationSection, {
      error: 'Startup idea details are incomplete: problem',
      onGenerate: () => {},
      canGenerate: true,
    })
  )
  assert.match(mvpErrorHtml, /Recommendation generation failed/)
  assert.match(mvpErrorHtml, /Try Again/)
  assert.doesNotMatch(mvpErrorHtml, /Ready to discover your MVP/)

  const mvpFullHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MVPRecommendationSection, {
      onGenerate: () => {},
      recommendation: {
        status: 'completed',
        recommendation_result: {
          mvp_objective: 'Launch core audit workflow.',
          core_problem: 'Manual evidence prep.',
          value_proposition: 'Automated ERP sync.',
          target_customer: 'Mid-market controllers',
          features: [
            {
              feature_name: 'ERP Evidence Sync',
              description: 'Sync trial balance and GL entries.',
              category: 'Core',
              priority: 'Must-have',
              estimated_complexity: 'Medium',
              mvp_inclusion: true,
            },
          ],
          development_roadmap: {
            phase_1: { features: ['ERP Evidence Sync'] },
            phase_2: { features: [] },
            phase_3: { features: [] },
          },
          customer_validation_plan: {
            target_testers: ['5 controllers'],
            testing_activities: ['SOC2 prep trial'],
            feedback_to_collect: ['Hours saved'],
            success_indicators: ['50% time reduction'],
          },
          excluded_features: [],
          assumptions: ['Controllers use NetSuite'],
          limitations: ['Single ERP in v1'],
          dependencies: ['ERP OAuth'],
        },
      },
    })
  )
  assert.match(mvpFullHtml, /ERP Evidence Sync/)
  assert.match(mvpFullHtml, /Development Roadmap/)
  assert.match(mvpFullHtml, /Regenerate Recommendations/)

  // 8. GoToMarketSection CTA, loading, error, and full 8-section render checks
  const gtmReadyHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(GoToMarketSection, { onGenerate: () => {}, canGenerate: true })
  )
  assert.match(gtmReadyHtml, /Generate Go-To-Market Strategy/)

  const gtmLoadingHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(GoToMarketSection, { loading: true })
  )
  assert.match(gtmLoadingHtml, /Building Your Go-To-Market Strategy/)

  const gtmErrorHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(GoToMarketSection, { error: 'Groq rate limit', onGenerate: () => {}, canGenerate: true })
  )
  assert.match(gtmErrorHtml, /Go-To-Market Strategy Unavailable/)
  assert.match(gtmErrorHtml, /Try Again/)

  const gtmFullHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(GoToMarketSection, {
      onGenerate: () => {},
      gtmData: {
        status: 'completed',
        gtm_strategy: {
          status: 'completed',
          market_positioning: {
            positioning_statement: 'For urban clinics, MediQueue cuts waiting-room chaos.',
            unique_value_proposition: 'WhatsApp-native queue alerts.',
            customer_problem: 'Uncertain wait times.',
            main_differentiators: ['No app download needed'],
            competitive_positioning: 'Lighter than EHR suites.',
            brand_messaging: 'Know your turn before you leave.',
          },
          first_customer_acquisition: {
            recommended_initial_segment: 'Specialty Clinics',
            ideal_early_adopter_profile: '2-5 doctor clinics',
            customer_characteristics: ['High OPD volume'],
            customer_pain_points: ['Crowded waiting rooms'],
            why_target_first: 'Fast owner sign-off',
            where_and_how_to_reach: ['Clinic walk-ins'],
            initial_validation_approach: '14-day pilot',
          },
          customer_acquisition_channels: [
            {
              channel: 'Direct Clinic Outreach',
              target_audience: 'Clinic owners',
              suitability_reason: 'Fast demo feedback',
              implementation_approach: 'Visit 20 local clinics',
              cost_level: 'Low',
              priority: 'High',
              success_metric: 'Pilot conversions',
            },
          ],
          marketing_strategy: {
            initial_launch_campaign: '30-Day Zero-Chaos Waiting Room',
            core_messaging: 'Cut reception phone calls.',
            marketing_objectives: ['Onboard 10 clinics'],
            content_themes: ['Patient wait-time guides'],
            campaign_ideas: ['Clinic case study'],
            marketing_priorities: ['Local proof'],
          },
          launch_roadmap: {
            pre_launch: { phase_label: 'Pre-Launch', timeline: 'Days 1-30', tasks: ['Build pilot'], deliverables: ['Demo'], success_criteria: ['5 pilots'] },
            launch: { phase_label: 'Launch', timeline: 'Days 31-60', tasks: ['Go live'], deliverables: ['Case study'], success_criteria: ['300 bookings'] },
            post_launch: { phase_label: 'Post-Launch', timeline: 'Days 61-90', tasks: ['Referrals'], deliverables: ['Playbook'], success_criteria: ['10 clinics'] },
          },
          budget_and_resources: {
            budget_categories: [{ category: 'WhatsApp API', suggested_allocation: '35% (estimate)', rationale: 'Alerts' }],
            human_resources: ['Founder'],
            technical_resources: ['FastAPI + WhatsApp'],
            low_cost_alternatives: ['Manual onboarding'],
            assumptions: ['Bootstrapped'],
            estimate_disclaimer: 'Planning estimates only.',
          },
          kpis_and_measurement: [
            { metric: 'CAC', meaning: 'Cost per clinic', why_it_matters: 'Sustainability', how_to_measure: 'Spend / clinics', monitoring_frequency: 'Monthly' },
          ],
          risks_and_contingency: [
            { category: 'Adoption', risk: 'Paper fallback', evidence_basis: 'Assumption', mitigation_strategy: '10-sec check-in', contingency_action: 'On-site help' },
          ],
          sources: [{ title: 'Clinic Report', url: 'https://example.com/clinic', source: 'example.com' }],
          assumptions: ['Clinics use WhatsApp'],
          limitations: ['No EHR integration yet'],
        },
      },
    })
  )
  assert.match(gtmFullHtml, /1\. Market Positioning/)
  assert.match(gtmFullHtml, /Direct Clinic Outreach/)
  assert.match(gtmFullHtml, /30 \/ 60 \/ 90-Day Launch Plan/)
  assert.match(gtmFullHtml, /Planning estimates only/)
  assert.match(gtmFullHtml, /CAC/)
  assert.match(gtmFullHtml, /Key Launch Risks/)

  console.log('ALL FRONTEND RENDER CHECKS PASSED (MarketOpportunity + CompetitorAnalysis + MVPRecommendation + GoToMarket)')
} finally {
  if (fs.existsSync(tempBundle)) {
    fs.unlinkSync(tempBundle)
  }
  if (fs.existsSync(tempCompBundle)) {
    fs.unlinkSync(tempCompBundle)
  }
  if (fs.existsSync(tempMvpBundle)) {
    fs.unlinkSync(tempMvpBundle)
  }
  if (fs.existsSync(tempGtmBundle)) {
    fs.unlinkSync(tempGtmBundle)
  }
}

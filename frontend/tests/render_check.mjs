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

const bundles = []

async function loadComponent(fileName) {
  const outfile = path.join(__dirname, `.tmp_${fileName}.mjs`)
  bundles.push(outfile)
  await esbuild.build({
    entryPoints: [path.join(frontendDir, 'src', 'components', `${fileName}.jsx`)],
    bundle: true,
    platform: 'node',
    format: 'esm',
    outfile,
    external: ['react', 'react-dom', 'lucide-react'],
    jsx: 'automatic',
  })
  const loaded = await import(pathToFileURL(outfile).href)
  return loaded.default
}

try {
  const MarketOpportunitySection = await loadComponent('MarketOpportunitySection')
  const MarketAnalysisSection = await loadComponent('MarketAnalysisSection')
  const CompetitorAnalysisSection = await loadComponent('CompetitorAnalysisSection')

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

  assert.match(b2bHtml, /Evidence-Backed Market Size Comparison/)
  assert.match(b2bHtml, /\$12B/)
  assert.match(b2bHtml, /\$3\.2B/)
  assert.match(b2bHtml, /Mid-Market SaaS Controllers/)
  assert.match(b2bHtml, /Side-by-Side Customer Segment Matrix/)
  assert.match(b2bHtml, /Regulatory/)
  assert.match(b2bHtml, /Research Org/)

  const populatedAnalysis = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketAnalysisSection, {
      marketAnalysis: {
        market_insights: [{ category: 'Demand', title: 'AI tutoring demand', snippet: 'Students want adaptive plans.', source: 'EdSurge', sourceUrl: 'https://example.com/insight' }],
        existing_solutions: [{ company: 'Quizlet', title: 'Quizlet Learn', description: 'Practice sets.', whyMatters: 'Adjacent study habit.', sourceUrl: 'https://quizlet.com' }],
        research_signals: [{ label: 'Exam stress', desc: 'Recurring search theme.', strength: 'High' }],
      },
    })
  )
  assert.match(populatedAnalysis, /Market Insights/)
  assert.match(populatedAnalysis, /AI tutoring demand/)
  assert.match(populatedAnalysis, /Quizlet/)
  assert.match(populatedAnalysis, /Research Signals/)

  const emptyAnalysis = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketAnalysisSection, {
      marketAnalysis: { market_insights: [], existing_solutions: [], research_signals: [] },
    })
  )
  assert.match(emptyAnalysis, /No market analysis evidence was returned for this submission/)

  const missingAnalysis = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MarketAnalysisSection, { marketAnalysis: null, isStale: true })
  )
  assert.match(missingAnalysis, /No market analysis is available for this submission/)
  assert.match(missingAnalysis, /reflects the original submission/)

  const competitorLoading = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, { isLoading: true })
  )
  assert.match(competitorLoading, /Analysing competitors/)

  const competitorError = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, {
      status: 'error',
      errorMessage: 'Tavily competitor failure',
      onRerun: () => {},
    })
  )
  assert.match(competitorError, /Competitor Analysis Unavailable/)
  assert.match(competitorError, /Tavily competitor failure/)
  assert.match(competitorError, /Rerun competitor analysis/)

  const competitorEmpty = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, { onRerun: () => {} })
  )
  assert.match(competitorEmpty, /Run competitor analysis/)

  const supportedCompetitor = {
    name: 'Quizlet',
    category: 'direct',
    description: 'Study practice product.',
    website: 'https://quizlet.com',
    pricing: {
      summary: '$7.99 per month',
      evidence_status: 'supported',
      source_url: 'https://quizlet.com/pricing',
    },
    evidence_sources: [{ title: 'Quizlet pricing', url: 'https://quizlet.com/pricing' }],
  }

  const completedHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, {
      status: 'completed',
      competitorAnalysis: {
        status: 'completed',
        competitors: [supportedCompetitor],
        comparison_rows: [{ dimension: 'Audience', cells: [{ competitor_name: 'Quizlet', value: 'Students' }] }],
        competitive_gaps: ['Weak adaptive planning'],
        threats: ['Large existing user base'],
        recommendations: [{ title: 'Lead with adaptation', action: 'Show the weekly plan difference.', priority: 'High' }],
        sources: [{ title: 'Quizlet pricing', url: 'https://quizlet.com/pricing', content: 'Plus is $7.99 per month.' }],
        limitations: [],
      },
    })
  )
  assert.match(completedHtml, /Quizlet/)
  assert.match(completedHtml, /Source-supported/)
  assert.match(completedHtml, /https:\/\/quizlet.com\/pricing/)
  assert.match(completedHtml, /Competitor Comparison/)
  assert.doesNotMatch(completedHtml, /Unverified/)

  const partialHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, {
      status: 'partial',
      isStale: true,
      competitorAnalysis: {
        status: 'partial',
        competitors: [{
          name: 'Anki',
          description: 'Flashcard tool.',
          pricing: { summary: 'About $25 once.', evidence_status: 'partial', source_url: 'https://apps.ankiweb.net' },
        }],
        comparison_rows: [],
        limitations: ['Pricing page was incomplete.'],
        sources: [],
      },
    })
  )
  assert.match(partialHtml, /Partial competitor coverage/)
  assert.match(partialHtml, /Partially supported/)
  assert.match(partialHtml, /https:\/\/apps.ankiweb.net/)
  assert.match(partialHtml, /may reflect an earlier Market Opportunity result/)
  assert.match(partialHtml, /No grounded comparison is available/)

  const insufficientHtmlCompetitor = ReactDOMServer.renderToStaticMarkup(
    React.createElement(CompetitorAnalysisSection, {
      status: 'insufficient_data',
      competitorAnalysis: {
        status: 'insufficient_data',
        competitors: [{
          name: 'RemNote',
          description: 'Notes and flashcards.',
          pricing: {
            summary: 'The page mentions $999 beside an unrelated sentence.',
            evidence_status: 'insufficient_data',
            source_url: 'https://example.com/unrelated',
          },
        }],
        comparison_rows: [],
        limitations: ['No pricing context was verified.'],
        sources: [],
      },
    })
  )
  assert.match(insufficientHtmlCompetitor, /Insufficient competitor evidence/)
  assert.match(insufficientHtmlCompetitor, /Unverified/)
  assert.match(insufficientHtmlCompetitor, /\$999/)
  assert.doesNotMatch(insufficientHtmlCompetitor, /Source-supported/)
  assert.doesNotMatch(insufficientHtmlCompetitor, /Partially supported/)
  assert.doesNotMatch(insufficientHtmlCompetitor, /https:\/\/example.com\/unrelated/)
  assert.doesNotMatch(insufficientHtmlCompetitor, /confirmed/)

  console.log('ALL FRONTEND RENDER CHECKS PASSED (market opportunity, market analysis, competitor states, pricing labels)')
} finally {
  for (const bundle of bundles) {
    if (fs.existsSync(bundle)) {
      fs.unlinkSync(bundle)
    }
  }
}

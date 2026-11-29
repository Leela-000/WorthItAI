
import { Link, useNavigate } from 'react-router-dom'
import { useEffect } from 'react'
import {
  ArrowLeft,
  ExternalLink,
  TrendingUp,
  Building2,
  Activity,
  Search,
  Lightbulb,
  Globe,
  AlertCircle,
  CheckCircle,
  BarChart3,
  Sparkles,
  RefreshCw,
} from 'lucide-react'

import { useIdea } from '../data/IdeaContext'

export default function ResultsPage() {
  const { idea, analysisResult } = useIdea()
  const navigate = useNavigate()

  useEffect(() => {
    if (!analysisResult) {
      navigate('/submit')
    }
  }, [analysisResult, navigate])

  if (!analysisResult) return null

  const extracted = analysisResult.extracted_details || {}
  const results = analysisResult.web_search_results || []

  const startupName =
    extracted.startup_name || idea.name || 'Your Startup Idea'

  const industry = extracted.industry || 'Not specified'

  return (
    <>
      <div className="page-header">
        <div className="container" style={{ textAlign: 'center' }}>
          <span className="badge badge--teal">
            Step 3 of 3
          </span>

          <h1 style={{ color: 'white', marginBottom: 10 }}>
            Market Research Results
          </h1>

          <p style={{ color: 'rgba(255,255,255,0.65)' }}>
            Live web research based on your startup idea.
          </p>
        </div>
      </div>

      <div className="section section--sm">
        <div className="container">

          {/* Idea overview */}
          <section style={{ marginBottom: 32 }}>
            <div className="card" style={{ padding: 28 }}>
              <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: 10,
                marginBottom: 16
              }}>
                <Lightbulb color="var(--color-teal)" />
                <h2 style={{ margin: 0 }}>Your Startup Idea</h2>
              </div>

              <h3>{startupName}</h3>

              <span className="badge badge--teal">
                {industry}
              </span>

              <p style={{ marginTop: 16 }}>
                {extracted.summary || idea.description}
              </p>

              <p>
                <strong>Problem:</strong>{' '}
                {extracted.problem || 'Not available'}
              </p>

              <p>
                <strong>Solution:</strong>{' '}
                {extracted.solution || 'Not available'}
              </p>

              <p>
                <strong>Target Audience:</strong>{' '}
                {extracted.target_audience || 'Not available'}
              </p>
            </div>
          </section>

          {/* Tavily search results */}
          <section style={{ marginBottom: 40 }}>
            <div style={{ marginBottom: 20 }}>
              <h2>
                <Search
                  size={22}
                  style={{ verticalAlign: 'middle', marginRight: 8 }}
                />
                Live Market & Competitor Search
              </h2>

              <p style={{ color: 'var(--color-muted)' }}>
                Information retrieved by the Tavily Web Search Agent.
              </p>
            </div>

            <div className="card" style={{ padding: 20, marginBottom: 20 }}>
              <strong>{results.length}</strong>
              {' '}search results returned by Tavily
            </div>

            {results.length === 0 ? (
              <div className="sample-notice">
                <AlertTriangle size={18} />
                <span>
                  No web search results were returned. Please try again
                  or check the Tavily API configuration.
                </span>
              </div>
            ) : (
              <div style={{
                display: 'flex',
                flexDirection: 'column',
                gap: 16
              }}>
                {results.map((item, index) => (
                  <div
                    className="card"
                    key={item.url || index}
                    style={{ padding: 24 }}
                  >
                    <h3 style={{ marginBottom: 10 }}>
                      {item.title || 'Untitled search result'}
                    </h3>

                    <p style={{
                      color: 'var(--color-text-light)',
                      lineHeight: 1.7
                    }}>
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

          <div className="card card--navy" style={{
            padding: 28,
            textAlign: 'center'
          }}>
            <h3 style={{ color: 'white' }}>
              Want to validate another idea?
            </h3>

            <Link to="/submit" className="btn btn--primary">
              Validate a New Idea
              <ArrowRight size={16} />
            </Link>
          </div>

        </div>
      </div>
    </>
  )
}
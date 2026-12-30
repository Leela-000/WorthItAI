import { useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  RefreshCw,
} from 'lucide-react'

import { downloadValidationReportPdf } from '../Services/api'

function statusBadgeStyle(status) {
  if (status === 'completed') {
    return { background: 'var(--color-success-bg)', color: 'var(--color-success)' }
  }
  if (status === 'partial' || status === 'insufficient_data' || status === 'rate_limited') {
    return { background: 'var(--color-amber-light)', color: 'var(--color-amber)' }
  }
  if (status === 'unavailable') {
    return { background: 'var(--color-surface-alt)', color: 'var(--color-muted)' }
  }
  return { background: 'var(--color-error-bg)', color: 'var(--color-error)' }
}

function formatModuleStatus(status) {
  const labels = {
    completed: 'Included',
    partial: 'Included (Partial)',
    insufficient_data: 'Limited Evidence',
    unavailable: 'Not Run Yet',
    rate_limited: 'AI Limit Reached',
    error: 'Needs Retry',
  }
  return labels[(status || '').toLowerCase()] || (status || 'Not Run').replace('_', ' ')
}

export default function ValidationReportSection({
  reportResponse,
  loading,
  error,
  onGenerate,
  canGenerate = true,
}) {
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState('')
  const [downloadSuccess, setDownloadSuccess] = useState('')

  const report = reportResponse?.report || null
  const pdfUrl = reportResponse?.pdf_download_url || ''

  async function handleDownloadPdf() {
    if (!pdfUrl || downloading) return
    setDownloading(true)
    setDownloadError('')
    setDownloadSuccess('')
    try {
      const filename = await downloadValidationReportPdf(
        pdfUrl,
        `WorthItAI_Validation_Report_${reportResponse?.report_id || 'latest'}.pdf`
      )
      setDownloadSuccess(`Downloaded ${filename}`)
    } catch (err) {
      setDownloadError(err?.message || 'Could not download the PDF report.')
    } finally {
      setDownloading(false)
    }
  }

  return (
    <section id="validation-report" style={{ marginTop: 40, marginBottom: 40 }}>
      <div className="card report-hero-card">
        <div className="report-hero-card__top">
          <div>
            <div className="mo-section-eyebrow" style={{ marginBottom: 6 }}>
              <FileText size={14} />
              Milestone 4 · Report Generation Agent
            </div>
            <h2 style={{ marginBottom: 6 }}>Startup Validation Report (Color PDF)</h2>
            <p style={{ margin: 0, color: 'var(--color-muted)', maxWidth: 640 }}>
              Compiles your completed Market Opportunity, TAM/SAM/SOM, Customer Segmentation, Competitor, SWOT & Risk, MVP, and Go-To-Market results into a polished, downloadable color PDF — without rerunning any AI agent.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
            <button
              type="button"
              className="btn btn--primary"
              onClick={onGenerate}
              disabled={loading || !canGenerate}
            >
              {loading ? (
                <>
                  <RefreshCw size={15} className="report-spin" />
                  Generating Report…
                </>
              ) : report ? (
                <>
                  <RefreshCw size={15} />
                  Regenerate Report
                </>
              ) : (
                <>
                  <FileText size={15} />
                  Generate Startup Validation Report
                </>
              )}
            </button>

            {report && pdfUrl && (
              <button
                type="button"
                className="btn btn--outline"
                onClick={handleDownloadPdf}
                disabled={downloading}
              >
                <Download size={15} />
                {downloading ? 'Preparing PDF…' : 'Download Color PDF'}
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="mo-banner mo-banner--warn" style={{ marginTop: 16 }}>
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>
              <strong>Report Generation Failed</strong>
              <p style={{ margin: '4px 0 0' }}>{error}</p>
            </div>
          </div>
        )}

        {downloadError && (
          <div className="mo-banner mo-banner--warn" style={{ marginTop: 12 }}>
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>{downloadError}</span>
          </div>
        )}

        {downloadSuccess && (
          <div className="report-success-note" style={{ marginTop: 12 }}>
            <CheckCircle2 size={16} />
            <span>{downloadSuccess}</span>
          </div>
        )}

        {report && (
          <div className="report-preview">
            <div className="report-preview__meta">
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <CheckCircle2 size={18} color="var(--color-success)" />
                <strong>{report.report_title}</strong>
                <span className="mo-status-chip" style={statusBadgeStyle(report.status)}>
                  {report.status === 'completed' ? 'Full Report' : 'Consolidated Report'}
                </span>
              </div>
              <span style={{ fontSize: '0.8rem', color: 'var(--color-muted)' }}>
                Generated {report.generated_at} · {report.research_resources?.length || 0} cited sources · {report.charts?.length || 0} chart(s)
              </span>
            </div>

            {report.unavailable_sections?.length > 0 && (
              <div className="mo-banner mo-banner--info" style={{ marginTop: 12 }}>
                <AlertTriangle size={17} style={{ flexShrink: 0, marginTop: 2 }} />
                <span>
                  <strong>Unavailable sections clearly flagged in the PDF:</strong>{' '}
                  {report.unavailable_sections.join(', ')}. No data was fabricated to fill missing sections.
                </span>
              </div>
            )}

            <div className="report-module-grid">
              {(report.module_statuses || []).map(mod => (
                <div key={mod.module} className="report-module-pill">
                  <span style={{ fontWeight: 600, color: 'var(--color-navy)', fontSize: '0.84rem' }}>
                    {mod.module}
                  </span>
                  <span className="mo-status-chip" style={statusBadgeStyle(mod.status)}>
                    {formatModuleStatus(mod.status)}
                  </span>
                </div>
              ))}
            </div>

            <div className="report-summary-box">
              <h4 style={{ marginTop: 0, marginBottom: 8 }}>Executive Summary Preview</h4>
              <p style={{ margin: '0 0 8px', fontSize: '0.9rem' }}>
                {report.executive_summary?.short_description}
              </p>
              <div className="mo-two-col">
                <div>
                  <strong style={{ fontSize: '0.82rem', color: 'var(--color-teal)' }}>Key Findings</strong>
                  <ul className="report-bullet-list">
                    {(report.executive_summary?.key_findings || []).map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <strong style={{ fontSize: '0.82rem', color: 'var(--color-amber)' }}>Important Concerns</strong>
                  <ul className="report-bullet-list">
                    {(report.executive_summary?.important_concerns || []).map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>

            {(report.research_resources?.length || 0) > 0 && (
              <details className="report-details">
                <summary>
                  Preview Cited Research Resources ({report.research_resources.length})
                </summary>
                <div className="report-resources-list">
                  {report.research_resources.slice(0, 12).map((src, idx) => (
                    <div key={`${src.url}-${idx}`} className="report-resource-item">
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mo-source-link"
                      >
                        {src.title}
                        <ExternalLink size={12} />
                      </a>
                      {src.summary && (
                        <p style={{ margin: '2px 0 0', fontSize: '0.8rem', color: 'var(--color-muted)' }}>
                          {src.summary}
                        </p>
                      )}
                    </div>
                  ))}
                  {report.research_resources.length > 12 && (
                    <p style={{ margin: '6px 0 0', fontSize: '0.8rem', color: 'var(--color-muted)' }}>
                      +{report.research_resources.length - 12} more clickable sources included inside the downloaded PDF.
                    </p>
                  )}
                </div>
              </details>
            )}
          </div>
        )}
      </div>
    </section>
  )
}

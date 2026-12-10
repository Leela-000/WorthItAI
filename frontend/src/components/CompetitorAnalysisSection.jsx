import React from "react";

export default function CompetitorAnalysisSection({
  analysis,
  status,
  error,
  loading,
  onRerun,
}) {
  if (loading) {
    return (
      <section className="rounded-xl border p-6">
        <h2 className="text-xl font-semibold">Competitor Analysis</h2>
        <p className="mt-3">Analyzing competitors. Please wait...</p>
      </section>
    );
  }

  const competitors = analysis?.competitors || [];
  const marketGaps = analysis?.market_gaps || [];
  const opportunities = analysis?.differentiation_opportunities || [];
  const limitations = analysis?.limitations || [];

  return (
    <section className="space-y-6 rounded-xl border p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold">Competitor Analysis</h2>
          <p className="mt-1 text-sm text-gray-500">
            Understand competitors, market gaps, and differentiation opportunities.
          </p>
        </div>

        <button
          onClick={onRerun}
          disabled={loading}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          Run Again
        </button>
      </div>

      {status && (
        <p className="text-sm">
          Status: <strong>{status}</strong>
        </p>
      )}

      {error && (
        <div className="rounded-lg bg-red-50 p-4 text-red-700">
          {error}
        </div>
      )}

      {competitors.length > 0 ? (
        <div>
          <h3 className="mb-3 text-lg font-semibold">Identified Competitors</h3>

          <div className="grid gap-4 md:grid-cols-2">
            {competitors.map((competitor, index) => (
              <div key={index} className="rounded-lg border p-4">
                <h4 className="text-lg font-semibold">
                  {competitor.company || "Unnamed Competitor"}
                </h4>

                <p className="mt-1 text-sm text-indigo-600">
                  {competitor.competitor_type || "Competitor"}
                </p>

                <p className="mt-3 text-sm">
                  {competitor.description || "No description available."}
                </p>

                {competitor.website && (
                  <a
                    href={competitor.website}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-block text-sm text-blue-600 underline"
                  >
                    Visit Website
                  </a>
                )}

                <div className="mt-3">
                  <strong className="text-sm">Products</strong>
                  <p className="text-sm">
                    {(competitor.products || []).join(", ") || "Not available"}
                  </p>
                </div>

                <div className="mt-3">
                  <strong className="text-sm">Strengths</strong>
                  <ul className="ml-5 list-disc text-sm">
                    {(competitor.strengths || []).map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>

                <div className="mt-3">
                  <strong className="text-sm">Weaknesses</strong>
                  <ul className="ml-5 list-disc text-sm">
                    {(competitor.weaknesses || []).map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>

                <div className="mt-3">
                  <strong className="text-sm">Pricing</strong>
                  <p className="text-sm">
                    {competitor.pricing?.pricing_details || "Pricing not available"}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-gray-500">No competitor information available yet.</p>
      )}

      {marketGaps.length > 0 && (
        <div>
          <h3 className="mb-3 text-lg font-semibold">Market Gaps</h3>
          <div className="space-y-3">
            {marketGaps.map((gap, index) => (
              <div key={index} className="rounded-lg border p-4">
                <h4 className="font-semibold">{gap.gap}</h4>
                <p className="mt-1 text-sm">{gap.evidence}</p>
                <p className="mt-1 text-sm text-gray-500">
                  Affected customers: {gap.affected_customers || "Not specified"}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {opportunities.length > 0 && (
        <div>
          <h3 className="mb-3 text-lg font-semibold">
            Differentiation Opportunities
          </h3>
          <div className="space-y-3">
            {opportunities.map((item, index) => (
              <div key={index} className="rounded-lg border p-4">
                <h4 className="font-semibold">{item.opportunity}</h4>
                <p className="mt-1 text-sm">{item.explanation}</p>
                <p className="mt-1 text-sm text-gray-500">
                  Target customers: {item.target_customers || "Not specified"}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {limitations.length > 0 && (
        <div className="rounded-lg bg-yellow-50 p-4">
          <h3 className="font-semibold">Limitations</h3>
          <ul className="ml-5 mt-2 list-disc text-sm">
            {limitations.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
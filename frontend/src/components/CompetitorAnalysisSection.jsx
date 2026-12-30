import React from "react";

const toArray = (value) => (Array.isArray(value) ? value : []);

const displayValue = (value, fallback = "Not available") => {
  if (value === null || value === undefined || value === "") {
    return fallback;
  }
  return value;
};

const parseAnalysis = (input) => {
  if (!input) return null;

  let data = input;

  if (typeof data === "string") {
    try {
      data = JSON.parse(data);
    } catch {
      return null;
    }
  }

  if (data?.result_json) data = data.result_json;

  if (typeof data === "string") {
    try {
      data = JSON.parse(data);
    } catch {
      return null;
    }
  }

  if (data?.result && typeof data.result === "object") {
    data = data.result;
  }

  if (data?.analysis && typeof data.analysis === "object") {
    data = data.analysis;
  }

  return data;
};

const getStatusLabel = (status) => {
  const labels = {
    completed: "Completed",
    partial: "Partially completed",
    insufficient_data: "Insufficient data",
  };

  return labels[status] || "Not available";
};

const getStatusClass = (status) => {
  const classes = {
    completed: "bg-green-100 text-green-800",
    partial: "bg-yellow-100 text-yellow-800",
    insufficient_data: "bg-gray-100 text-gray-700",
  };

  return classes[status] || "bg-gray-100 text-gray-700";
};

function SectionHeader({ title, description }) {
  return (
    <div className="mb-4">
      <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
      {description && (
        <p className="mt-1 text-sm text-gray-500">{description}</p>
      )}
    </div>
  );
}

function DetailList({
  title,
  items,
  emptyMessage = "No information available.",
}) {
  const values = toArray(items).filter(
    (item) => item !== null && item !== undefined && item !== ""
  );

  return (
    <div>
      {title && (
        <h4 className="mb-2 text-sm font-semibold text-gray-800">{title}</h4>
      )}

      {values.length > 0 ? (
        <ul className="list-disc space-y-1 pl-5 text-sm text-gray-700">
          {values.map((item, index) => (
            <li key={index}>
              {typeof item === "string"
                ? item
                : displayValue(item?.title || item?.description)}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-gray-500">{emptyMessage}</p>
      )}
    </div>
  );
}

function SourceLinks({ sources }) {
  const validSources = toArray(sources).filter(
    (source) =>
      source &&
      typeof source.url === "string" &&
      source.url.trim()
  );

  if (!validSources.length) {
    return (
      <p className="text-sm text-gray-500">No research sources available.</p>
    );
  }

  return (
    <div className="space-y-3">
      {validSources.map((source, index) => (
        <div
          key={`${source.url}-${index}`}
          className="rounded-lg border border-gray-200 p-3"
        >
          <a
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-blue-600 hover:underline"
          >
            {displayValue(source.title, source.url)} ↗
          </a>

          {source.source && (
            <p className="mt-1 text-xs text-gray-500">
              Source: {source.source}
            </p>
          )}

          {source.published_date && (
            <p className="text-xs text-gray-500">
              Published: {source.published_date}
            </p>
          )}

          {source.content && (
            <p className="mt-2 text-sm text-gray-600">
              {source.content}
            </p>
          )}

          {source.credibility_tier && (
            <span className="mt-2 inline-block rounded-full bg-gray-100 px-2 py-1 text-xs text-gray-600">
              {source.credibility_tier}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

function CompetitorCard({ competitor, index }) {
  const pricing = competitor.pricing || {};

  const categoryLabels = {
    direct: "Direct competitor",
    indirect: "Indirect competitor",
    substitute: "Substitute",
  };

  const evidenceLabels = {
    supported: "Supported",
    partial: "Partially supported",
    insufficient_data: "Insufficient evidence",
  };

  return (
    <article className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-lg font-semibold text-gray-900">
          {index + 1}. {displayValue(competitor.name, "Unnamed competitor")}
        </h4>

        <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
          {categoryLabels[competitor.category] || "Competitor"}
        </span>
      </div>

      <p className="mb-3 text-sm text-gray-700">
        {displayValue(competitor.description)}
      </p>

      {competitor.website && (
        <a
          href={competitor.website}
          target="_blank"
          rel="noopener noreferrer"
          className="mb-3 inline-block text-sm text-blue-600 hover:underline"
        >
          Visit website ↗
        </a>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <h5 className="mb-1 text-sm font-semibold text-gray-800">
            Target customers
          </h5>
          <p className="text-sm text-gray-600">
            {displayValue(competitor.target_customers)}
          </p>
        </div>

        <div>
          <h5 className="mb-1 text-sm font-semibold text-gray-800">
            Pricing information
          </h5>

          <p className="text-sm text-gray-600">
            {displayValue(pricing.summary)}
          </p>

          <span className="mt-2 inline-block rounded-full bg-gray-100 px-2 py-1 text-xs text-gray-600">
            {evidenceLabels[pricing.evidence_status] ||
              "Evidence status unavailable"}
          </span>

          {pricing.source_url && (
            <a
              href={pricing.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 block text-xs text-blue-600 hover:underline"
            >
              View pricing source ↗
            </a>
          )}
        </div>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <DetailList title="Key features" items={competitor.key_features} />
        <DetailList title="Strengths" items={competitor.strengths} />
        <DetailList title="Weaknesses" items={competitor.weaknesses} />

        <div>
          <h5 className="mb-2 text-sm font-semibold text-gray-800">
            Differentiation compared with your idea
          </h5>
          <p className="text-sm text-gray-700">
            {displayValue(competitor.differentiation_vs_idea)}
          </p>
        </div>
      </div>

      {toArray(competitor.evidence_sources).length > 0 && (
        <div className="mt-4 border-t border-gray-100 pt-4">
          <h5 className="mb-2 text-sm font-semibold text-gray-800">
            Competitor evidence
          </h5>
          <SourceLinks sources={competitor.evidence_sources} />
        </div>
      )}
    </article>
  );
}

function ComparisonSection({ rows }) {
  const validRows = toArray(rows);

  if (!validRows.length) {
    return (
      <p className="text-sm text-gray-500">
        No supported competitor comparison is available.
      </p>
    );
  }

  const competitorNames = [
    ...new Set(
      validRows.flatMap((row) =>
        toArray(row.cells).map((cell) => cell.competitor_name)
      )
    ),
  ];

  return (
    <div className="overflow-x-auto rounded-lg border border-gray-200">
      <table className="w-full min-w-[500px] border-collapse text-left text-sm">
        <thead className="bg-gray-50">
          <tr>
            <th className="border-b border-gray-200 p-3 font-semibold text-gray-800">
              Comparison dimension
            </th>

            {competitorNames.map((name, index) => (
              <th
                key={`${name}-${index}`}
                className="border-b border-gray-200 p-3 font-semibold text-gray-800"
              >
                {name}
              </th>
            ))}
          </tr>
        </thead>

        <tbody>
          {validRows.map((row, rowIndex) => {
            const cellMap = new Map(
              toArray(row.cells).map((cell) => [
                cell.competitor_name,
                cell.value,
              ])
            );

            return (
              <tr key={`${row.dimension}-${rowIndex}`}>
                <td className="border-b border-gray-100 bg-gray-50 p-3 font-medium text-gray-800">
                  {row.dimension}
                </td>

                {competitorNames.map((name, cellIndex) => (
                  <td
                    key={`${name}-${cellIndex}`}
                    className="border-b border-gray-100 p-3 text-gray-700"
                  >
                    {displayValue(cellMap.get(name))}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function RecommendationCard({ recommendation }) {
  const priorityClasses = {
    High: "bg-red-100 text-red-700",
    Medium: "bg-yellow-100 text-yellow-700",
    Low: "bg-green-100 text-green-700",
  };

  return (
    <div className="rounded-lg border border-gray-200 p-4">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-semibold text-gray-900">
          {recommendation.title}
        </h4>

        <span
          className={`rounded-full px-2 py-1 text-xs font-medium ${
            priorityClasses[recommendation.priority] ||
            "bg-gray-100 text-gray-700"
          }`}
        >
          {recommendation.priority || "Medium"} priority
        </span>
      </div>

      <p className="text-sm text-gray-700">
        {displayValue(recommendation.action)}
      </p>
    </div>
  );
}

export default function CompetitorAnalysisSection({
  analysis,
  status,
  error,
  loading = false,
  onRerun,
}) {
  const result = parseAnalysis(analysis);
  const effectiveStatus = status || result?.status;

  if (loading) {
    return (
      <div className="rounded-xl border border-gray-200 bg-white p-6 text-center">
        <p className="text-sm text-gray-600">
          Researching competitors and analysing available evidence...
        </p>
      </div>
    );
  }

  if (effectiveStatus === "error" || (!result && error)) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-5">
        <h3 className="font-semibold text-red-800">
          Competitor analysis could not be completed
        </h3>

        <p className="mt-2 text-sm text-red-700">
          {typeof error === "string"
            ? error
            : error?.message || "An unexpected error occurred."}
        </p>

        {onRerun && (
          <button
            type="button"
            onClick={onRerun}
            className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
          >
            Retry analysis
          </button>
        )}
      </div>
    );
  }

  if (!result) {
    return (
      <div className="rounded-xl border border-gray-200 bg-white p-6">
        <p className="text-sm text-gray-600">
          No competitor analysis is available yet.
        </p>

        {onRerun && (
          <button
            type="button"
            onClick={onRerun}
            className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Run competitor analysis
          </button>
        )}
      </div>
    );
  }

  const competitors = toArray(result.competitors);
  const recommendations = toArray(result.recommendations);

  const directCount = competitors.filter(
    (item) => item.category === "direct"
  ).length;

  const indirectCount = competitors.filter(
    (item) => item.category === "indirect"
  ).length;

  const substituteCount = competitors.filter(
    (item) => item.category === "substitute"
  ).length;

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-bold text-gray-900">
              Competitor Analysis
            </h2>
            <p className="mt-1 text-sm text-gray-500">
              Competitor discovery, evidence review and competitive positioning.
            </p>
          </div>

          <span
            className={`rounded-full px-3 py-1 text-sm font-medium ${getStatusClass(
              effectiveStatus
            )}`}
          >
            {getStatusLabel(effectiveStatus)}
          </span>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
          {[
            ["Total competitors", competitors.length],
            ["Direct competitors", directCount],
            ["Indirect competitors", indirectCount],
            ["Substitutes", substituteCount],
          ].map(([label, value]) => (
            <div key={label} className="rounded-lg bg-gray-50 p-4">
              <p className="text-2xl font-bold text-gray-900">{value}</p>
              <p className="text-xs text-gray-500">{label}</p>
            </div>
          ))}
        </div>

        {onRerun && (
          <button
            type="button"
            onClick={onRerun}
            className="mt-5 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Rerun competitor analysis
          </button>
        )}
      </section>

      <section>
        <SectionHeader
          title="Identified Competitors"
          description="Companies and alternatives identified through available research."
        />

        {competitors.length > 0 ? (
          <div className="space-y-4">
            {competitors.map((competitor, index) => (
              <CompetitorCard
                key={`${competitor.name}-${index}`}
                competitor={competitor}
                index={index}
              />
            ))}
          </div>
        ) : (
          <p className="rounded-lg bg-gray-50 p-4 text-sm text-gray-600">
            No sufficiently supported competitors were identified in the retrieved research.
          </p>
        )}
      </section>

      <section>
        <SectionHeader
          title="Competitor Comparison"
          description="Comparison across the dimensions returned by the research agent."
        />
        <ComparisonSection rows={result.comparison_rows} />
      </section>

      <section>
        <SectionHeader
          title="Identified Competitive Gaps"
          description="Potential unmet needs or areas where existing solutions may be limited."
        />
        <DetailList
          items={result.competitive_gaps}
          emptyMessage="No sufficiently supported competitive gaps were identified."
        />
      </section>

      <section>
        <SectionHeader
          title="Competitive Threats"
          description="Potential risks arising from existing competitors and alternatives."
        />
        <DetailList
          items={result.threats}
          emptyMessage="No specific competitive threats were returned."
        />
      </section>

      <section>
        <SectionHeader
          title="Differentiation Recommendations"
          description="Suggested actions to strengthen your startup's competitive position."
        />

        {recommendations.length > 0 ? (
          <div className="space-y-3">
            {recommendations.map((recommendation, index) => (
              <RecommendationCard
                key={`${recommendation.title}-${index}`}
                recommendation={recommendation}
              />
            ))}
          </div>
        ) : (
          <p className="text-sm text-gray-500">
            No recommendations are currently available.
          </p>
        )}
      </section>

      <section>
        <SectionHeader
          title="Research Sources"
          description="External sources retrieved during competitor research."
        />
        <SourceLinks sources={result.sources} />
      </section>

      {(toArray(result.limitations).length > 0 ||
        toArray(result.research_queries_used).length > 0) && (
        <section className="rounded-xl border border-gray-200 bg-white p-5">
          <SectionHeader
            title="Research Notes"
            description="Limitations and queries associated with this analysis."
          />

          {toArray(result.limitations).length > 0 && (
            <div className="mb-5">
              <DetailList title="Limitations" items={result.limitations} />
            </div>
          )}

          {toArray(result.research_queries_used).length > 0 && (
            <DetailList
              title="Research queries used"
              items={result.research_queries_used}
            />
          )}
        </section>
      )}
    </div>
  );
}

import {
  AlertCircle,
  CheckCircle2,
  Lightbulb,
  RefreshCw,
  Rocket,
  Sparkles,
  Target,
  Users,
} from "lucide-react";

const colors = {
  primary: "#6D5CE8",
  primaryLight: "#F1EFFF",
  text: "#202033",
  muted: "#73738A",
  border: "#E8E7F0",
  background: "#FFFFFF",
  green: "#16865B",
};

function getPriorityColor(priority) {
  const value = String(priority || "").toLowerCase();

  if (value.includes("must")) {
    return {
      background: "#FCE8E8",
      color: "#C0392B",
    };
  }

  if (value.includes("should")) {
    return {
      background: "#FFF3DB",
      color: "#A66A00",
    };
  }

  return {
    background: "#EAF0FF",
    color: "#405DB5",
  };
}

// Safely convert values into displayable text.
function safeText(value, fallback = "Not provided") {
  if (value === null || value === undefined || value === "") {
    return fallback;
  }

  if (typeof value === "string" || typeof value === "number") {
    return String(value);
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  if (Array.isArray(value)) {
    return value.map((item) => safeText(item, "")).filter(Boolean).join(", ");
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return fallback;
}

function InfoCard({ title, children, icon: Icon }) {
  return (
    <div
      style={{
        background: colors.background,
        border: `1px solid ${colors.border}`,
        borderRadius: 14,
        padding: 20,
        marginBottom: 18,
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 9,
          marginBottom: 14,
        }}
      >
        {Icon && <Icon size={19} color={colors.primary} />}

        <h3
          style={{
            margin: 0,
            color: colors.text,
            fontSize: 16,
            fontWeight: 700,
          }}
        >
          {title}
        </h3>
      </div>

      {children}
    </div>
  );
}

function MVPRecommendationSection({
  recommendation,
  loading = false,
  error = null,
  onGenerate,
  canGenerate = true,
}) {
  const result =
    recommendation?.recommendation_result || recommendation;

  const features = Array.isArray(result?.features)
    ? result.features
    : [];

  const roadmap =
    result?.development_roadmap &&
    typeof result.development_roadmap === "object"
      ? result.development_roadmap
      : {};

  const validationPlan =
    result?.customer_validation_plan &&
    typeof result.customer_validation_plan === "object"
      ? result.customer_validation_plan
      : {};

  const excludedFeatures = Array.isArray(result?.excluded_features)
    ? result.excluded_features
    : [];

  const hasResult =
    result &&
    typeof result === "object" &&
    Object.keys(result).length > 0 &&
    Array.isArray(result.features);

  const roadmapPhases = ["phase_1", "phase_2", "phase_3"];

  return (
    <section
      id="mvp-recommendations"
      style={{
        width: "100%",
        margin: "30px 0",
        fontFamily: "inherit",
        color: colors.text,
        scrollMarginTop: 84,
      }}
    >
      {/* Header */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 12,
          marginBottom: 20,
        }}
      >
        <div
          style={{
            width: 46,
            height: 46,
            borderRadius: 13,
            background: colors.primaryLight,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <Rocket size={24} color={colors.primary} />
        </div>

        <div>
          <h2
            style={{
              margin: 0,
              fontSize: 23,
              fontWeight: 750,
            }}
          >
            MVP Feature Recommendations
          </h2>

          <p
            style={{
              margin: "5px 0 0",
              color: colors.muted,
              fontSize: 13,
            }}
          >
            Identify the essential features to build your first viable product.
          </p>
        </div>
      </div>

      {/* Generate Button */}
      {!hasResult && !loading && !error && (
        <div
          style={{
            padding: 28,
            border: `1px solid ${colors.border}`,
            borderRadius: 16,
            background: "#FAF9FF",
            textAlign: "center",
          }}
        >
          <Sparkles
            size={34}
            color={colors.primary}
            style={{ marginBottom: 12 }}
          />

          <h3 style={{ margin: "0 0 8px" }}>
            Ready to discover your MVP?
          </h3>

          <p
            style={{
              color: colors.muted,
              fontSize: 14,
              marginBottom: 20,
            }}
          >
            Generate a prioritized feature roadmap based on your startup idea,
            market opportunity, and competitor analysis.
          </p>

          <button
            onClick={onGenerate}
            disabled={!canGenerate || loading}
            style={{
              border: "none",
              borderRadius: 9,
              padding: "12px 22px",
              background: colors.primary,
              color: "#FFFFFF",
              fontWeight: 650,
              fontSize: 14,
              cursor: canGenerate ? "pointer" : "not-allowed",
              opacity: canGenerate ? 1 : 0.6,
            }}
          >
            <Sparkles
              size={16}
              style={{
                verticalAlign: "middle",
                marginRight: 8,
              }}
            />
            Generate MVP Recommendations
          </button>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div
          style={{
            padding: 35,
            textAlign: "center",
            border: `1px solid ${colors.border}`,
            borderRadius: 14,
          }}
        >
          <RefreshCw
            size={30}
            color={colors.primary}
            style={{
              animation: "mvp-spin 1.5s linear infinite",
            }}
          />

          <p style={{ fontWeight: 600 }}>
            Analyzing your startup idea...
          </p>

          <p style={{ color: colors.muted, fontSize: 13 }}>
            Generating feature priorities and your MVP roadmap.
          </p>

          <style>
            {`
              @keyframes mvp-spin {
                from { transform: rotate(0deg); }
                to { transform: rotate(360deg); }
              }
            `}
          </style>
        </div>
      )}

      {/* Error */}
      {error && !loading && (
        <div
          style={{
            padding: 18,
            border: "1px solid #F2C5C5",
            borderRadius: 12,
            background: "#FFF5F5",
            color: "#B42318",
          }}
        >
          <div
            style={{
              display: "flex",
              gap: 9,
              alignItems: "center",
              marginBottom: 8,
              fontWeight: 700,
            }}
          >
            <AlertCircle size={19} />
            Recommendation generation failed
          </div>

          <p style={{ fontSize: 13, margin: "0 0 14px" }}>
            {safeText(error)}
          </p>

          <button
            onClick={onGenerate}
            disabled={!canGenerate}
            style={{
              padding: "9px 15px",
              border: "none",
              borderRadius: 8,
              background: "#B42318",
              color: "#FFFFFF",
              cursor: canGenerate ? "pointer" : "not-allowed",
            }}
          >
            Try Again
          </button>
        </div>
      )}

      {/* Results */}
      {hasResult && !loading && (
        <>
          {/* Summary */}
          <InfoCard title="MVP Overview" icon={Target}>
            <p style={{ lineHeight: 1.7, fontSize: 14 }}>
              {safeText(result.mvp_objective, "No MVP objective provided.")}
            </p>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
                gap: 14,
                marginTop: 18,
              }}
            >
              {[
                ["Core Problem", result.core_problem],
                ["Value Proposition", result.value_proposition],
                ["Target Customer", result.target_customer],
              ].map(([title, value]) => (
                <div key={title}>
                  <small style={{ color: colors.muted }}>{title}</small>

                  <p style={{ fontSize: 13, lineHeight: 1.6 }}>
                    {safeText(value)}
                  </p>
                </div>
              ))}
            </div>
          </InfoCard>

          {/* Recommended Features */}
          <InfoCard title="Recommended MVP Features" icon={Lightbulb}>
            {features.length === 0 ? (
              <p>No feature recommendations available.</p>
            ) : (
              <div style={{ display: "grid", gap: 14 }}>
                {features.map((feature, index) => {
                  const priorityStyle = getPriorityColor(feature.priority);

                  return (
                    <div
                      key={index}
                      style={{
                        border: `1px solid ${colors.border}`,
                        borderRadius: 11,
                        padding: 16,
                      }}
                    >
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          flexWrap: "wrap",
                          gap: 10,
                        }}
                      >
                        <h4 style={{ margin: 0, fontSize: 15 }}>
                          {index + 1}. {safeText(feature.feature_name)}
                        </h4>

                        <span
                          style={{
                            background: priorityStyle.background,
                            color: priorityStyle.color,
                            padding: "5px 10px",
                            borderRadius: 20,
                            fontSize: 11,
                            fontWeight: 700,
                          }}
                        >
                          {safeText(feature.priority, "Unspecified")}
                        </span>
                      </div>

                      <p
                        style={{
                          color: colors.muted,
                          fontSize: 13,
                          lineHeight: 1.6,
                        }}
                      >
                        {safeText(feature.description)}
                      </p>

                      <div
                        style={{
                          display: "flex",
                          flexWrap: "wrap",
                          gap: 8,
                          marginBottom: 10,
                        }}
                      >
                        <span
                          style={{
                            background: "#F2F1F8",
                            padding: "5px 9px",
                            borderRadius: 6,
                            fontSize: 11,
                          }}
                        >
                          Category: {safeText(feature.category, "N/A")}
                        </span>

                        <span
                          style={{
                            background: "#F2F1F8",
                            padding: "5px 9px",
                            borderRadius: 6,
                            fontSize: 11,
                          }}
                        >
                          Complexity: {safeText(feature.estimated_complexity, "N/A")}
                        </span>

                        <span
                          style={{
                            background: "#F2F1F8",
                            padding: "5px 9px",
                            borderRadius: 6,
                            fontSize: 11,
                          }}
                        >
                          MVP: {safeText(feature.mvp_inclusion, "N/A")}
                        </span>
                      </div>

                      {feature.customer_value && (
                        <p style={{ fontSize: 12 }}>
                          <strong>Customer Value:</strong>{" "}
                          {safeText(feature.customer_value)}
                        </p>
                      )}

                      {feature.reason && (
                        <p style={{ fontSize: 12 }}>
                          <strong>Reason:</strong> {safeText(feature.reason)}
                        </p>
                      )}

                      {feature.differentiation_value && (
                        <p style={{ fontSize: 12 }}>
                          <strong>Differentiation:</strong>{" "}
                          {safeText(feature.differentiation_value)}
                        </p>
                      )}

                      {feature.implementation_considerations && (
                        <p style={{ fontSize: 12 }}>
                          <strong>Implementation:</strong>{" "}
                          {safeText(feature.implementation_considerations)}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </InfoCard>

          {/* Prioritization */}
          {result.prioritization_summary && (
            <InfoCard title="Feature Prioritization" icon={CheckCircle2}>
              <p style={{ fontSize: 14, lineHeight: 1.7 }}>
                {safeText(result.prioritization_summary)}
              </p>
            </InfoCard>
          )}

          {/* Development Roadmap */}
          <InfoCard title="Development Roadmap" icon={Rocket}>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
                gap: 14,
              }}
            >
              {roadmapPhases.map((phase, index) => {
                const phaseData = roadmap[phase];

                const phaseFeatures = Array.isArray(phaseData)
                  ? phaseData
                  : Array.isArray(phaseData?.features)
                    ? phaseData.features
                    : [];

                return (
                  <div
                    key={phase}
                    style={{
                      padding: 15,
                      background: "#F8F7FF",
                      borderRadius: 10,
                      borderTop: `3px solid ${colors.primary}`,
                    }}
                  >
                    <strong>Phase {index + 1}</strong>

                    {phaseFeatures.length > 0 ? (
                      <ul
                        style={{
                          paddingLeft: 18,
                          marginTop: 12,
                          marginBottom: 0,
                        }}
                      >
                        {phaseFeatures.map((feature, featureIndex) => (
                          <li
                            key={featureIndex}
                            style={{
                              fontSize: 13,
                              lineHeight: 1.8,
                              marginBottom: 6,
                            }}
                          >
                            {safeText(feature)}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p style={{ fontSize: 13, color: colors.muted }}>
                        No features assigned yet.
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          </InfoCard>

          {/* Customer Validation */}
          <InfoCard title="Customer Validation Plan" icon={Users}>
            {[
              ["Target Testers", validationPlan.target_testers],
              ["Testing Activities", validationPlan.testing_activities],
              ["Feedback to Collect", validationPlan.feedback_to_collect],
              ["Success Indicators", validationPlan.success_indicators],
            ].map(([title, value]) => (
              <div key={title} style={{ marginBottom: 14 }}>
                <strong style={{ fontSize: 13 }}>{title}</strong>

                <p
                  style={{
                    fontSize: 13,
                    color: colors.muted,
                    lineHeight: 1.6,
                    marginTop: 5,
                  }}
                >
                  {safeText(value)}
                </p>
              </div>
            ))}
          </InfoCard>

          {/* Excluded Features */}
          {excludedFeatures.length > 0 && (
            <InfoCard title="Features to Exclude Initially">
              <ul style={{ paddingLeft: 20 }}>
                {excludedFeatures.map((item, index) => (
                  <li
                    key={index}
                    style={{
                      fontSize: 13,
                      lineHeight: 1.8,
                    }}
                  >
                    {typeof item === "string"
                      ? item
                      : safeText(
                          item?.feature_name || item?.name || item?.title || item
                        )}
                  </li>
                ))}
              </ul>
            </InfoCard>
          )}

          {/* Assumptions, Limitations and Dependencies */}
          {[
            ["Assumptions", result.assumptions],
            ["Limitations", result.limitations],
            ["Dependencies", result.dependencies],
          ].map(([title, value]) => (
            value !== undefined &&
            value !== null && (
              <InfoCard key={title} title={title}>
                {Array.isArray(value) ? (
                  <ul style={{ paddingLeft: 20 }}>
                    {value.map((item, index) => (
                      <li
                        key={index}
                        style={{
                          fontSize: 13,
                          lineHeight: 1.8,
                        }}
                      >
                        {safeText(item)}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p style={{ fontSize: 13, lineHeight: 1.7 }}>
                    {safeText(value)}
                  </p>
                )}
              </InfoCard>
            )
          ))}

          {/* Regenerate */}
          <div style={{ textAlign: "right", marginTop: 20 }}>
            <button
              onClick={onGenerate}
              disabled={loading || !canGenerate}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 8,
                padding: "11px 18px",
                border: `1px solid ${colors.primary}`,
                borderRadius: 9,
                background: "#FFFFFF",
                color: colors.primary,
                fontWeight: 650,
                cursor: "pointer",
              }}
            >
              <RefreshCw size={16} />
              Regenerate Recommendations
            </button>
          </div>
        </>
      )}
    </section>
  );
}

export default MVPRecommendationSection;
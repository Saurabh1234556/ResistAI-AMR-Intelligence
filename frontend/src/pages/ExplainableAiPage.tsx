import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Info } from "lucide-react";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable } from "@/components/DataTable";
import { ErrorState, LoadingState } from "@/components/StateViews";
import { useAntibioticXai, useXaiOverview } from "@/hooks/useResistAiApi";

const ANTIBIOTICS = [
  "ampicillin",
  "ciprofloxacin",
  "gentamicin",
  "trimethoprim-sulfamethoxazole",
  "tetracycline",
  "ceftriaxone",
  "amoxicillin-clavulanic acid",
  "meropenem",
];

export function ExplainableAiPage() {
  const [abx, setAbx] = useState("ampicillin");
  const xaiOverview = useXaiOverview();
  const abxXai = useAntibioticXai(abx);

  if (xaiOverview.isLoading || abxXai.isLoading) return <LoadingState label="Loading Phase 3.3 SHAP explanations..." />;
  if (xaiOverview.isError) return <ErrorState message={xaiOverview.error.message} />;
  if (abxXai.isError) return <ErrorState message={abxXai.error.message} />;

  const data = abxXai.data;
  const stabilityRows = xaiOverview.data?.fold_stability ?? [];

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-2.5 rounded-lg border border-cyan-200 bg-cyan-50/80 px-4 py-3 text-xs text-cyan-950 dark:border-cyan-800 dark:bg-cyan-950/40 dark:text-cyan-200">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-600" />
        <span>
          <strong>Attribution Notice:</strong>{" "}
          {data?.attribution_disclaimer ??
            "SHAP values quantify predictive feature attribution within the trained model, not biological causation."}
        </span>
      </div>

      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-4 py-4">
          <div className="flex flex-wrap gap-2">
            {ANTIBIOTICS.map((a) => (
              <button
                key={a}
                type="button"
                onClick={() => setAbx(a)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                  abx === a
                    ? "border-cyan-600 bg-cyan-600 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                }`}
              >
                {a}
                {a === "meropenem" ? " (exploratory)" : ""}
              </button>
            ))}
          </div>
          {data && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge variant={data.validation_tier === "exploratory_only" ? "warning" : "cyan"}>
                {data.validation_tier}
              </Badge>
              <Badge>{data.feature_block} / {data.model_name}</Badge>
              <span className="text-slate-500">{data.explainer_method}</span>
            </div>
          )}
        </CardContent>
      </Card>

      {data && (
        <>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Top 15 Genomic Features by Mean |SHAP| ({data.antibiotic})</CardTitle>
              </CardHeader>
              <CardContent className="h-96">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.top_features.slice(0, 15)} layout="vertical" margin={{ left: 60, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis dataKey="feature_name" type="category" width={140} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="mean_abs_shap" fill="#0891b2" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>5-Fold BioProject-Grouped Explanation Stability</CardTitle>
              </CardHeader>
              <CardContent className="h-96">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stabilityRows} margin={{ bottom: 40, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="antibiotic" angle={-25} textAnchor="end" interval={0} tick={{ fontSize: 10 }} />
                    <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="top10_jaccard_mean" name="Top-10 Jaccard" fill="#0891b2" />
                    <Bar dataKey="spearman_rho_mean" name="Spearman Rho" fill="#6366f1" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Biological Feature Annotations (ReferenceGeneCatalog)</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                rows={data.biological_annotations as unknown as Record<string, unknown>[]}
                searchPlaceholder="Search feature or product..."
                columns={[
                  { key: "feature_name", label: "Feature" },
                  { key: "feature_category", label: "Category" },
                  { key: "product_name", label: "Catalog Product" },
                  { key: "amr_class", label: "AMR Class" },
                  { key: "interpretation_caveat", label: "Caveat" },
                ]}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Representative Isolate Local Explanations ({data.antibiotic})</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                rows={data.local_explanations as unknown as Record<string, unknown>[]}
                searchPlaceholder="Filter by case or isolate..."
                columns={[
                  { key: "case_type", label: "Case Type" },
                  { key: "isolate_id", label: "Isolate ID" },
                  { key: "prob_calibrated", label: "P(R)" },
                  { key: "feature_name", label: "Feature" },
                  { key: "feature_value", label: "Value" },
                  { key: "shap_value", label: "SHAP" },
                  { key: "direction", label: "Direction" },
                ]}
              />
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}

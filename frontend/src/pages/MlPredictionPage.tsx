import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Download, Play, Upload } from "lucide-react";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DisclaimerBanner, ErrorState, LoadingState } from "@/components/StateViews";
import { useModels } from "@/hooks/useResistAiApi";
import { useAuth } from "@/hooks/useAuth";
import { downloadCsv, parseDelimitedText } from "@/lib/utils";
import { resistAiApi } from "@/services/apiClient";
import type { BatchPredictionResponse, PredictionRecord } from "@/types/api";

export function MlPredictionPage() {
  const { user, selectedProjectId } = useAuth();
  const qc = useQueryClient();
  const models = useModels();
  const [selectedAbx, setSelectedAbx] = useState<string[]>(["ampicillin", "ciprofloxacin", "gentamicin"]);
  const [threshold, setThreshold] = useState(0.5);
  const [inputFormat, setInputFormat] = useState<"engineered_matrix" | "amrfinder_annotations">("engineered_matrix");
  const [allowMissing, setAllowMissing] = useState(true);
  const [includeShap, setIncludeShap] = useState(true);

  const [sampleId, setSampleId] = useState("ISOLATE_DEMO_01");
  const [quickFeatures, setQuickFeatures] = useState(
    "acq__blaTEM-1, fam__blaTEM, cls__BETA-LACTAM, mut__gyrA_S83L, mut__parC_S80I, acq__aac(3)-IId"
  );
  const [uploadedRows, setUploadedRows] = useState<Record<string, unknown>[] | null>(null);
  const [uploadedName, setUploadedName] = useState("");

  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [batchResults, setBatchResults] = useState<BatchPredictionResponse[]>([]);
  const [singleResults, setSingleResults] = useState<PredictionRecord[]>([]);

  if (models.isLoading) return <LoadingState label="Loading validated Phase 3.2.1 model registry..." />;
  if (models.isError) return <ErrorState message={models.error.message} />;
  const modelList = models.data ?? [];

  const toggleAbx = (abx: string) => {
    setSelectedAbx((prev) => (prev.includes(abx) ? prev.filter((a) => a !== abx) : [...prev, abx]));
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const delim = file.name.toLowerCase().endsWith(".tsv") ? "\t" : ",";
      const rows = parseDelimitedText(text, delim);
      setUploadedRows(rows);
      setUploadedName(file.name);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to parse uploaded file.");
    }
  };

  const runQuickPredict = async () => {
    setError(null);
    setBatchResults([]);
    setSingleResults([]);
    if (!selectedAbx.length) {
      setError("Select at least one antibiotic.");
      return;
    }
    const featMap: Record<string, number> = {};
    quickFeatures
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean)
      .forEach((f) => {
        featMap[f] = 1;
      });
    if (!Object.keys(featMap).length) {
      setError("Enter at least one genomic feature token.");
      return;
    }

    setRunning(true);
    try {
      const pid = user && selectedProjectId ? selectedProjectId : null;
      const out = await Promise.all(
        selectedAbx.map((abx) =>
          resistAiApi.predictSingle(
            {
              sample_id: sampleId,
              antibiotic: abx,
              features: featMap,
              allow_missing_as_zero: true,
              threshold,
              include_explanations: includeShap,
              top_k_features: 6,
            },
            pid
          )
        )
      );
      setSingleResults(out);
      if (pid) {
        qc.invalidateQueries({ queryKey: ["project-predictions", pid] });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prediction failed.");
    } finally {
      setRunning(false);
    }
  };

  const runBatchPredict = async () => {
    setError(null);
    setSingleResults([]);
    setBatchResults([]);
    if (!uploadedRows?.length) {
      setError("Upload a CSV or TSV file first.");
      return;
    }
    if (!selectedAbx.length) {
      setError("Select at least one antibiotic.");
      return;
    }
    setRunning(true);
    try {
      const pid = user && selectedProjectId ? selectedProjectId : null;
      const out = await Promise.all(
        selectedAbx.map((abx) =>
          resistAiApi.predictBatch(
            {
              antibiotic: abx,
              input_format: inputFormat,
              records: uploadedRows,
              allow_missing_as_zero: allowMissing,
              threshold,
              include_explanations: includeShap,
            },
            pid
          )
        )
      );
      setBatchResults(out);
      if (pid) {
        qc.invalidateQueries({ queryKey: ["project-predictions", pid] });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch prediction failed.");
    } finally {
      setRunning(false);
    }
  };

  const flatRows: Record<string, unknown>[] = [
    ...singleResults.map((r) => ({
      sample_id: r.sample_id,
      antibiotic: r.antibiotic,
      validation_tier: r.validation_tier,
      probability: r.predicted_resistance_probability,
      classification: r.predicted_classification,
      model_algorithm: r.model_algorithm,
      feature_block: r.feature_block,
      model_version: r.model_version,
      calibration_status: r.calibration_status,
      threshold_used: r.threshold_used,
    })),
    ...batchResults.flatMap((b) =>
      b.predictions.map((r) => ({
        sample_id: r.sample_id,
        antibiotic: r.antibiotic,
        validation_tier: r.validation_tier,
        probability: r.predicted_resistance_probability,
        classification: r.predicted_classification,
        model_algorithm: r.model_algorithm,
        feature_block: r.feature_block,
        model_version: r.model_version,
        calibration_status: r.calibration_status,
        threshold_used: r.threshold_used,
      }))
    ),
  ];

  return (
    <div className="space-y-5">
      <DisclaimerBanner />

      <Card>
        <CardHeader>
          <CardTitle>1. Select Target Antibiotics &amp; Inference Settings</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {modelList.map((m) => {
              const active = selectedAbx.includes(m.antibiotic);
              const isExp = m.validation_tier === "exploratory_only";
              return (
                <button
                  key={m.antibiotic}
                  type="button"
                  onClick={() => toggleAbx(m.antibiotic)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? "border-cyan-600 bg-cyan-50 text-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-200"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  <span>{m.antibiotic}</span>
                  {isExp && <Badge variant="warning">Exploratory</Badge>}
                </button>
              );
            })}
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <label htmlFor="threshold-slider" className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                Classification Threshold: <span className="font-bold text-cyan-700 dark:text-cyan-400">{threshold.toFixed(2)}</span>
              </label>
              <input
                id="threshold-slider"
                type="range"
                min={0.05}
                max={0.95}
                step={0.05}
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value))}
                className="mt-2 w-full accent-cyan-600"
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={allowMissing}
                onChange={(e) => setAllowMissing(e.target.checked)}
                className="accent-cyan-600"
              />
              Zero-fill missing engineered schema columns
            </label>
            <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={includeShap}
                onChange={(e) => setIncludeShap(e.target.checked)}
                className="accent-cyan-600"
              />
              Include SHAP feature attributions
            </label>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>2A. Single-Isolate Prediction (POST /predict)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div>
              <label htmlFor="single-sample-id" className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Sample ID
              </label>
              <input
                id="single-sample-id"
                value={sampleId}
                onChange={(e) => setSampleId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label htmlFor="single-features" className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Present Genomic Features (comma-separated)
              </label>
              <textarea
                id="single-features"
                rows={3}
                value={quickFeatures}
                onChange={(e) => setQuickFeatures(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 p-2.5 font-mono text-xs dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <Button onClick={runQuickPredict} disabled={running}>
              <Play className="h-4 w-4" />
              {running ? "Running..." : "Predict Single Isolate"}
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>2B. Batch File Inference (POST /predict/batch)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div>
              <label htmlFor="batch-format" className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Input Format
              </label>
              <select
                id="batch-format"
                value={inputFormat}
                onChange={(e) => setInputFormat(e.target.value as "engineered_matrix" | "amrfinder_annotations")}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="engineered_matrix">Engineered Genomic Feature Matrix (CSV/TSV)</option>
                <option value="amrfinder_annotations">Raw AMRFinderPlus Annotation Table (CSV/TSV)</option>
              </select>
            </div>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-5 text-xs text-slate-600 hover:border-cyan-500 dark:border-slate-700 dark:bg-slate-800/50 dark:text-slate-300">
              <Upload className="h-4 w-4 text-cyan-600" />
              <span>{uploadedName ? `Loaded: ${uploadedName} (${uploadedRows?.length} rows)` : "Upload CSV or TSV file"}</span>
              <input type="file" accept=".csv,.tsv" onChange={handleFileUpload} className="hidden" />
            </label>
            <Button onClick={runBatchPredict} disabled={running || !uploadedRows?.length}>
              <Play className="h-4 w-4" />
              {running ? "Running Batch..." : "Run Batch Inference"}
            </Button>
          </CardContent>
        </Card>
      </div>

      {error && <ErrorState message={error} />}

      {batchResults.some((b) => b.warnings.length > 0) && (
        <div className="space-y-2">
          {batchResults.flatMap((b) =>
            b.warnings.map((w, i) => (
              <div
                key={`${b.antibiotic}-${i}`}
                className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  <strong>{b.antibiotic}:</strong> {w}
                </span>
              </div>
            ))
          )}
        </div>
      )}

      {flatRows.length > 0 && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Prediction Results ({flatRows.length} rows)</CardTitle>
            <Button
              variant="outline"
              onClick={() => downloadCsv("resistai_predictions.csv", flatRows)}
            >
              <Download className="h-4 w-4" />
              Export CSV
            </Button>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-800/70">
                <tr>
                  <th className="px-3 py-2">Sample</th>
                  <th className="px-3 py-2">Antibiotic</th>
                  <th className="px-3 py-2">Tier</th>
                  <th className="px-3 py-2">Probability</th>
                  <th className="px-3 py-2">Classification</th>
                  <th className="px-3 py-2">Model / Block / Version</th>
                  <th className="px-3 py-2">Calibration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {flatRows.map((r, i) => (
                  <tr key={i}>
                    <td className="px-3 py-2 font-mono">{String(r.sample_id)}</td>
                    <td className="px-3 py-2 font-medium">{String(r.antibiotic)}</td>
                    <td className="px-3 py-2">
                      <Badge variant={r.validation_tier === "exploratory_only" ? "warning" : "cyan"}>
                        {String(r.validation_tier)}
                      </Badge>
                    </td>
                    <td className="px-3 py-2 font-semibold">{Number(r.probability).toFixed(4)}</td>
                    <td className="px-3 py-2">
                      <Badge variant={String(r.classification).includes("Resistant") ? "danger" : "success"}>
                        {String(r.classification)}
                      </Badge>
                    </td>
                    <td className="px-3 py-2 text-slate-500">
                      {String(r.model_algorithm)} / {String(r.feature_block)} / {String(r.model_version)}
                    </td>
                    <td className="px-3 py-2 text-slate-500">{String(r.calibration_status)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {singleResults.some((r) => r.top_contributing_features.length > 0) && (
        <Card>
          <CardHeader>
            <CardTitle>Local SHAP Feature Attributions (Model Attribution Only, Not Causal Evidence)</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2">
            {singleResults.map((res) => (
              <div key={res.antibiotic} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold">{res.antibiotic}</span>
                  <span className="text-xs text-slate-500">P(R) = {res.predicted_resistance_probability.toFixed(4)}</span>
                </div>
                <div className="space-y-1.5">
                  {res.top_contributing_features.map((f) => (
                    <div key={f.feature_name} className="flex items-center justify-between text-xs">
                      <span className="font-mono text-slate-700 dark:text-slate-300">
                        {f.feature_name} ({f.feature_value})
                      </span>
                      <span className={f.shap_value >= 0 ? "font-semibold text-rose-600" : "font-semibold text-cyan-600"}>
                        {f.shap_value >= 0 ? "+" : ""}
                        {f.shap_value.toFixed(4)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

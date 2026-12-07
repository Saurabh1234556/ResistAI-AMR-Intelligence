import { useState } from "react";
import { Download, Play, Upload } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DisclaimerBanner, ErrorState } from "@/components/StateViews";
import { useModels } from "@/hooks/useResistAiApi";
import { downloadCsv, parseDelimitedText } from "@/lib/utils";
import { resistAiApi } from "@/services/apiClient";
import type { BatchPredictionResponse } from "@/types/api";

export function UploadAnalysisPage() {
  const models = useModels();
  const [format, setFormat] = useState<"engineered_matrix" | "amrfinder_annotations">("engineered_matrix");
  const [rows, setRows] = useState<Record<string, unknown>[] | null>(null);
  const [fileName, setFileName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<BatchPredictionResponse[]>([]);

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const f = e.target.files?.[0];
    if (!f) return;
    try {
      const txt = await f.text();
      const delim = f.name.toLowerCase().endsWith(".tsv") ? "\t" : ",";
      setRows(parseDelimitedText(txt, delim));
      setFileName(f.name);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to parse file.");
    }
  };

  const runScreening = async () => {
    if (!rows?.length || !models.data?.length) return;
    setError(null);
    setLoading(true);
    try {
      const primary = models.data.filter((m) => m.validation_tier === "primary");
      const out = await Promise.all(
        primary.map((m) =>
          resistAiApi.predictBatch({
            antibiotic: m.antibiotic,
            input_format: format,
            records: rows,
            allow_missing_as_zero: true,
            include_explanations: false,
          })
        )
      );
      setResults(out);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Screening failed.");
    } finally {
      setLoading(false);
    }
  };

  const chartData = results.map((b) => {
    const pos = b.predictions.filter((p) => p.binary_prediction === 1).length;
    return {
      antibiotic: b.antibiotic,
      predicted_resistant_pct: b.predictions.length ? Number(((pos / b.predictions.length) * 100).toFixed(1)) : 0,
    };
  });

  const exportRows = results.flatMap((b) =>
    b.predictions.map((p) => ({
      sample_id: p.sample_id,
      antibiotic: p.antibiotic,
      probability: p.predicted_resistance_probability,
      classification: p.predicted_classification,
      model_version: p.model_version,
    }))
  );

  return (
    <div className="space-y-5">
      <DisclaimerBanner />
      <Card>
        <CardHeader>
          <CardTitle>Multi-Antibiotic Primary Panel Upload Screening (7 Primary Models)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label htmlFor="upload-fmt" className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Uploaded File Schema
              </label>
              <select
                id="upload-fmt"
                value={format}
                onChange={(e) => setFormat(e.target.value as "engineered_matrix" | "amrfinder_annotations")}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="engineered_matrix">Engineered Genomic Feature Matrix (CSV/TSV)</option>
                <option value="amrfinder_annotations">AMRFinderPlus Annotation Table (CSV/TSV)</option>
              </select>
            </div>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-4 text-xs text-slate-600 hover:border-cyan-500 dark:border-slate-700 dark:bg-slate-800/50 dark:text-slate-300">
              <Upload className="h-4 w-4 text-cyan-600" />
              <span>{fileName ? `${fileName} (${rows?.length} rows)` : "Choose CSV or TSV file"}</span>
              <input type="file" accept=".csv,.tsv" onChange={handleFile} className="hidden" />
            </label>
          </div>

          <Button onClick={runScreening} disabled={loading || !rows?.length}>
            <Play className="h-4 w-4" />
            {loading ? "Screening across 7 antibiotics..." : "Run 7-Antibiotic Panel"}
          </Button>
        </CardContent>
      </Card>

      {error && <ErrorState message={error} />}

      {chartData.length > 0 && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Predicted Resistance Rate (%) Across Uploaded Isolates</CardTitle>
            <Button variant="outline" onClick={() => downloadCsv("upload_panel_predictions.csv", exportRows)}>
              <Download className="h-4 w-4" />
              Export CSV
            </Button>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ bottom: 35, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="antibiotic" angle={-20} textAnchor="end" interval={0} tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="predicted_resistant_pct" name="Predicted Resistant (%)" fill="#0891b2" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

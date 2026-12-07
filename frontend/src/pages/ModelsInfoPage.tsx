import { useState } from "react";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { ErrorState, LoadingState } from "@/components/StateViews";
import { useApiHealth, useModelDetail, useModels } from "@/hooks/useResistAiApi";
import { API_BASE_URL } from "@/services/apiClient";

export function ModelsInfoPage() {
  const health = useApiHealth();
  const models = useModels();
  const [selectedAbx, setSelectedAbx] = useState("ampicillin");
  const detail = useModelDetail(selectedAbx);

  if (models.isLoading) return <LoadingState label="Loading model registry..." />;
  if (models.isError) return <ErrorState message={models.error.message} />;

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>FastAPI Service &amp; Registry Status</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 text-xs sm:grid-cols-3">
          <div>
            <span className="text-slate-500">API Base URL:</span>{" "}
            <code className="font-mono font-semibold text-cyan-700 dark:text-cyan-400">{API_BASE_URL}</code>
          </div>
          <div>
            <span className="text-slate-500">Status:</span>{" "}
            <Badge variant={health.data?.status === "ok" ? "success" : "warning"}>
              {health.data?.status ?? "unknown"}
            </Badge>
          </div>
          <div>
            <span className="text-slate-500">Authoritative Selection:</span> Phase 3.2.1 (`inner_cv_pr_auc`)
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Packaged AMR Models ({models.data?.length ?? 0})</CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
            <thead className="bg-slate-50 dark:bg-slate-800/70">
              <tr>
                <th className="px-3 py-2">Antibiotic</th>
                <th className="px-3 py-2">Tier</th>
                <th className="px-3 py-2">Block / Algorithm</th>
                <th className="px-3 py-2">Features</th>
                <th className="px-3 py-2">Calibration Policy</th>
                <th className="px-3 py-2">Version</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(models.data ?? []).map((m) => (
                <tr
                  key={m.antibiotic}
                  onClick={() => setSelectedAbx(m.antibiotic)}
                  className="cursor-pointer hover:bg-cyan-50/50 dark:hover:bg-slate-800/50"
                >
                  <td className="px-3 py-2 font-semibold text-cyan-700 dark:text-cyan-400">{m.antibiotic}</td>
                  <td className="px-3 py-2">
                    <Badge variant={m.validation_tier === "exploratory_only" ? "warning" : "cyan"}>
                      {m.validation_tier}
                    </Badge>
                  </td>
                  <td className="px-3 py-2">{m.feature_block} / {m.model_algorithm}</td>
                  <td className="px-3 py-2">{m.n_features}</td>
                  <td className="px-3 py-2 text-slate-500">{m.calibration_status}</td>
                  <td className="px-3 py-2 font-mono">{m.model_version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {detail.data && (
        <Card>
          <CardHeader>
            <CardTitle>Model Detail: {detail.data.antibiotic} (click any row above)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div>
              <strong className="text-slate-700 dark:text-slate-200">Known Limitations:</strong>
              <ul className="mt-1 list-disc pl-5 text-slate-600 dark:text-slate-400">
                {detail.data.known_limitations.map((lim, i) => (
                  <li key={i}>{lim}</li>
                ))}
              </ul>
            </div>
            <div>
              <strong className="text-slate-700 dark:text-slate-200">
                Sample Required Features ({detail.data.n_features} total):
              </strong>
              <p className="mt-1 font-mono text-[11px] text-slate-500">
                {detail.data.required_features.slice(0, 20).join(", ")} ...
              </p>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

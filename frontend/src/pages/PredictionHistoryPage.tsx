import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/hooks/useAuth";
import { resistAiApi } from "@/services/apiClient";

export function PredictionHistoryPage() {
  const { selectedProjectId } = useAuth();
  const qc = useQueryClient();

  const q = useQuery({
    queryKey: ["project-predictions", selectedProjectId],
    queryFn: () => resistAiApi.listProjectPredictions(selectedProjectId!),
    enabled: Boolean(selectedProjectId),
  });

  const delMut = useMutation({
    mutationFn: resistAiApi.deletePrediction,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["project-predictions", selectedProjectId] }),
  });

  if (!selectedProjectId) {
    return (
      <EmptyState
        title="No Active Project Selected"
        description="Select a project in Projects to inspect persisted ML prediction history."
      />
    );
  }
  if (q.isLoading) return <LoadingState label="Loading persisted predictions..." />;
  if (q.isError) return <ErrorState message={q.error.message} />;

  const rows = q.data ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Persisted Prediction History ({rows.length})</CardTitle>
      </CardHeader>
      <CardContent>
        {rows.length === 0 ? (
          <EmptyState
            title="No predictions recorded yet"
            description="Run ML Resistance Prediction while this project is active to persist prediction records."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-800/70">
                <tr>
                  <th className="px-3 py-2">Timestamp</th>
                  <th className="px-3 py-2">Antibiotic</th>
                  <th className="px-3 py-2">Probability</th>
                  <th className="px-3 py-2">Classification</th>
                  <th className="px-3 py-2">Model / Block</th>
                  <th className="px-3 py-2">Input SHA-256</th>
                  <th className="px-3 py-2">Delete</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td className="px-3 py-2 text-slate-500">{new Date(r.created_at).toLocaleString()}</td>
                    <td className="px-3 py-2 font-medium">{r.antibiotic}</td>
                    <td className="px-3 py-2 font-semibold">{r.probability.toFixed(4)}</td>
                    <td className="px-3 py-2">
                      <Badge variant={r.classification.includes("Resistant") ? "danger" : "success"}>
                        {r.classification}
                      </Badge>
                    </td>
                    <td className="px-3 py-2">{r.model_name} / {r.feature_block} ({r.model_version})</td>
                    <td className="px-3 py-2 font-mono">{r.input_sha256.slice(0, 12)}...</td>
                    <td className="px-3 py-2">
                      <button
                        type="button"
                        onClick={() => delMut.mutate(r.id)}
                        className="text-rose-600 hover:underline"
                        aria-label={`Delete prediction ${r.id}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

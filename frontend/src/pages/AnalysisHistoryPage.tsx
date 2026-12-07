import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play } from "lucide-react";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/hooks/useAuth";
import { resistAiApi } from "@/services/apiClient";

export function AnalysisHistoryPage({ datasetId }: { datasetId: string }) {
  const { selectedProjectId } = useAuth();
  const qc = useQueryClient();

  const analysesQ = useQuery({
    queryKey: ["project-analyses", selectedProjectId],
    queryFn: () => resistAiApi.listProjectAnalyses(selectedProjectId!),
    enabled: Boolean(selectedProjectId),
  });

  const reportsQ = useQuery({
    queryKey: ["project-reports", selectedProjectId],
    queryFn: () => resistAiApi.listProjectReports(selectedProjectId!),
    enabled: Boolean(selectedProjectId),
  });

  const runMut = useMutation({
    mutationFn: () => resistAiApi.runProjectAnalysis(selectedProjectId!, "cohort_overview", datasetId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["project-analyses", selectedProjectId] });
      qc.invalidateQueries({ queryKey: ["project-reports", selectedProjectId] });
    },
  });

  if (!selectedProjectId) {
    return (
      <EmptyState
        title="No Active Project Selected"
        description="Select a project in Projects to run and inspect persisted analyses and reports."
      />
    );
  }
  if (analysesQ.isLoading) return <LoadingState label="Loading analysis history..." />;
  if (analysesQ.isError) return <ErrorState message={analysesQ.error.message} />;

  const analyses = analysesQ.data ?? [];
  const reports = reportsQ.data ?? [];

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Run &amp; Persist Cohort Analysis ({datasetId})</CardTitle>
          <Button onClick={() => runMut.mutate()} disabled={runMut.isPending}>
            <Play className="h-4 w-4" />
            {runMut.isPending ? "Running..." : "Run Cohort Summary & Save Report"}
          </Button>
        </CardHeader>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Analysis Jobs ({analyses.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {analyses.length === 0 ? (
            <EmptyState title="No analyses recorded" description="Click 'Run Cohort Summary & Save Report' above." />
          ) : (
            <div className="space-y-3">
              {analyses.map((a) => (
                <div key={a.id} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{a.analysis_type}</span>
                    <Badge variant={a.status === "completed" ? "success" : "danger"}>{a.status}</Badge>
                  </div>
                  <div className="mt-1 text-slate-500">
                    Dataset: {String(a.parameters_json.catalog_dataset_id ?? "—")} | Created: {new Date(a.created_at).toLocaleString()}
                  </div>
                  {a.error_message && <p className="mt-1 text-rose-600">{a.error_message}</p>}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Persisted Project Reports ({reports.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {reports.length === 0 ? (
            <EmptyState title="No reports generated yet" description="Run an analysis above to generate a checksummed report." />
          ) : (
            <div className="space-y-2 text-xs">
              {reports.map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 dark:border-slate-800">
                  <span>{r.report_type}</span>
                  <span className="font-mono text-slate-500">SHA-256: {r.sha256.slice(0, 16)}...</span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

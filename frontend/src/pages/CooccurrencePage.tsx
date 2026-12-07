import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { resistAiApi } from "@/services/apiClient";

export function CooccurrencePage({ datasetId }: { datasetId: string }) {
  const [minSupport, setMinSupport] = useState(5);
  const q = useQuery({
    queryKey: ["cooccurrence", datasetId, minSupport],
    queryFn: () => resistAiApi.getCooccurrence(datasetId, minSupport, 0.05),
    enabled: Boolean(datasetId),
  });

  if (q.isLoading) return <LoadingState label="Computing Fisher exact + BH-FDR co-occurrence..." />;
  if (q.isError) return <ErrorState message={q.error.message} />;
  if (!q.data?.eligible) {
    return (
      <EmptyState
        title="Co-occurrence Network Not Eligible"
        description={q.data?.reason || "Insufficient sample size for statistical co-occurrence."}
      />
    );
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <Card>
          <CardContent className="py-4">
            <div className="text-xs text-slate-500">Isolates</div>
            <div className="text-xl font-bold">{q.data.n_samples}</div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="py-4">
            <div className="text-xs text-slate-500">Tested Gene Pairs</div>
            <div className="text-xl font-bold">{q.data.total_tested_pairs}</div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="py-4">
            <div className="text-xs text-slate-500">Significant Edges (FDR &lt; 0.05)</div>
            <div className="text-xl font-bold text-cyan-700 dark:text-cyan-400">{q.data.significant_edges_count}</div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="py-4">
            <label htmlFor="min-sup" className="block text-xs text-slate-500">
              Min Support: {minSupport}
            </label>
            <input
              id="min-sup"
              type="range"
              min={2}
              max={25}
              value={minSupport}
              onChange={(e) => setMinSupport(Number(e.target.value))}
              className="mt-2 w-full accent-cyan-600"
            />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Top Significant Gene Co-occurrence Pairs (Jaccard, Phi, BH-FDR)</CardTitle>
        </CardHeader>
        <CardContent>
          {q.data.top_edges.length > 0 ? (
            <DataTable
              rows={q.data.top_edges}
              searchPlaceholder="Filter by gene..."
              columns={Object.keys(q.data.top_edges[0]).map((k) => ({ key: k, label: k }))}
            />
          ) : (
            <EmptyState title="No significant edges" description="Try lowering the minimum support threshold." />
          )}
        </CardContent>
      </Card>
    </div>
  );
}

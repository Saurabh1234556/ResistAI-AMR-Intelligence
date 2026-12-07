import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { resistAiApi } from "@/services/apiClient";

export function GeneExplorerPage({ datasetId }: { datasetId: string }) {
  const q = useQuery({
    queryKey: ["genes", datasetId],
    queryFn: () => resistAiApi.getGenes(datasetId, 100),
    enabled: Boolean(datasetId),
  });

  if (q.isLoading) return <LoadingState label="Loading gene prevalence..." />;
  if (q.isError) return <ErrorState message={q.error.message} />;
  if (!q.data?.gene_prevalence.length) {
    return <EmptyState title="No gene records" description="The selected dataset has no gene prevalence records." />;
  }

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>Top 20 AMR Gene Families ({datasetId})</CardTitle>
        </CardHeader>
        <CardContent className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={q.data.top_gene_families.slice(0, 15)} margin={{ bottom: 45, right: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="gene_family" angle={-30} textAnchor="end" interval={0} tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="count" fill="#0891b2" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Sample-Aware Gene Prevalence Table</CardTitle>
        </CardHeader>
        <CardContent>
          <DataTable
            rows={q.data.gene_prevalence}
            searchPlaceholder="Search gene symbol..."
            columns={Object.keys(q.data.gene_prevalence[0]).map((k) => ({ key: k, label: k }))}
          />
        </CardContent>
      </Card>
    </div>
  );
}

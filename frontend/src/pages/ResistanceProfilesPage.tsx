import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { resistAiApi } from "@/services/apiClient";

export function ResistanceProfilesPage({ datasetId }: { datasetId: string }) {
  const q = useQuery({
    queryKey: ["resistance-profiles", datasetId],
    queryFn: () => resistAiApi.getResistanceProfiles(datasetId),
    enabled: Boolean(datasetId),
  });

  if (q.isLoading) return <LoadingState label="Loading resistance class profiles..." />;
  if (q.isError) return <ErrorState message={q.error.message} />;
  if (!q.data?.class_summary.length) {
    return <EmptyState title="No class summary" description="No drug-class annotations available in this dataset." />;
  }

  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Samples Carrying Each Drug Class ({datasetId})</CardTitle>
          </CardHeader>
          <CardContent className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={q.data.samples_per_class.slice(0, 14)} layout="vertical" margin={{ left: 55, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="drug_class" type="category" width={130} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="sample_count" fill="#0284c7" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Multi-Class Determinant Burden per Isolate</CardTitle>
          </CardHeader>
          <CardContent className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={q.data.multi_class_burden} margin={{ right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="drug_class_count" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="isolate_count" fill="#0d9488" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Drug Class Summary</CardTitle>
        </CardHeader>
        <CardContent>
          <DataTable
            rows={q.data.class_summary}
            searchPlaceholder="Filter drug classes..."
            columns={Object.keys(q.data.class_summary[0]).map((k) => ({ key: k, label: k }))}
          />
        </CardContent>
      </Card>
    </div>
  );
}

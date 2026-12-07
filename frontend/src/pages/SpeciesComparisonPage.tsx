import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { DataTable } from "@/components/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { resistAiApi } from "@/services/apiClient";

export function SpeciesComparisonPage({ datasetId }: { datasetId: string }) {
  const q = useQuery({
    queryKey: ["species", datasetId],
    queryFn: () => resistAiApi.getSpeciesComparison(datasetId),
    enabled: Boolean(datasetId),
  });

  if (q.isLoading) return <LoadingState label="Checking species comparison eligibility..." />;
  if (q.isError) return <ErrorState message={q.error.message} />;
  if (!q.data?.eligible) {
    return (
      <EmptyState
        title="Species Comparison Not Applicable"
        description={q.data?.reason || "Dataset does not contain multiple species for comparison."}
      />
    );
  }

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>AMR Records &amp; Isolates by Species ({datasetId})</CardTitle>
        </CardHeader>
        <CardContent className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={q.data.species_summary} margin={{ bottom: 35, right: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="species" angle={-20} textAnchor="end" interval={0} tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="sample_count" name="Isolates" fill="#0891b2" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Species Summary</CardTitle>
        </CardHeader>
        <CardContent>
          <DataTable
            rows={q.data.species_summary}
            columns={Object.keys(q.data.species_summary[0] ?? {}).map((k) => ({ key: k, label: k }))}
          />
        </CardContent>
      </Card>
    </div>
  );
}

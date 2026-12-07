import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { resistAiApi } from "@/services/apiClient";

export function SurveillancePage({ datasetId }: { datasetId: string }) {
  const q = useQuery({
    queryKey: ["surveillance", datasetId],
    queryFn: () => resistAiApi.getSurveillance(datasetId),
    enabled: Boolean(datasetId),
  });

  if (q.isLoading) return <LoadingState label="Loading genomic surveillance summaries..." />;
  if (q.isError) return <ErrorState message={q.error.message} />;
  if (!q.data) return null;

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>Temporal Surveillance ({datasetId})</CardTitle>
        </CardHeader>
        <CardContent>
          {q.data.temporal_eligible && q.data.yearly_summary.length > 0 ? (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={q.data.yearly_summary}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="collection_year" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="sample_count" name="Isolates" stroke="#0891b2" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState title="Temporal Surveillance Unavailable" description={q.data.temporal_reason || "No collection_year metadata."} />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Geographic Distribution ({datasetId})</CardTitle>
        </CardHeader>
        <CardContent>
          {q.data.spatial_eligible && q.data.location_summary.length > 0 ? (
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={q.data.location_summary.slice(0, 15)} layout="vertical" margin={{ left: 50, right: 16 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="location" type="category" width={120} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="sample_count" name="Isolates" fill="#0284c7" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState title="Geographic Surveillance Unavailable" description={q.data.spatial_reason || "No location metadata."} />
          )}
        </CardContent>
      </Card>
    </div>
  );
}

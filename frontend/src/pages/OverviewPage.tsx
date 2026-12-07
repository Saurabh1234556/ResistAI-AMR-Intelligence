import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { useModels, useOverview } from "@/hooks/useResistAiApi";

export function OverviewPage({ datasetId }: { datasetId: string }) {
  const overview = useOverview(datasetId);
  const models = useModels();

  if (overview.isLoading) return <LoadingState label="Loading cohort overview..." />;
  if (overview.isError) return <ErrorState message={overview.error.message} />;
  if (!overview.data) return <EmptyState title="No overview data" description="Select a valid dataset." />;

  const { metrics, eligibility, top_genes, top_classes } = overview.data;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        {[
          { label: "AMR Records", value: (metrics.total_records ?? 0).toLocaleString() },
          { label: "Unique Isolates", value: (metrics.unique_samples ?? 0).toLocaleString() },
          { label: "Unique Genes", value: (metrics.unique_genes ?? 0).toLocaleString() },
          { label: "Drug Classes", value: metrics.unique_drug_classes != null ? metrics.unique_drug_classes.toLocaleString() : "—" },
          { label: "Validated ML Models", value: models.data ? `${models.data.length}` : "—" },
        ].map((kpi) => (
          <Card key={kpi.label}>
            <CardContent className="py-4">
              <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{kpi.label}</div>
              <div className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{kpi.value}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Top Detected AMR Genes ({datasetId})</CardTitle>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={top_genes} layout="vertical" margin={{ left: 30, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="gene_symbol" type="category" width={95} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0891b2" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Top Antimicrobial Drug Classes</CardTitle>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={top_classes} layout="vertical" margin={{ left: 40, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis dataKey="drug_class" type="category" width={120} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0284c7" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Analytical Module Eligibility ({datasetId})</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(eligibility).map(([mod, info]) => (
            <div key={mod} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold capitalize text-slate-800 dark:text-slate-100">
                  {mod.replace(/_/g, " ")}
                </span>
                <Badge variant={info.eligible ? "success" : "warning"}>
                  {info.eligible ? "Eligible" : "Ineligible"}
                </Badge>
              </div>
              <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">{info.reason}</p>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { resistAiApi } from "@/services/apiClient";

export function ReportsPage() {
  const listQ = useQuery({ queryKey: ["reports-list"], queryFn: resistAiApi.listReports });
  const [selectedId, setSelectedId] = useState<string>("docs/EXPLAINABLE_AI.md");

  const contentQ = useQuery({
    queryKey: ["report-content", selectedId],
    queryFn: () => resistAiApi.getReportContent(selectedId),
    enabled: Boolean(selectedId),
  });

  if (listQ.isLoading) return <LoadingState label="Loading research reports..." />;
  if (listQ.isError) return <ErrorState message={listQ.error.message} />;
  const reports = listQ.data ?? [];

  return (
    <div className="grid gap-5 lg:grid-cols-4">
      <Card className="lg:col-span-1">
        <CardHeader>
          <CardTitle>Available Reports ({reports.length})</CardTitle>
        </CardHeader>
        <CardContent className="max-h-[34rem] space-y-1 overflow-y-auto p-3">
          {reports.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => setSelectedId(r.id)}
              className={`flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs ${
                selectedId === r.id
                  ? "bg-cyan-50 font-semibold text-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-200"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <FileText className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{r.name}</span>
            </button>
          ))}
        </CardContent>
      </Card>

      <Card className="lg:col-span-3">
        <CardHeader>
          <CardTitle>{selectedId}</CardTitle>
        </CardHeader>
        <CardContent>
          {contentQ.isLoading && <LoadingState label="Loading report content..." />}
          {contentQ.isError && <ErrorState message={contentQ.error.message} />}
          {contentQ.data ? (
            <pre className="max-h-[34rem] overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 font-mono text-xs text-slate-800 dark:bg-slate-950 dark:text-slate-200">
              {contentQ.data.content}
            </pre>
          ) : (
            !contentQ.isLoading && <EmptyState title="Select a report" description="Choose a markdown report from the list." />
          )}
        </CardContent>
      </Card>
    </div>
  );
}

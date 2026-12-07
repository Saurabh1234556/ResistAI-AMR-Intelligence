import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2, Upload } from "lucide-react";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/hooks/useAuth";
import { resistAiApi } from "@/services/apiClient";

export function DatasetRegistryPage() {
  const { selectedProjectId } = useAuth();
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [retainRaw, setRetainRaw] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const q = useQuery({
    queryKey: ["project-datasets", selectedProjectId],
    queryFn: () => resistAiApi.listProjectDatasets(selectedProjectId!),
    enabled: Boolean(selectedProjectId),
  });

  const uploadMut = useMutation({
    mutationFn: () => resistAiApi.uploadProjectDataset(selectedProjectId!, file!, retainRaw),
    onSuccess: () => {
      setFile(null);
      setErr(null);
      qc.invalidateQueries({ queryKey: ["project-datasets", selectedProjectId] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const delMut = useMutation({
    mutationFn: resistAiApi.deleteDataset,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["project-datasets", selectedProjectId] }),
    onError: (e: Error) => setErr(e.message),
  });

  if (!selectedProjectId) {
    return (
      <EmptyState
        title="No Active Project Selected"
        description="Go to Projects and create or select a project to manage its registered datasets."
      />
    );
  }
  if (q.isLoading) return <LoadingState label="Loading project datasets..." />;
  if (q.isError) return <ErrorState message={q.error.message} />;

  const datasets = q.data ?? [];

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>Register Controlled Dataset Upload (CSV/TSV, max 10 MB)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-center gap-4">
            <input
              type="file"
              accept=".csv,.tsv"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="text-xs"
            />
            <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={retainRaw}
                onChange={(e) => setRetainRaw(e.target.checked)}
                className="accent-cyan-600"
              />
              Explicitly retain raw file in controlled project storage
            </label>
          </div>
          {err && <ErrorState message={err} />}
          <Button onClick={() => uploadMut.mutate()} disabled={!file || uploadMut.isPending}>
            <Upload className="h-4 w-4" />
            {uploadMut.isPending ? "Validating & Registering..." : "Register Dataset"}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Registered Project Datasets ({datasets.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {datasets.length === 0 ? (
            <EmptyState title="No datasets registered" description="Upload a CSV or TSV file above." />
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs dark:divide-slate-800">
                <thead className="bg-slate-50 dark:bg-slate-800/70">
                  <tr>
                    <th className="px-3 py-2">Name</th>
                    <th className="px-3 py-2">Format / Size</th>
                    <th className="px-3 py-2">SHA-256</th>
                    <th className="px-3 py-2">Raw Retained</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {datasets.map((d) => (
                    <tr key={d.id}>
                      <td className="px-3 py-2 font-medium">{d.name}</td>
                      <td className="px-3 py-2">{d.file_format.toUpperCase()} ({d.file_size} B)</td>
                      <td className="px-3 py-2 font-mono">{d.sha256.slice(0, 12)}...</td>
                      <td className="px-3 py-2">{d.raw_file_retained ? "Yes" : "Metadata only"}</td>
                      <td className="px-3 py-2"><Badge variant="success">{d.validation_status}</Badge></td>
                      <td className="px-3 py-2">
                        <button
                          type="button"
                          onClick={() => delMut.mutate(d.id)}
                          className="text-rose-600 hover:underline"
                          aria-label={`Delete ${d.name}`}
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
    </div>
  );
}

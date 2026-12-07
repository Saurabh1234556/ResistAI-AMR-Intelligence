import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FolderPlus, Trash2 } from "lucide-react";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { useAuth } from "@/hooks/useAuth";
import { resistAiApi } from "@/services/apiClient";

export function ProjectsPage() {
  const { selectedProjectId, setSelectedProjectId } = useAuth();
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const projectsQ = useQuery({
    queryKey: ["user-projects"],
    queryFn: resistAiApi.listProjects,
  });

  const createMut = useMutation({
    mutationFn: () => resistAiApi.createProject(name, description),
    onSuccess: (p) => {
      setName("");
      setDescription("");
      setErr(null);
      setSelectedProjectId(p.id);
      qc.invalidateQueries({ queryKey: ["user-projects"] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const deleteMut = useMutation({
    mutationFn: resistAiApi.deleteProject,
    onSuccess: (_v, id) => {
      if (selectedProjectId === id) setSelectedProjectId(null);
      qc.invalidateQueries({ queryKey: ["user-projects"] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  if (projectsQ.isLoading) return <LoadingState label="Loading your projects..." />;
  if (projectsQ.isError) return <ErrorState message={projectsQ.error.message} />;
  const projects = projectsQ.data ?? [];

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader>
          <CardTitle>Create New Research Project</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="grid gap-3 md:grid-cols-2">
            <input
              type="text"
              placeholder="Project name (e.g. E. coli Surveillance Q4)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="text"
              placeholder="Optional description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          {err && <ErrorState message={err} />}
          <Button
            onClick={() => createMut.mutate()}
            disabled={!name.trim() || createMut.isPending}
          >
            <FolderPlus className="h-4 w-4" />
            {createMut.isPending ? "Creating..." : "Create Project"}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Your Projects ({projects.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {projects.length === 0 ? (
            <EmptyState
              title="No projects yet"
              description="Create a project above to persist datasets, ML predictions, and analyses."
            />
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {projects.map((p) => {
                const isSelected = p.id === selectedProjectId;
                return (
                  <div
                    key={p.id}
                    className={`rounded-lg border p-4 ${
                      isSelected
                        ? "border-cyan-600 bg-cyan-50/50 dark:bg-cyan-950/30"
                        : "border-slate-200 dark:border-slate-800"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="font-semibold text-sm">{p.name}</div>
                        <p className="mt-0.5 text-xs text-slate-500">{p.description || "No description"}</p>
                      </div>
                      <Badge variant={isSelected ? "cyan" : "default"}>{p.status}</Badge>
                    </div>
                    <div className="mt-3 flex items-center gap-2">
                      <Button
                        variant={isSelected ? "primary" : "outline"}
                        onClick={() => setSelectedProjectId(p.id)}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {isSelected ? "Active Project" : "Select"}
                      </Button>
                      <Button variant="outline" onClick={() => deleteMut.mutate(p.id)}>
                        <Trash2 className="h-3.5 w-3.5 text-rose-600" />
                        Delete
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

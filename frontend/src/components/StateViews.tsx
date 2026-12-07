import { AlertCircle, Info, Loader2, ShieldAlert } from "lucide-react";

export function DisclaimerBanner({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50/90 px-4 py-2.5 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
      <span>
        <strong>Research &amp; Surveillance Use Only:</strong>{" "}
        {compact
          ? "Outputs are statistical ML/genomic associations, not clinical AST results."
          : "All ResistAI predictions, SHAP attributions, and genomic summaries are research and surveillance outputs trained on public NCBI genomes. They are not clinical antimicrobial susceptibility testing (AST) results and must not guide patient treatment."}
      </span>
    </div>
  );
}

export function LoadingState({ label = "Loading scientific data..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2.5 rounded-xl border border-slate-200 bg-white p-10 text-sm text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
      <Loader2 className="h-5 w-5 animate-spin text-cyan-600" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200">
      <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
      <div>
        <div className="font-semibold">Backend Request Error</div>
        <p className="mt-0.5 text-xs opacity-90">{message}</p>
      </div>
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/60 p-8 text-center dark:border-slate-700 dark:bg-slate-900/50">
      <Info className="h-6 w-6 text-slate-400" />
      <h4 className="mt-2 text-sm font-semibold text-slate-800 dark:text-slate-200">{title}</h4>
      <p className="mt-1 max-w-md text-xs text-slate-500 dark:text-slate-400">{description}</p>
    </div>
  );
}

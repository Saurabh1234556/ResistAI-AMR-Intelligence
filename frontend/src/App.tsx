import { lazy, Suspense, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { LoadingState } from "@/components/StateViews";
import { AuthProvider, useAuth } from "@/hooks/useAuth";
import { useApiHealth, useDatasets } from "@/hooks/useResistAiApi";
import { DashboardLayout } from "@/layouts/DashboardLayout";
import type { PageId } from "@/lib/navigation";

const OverviewPage = lazy(() => import("@/pages/OverviewPage").then((m) => ({ default: m.OverviewPage })));
const MlPredictionPage = lazy(() => import("@/pages/MlPredictionPage").then((m) => ({ default: m.MlPredictionPage })));
const ExplainableAiPage = lazy(() => import("@/pages/ExplainableAiPage").then((m) => ({ default: m.ExplainableAiPage })));
const GeneExplorerPage = lazy(() => import("@/pages/GeneExplorerPage").then((m) => ({ default: m.GeneExplorerPage })));
const ResistanceProfilesPage = lazy(() => import("@/pages/ResistanceProfilesPage").then((m) => ({ default: m.ResistanceProfilesPage })));
const UploadAnalysisPage = lazy(() => import("@/pages/UploadAnalysisPage").then((m) => ({ default: m.UploadAnalysisPage })));
const SpeciesComparisonPage = lazy(() => import("@/pages/SpeciesComparisonPage").then((m) => ({ default: m.SpeciesComparisonPage })));
const CooccurrencePage = lazy(() => import("@/pages/CooccurrencePage").then((m) => ({ default: m.CooccurrencePage })));
const SurveillancePage = lazy(() => import("@/pages/SurveillancePage").then((m) => ({ default: m.SurveillancePage })));
const ReportsPage = lazy(() => import("@/pages/ReportsPage").then((m) => ({ default: m.ReportsPage })));
const ModelsInfoPage = lazy(() => import("@/pages/ModelsInfoPage").then((m) => ({ default: m.ModelsInfoPage })));
const AuthPage = lazy(() => import("@/pages/AuthPage").then((m) => ({ default: m.AuthPage })));
const ProjectsPage = lazy(() => import("@/pages/ProjectsPage").then((m) => ({ default: m.ProjectsPage })));
const DatasetRegistryPage = lazy(() => import("@/pages/DatasetRegistryPage").then((m) => ({ default: m.DatasetRegistryPage })));
const PredictionHistoryPage = lazy(() => import("@/pages/PredictionHistoryPage").then((m) => ({ default: m.PredictionHistoryPage })));
const AnalysisHistoryPage = lazy(() => import("@/pages/AnalysisHistoryPage").then((m) => ({ default: m.AnalysisHistoryPage })));

const queryClient = new QueryClient();
const PROTECTED_PAGES: Set<PageId> = new Set([
  "projects",
  "project-datasets",
  "prediction-history",
  "analysis-history",
]);

function ResistAiShell() {
  const { user, loading: authLoading } = useAuth();
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>("ecoli_500_v2");
  const health = useApiHealth();
  const datasets = useDatasets();

  const datasetList = datasets.data ?? [
    { dataset_id: "ecoli_500_v2", dataset_name: "NCBI E. coli Real-world Cohort v2", provenance: "Real-world NCBI" },
  ];

  const isProtected = PROTECTED_PAGES.has(activePage);

  return (
    <DashboardLayout
      activePage={activePage}
      onSelectPage={setActivePage}
      datasets={datasetList}
      selectedDatasetId={selectedDatasetId}
      onSelectDatasetId={setSelectedDatasetId}
      health={health.data}
    >
      <ErrorBoundary key={activePage}>
        <Suspense fallback={<LoadingState label="Loading module..." />}>
          {activePage === "auth" || (isProtected && !authLoading && !user) ? (
            <AuthPage onSuccess={() => setActivePage(isProtected ? activePage : "projects")} />
          ) : (
            <>
              {activePage === "overview" && <OverviewPage datasetId={selectedDatasetId} />}
              {activePage === "predict" && <MlPredictionPage />}
              {activePage === "xai" && <ExplainableAiPage />}
              {activePage === "genes" && <GeneExplorerPage datasetId={selectedDatasetId} />}
              {activePage === "resistance" && <ResistanceProfilesPage datasetId={selectedDatasetId} />}
              {activePage === "upload" && <UploadAnalysisPage />}
              {activePage === "species" && <SpeciesComparisonPage datasetId={selectedDatasetId} />}
              {activePage === "cooccurrence" && <CooccurrencePage datasetId={selectedDatasetId} />}
              {activePage === "surveillance" && <SurveillancePage datasetId={selectedDatasetId} />}
              {activePage === "reports" && <ReportsPage />}
              {activePage === "models" && <ModelsInfoPage />}
              {activePage === "projects" && <ProjectsPage />}
              {activePage === "project-datasets" && <DatasetRegistryPage />}
              {activePage === "prediction-history" && <PredictionHistoryPage />}
              {activePage === "analysis-history" && <AnalysisHistoryPage datasetId={selectedDatasetId} />}
            </>
          )}
        </Suspense>
      </ErrorBoundary>
    </DashboardLayout>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ResistAiShell />
      </AuthProvider>
    </QueryClientProvider>
  );
}

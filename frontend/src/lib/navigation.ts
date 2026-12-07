import {
  BarChart3,
  Brain,
  Cpu,
  Database,
  Dna,
  FileText,
  FolderKanban,
  GitBranch,
  Globe,
  History,
  LayoutDashboard,
  LineChart,
  Network,
  ShieldCheck,
  Upload,
} from "lucide-react";

export type PageId =
  | "overview"
  | "predict"
  | "xai"
  | "genes"
  | "resistance"
  | "upload"
  | "species"
  | "cooccurrence"
  | "surveillance"
  | "reports"
  | "models"
  | "projects"
  | "project-datasets"
  | "prediction-history"
  | "analysis-history"
  | "auth";

export const NAV_ITEMS: { id: PageId; label: string; icon: typeof LayoutDashboard; protected?: boolean }[] = [
  { id: "overview", label: "Overview Dashboard", icon: LayoutDashboard },
  { id: "predict", label: "ML Resistance Prediction", icon: Cpu },
  { id: "xai", label: "Explainable AI (SHAP)", icon: Brain },
  { id: "genes", label: "Gene Explorer", icon: Dna },
  { id: "resistance", label: "Resistance Profiles", icon: BarChart3 },
  { id: "upload", label: "Upload Analysis", icon: Upload },
  { id: "species", label: "Species Comparison", icon: GitBranch },
  { id: "cooccurrence", label: "Co-occurrence Network", icon: Network },
  { id: "surveillance", label: "Genomic Surveillance", icon: Globe },
  { id: "reports", label: "Research Reports", icon: FileText },
  { id: "models", label: "API / Model Info", icon: ShieldCheck },
  { id: "projects", label: "Projects", icon: FolderKanban, protected: true },
  { id: "project-datasets", label: "Dataset Registry", icon: Database, protected: true },
  { id: "prediction-history", label: "Prediction History", icon: History, protected: true },
  { id: "analysis-history", label: "Analysis History", icon: LineChart, protected: true },
];

export type ValidationTier = "primary" | "exploratory_only";

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  registry_loaded: boolean;
  primary_models_count: number;
  exploratory_models_count: number;
  supported_primary_antibiotics: string[];
  exploratory_antibiotics: string[];
}

export interface PublicModelSummary {
  antibiotic: string;
  validation_tier: ValidationTier;
  model_algorithm: string;
  feature_block: string;
  n_features: number;
  preprocessing_config: Record<string, unknown>;
  training_dataset_version: string;
  training_evaluation_metadata: Record<string, unknown>;
  calibration_status: string;
  use_calibrated_probabilities: boolean;
  default_threshold: number;
  model_version: string;
  known_limitations: string[];
}

export interface PublicModelDetail extends PublicModelSummary {
  required_features: string[];
}

export interface FeatureContribution {
  feature_name: string;
  raw_symbol: string;
  feature_category: string;
  feature_value: number;
  shap_value: number;
  abs_shap_value: number;
  direction: "toward_resistant" | "toward_susceptible" | "neutral";
  catalog_product_name: string;
  amr_class: string;
  attribution_note: string;
}

export interface PredictionRecord {
  sample_id: string;
  antibiotic: string;
  validation_tier: ValidationTier;
  predicted_resistance_probability: number;
  predicted_classification: "Predicted Resistant (R)" | "Predicted Susceptible (S)";
  binary_prediction: number;
  model_version: string;
  model_algorithm: string;
  feature_block: string;
  calibration_status: string;
  threshold_used: number;
  input_validation_status: "valid" | "valid_with_warnings";
  non_clinical_disclaimer: string;
  top_contributing_features: FeatureContribution[];
}

export interface InputValidationReport {
  is_valid: boolean;
  input_format: "engineered_matrix" | "amrfinder_annotations";
  n_samples: number;
  n_matched_features: number;
  n_required_features: number;
  missing_features: string[];
  unexpected_features: string[];
  errors: string[];
  warnings: string[];
}

export interface BatchPredictionResponse {
  antibiotic: string;
  validation_tier: ValidationTier;
  model_version: string;
  feature_block: string;
  calibration_status: string;
  threshold_used: number;
  validation_report: InputValidationReport;
  predictions: PredictionRecord[];
  warnings: string[];
}

export interface SinglePredictRequest {
  sample_id: string;
  antibiotic: string;
  features: Record<string, number>;
  allow_missing_as_zero?: boolean;
  threshold?: number | null;
  include_explanations?: boolean;
  top_k_features?: number;
}

export interface BatchPredictRequest {
  antibiotic: string;
  input_format: "engineered_matrix" | "amrfinder_annotations";
  records: Record<string, unknown>[];
  allow_missing_as_zero?: boolean;
  reject_unexpected?: boolean;
  threshold?: number | null;
  include_explanations?: boolean;
  top_k_features?: number;
}

export interface XaiFeatureSummary {
  antibiotic: string;
  validation_tier: ValidationTier;
  feature_block: string;
  model_name: string;
  explainer_method: string;
  feature_name: string;
  feature_category: string;
  raw_symbol: string;
  mean_abs_shap: number;
  mean_signed_shap: number;
  shap_share_pct: number;
  contribution_direction: string;
  rank: number;
  mean_abs_shap_across_folds?: number;
  sd_abs_shap_across_folds?: number;
}

export interface XaiLocalExplanation {
  case_type: string;
  isolate_id: string;
  true_ast_label: number;
  pred_label: number;
  prob_calibrated: number;
  feature_rank: number;
  feature_name: string;
  feature_category: string;
  raw_symbol: string;
  feature_value: number;
  shap_value: number;
  direction: string;
}

export interface XaiStabilityRow {
  antibiotic: string;
  validation_tier: ValidationTier;
  feature_block: string;
  model_name: string;
  top10_jaccard_mean: number;
  top20_jaccard_mean: number;
  spearman_rho_mean: number;
}

export interface XaiBioAnnotation {
  feature_name: string;
  feature_category: string;
  raw_symbol: string;
  catalog_matched: boolean;
  product_name: string;
  gene_family: string;
  amr_class: string;
  amr_subclass: string;
  interpretation_caveat: string;
}

export interface AntibioticXaiResponse {
  antibiotic: string;
  validation_tier: ValidationTier;
  feature_block: string;
  model_name: string;
  explainer_method: string;
  top_features: XaiFeatureSummary[];
  local_explanations: XaiLocalExplanation[];
  stability: XaiStabilityRow | null;
  biological_annotations: XaiBioAnnotation[];
  attribution_disclaimer: string;
}

export interface DatasetCatalogEntry {
  dataset_id: string;
  dataset_name: string;
  provenance: string;
  description?: string;
}

export interface OverviewResponse {
  dataset_id: string;
  metrics: {
    total_records: number;
    unique_samples: number;
    unique_genes: number;
    unique_drug_classes: number | null;
    unique_gene_families?: number | null;
  };
  eligibility: Record<string, { eligible: boolean; reason: string }>;
  top_genes: { gene_symbol?: string; count?: number; [k: string]: unknown }[];
  top_classes: { drug_class?: string; count?: number; [k: string]: unknown }[];
}

export interface ReportSummary {
  id: string;
  name: string;
  category: string;
}

export interface UserPublic {
  id: string;
  email: string;
  is_active: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: UserPublic;
}

export interface ProjectPublic {
  id: string;
  owner_id: string;
  name: string;
  description: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface DatasetPublic {
  id: string;
  project_id: string;
  name: string;
  source: string;
  file_format: string;
  file_size: number;
  sha256: string;
  raw_file_retained: boolean;
  validation_status: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface PersistedPredictionPublic {
  id: string;
  project_id: string;
  user_id: string;
  antibiotic: string;
  model_name: string;
  model_version: string;
  feature_block: string;
  probability: number;
  classification: string;
  threshold: number;
  input_type: string;
  input_sha256: string;
  feature_schema_version: string;
  created_at: string;
}

export interface AnalysisPublic {
  id: string;
  project_id: string;
  user_id: string;
  analysis_type: string;
  dataset_id: string | null;
  status: string;
  parameters_json: Record<string, unknown>;
  result_summary_json: Record<string, unknown>;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface ProjectReportPublic {
  id: string;
  project_id: string;
  analysis_id: string | null;
  report_type: string;
  sha256: string;
  created_at: string;
}

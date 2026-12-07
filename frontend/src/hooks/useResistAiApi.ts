import { useQuery } from "@tanstack/react-query";
import { resistAiApi } from "@/services/apiClient";

export function useApiHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: resistAiApi.getHealth,
    retry: 1,
    staleTime: 30_000,
  });
}

export function useModels() {
  return useQuery({
    queryKey: ["models"],
    queryFn: () => resistAiApi.listModels(true),
    staleTime: 60_000,
  });
}

export function useModelDetail(antibiotic: string) {
  return useQuery({
    queryKey: ["model", antibiotic],
    queryFn: () => resistAiApi.getModelDetail(antibiotic),
    enabled: Boolean(antibiotic),
    staleTime: 60_000,
  });
}

export function useDatasets() {
  return useQuery({
    queryKey: ["datasets"],
    queryFn: resistAiApi.listDatasets,
    staleTime: 60_000,
  });
}

export function useOverview(datasetId: string) {
  return useQuery({
    queryKey: ["overview", datasetId],
    queryFn: () => resistAiApi.getOverview(datasetId),
    enabled: Boolean(datasetId),
  });
}

export function useXaiOverview() {
  return useQuery({
    queryKey: ["xai-overview"],
    queryFn: resistAiApi.getXaiOverview,
  });
}

export function useAntibioticXai(antibiotic: string) {
  return useQuery({
    queryKey: ["xai", antibiotic],
    queryFn: () => resistAiApi.getAntibioticXai(antibiotic),
    enabled: Boolean(antibiotic),
  });
}

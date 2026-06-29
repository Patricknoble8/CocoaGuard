import { API_ENDPOINTS } from "@/lib/api-config";
import { apiClient, ApiError } from "@/lib/api-client";
import {
  CNN_PREDICTION_MODEL,
  getDefaultPredictionModel,
} from "@/lib/prediction-model";
import type { PredictResponse, SavePredictionRequest } from "@/types/api";
import type { PredictionHistoryEntry } from "@/types/history";
import type {
  PredictionModelMetadata,
  PredictionResult,
} from "@/types/prediction";
import type { AccountStatistics } from "@/types/profile";
import type { DashboardAnalytics } from "@/types/dashboard";
import type {
  PredictionFeedback,
  SubmitPredictionFeedbackRequest,
} from "@/types/feedback";

export class PredictionApiError extends Error {
  status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "PredictionApiError";
    this.status = status;
  }
}

function notifyPredictionsUpdated(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("predictions-updated"));
  }
}

function normalizePredictionModel(
  response?: Pick<
    PredictResponse,
    "model" | "modelId" | "modelLabel" | "modelArchitecture" | "modelVersion"
  >,
): PredictionModelMetadata {
  const fallback = getDefaultPredictionModel();
  const architecture =
    response?.model?.architecture ?? response?.modelArchitecture;

  return {
    id: response?.model?.id ?? response?.modelId ?? fallback.id,
    label: response?.model?.label ?? response?.modelLabel ?? fallback.label,
    architecture:
      architecture === CNN_PREDICTION_MODEL.architecture
        ? architecture
        : fallback.architecture,
    architectureName:
      response?.model?.architectureName ?? fallback.architectureName,
    version: response?.model?.version ?? response?.modelVersion ?? fallback.version,
  };
}

function toHistoryEntry(
  response: PredictResponse,
  fallbackImageUrl: string,
): PredictionHistoryEntry {
  return {
    id: response.id ?? `pred-${crypto.randomUUID()}`,
    date: response.date ?? new Date().toISOString(),
    imageUrl: response.imageUrl ?? fallbackImageUrl,
    disease: response.disease,
    diseaseId: response.diseaseId,
    confidence: response.confidence,
    description: response.description,
    recommendation: response.recommendation,
    model: normalizePredictionModel(response),
  };
}

function toPredictionResult(response: PredictResponse): PredictionResult {
  return {
    disease: response.disease,
    diseaseId: response.diseaseId,
    confidence: response.confidence,
    description: response.description,
    recommendation: response.recommendation,
    model: normalizePredictionModel(response),
  };
}

function buildCnnPredictionFormData(file: File): FormData {
  const formData = new FormData();
  formData.append("image", file);
  formData.append("model", CNN_PREDICTION_MODEL.requestValue);
  formData.append("modelId", CNN_PREDICTION_MODEL.id);
  formData.append("modelArchitecture", CNN_PREDICTION_MODEL.architecture);
  return formData;
}

async function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(new Error("Failed to read image file."));
    reader.readAsDataURL(file);
  });
}

export async function fetchPredictions(): Promise<PredictionHistoryEntry[]> {
  return apiClient.get<PredictionHistoryEntry[]>(API_ENDPOINTS.predictions.list);
}

export async function fetchPredictionFeedback(): Promise<PredictionFeedback[]> {
  return apiClient.get<PredictionFeedback[]>(
    API_ENDPOINTS.predictions.feedbackList,
  );
}

export async function analyzeLeafImage(
  file: File,
): Promise<PredictionResult> {
  const response = await analyzeAndSaveLeafImage(file);
  return response.result;
}

export async function analyzeAndSaveLeafImage(file: File): Promise<{
  result: PredictionResult;
  historyEntry: PredictionHistoryEntry;
}> {
  try {
    const formData = buildCnnPredictionFormData(file);

    const response = await apiClient.upload<PredictResponse>(
      API_ENDPOINTS.predictions.predict,
      formData,
      { timeoutMs: 120_000 },
    );

    const fallbackImageUrl = await fileToDataUrl(file);
    const result = toPredictionResult(response);
    const historyEntry = toHistoryEntry(response, fallbackImageUrl);

    if (!response.id) {
      const saved = await savePredictionRecord(file, result);
      notifyPredictionsUpdated();
      return { result, historyEntry: saved };
    }

    notifyPredictionsUpdated();
    return { result, historyEntry };
  } catch (error) {
    const message =
      error instanceof ApiError
        ? error.message
        : error instanceof Error
          ? error.message
          : "Analysis failed.";
    throw new PredictionApiError(
      message,
      error instanceof ApiError ? error.status : undefined,
    );
  }
}

export async function savePredictionRecord(
  imageFile: File,
  result: PredictionResult,
): Promise<PredictionHistoryEntry> {
  const formData = new FormData();
  formData.append("image", imageFile);
  formData.append("disease", result.disease);
  formData.append("diseaseId", result.diseaseId);
  formData.append("confidence", String(result.confidence));
  formData.append("description", result.description);
  formData.append("recommendation", result.recommendation);
  formData.append("model", result.model.id);
  formData.append("modelLabel", result.model.label);
  formData.append("modelArchitecture", result.model.architecture);
  formData.append("modelVersion", result.model.version ?? "");

  const entry = await apiClient.upload<PredictionHistoryEntry>(
    API_ENDPOINTS.predictions.list,
    formData,
    { timeoutMs: 60_000 },
  );

  notifyPredictionsUpdated();
  return entry;
}

export async function savePredictionMetadata(
  payload: SavePredictionRequest,
): Promise<PredictionHistoryEntry> {
  const entry = await apiClient.post<PredictionHistoryEntry>(
    API_ENDPOINTS.predictions.list,
    payload,
  );
  notifyPredictionsUpdated();
  return entry;
}

export async function submitPredictionFeedback(
  predictionId: string,
  payload: SubmitPredictionFeedbackRequest,
): Promise<PredictionFeedback> {
  const feedback = await apiClient.post<PredictionFeedback>(
    API_ENDPOINTS.predictions.feedback(predictionId),
    payload,
  );
  notifyPredictionsUpdated();
  return feedback;
}

export async function fetchDashboardAnalytics(): Promise<DashboardAnalytics> {
  return apiClient.get<DashboardAnalytics>(
    API_ENDPOINTS.predictions.analytics.dashboard,
  );
}

export async function fetchAccountStatistics(): Promise<AccountStatistics> {
  return apiClient.get<AccountStatistics>(
    API_ENDPOINTS.predictions.analytics.account,
  );
}

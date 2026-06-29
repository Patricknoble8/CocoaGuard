import type {
  DiseaseId,
  PredictionModelMetadata,
} from "@/types/prediction";
import type { PredictionFeedbackSummary } from "@/types/feedback";

export type PredictionHistoryEntry = {
  id: string;
  date: string;
  imageUrl: string;
  disease: string;
  diseaseId: DiseaseId;
  confidence: number;
  description?: string;
  recommendation?: string;
  model?: PredictionModelMetadata;
  feedback?: PredictionFeedbackSummary;
};

export type DiseaseFilterValue = "all" | DiseaseId;

import type {
  DiseaseId,
  PredictionModelMetadata,
} from "@/types/prediction";

export type PredictionFeedbackType =
  | "correct"
  | "wrong_prediction"
  | "not_cocoa_leaf"
  | "poor_quality"
  | "other";

export type PredictionFeedbackActualLabel =
  | DiseaseId
  | "not_cocoa_leaf"
  | "poor_quality"
  | "unknown";

export type PredictionFeedbackReviewStatus =
  | "queued"
  | "reviewed"
  | "accepted"
  | "rejected";

export type SubmitPredictionFeedbackRequest = {
  feedbackType: PredictionFeedbackType;
  actualLabel?: PredictionFeedbackActualLabel | null;
  notes?: string | null;
};

export type PredictionFeedbackSummary = {
  id: string;
  date: string;
  feedbackType: PredictionFeedbackType;
  actualLabel?: PredictionFeedbackActualLabel | null;
  reviewStatus: PredictionFeedbackReviewStatus;
};

export type PredictionFeedback = PredictionFeedbackSummary & {
  predictionId: string;
  predictedDisease: string;
  predictedDiseaseId: string;
  predictedConfidence: number;
  imageUrl?: string | null;
  model?: PredictionModelMetadata | null;
  notes?: string | null;
};

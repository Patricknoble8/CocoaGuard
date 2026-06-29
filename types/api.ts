import type { User } from "@/types/auth";
import type { ActivityLogEntry } from "@/types/profile";
import type { PredictionHistoryEntry } from "@/types/history";
import type {
  PredictionFeedback,
  PredictionFeedbackSummary,
  SubmitPredictionFeedbackRequest,
} from "@/types/feedback";
import type {
  PredictionModelMetadata,
  PredictionResult,
} from "@/types/prediction";
import type { AccountStatistics } from "@/types/profile";
import type { DashboardAnalytics } from "@/types/dashboard";

export type AuthTokenResponse = {
  token?: string;
  accessToken?: string;
  user: User;
};

export type MessageResponse = {
  message?: string;
};

export type PredictResponse = Omit<PredictionResult, "model"> & {
  id?: string;
  date?: string;
  imageUrl?: string;
  model?: Partial<PredictionModelMetadata>;
  modelId?: string;
  modelLabel?: string;
  modelArchitecture?: PredictionModelMetadata["architecture"];
  modelVersion?: string;
};

export type SavePredictionRequest = {
  disease: string;
  diseaseId: PredictionResult["diseaseId"];
  confidence: number;
  description: string;
  recommendation: string;
  model: PredictionModelMetadata;
};

export type {
  User,
  ActivityLogEntry,
  PredictionHistoryEntry,
  PredictionFeedback,
  PredictionFeedbackSummary,
  SubmitPredictionFeedbackRequest,
  AccountStatistics,
  DashboardAnalytics,
};

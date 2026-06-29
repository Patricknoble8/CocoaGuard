export type DiseaseId =
  | "cssvd"
  | "anthracnose"
  | "healthy";

export type PredictionModelArchitecture = "cnn";

export type PredictionModelMetadata = {
  id: string;
  label: string;
  architecture: PredictionModelArchitecture;
  architectureName: string;
  version?: string;
};

export type PredictionResult = {
  disease: string;
  diseaseId: DiseaseId;
  confidence: number;
  description: string;
  recommendation: string;
  model: PredictionModelMetadata;
};

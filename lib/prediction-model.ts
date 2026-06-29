import type { PredictionModelMetadata } from "@/types/prediction";

export const CNN_PREDICTION_MODEL = {
  id: "cnn-cocoa-leaf-v1",
  requestValue: "cnn-cocoa-leaf-v1",
  label: "Cocoa Leaf CNN",
  architecture: "cnn",
  architectureName: "Convolutional Neural Network",
  version: "1.0",
} as const satisfies PredictionModelMetadata & {
  requestValue: string;
};

export function getDefaultPredictionModel(): PredictionModelMetadata {
  return {
    id: CNN_PREDICTION_MODEL.id,
    label: CNN_PREDICTION_MODEL.label,
    architecture: CNN_PREDICTION_MODEL.architecture,
    architectureName: CNN_PREDICTION_MODEL.architectureName,
    version: CNN_PREDICTION_MODEL.version,
  };
}

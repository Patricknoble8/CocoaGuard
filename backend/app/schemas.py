from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PredictionModelMetadata(BaseModel):
    id: str
    label: str
    architecture: Literal["cnn"]
    architectureName: str
    version: str | None = None


class PredictResponse(BaseModel):
    id: str
    date: str
    disease: str
    diseaseId: Literal["cssvd", "anthracnose", "healthy"]
    confidence: float = Field(ge=0, le=100)
    description: str
    recommendation: str
    model: PredictionModelMetadata


class HealthResponse(BaseModel):
    status: Literal["ok", "model_missing"]
    modelPath: str
    modelLoaded: bool
    model: PredictionModelMetadata


FeedbackType = Literal[
    "correct",
    "wrong_prediction",
    "not_cocoa_leaf",
    "poor_quality",
    "other",
]

FeedbackActualLabel = Literal[
    "cssvd",
    "anthracnose",
    "healthy",
    "not_cocoa_leaf",
    "poor_quality",
    "unknown",
]

FeedbackReviewStatus = Literal["queued", "reviewed", "accepted", "rejected"]


class PredictionFeedbackRequest(BaseModel):
    feedbackType: FeedbackType
    actualLabel: FeedbackActualLabel | None = None
    notes: str | None = Field(default=None, max_length=1000)


class PredictionFeedbackSummary(BaseModel):
    id: str
    date: str
    feedbackType: FeedbackType
    actualLabel: FeedbackActualLabel | None = None
    reviewStatus: FeedbackReviewStatus = "queued"


class PredictionFeedbackResponse(PredictionFeedbackSummary):
    predictionId: str
    predictedDisease: str
    predictedDiseaseId: str
    predictedConfidence: float = Field(ge=0, le=100)
    imageUrl: str | None = None
    model: PredictionModelMetadata | dict | None = None
    notes: str | None = None

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Body, File, Form, Header, HTTPException, UploadFile, status
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app import dev_store
from app.dev_store import AuthError, StoreError
from app.firebase_service import FirebaseService
from app.model_service import (
    CnnModelService,
    ImageValidationError,
    ModelLoadError,
    NonCocoaLeafImageError,
)
from app.schemas import (
    HealthResponse,
    PredictResponse,
    PredictionFeedbackRequest,
    PredictionFeedbackResponse,
    PredictionModelMetadata,
)


settings = get_settings()
model_service = CnnModelService(settings)
firebase_service = FirebaseService(settings)

app = FastAPI(
    title=settings.app_name,
    version=settings.model_version,
    description="CNN inference API for CocoaGuard cocoa leaf disease scans.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def model_metadata() -> PredictionModelMetadata:
    return PredictionModelMetadata(
        id=settings.model_id,
        label=settings.model_label,
        architecture="cnn",
        architectureName=settings.model_architecture_name,
        version=settings.model_version,
    )


def model_metadata_dict() -> dict[str, str | None]:
    return model_metadata().model_dump()


def require_current_user(authorization: str | None) -> dict:
    try:
        firebase_user = firebase_service.user_from_authorization(authorization)
        if firebase_user:
            return firebase_user
        return dev_store.require_user(authorization)
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


def get_current_user_if_available(authorization: str | None) -> dict | None:
    try:
        firebase_user = firebase_service.user_from_authorization(
            authorization,
            require_active=False,
        )
        if firebase_user and firebase_user.get("isActive", True):
            return firebase_user
    except AuthError:
        return None

    return dev_store.get_user_from_authorization(authorization)


def is_firebase_user(user: dict) -> bool:
    return user.get("authProvider") == "firebase"


def update_user_record(user: dict, updates: dict) -> dict:
    if is_firebase_user(user):
        return firebase_service.update_user(user["id"], updates)
    return dev_store.update_user(user["id"], updates)


def add_user_activity(user: dict, activity: str) -> dict:
    if is_firebase_user(user):
        return firebase_service.add_activity(user["id"], activity)
    return dev_store.add_activity(user["id"], activity)


def list_user_activities(user: dict) -> list[dict]:
    if is_firebase_user(user):
        return firebase_service.list_activities(user["id"])
    return dev_store.list_activities(user["id"])


def add_user_prediction(user: dict, **kwargs) -> dict:
    if is_firebase_user(user):
        return firebase_service.add_prediction(user["id"], **kwargs)
    return dev_store.add_prediction(user["id"], **kwargs)


def list_user_predictions(user: dict) -> list[dict]:
    if is_firebase_user(user):
        return firebase_service.list_predictions(user["id"])
    return dev_store.list_predictions(user["id"])


def add_user_prediction_feedback(
    user: dict,
    prediction_id: str,
    payload: PredictionFeedbackRequest,
) -> dict:
    data = payload.model_dump()
    if is_firebase_user(user):
        return firebase_service.add_prediction_feedback(user["id"], prediction_id, data)
    return dev_store.add_prediction_feedback(user["id"], prediction_id, data)


def list_user_prediction_feedback(user: dict) -> list[dict]:
    if is_firebase_user(user):
        return firebase_service.list_prediction_feedback(user["id"])
    return dev_store.list_prediction_feedback(user["id"])


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    model_exists = settings.model_path.exists()
    return HealthResponse(
        status="ok" if model_exists else "model_missing",
        modelPath=str(settings.model_path),
        modelLoaded=model_service.is_loaded,
        model=model_metadata(),
    )


@app.post("/auth/register")
def register(
    payload: dict = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    try:
        firebase_user = firebase_service.user_from_authorization(
            authorization,
            payload=payload,
        )
        if firebase_user:
            return {"user": firebase_user}
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    try:
        user, token = dev_store.create_user(payload)
    except StoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return {"user": user, "token": token}


@app.post("/auth/login")
def login(
    payload: dict = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    try:
        firebase_user = firebase_service.user_from_authorization(authorization)
        if firebase_user:
            return {"user": firebase_user}
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    try:
        user, token = dev_store.authenticate_user(payload)
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    return {"user": user, "token": token}


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(authorization: str | None = Header(None)) -> None:
    dev_store.logout(authorization)


@app.get("/auth/me")
def me(authorization: str | None = Header(None)) -> dict:
    return require_current_user(authorization)


@app.patch("/users/me/profile")
def update_profile(
    payload: dict = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    updates = {
        key: payload[key]
        for key in ("name", "email", "phone", "region", "district")
        if key in payload
    }
    updated = update_user_record(user, updates)
    add_user_activity(user, "Updated profile")
    return updated


@app.patch("/users/me/farm")
def update_farm(
    payload: dict = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    updated = update_user_record(user, {"farm": payload})
    add_user_activity(user, "Updated farm profile")
    return updated


@app.patch("/users/me/notifications")
def update_notifications(
    payload: dict = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    updated = update_user_record(user, {"notifications": payload})
    add_user_activity(user, "Updated notification preferences")
    return updated


@app.post("/users/me/avatar")
async def update_avatar(
    avatar: UploadFile = File(...),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    avatar_bytes = await avatar.read()
    avatar_url = dev_store.image_data_url(avatar_bytes, avatar.content_type)
    updated = update_user_record(user, {"avatarUrl": avatar_url})
    add_user_activity(user, "Updated profile photo")
    return updated


@app.delete("/users/me/avatar")
def delete_avatar(authorization: str | None = Header(None)) -> dict:
    user = require_current_user(authorization)
    updated = update_user_record(user, {"avatarUrl": None})
    add_user_activity(user, "Removed profile photo")
    return updated


@app.post("/users/me/change-password")
def change_password(
    payload: dict = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    if is_firebase_user(user):
        return firebase_service.update_password(user["id"])

    try:
        return dev_store.update_password(
            user["id"],
            str(payload.get("currentPassword", "")),
            str(payload.get("newPassword", "")),
        )
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


@app.post("/users/me/deactivate", status_code=status.HTTP_204_NO_CONTENT)
def deactivate(authorization: str | None = Header(None)) -> None:
    user = require_current_user(authorization)
    if is_firebase_user(user):
        firebase_service.deactivate_user(user["id"])
    else:
        dev_store.update_user(user["id"], {"isActive": False})
        dev_store.logout(authorization)


@app.delete("/users/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(authorization: str | None = Header(None)) -> None:
    user = require_current_user(authorization)
    if is_firebase_user(user):
        firebase_service.delete_user(user["id"])
    else:
        dev_store.update_user(user["id"], {"isActive": False})
        dev_store.logout(authorization)


@app.get("/users/me/activities")
def list_activities(authorization: str | None = Header(None)) -> list[dict]:
    user = require_current_user(authorization)
    return list_user_activities(user)


@app.post("/users/me/activities")
def create_activity(
    payload: dict = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    activity = str(payload.get("activity", "Updated account"))
    return {"activity": add_user_activity(user, activity)}


@app.post("/predict", response_model=PredictResponse)
async def predict(
    image: UploadFile = File(...),
    model: str = Form("cnn-cocoa-leaf-v1"),
    modelId: str | None = Form(None),
    modelArchitecture: str = Form("cnn"),
    authorization: str | None = Header(None),
) -> PredictResponse:
    requested_model = modelId or model
    if requested_model != settings.model_id or modelArchitecture != "cnn":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Unsupported model request. Use "
                f"model={settings.model_id} and modelArchitecture=cnn."
            ),
        )

    if image.content_type and not image.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload a JPEG, PNG, or WebP image.",
        )

    image_bytes = await image.read()
    max_upload_bytes = settings.max_upload_mb * 1024 * 1024
    if len(image_bytes) > max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image upload must be {settings.max_upload_mb} MB or smaller.",
        )

    try:
        prediction = model_service.predict(image_bytes)
    except NonCocoaLeafImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except ImageValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ModelLoadError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    info = prediction.disease_info
    current_user = get_current_user_if_available(authorization)
    model_data = model_metadata_dict()

    if current_user:
        entry = add_user_prediction(
            current_user,
            image_bytes=image_bytes,
            content_type=image.content_type,
            disease=info.disease,
            disease_id=info.diseaseId,
            confidence=prediction.confidence,
            description=info.description,
            recommendation=info.recommendation,
            model=model_data,
        )
        add_user_activity(current_user, "Uploaded Cocoa Leaf Image")
        prediction_id = entry["id"]
        prediction_date = entry["date"]
    else:
        prediction_id = f"pred-{uuid4()}"
        prediction_date = datetime.now(timezone.utc).isoformat()

    return PredictResponse(
        id=prediction_id,
        date=prediction_date,
        disease=info.disease,
        diseaseId=info.diseaseId,  # type: ignore[arg-type]
        confidence=prediction.confidence,
        description=info.description,
        recommendation=info.recommendation,
        model=model_metadata(),
    )


@app.get("/predictions")
def list_predictions(authorization: str | None = Header(None)) -> list[dict]:
    user = require_current_user(authorization)
    return list_user_predictions(user)


@app.post("/predictions")
async def save_prediction(
    image: UploadFile = File(...),
    disease: str = Form(...),
    diseaseId: str = Form(...),
    confidence: float = Form(...),
    description: str | None = Form(None),
    recommendation: str | None = Form(None),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    image_bytes = await image.read()
    return add_user_prediction(
        user,
        image_bytes=image_bytes,
        content_type=image.content_type,
        disease=disease,
        disease_id=diseaseId,
        confidence=confidence,
        description=description,
        recommendation=recommendation,
        model=model_metadata_dict(),
    )


@app.get(
    "/predictions/feedback",
    response_model=list[PredictionFeedbackResponse],
)
def list_feedback(authorization: str | None = Header(None)) -> list[dict]:
    user = require_current_user(authorization)
    return list_user_prediction_feedback(user)


@app.post(
    "/predictions/{prediction_id}/feedback",
    response_model=PredictionFeedbackResponse,
)
def create_prediction_feedback(
    prediction_id: str,
    payload: PredictionFeedbackRequest = Body(...),
    authorization: str | None = Header(None),
) -> dict:
    user = require_current_user(authorization)
    try:
        feedback = add_user_prediction_feedback(user, prediction_id, payload)
    except StoreError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    add_user_activity(user, "Submitted prediction feedback")
    return feedback


@app.get("/predictions/analytics/account")
def account_statistics(authorization: str | None = Header(None)) -> dict:
    user = require_current_user(authorization)
    predictions = list_user_predictions(user)
    healthy = sum(1 for item in predictions if item["diseaseId"] == "healthy")
    return {
        "totalScans": len(predictions),
        "healthyLeaves": healthy,
        "diseasesDetected": len(predictions) - healthy,
        "lastScanDate": predictions[0]["date"] if predictions else None,
    }

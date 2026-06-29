from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


class StoreError(RuntimeError):
    pass


class AuthError(StoreError):
    pass


USERS_BY_EMAIL: dict[str, dict[str, Any]] = {}
PASSWORDS_BY_EMAIL: dict[str, str] = {}
TOKENS: dict[str, str] = {}
ACTIVITIES_BY_USER: dict[str, list[dict[str, Any]]] = {}
PREDICTIONS_BY_USER: dict[str, list[dict[str, Any]]] = {}
FEEDBACK_BY_USER: dict[str, list[dict[str, Any]]] = {}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
    except ValueError:
        return False
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(digest_hex)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
    return secrets.compare_digest(actual, expected)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    return dict(user)


def default_user(
    *,
    name: str,
    email: str,
    farm_name: str | None = None,
    region: str | None = None,
) -> dict[str, Any]:
    now = utc_now()
    return {
        "id": f"user-{uuid4()}",
        "name": name.strip(),
        "email": normalize_email(email),
        "phone": "",
        "region": (region or "").strip(),
        "district": "",
        "role": "farmer",
        "avatarUrl": None,
        "farm": {
            "name": (farm_name or "").strip(),
            "size": 0,
            "sizeUnit": "acres",
            "treeCount": 0,
            "location": "",
            "gpsCoordinates": "",
        },
        "notifications": {
            "email": True,
            "diseaseAlerts": True,
            "predictionReports": True,
            "systemUpdates": True,
            "sms": False,
        },
        "lastPasswordChange": now,
        "createdAt": now,
        "isActive": True,
    }


def create_user(payload: dict[str, Any]) -> tuple[dict[str, Any], str]:
    email = normalize_email(str(payload.get("email", "")))
    password = str(payload.get("password", ""))
    if not email or not password:
        raise StoreError("Email and password are required.")
    if email in USERS_BY_EMAIL:
        raise StoreError("An account with this email already exists.")

    user = default_user(
        name=str(payload.get("name", "")) or email,
        email=email,
        farm_name=payload.get("farmName"),
        region=payload.get("region"),
    )
    USERS_BY_EMAIL[email] = user
    PASSWORDS_BY_EMAIL[email] = hash_password(password)
    token = issue_token(email)
    add_activity(user["id"], "Registered account")
    return public_user(user), token


def authenticate_user(payload: dict[str, Any]) -> tuple[dict[str, Any], str]:
    email = normalize_email(str(payload.get("email", "")))
    password = str(payload.get("password", ""))
    user = USERS_BY_EMAIL.get(email)
    password_hash = PASSWORDS_BY_EMAIL.get(email)
    if not user or not password_hash or not verify_password(password, password_hash):
        raise AuthError("Invalid email or password.")
    if not user.get("isActive", True):
        raise AuthError("Account is inactive.")
    token = issue_token(email)
    add_activity(user["id"], "Signed in")
    return public_user(user), token


def issue_token(email: str) -> str:
    token = f"dev-{uuid4()}"
    TOKENS[token] = normalize_email(email)
    return token


def extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token


def get_user_from_authorization(authorization: str | None) -> dict[str, Any] | None:
    token = extract_bearer_token(authorization)
    if not token:
        return None
    email = TOKENS.get(token)
    if not email:
        return None
    user = USERS_BY_EMAIL.get(email)
    return public_user(user) if user else None


def require_user(authorization: str | None) -> dict[str, Any]:
    user = get_user_from_authorization(authorization)
    if not user:
        raise AuthError("Authentication required.")
    return user


def logout(authorization: str | None) -> None:
    token = extract_bearer_token(authorization)
    if token:
        TOKENS.pop(token, None)


def update_user(user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    user = find_user_by_id(user_id)
    if not user:
        raise AuthError("Authentication required.")
    user.update(updates)
    return public_user(user)


def update_password(user_id: str, current_password: str, new_password: str) -> dict[str, Any]:
    user = find_user_by_id(user_id)
    if not user:
        raise AuthError("Authentication required.")
    email = user["email"]
    if not verify_password(current_password, PASSWORDS_BY_EMAIL[email]):
        raise AuthError("Current password is incorrect.")
    PASSWORDS_BY_EMAIL[email] = hash_password(new_password)
    user["lastPasswordChange"] = utc_now()
    add_activity(user_id, "Changed password")
    return public_user(user)


def find_user_by_id(user_id: str) -> dict[str, Any] | None:
    for user in USERS_BY_EMAIL.values():
        if user["id"] == user_id:
            return user
    return None


def add_activity(
    user_id: str,
    activity: str,
    status: str = "completed",
) -> dict[str, Any]:
    entry = {
        "id": f"act-{uuid4()}",
        "date": utc_now(),
        "activity": activity,
        "status": status,
    }
    ACTIVITIES_BY_USER.setdefault(user_id, []).insert(0, entry)
    return entry


def list_activities(user_id: str) -> list[dict[str, Any]]:
    return ACTIVITIES_BY_USER.get(user_id, [])


def image_data_url(image_bytes: bytes, content_type: str | None) -> str:
    media_type = content_type if content_type and content_type.startswith("image/") else "image/jpeg"
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{media_type};base64,{encoded}"


def add_prediction(
    user_id: str,
    *,
    image_bytes: bytes,
    content_type: str | None,
    disease: str,
    disease_id: str,
    confidence: float,
    description: str | None = None,
    recommendation: str | None = None,
    model: dict[str, Any] | None = None,
) -> dict[str, Any]:
    entry = {
        "id": f"pred-{uuid4()}",
        "date": utc_now(),
        "imageUrl": image_data_url(image_bytes, content_type),
        "disease": disease,
        "diseaseId": disease_id,
        "confidence": confidence,
    }
    if description:
        entry["description"] = description
    if recommendation:
        entry["recommendation"] = recommendation
    if model:
        entry["model"] = model
    PREDICTIONS_BY_USER.setdefault(user_id, []).insert(0, entry)
    return entry


def list_predictions(user_id: str) -> list[dict[str, Any]]:
    return PREDICTIONS_BY_USER.get(user_id, [])


def find_prediction(user_id: str, prediction_id: str) -> dict[str, Any] | None:
    for prediction in PREDICTIONS_BY_USER.get(user_id, []):
        if prediction["id"] == prediction_id:
            return prediction
    return None


def add_prediction_feedback(
    user_id: str,
    prediction_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    prediction = find_prediction(user_id, prediction_id)
    if not prediction:
        raise StoreError("Prediction was not found for this account.")

    now = utc_now()
    entry = {
        "id": f"fb-{uuid4()}",
        "date": now,
        "predictionId": prediction_id,
        "feedbackType": payload["feedbackType"],
        "actualLabel": payload.get("actualLabel"),
        "notes": (payload.get("notes") or "").strip() or None,
        "reviewStatus": "queued",
        "predictedDisease": prediction["disease"],
        "predictedDiseaseId": prediction["diseaseId"],
        "predictedConfidence": prediction["confidence"],
        "imageUrl": prediction.get("imageUrl"),
        "model": prediction.get("model"),
    }
    feedback_summary = {
        key: entry[key]
        for key in ("id", "date", "feedbackType", "actualLabel", "reviewStatus")
    }
    prediction["feedback"] = feedback_summary
    FEEDBACK_BY_USER.setdefault(user_id, []).insert(0, entry)
    return entry


def list_prediction_feedback(user_id: str) -> list[dict[str, Any]]:
    return FEEDBACK_BY_USER.get(user_id, [])

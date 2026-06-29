from __future__ import annotations

from typing import Any

import firebase_admin
from firebase_admin import auth, credentials, firestore

from app import dev_store
from app.config import Settings
from app.dev_store import AuthError, StoreError


class FirebaseService:
    def __init__(self, settings: Settings):
        self._enabled = False
        self._db: firestore.Client | None = None
        self._app: firebase_admin.App | None = None
        self.error: str | None = None

        if not settings.firebase_enabled:
            self.error = "Firebase is disabled by FIREBASE_ENABLED."
            return

        if not settings.firebase_credentials_path:
            self.error = "Firebase service account JSON was not found."
            return

        if not settings.firebase_credentials_path.exists():
            self.error = (
                "Firebase service account JSON does not exist at "
                f"{settings.firebase_credentials_path}."
            )
            return

        try:
            try:
                self._app = firebase_admin.get_app()
            except ValueError:
                options: dict[str, str] = {}
                if settings.firebase_project_id:
                    options["projectId"] = settings.firebase_project_id

                self._app = firebase_admin.initialize_app(
                    credentials.Certificate(str(settings.firebase_credentials_path)),
                    options,
                )

            self._db = firestore.client(app=self._app)
            self._enabled = True
        except Exception as exc:  # pragma: no cover - depends on local secrets.
            self.error = f"Firebase Admin initialization failed: {exc}"
            self._enabled = False

    @property
    def enabled(self) -> bool:
        return self._enabled and self._db is not None

    def verify_authorization(self, authorization: str | None) -> dict[str, Any] | None:
        if not self.enabled:
            return None

        token = dev_store.extract_bearer_token(authorization)
        if not token:
            return None

        if token.startswith("dev-") or token.count(".") != 2:
            return None

        try:
            return auth.verify_id_token(
                token,
                app=self._app,
                clock_skew_seconds=60,
            )
        except Exception as exc:
            raise AuthError("Invalid or expired Firebase session.") from exc

    def user_from_authorization(
        self,
        authorization: str | None,
        *,
        payload: dict[str, Any] | None = None,
        require_active: bool = True,
    ) -> dict[str, Any] | None:
        claims = self.verify_authorization(authorization)
        if not claims:
            return None
        return self.get_or_create_user(
            claims,
            payload=payload,
            require_active=require_active,
        )

    def get_or_create_user(
        self,
        claims: dict[str, Any],
        *,
        payload: dict[str, Any] | None = None,
        require_active: bool = True,
    ) -> dict[str, Any]:
        self._require_enabled()
        uid = str(claims["uid"])
        user_ref = self._db.collection("users").document(uid)  # type: ignore[union-attr]
        snapshot = user_ref.get()

        if snapshot.exists:
            user = snapshot.to_dict() or {}
            user.setdefault("id", uid)
            user.setdefault("authProvider", "firebase")
        else:
            user = self._build_default_user(uid, claims, payload)
            user_ref.set(user)
            self.add_activity(uid, "Registered account")

        updates = self._profile_updates_from_payload(user, claims, payload)
        if updates:
            user.update(updates)
            user_ref.set(user, merge=True)

        if require_active and not user.get("isActive", True):
            raise AuthError("Account is inactive.")

        return dev_store.public_user(user)

    def update_user(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        self._require_enabled()
        user_ref = self._db.collection("users").document(user_id)  # type: ignore[union-attr]
        snapshot = user_ref.get()
        if not snapshot.exists:
            raise AuthError("Authentication required.")

        user = snapshot.to_dict() or {}
        user.update(updates)
        user["id"] = user_id
        user_ref.set(user, merge=True)
        return dev_store.public_user(user)

    def update_password(self, user_id: str) -> dict[str, Any]:
        user = self.update_user(user_id, {"lastPasswordChange": dev_store.utc_now()})
        self.add_activity(user_id, "Changed password")
        return user

    def deactivate_user(self, user_id: str) -> None:
        self.update_user(user_id, {"isActive": False})
        self.add_activity(user_id, "Deactivated account")
        try:
            auth.update_user(user_id, disabled=True, app=self._app)
        except Exception:
            pass

    def delete_user(self, user_id: str) -> None:
        self._require_enabled()
        user_ref = self._db.collection("users").document(user_id)  # type: ignore[union-attr]
        for collection_name in ("activities", "predictions", "feedback"):
            for document in user_ref.collection(collection_name).stream():
                document.reference.delete()
        user_ref.delete()
        try:
            auth.delete_user(user_id, app=self._app)
        except Exception:
            pass

    def add_activity(
        self,
        user_id: str,
        activity: str,
        status: str = "completed",
    ) -> dict[str, Any]:
        self._require_enabled()
        entry = {
            "id": f"act-{dev_store.uuid4()}",
            "date": dev_store.utc_now(),
            "activity": activity,
            "status": status,
        }
        self._db.collection("users").document(user_id).collection(  # type: ignore[union-attr]
            "activities",
        ).document(entry["id"]).set(entry)
        return entry

    def list_activities(self, user_id: str) -> list[dict[str, Any]]:
        self._require_enabled()
        documents = (
            self._db.collection("users")  # type: ignore[union-attr]
            .document(user_id)
            .collection("activities")
            .order_by("date", direction=firestore.Query.DESCENDING)
            .stream()
        )
        return [self._document_data(document) for document in documents]

    def add_prediction(
        self,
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
        self._require_enabled()
        entry = {
            "id": f"pred-{dev_store.uuid4()}",
            "date": dev_store.utc_now(),
            "imageUrl": dev_store.image_data_url(image_bytes, content_type),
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

        self._db.collection("users").document(user_id).collection(  # type: ignore[union-attr]
            "predictions",
        ).document(entry["id"]).set(entry)
        return entry

    def list_predictions(self, user_id: str) -> list[dict[str, Any]]:
        self._require_enabled()
        documents = (
            self._db.collection("users")  # type: ignore[union-attr]
            .document(user_id)
            .collection("predictions")
            .order_by("date", direction=firestore.Query.DESCENDING)
            .stream()
        )
        return [self._document_data(document) for document in documents]

    def add_prediction_feedback(
        self,
        user_id: str,
        prediction_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        self._require_enabled()
        user_ref = self._db.collection("users").document(user_id)  # type: ignore[union-attr]
        prediction_ref = user_ref.collection("predictions").document(prediction_id)
        prediction_snapshot = prediction_ref.get()
        if not prediction_snapshot.exists:
            raise StoreError("Prediction was not found for this account.")

        prediction = prediction_snapshot.to_dict() or {}
        now = dev_store.utc_now()
        entry = {
            "id": f"fb-{dev_store.uuid4()}",
            "date": now,
            "predictionId": prediction_id,
            "feedbackType": payload["feedbackType"],
            "actualLabel": payload.get("actualLabel"),
            "notes": (payload.get("notes") or "").strip() or None,
            "reviewStatus": "queued",
            "predictedDisease": prediction.get("disease", ""),
            "predictedDiseaseId": prediction.get("diseaseId", ""),
            "predictedConfidence": prediction.get("confidence", 0),
            "imageUrl": prediction.get("imageUrl"),
            "model": prediction.get("model"),
        }
        feedback_summary = {
            key: entry[key]
            for key in ("id", "date", "feedbackType", "actualLabel", "reviewStatus")
        }
        user_ref.collection("feedback").document(entry["id"]).set(entry)
        prediction_ref.set({"feedback": feedback_summary}, merge=True)
        return entry

    def list_prediction_feedback(self, user_id: str) -> list[dict[str, Any]]:
        self._require_enabled()
        documents = (
            self._db.collection("users")  # type: ignore[union-attr]
            .document(user_id)
            .collection("feedback")
            .order_by("date", direction=firestore.Query.DESCENDING)
            .stream()
        )
        return [self._document_data(document) for document in documents]

    def _require_enabled(self) -> None:
        if not self.enabled:
            raise AuthError(self.error or "Firebase is not configured.")

    def _build_default_user(
        self,
        uid: str,
        claims: dict[str, Any],
        payload: dict[str, Any] | None,
    ) -> dict[str, Any]:
        email = str(payload.get("email") or claims.get("email") or "") if payload else str(claims.get("email") or "")
        name = str(payload.get("name") or claims.get("name") or email) if payload else str(claims.get("name") or email)
        farm_name = str(payload.get("farmName") or "") if payload else ""
        region = str(payload.get("region") or "") if payload else ""
        user = dev_store.default_user(
            name=name,
            email=email,
            farm_name=farm_name,
            region=region,
        )
        user["id"] = uid
        user["authProvider"] = "firebase"
        user["firebaseUid"] = uid
        user["emailVerified"] = bool(claims.get("email_verified", False))
        if claims.get("picture"):
            user["avatarUrl"] = str(claims["picture"])
        return user

    def _profile_updates_from_payload(
        self,
        user: dict[str, Any],
        claims: dict[str, Any],
        payload: dict[str, Any] | None,
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if claims.get("email") and not user.get("email"):
            updates["email"] = str(claims["email"])
        if claims.get("name") and not user.get("name"):
            updates["name"] = str(claims["name"])
        if claims.get("picture") and not user.get("avatarUrl"):
            updates["avatarUrl"] = str(claims["picture"])

        if payload:
            if payload.get("name"):
                updates["name"] = str(payload["name"]).strip()
            if payload.get("email"):
                updates["email"] = dev_store.normalize_email(str(payload["email"]))
            if payload.get("region") and not user.get("region"):
                updates["region"] = str(payload["region"]).strip()
            if payload.get("farmName") and not user.get("farm", {}).get("name"):
                farm = dict(user.get("farm") or {})
                farm["name"] = str(payload["farmName"]).strip()
                updates["farm"] = farm

        updates["authProvider"] = "firebase"
        updates["firebaseUid"] = str(claims["uid"])
        updates["emailVerified"] = bool(claims.get("email_verified", False))
        return updates

    @staticmethod
    def _document_data(document: Any) -> dict[str, Any]:
        data = document.to_dict() or {}
        data.setdefault("id", document.id)
        return data

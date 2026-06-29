from __future__ import annotations

from dataclasses import dataclass


DISEASE_CLASS_ORDER = ("cssvd", "anthracnose", "healthy")
INVALID_UPLOAD_CLASS_ID = "not_cocoa_leaf"
TRAINING_CLASS_ORDER = (*DISEASE_CLASS_ORDER, INVALID_UPLOAD_CLASS_ID)

# Backward-compatible alias used by older code and existing 3-class models.
CLASS_ORDER = DISEASE_CLASS_ORDER


@dataclass(frozen=True)
class DiseaseInfo:
    diseaseId: str
    disease: str
    description: str
    recommendation: str


DISEASE_CATALOG: dict[str, DiseaseInfo] = {
    "cssvd": DiseaseInfo(
        diseaseId="cssvd",
        disease="CSSVD",
        description=(
            "Cocoa Swollen Shoot Virus Disease patterns were detected in the "
            "uploaded leaf image."
        ),
        recommendation=(
            "Isolate suspected trees, remove severely affected plants under "
            "extension guidance, and monitor mealybug vectors."
        ),
    ),
    "anthracnose": DiseaseInfo(
        diseaseId="anthracnose",
        disease="Anthracnose Leaf",
        description=(
            "Anthracnose leaf symptoms were detected in the uploaded cocoa "
            "leaf image."
        ),
        recommendation=(
            "Remove heavily affected leaves, improve sanitation and airflow, "
            "and confirm control measures with an agronomist."
        ),
    ),
    "healthy": DiseaseInfo(
        diseaseId="healthy",
        disease="Healthy Leaf",
        description=(
            "The uploaded cocoa leaf passed the cocoa-leaf image gate and did "
            "not match the trained disease classes strongly enough to flag an "
            "infection."
        ),
        recommendation=(
            "Continue routine field scouting and re-scan if new symptoms appear."
        ),
    ),
}


def is_invalid_upload_class(class_id: str) -> bool:
    return class_id == INVALID_UPLOAD_CLASS_ID


def is_supported_disease_class(class_id: str) -> bool:
    return class_id in DISEASE_CATALOG


def get_disease_info(class_id_or_index: str | int) -> DiseaseInfo:
    if isinstance(class_id_or_index, int):
        try:
            disease_id = DISEASE_CLASS_ORDER[class_id_or_index]
        except IndexError as exc:
            raise ValueError(
                f"Unsupported disease class index: {class_id_or_index}"
            ) from exc
    else:
        disease_id = class_id_or_index

    try:
        return DISEASE_CATALOG[disease_id]
    except KeyError as exc:
        raise ValueError(f"Unsupported disease class: {disease_id}") from exc

import numpy as np
from dataclasses import dataclass
from ..config import settings
from ..ml.model_loader import get_models
from ..ml.feature_extractor import extract_features
from ..utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class Classification:
    nrw_type: str
    confidence: float
    status: str


def classify_anomaly(features: dict) -> Classification:
    models = get_models()

    if models.type_classifier is None or models.scaler is None:
        hint = features.get("hint")
        return Classification(
            nrw_type=hint or "unknown",
            confidence=0.5 if hint else 0.0,
            status="classified" if hint else "detected",
        )

    try:
        X = extract_features(features, scaler=models.scaler)
        probs = models.type_classifier.predict_proba(X)[0]
        classes = models.type_classifier.classes_
        max_idx = int(np.argmax(probs))
        max_prob = float(probs[max_idx])
        predicted = str(classes[max_idx])

        if max_prob < settings.classification_unknown_threshold:
            return Classification(nrw_type="unknown", confidence=max_prob, status="classified")
        if max_prob < settings.classification_confidence_threshold:
            return Classification(nrw_type="uncertain", confidence=max_prob, status="classified")

        return Classification(nrw_type=predicted, confidence=max_prob, status="classified")
    except Exception as e:
        logger.exception("Classification failed: %s", e)
        hint = features.get("hint")
        return Classification(
            nrw_type=hint or "unknown",
            confidence=0.5 if hint else 0.0,
            status="classified" if hint else "detected",
        )

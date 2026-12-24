import logging
from dataclasses import dataclass, field
from typing import Any

from database import search_similar_incidents
from embeddings import build_incident_text, generate_embedding
from investigator import (
    investigate_incident,
    normalize_incident,
    validate_incident,
)

logger = logging.getLogger(__name__)


@dataclass
class WorkflowState:
    incident: dict

    normalized_incident: dict | None = None
    incident_text: str | None = None
    embedding: list[float] | None = None

    historical_incidents: list[dict] = field(default_factory=list)
    investigation: dict | None = None


def run_investigation_workflow(incident: dict) -> WorkflowState:
    state = WorkflowState(incident=incident)

    if not validate_incident(state.incident):
        raise ValueError("Invalid incident data received")

    state.normalized_incident = normalize_incident(state.incident)

    state.incident_text = build_incident_text(state.normalized_incident)

    state.embedding = generate_embedding(state.incident_text)

    try:
        state.historical_incidents = search_similar_incidents(state.embedding, limit=5)
    except Exception:
        logger.exception("Historical incident retrieval failed")
        state.historical_incidents = []

    state.investigation = investigate_incident(
        state.normalized_incident,
        historical_incidents=state.historical_incidents,
    )

    return state

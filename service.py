import logging

from database import (
    get_connection,
    save_incident,
    save_incident_embedding,
    save_investigation,
    search_similar_incidents,
)
from embeddings import MODEL_NAME, build_incident_text, generate_embedding
from investigator import investigate_incident

# Important note from transaction part whoever owns the connection manages commit and rollback. WHOEVER OWNS IT IN THIS CASE IT'S SERVICE.PY'S FUNCTION.
logger = logging.getLogger(__name__)


def investigate_and_store_incident(incident):
    incident_text = build_incident_text(incident)
    embedding = generate_embedding(incident_text)

    historical_incidents = search_similar_incidents(
        embedding,
        limit=5,
    )

    connection = get_connection()

    try:
        incident_id = save_incident(incident, connection)
        logger.info("Incident saved with ID %s", incident_id)

        investigation = investigate_incident(
            incident,
            historical_incidents=historical_incidents,
        )

        investigation_id = save_investigation(investigation, incident_id, connection)
        logger.info(
            "Investigation saved with ID %s for incident %s",
            investigation_id,
            incident_id,
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

        # Generate and store the embedding separately.
    try:
        save_incident_embedding(
            incident_id,
            embedding,
            MODEL_NAME,
        )

        logger.info("Embedding saved for incident %s", incident_id)

    except Exception:
        logger.exception(
            "Failed to save embedding for incident %s",
            incident_id,
        )

    return {
        "incident_id": incident_id,
        "investigation_id": investigation_id,
        **investigation,
        "retrieved_incidents": historical_incidents,
    }

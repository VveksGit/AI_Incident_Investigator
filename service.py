import logging

from database import (
    get_connection,
    save_incident,
    save_incident_embedding,
    save_investigation,
)
from embeddings import MODEL_NAME
from workflow import run_investigation_workflow

# Important note from transaction part whoever owns the connection manages commit and rollback. WHOEVER OWNS IT IN THIS CASE IT'S SERVICE.PY'S FUNCTION.
logger = logging.getLogger(__name__)


def investigate_and_store_incident(incident):
    state = run_investigation_workflow(incident)

    connection = get_connection()

    try:
        incident_id = save_incident(incident, connection)
        logger.info("Incident saved with ID %s", incident_id)

        investigation_id = save_investigation(
            state.investigation,
            incident_id,
            connection,
        )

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

    try:
        save_incident_embedding(
            incident_id,
            state.embedding,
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
        **state.investigation,
        "retrieved_incidents": state.historical_incidents,
    }

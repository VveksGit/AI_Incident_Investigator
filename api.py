import logging
from datetime import datetime
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from database import (
    get_incident_by_id,
    get_incidents,
    get_investigation_by_incident_id,
    search_similar_incidents,
)
from embeddings import generate_embedding
from service import investigate_and_store_incident

logger = logging.getLogger(__name__)

app = FastAPI()


class IncidentRequest(BaseModel):
    service: str
    timestamp: str
    description: str
    logs: list[str]
    deployment: dict


class HypothesisResponse(BaseModel):
    cause: str
    evidence: list[str]
    confidence: Literal["low", "medium", "high"]


class RetrievedIncidentResponse(BaseModel):
    incident_id: int
    service: str
    description: str
    cosine_distance: float


class InvestigationResponse(BaseModel):
    incident_id: int
    investigation_id: int
    incident_type: str
    summary: str
    hypotheses: list[HypothesisResponse]
    missing_information: list[str]
    retrieved_incidents: list[RetrievedIncidentResponse]


class IncidentResponse(BaseModel):
    id: int
    service: str
    timestamp: datetime
    description: str
    created_at: datetime


class StoredInvestigationResponse(BaseModel):
    id: int
    incident_id: int
    incident_type: str
    summary: str
    hypotheses: list[HypothesisResponse]
    missing_information: list[str]
    created_at: datetime


class IncidentSearchRequest(BaseModel):
    query: str
    limit: int = 5


@app.get("/")
def root():
    return {"message": "Incident Investigator API is running"}


@app.post("/incidents/investigate", response_model=InvestigationResponse)
def investigate_incident_endpoint(incident_data: IncidentRequest):
    try:
        incident = incident_data.model_dump()
        return investigate_and_store_incident(incident)

    except psycopg.Error as e:
        logger.exception("Database error during incident investigation")
        raise HTTPException(
            status_code=503,
            detail="Database service is temporarily unavailable.",
        )

    except Exception as e:
        logger.exception("Unexpected error during incident investigation")
        raise HTTPException(
            status_code=500,
            detail="Incident investigation service is temporarily unavailable.",
        )


@app.get("/incidents", response_model=list[IncidentResponse])
def get_incidents_endpoint():
    try:
        return get_incidents()

    except psycopg.Error:
        logger.exception("Database error while retrieving data")
        raise HTTPException(
            status_code=503, detail="Database service is temporarily unavailable."
        )


@app.get("/incidents/{incident_id}", response_model=IncidentResponse)
def get_incident_endpoint(incident_id: int):
    try:
        incident = get_incident_by_id(incident_id)

        if incident is None:
            raise HTTPException(status_code=404, detail="Incident not found.")

        return incident
    except psycopg.Error:
        logger.exception("Database error while retrieving data")
        raise HTTPException(
            status_code=503, detail="Database service is temporarily unavailable."
        )


@app.get(
    "/incidents/{incident_id}/investigation", response_model=StoredInvestigationResponse
)
def get_investigation_endpoint(incident_id: int):
    try:
        investigation = get_investigation_by_incident_id(incident_id)

        if investigation is None:
            raise HTTPException(status_code=404, detail="Investigation not found.")

        return investigation
    except psycopg.Error:
        logger.exception("Database error while retrieving data")
        raise HTTPException(
            status_code=503, detail="Database service is temporarily unavailable."
        )


@app.post("/incidents/search")
def search_incidents(request: IncidentSearchRequest):
    query = request.query.strip()

    if not query:
        raise HTTPException(
            status_code=422,
            detail="Search query cannot be empty.",
        )

    if not 1 <= request.limit <= 20:
        raise HTTPException(
            status_code=422,
            detail="Limit must be between 1 and 20.",
        )

    try:
        embedding = generate_embedding(query)
        results = search_similar_incidents(
            embedding,
            limit=request.limit,
        )

        return {
            "query": query,
            "results": results,
        }

    except psycopg.Error:
        logger.exception("Database error during incident search")
        raise HTTPException(
            status_code=503,
            detail="Database unavailable.",
        )

    except Exception:
        logger.exception("Unexpected error during incident search")
        raise HTTPException(
            status_code=500,
            detail="Incident search failed.",
        )

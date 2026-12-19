import json
import logging

from llm import run_tool_workflow
from tools import SEARCH_HISTORICAL_INCIDENTS_TOOL

logger = logging.getLogger(__name__)


def validate_incident(incident):
    required_fields = ["service", "timestamp", "description", "logs", "deployment"]
    for field in required_fields:
        if field not in incident:
            return False
    return True


def normalize_incident(incident):
    normalized = incident.copy()

    normalized["service"] = incident["service"].strip()
    normalized["timestamp"] = incident["timestamp"].strip()
    normalized["description"] = incident["description"].strip()

    normalized["logs"] = [log.strip() for log in incident["logs"] if log.strip()]

    return normalized


def build_prompt(incident, historical_incidents=None):
    historical_context = "No relevant historical incidents were retrieved."

    if historical_incidents:
        historical_context = json.dumps(
            historical_incidents,
            indent=2,
        )

    prompt = f"""
      You are an incident investigation assistant.

      Analyze the following software incident.

      Service:
      {incident["service"]}

      Timestamp:
      {incident["timestamp"]}

      Description:
      {incident["description"]}

      Logs:
      {chr(10).join(incident["logs"])}

      Deployment:
      Version: {incident["deployment"]["version"]}
      Deployed at: {incident["deployment"]["deployed_at"]}
      Historical incidents retrieved from the database: {historical_context}

      Rules for historical context:
      - Historical incidents are context only, not proof of the cause of the current incident.
      - Do not present logs or evidence from historical incidents as evidence observed in the current incident.
      - Use historical incidents to inform possible hypotheses, but base current-incident evidence on the current incident's own data.
      - If no historical incidents were retrieved, analyze the current incident using only its provided data.

      Return ONLY valid JSON.

      The JSON must follow this exact structure:

      {{
          "incident_type": "string",
          "summary": "string",
          "hypotheses": [
              {{
                  "cause": "string",
                  "evidence": ["string"],
                  "confidence": "low | medium | high"
              }}
          ],
          "missing_information": ["string"]
      }}

      Rules:
      - Do not use Markdown.
      - Do not include explanations outside the JSON.
      - Do not include recommendations.
      - Do not claim a hypothesis is confirmed unless the provided evidence establishes it.
      - Do not invent evidence.
      - Confidence describes how strongly the provided evidence supports the hypothesis.
    """

    return prompt


def validate_investigation(investigation):
    required_fields = ["incident_type", "summary", "hypotheses", "missing_information"]

    for field in required_fields:
        if field not in investigation:
            return False

    if not isinstance(investigation["incident_type"], str):
        return False

    if not isinstance(investigation["summary"], str):
        return False

    if not isinstance(investigation["hypotheses"], list):
        return False

    if not isinstance(investigation["missing_information"], list):
        return False

    for hypothesis in investigation["hypotheses"]:
        if not isinstance(hypothesis, dict):
            return False

        if "cause" not in hypothesis:
            return False

        if "evidence" not in hypothesis:
            return False

        if "confidence" not in hypothesis:
            return False

        if not isinstance(hypothesis["cause"], str):
            return False

        if not isinstance(hypothesis["evidence"], list):
            return False

        if hypothesis["confidence"] not in ["low", "medium", "high"]:
            return False

    return True


def investigate_incident(incident, historical_incidents=None):

    if not validate_incident(incident):
        logger.warning("Invalid incident data received")
        raise ValueError("Invalid incident data received")

    normalized_incident = normalize_incident(incident)
    prompt = build_prompt(
        normalized_incident,
        historical_incidents=historical_incidents,
    )

    result = run_tool_workflow(
        prompt,
        tools=[SEARCH_HISTORICAL_INCIDENTS_TOOL],
    )
    content = result["content"]
    investigation = json.loads(content)

    if not validate_investigation(investigation):
        logger.warning("LLM investigation output failed validation")
        raise ValueError("LLM investigation output failed validation")

    with open("llm_response.json", "w") as file:
        json.dump(result, file, indent=4)

    return investigation

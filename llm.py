import json
import logging
import os
import time

import requests
from dotenv import load_dotenv

from tools import execute_tool, TOOL_REGISTRY

from pydantic import BaseModel
from typing import Any


class ToolFunction(BaseModel):
    name: str
    arguments: str


class ToolCall(BaseModel):
    id: str
    function: ToolFunction


class LLMResponse(BaseModel):
    choices: list[dict[str, Any]]


load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MAX_TOOL_CALLS = 5


def call_llm(prompt):
    api_key = os.getenv("OPENROUTER_API_KEY")

    url = "https://openrouter.ai/api/v1/chat/completions"

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    data = {
        "model": os.getenv("OPENROUTER_MODEL"),
        "messages": [
            {
                "role": "system",
                "content": "You are an incident investigation assistant.",
            },
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
    }

    for attempt in range(3):
        try:
            response = requests.post(
                url,
                headers=headers,
                json=data,
                timeout=int(os.getenv("LLM_TIMEOUT")),
            )

            response.raise_for_status()
            return response.json()

        except requests.HTTPError as e:
            logger.error(
                "LLM HTTP ERROR (attempt %s/3): %s",
                attempt + 1,
                e,
            )

            if response.status_code < 500 or attempt == 2:
                raise

            time.sleep(2)

        except requests.RequestException as e:
            logger.error(
                "LLM API ERROR (attempt %s/3): %s",
                attempt + 1,
                e,
            )

            if attempt == 2:
                raise

            time.sleep(2)

        except ValueError as e:
            logger.error("LLM RESPONSE ERROR: %s", e)
            raise


def send_llm_request(data):
    api_key = os.getenv("OPENROUTER_API_KEY")

    url = "https://openrouter.ai/api/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    for attempt in range(3):
        try:
            response = requests.post(
                url,
                headers=headers,
                json=data,
                timeout=int(os.getenv("LLM_TIMEOUT")),
            )

            response.raise_for_status()
            return response.json()

        except requests.HTTPError as e:
            logger.error(
                "LLM HTTP ERROR (attempt %s/3): %s",
                attempt + 1,
                e,
            )

            if response.status_code < 500 or attempt == 2:
                raise

            time.sleep(2)

        except requests.RequestException as e:
            logger.error(
                "LLM API ERROR (attempt %s/3): %s",
                attempt + 1,
                e,
            )

            if attempt == 2:
                raise

            time.sleep(2)

        except ValueError as e:
            logger.error("LLM RESPONSE ERROR: %s", e)
            raise


def call_llm_with_tools(prompt, tools):
    data = {
        "model": os.getenv("OPENROUTER_MODEL"),
        "messages": [
            {
                "role": "system",
                "content": "You are an incident investigation assistant.",
            },
            {"role": "user", "content": prompt},
        ],
        "tools": tools,
        "tool_choice": "auto",
    }

    return send_llm_request(data)


def run_tool_workflow(prompt, tools):
    messages = [
        {
            "role": "system",
            "content": "You are an incident investigation assistant.",
        },
        {"role": "user", "content": prompt},
    ]

    response = call_llm_with_tools(prompt, tools)
    validated_response = LLMResponse.model_validate(response)

    assistant_message = validated_response.choices[0]["message"]
    tool_calls = assistant_message.get("tool_calls")

    if tool_calls:
        tool_calls = [
            ToolCall.model_validate(tool_call).model_dump() for tool_call in tool_calls
        ]

    if not tool_calls:
        return assistant_message

    if len(tool_calls) > MAX_TOOL_CALLS:
        raise ValueError("Maximum tool call limit exceeded.")

    messages.append(assistant_message)

    for tool_call in tool_calls:
        tool_name = tool_call["function"]["name"]

        logger.info("LLM requested tool: %s", tool_name)

        if tool_name not in TOOL_REGISTRY:
            raise ValueError(f"Unknown tool requested: {tool_name}")
        arguments = json.loads(tool_call["function"]["arguments"])

        try:
            result = execute_tool(tool_name, arguments)
            logger.info("Tool executed successfully: %s", tool_name)
            tool_result = json.dumps(result)

        except Exception as e:
            logger.error("TOOL EXECUTION ERROR: %s", e)
            tool_result = json.dumps({"error": "Tool execution failed."})

        messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": tool_result,
            }
        )

    data = {
        "model": os.getenv("OPENROUTER_MODEL"),
        "messages": messages,
    }

    response = send_llm_request(data)

    return response["choices"][0]["message"]

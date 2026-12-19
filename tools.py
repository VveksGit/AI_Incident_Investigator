from database import search_similar_incidents
from embeddings import generate_embedding


def search_historical_incidents(query: str, limit: int = 5):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("Limit must be an integer.")

    if not 1 <= limit <= 20:
        raise ValueError("Limit must be between 1 and 20.")

    embedding = generate_embedding(query)

    results = search_similar_incidents(
        embedding,
        limit=limit,
    )

    return results


SEARCH_HISTORICAL_INCIDENTS_TOOL = {
    "type": "function",
    "function": {
        "name": "search_historical_incidents",
        "description": (
            "Search historical incidents for cases similar to "
            "the current incident. Use this when historical context "
            "could help the investigation."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "A description of the incident or technical "
                        "problem to search for."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of historical incidents to return.",
                    "default": 5,
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}

TOOL_REGISTRY = {
    "search_historical_incidents": search_historical_incidents,
}


def execute_tool(tool_name: str, arguments: dict):
    if not isinstance(tool_name, str):
        raise ValueError("Tool name must be a string.")

    if tool_name not in TOOL_REGISTRY:
        raise ValueError(f"Unknown tool: {tool_name}")

    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a dictionary.")

    if tool_name == "search_historical_incidents":
        allowed_arguments = {"query", "limit"}

        if not set(arguments).issubset(allowed_arguments):
            raise ValueError("Unexpected tool arguments.")

        if "query" not in arguments:
            raise ValueError("Missing required argument: query")

    tool_function = TOOL_REGISTRY[tool_name]

    return tool_function(**arguments)

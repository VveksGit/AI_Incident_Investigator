from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

model = SentenceTransformer(MODEL_NAME)


def generate_embedding(text: str) -> list[float]:
    embedding = model.encode(text, normalize_embeddings=True)
    return embedding.tolist()


def build_incident_text(incident: dict) -> str:
    return (
        f"Service: {incident.get('service', '')}\n"
        f"Description: {incident.get('description', '')}\n"
        f"Logs: {incident.get('logs', [])}\n"
        f"Deployment: {incident.get('deployment', {})}"
    )

from pathlib import Path

from dotenv import load_dotenv
from google import genai
import numpy as np
from numpy.linalg import norm

from src.retry import call_with_retry

load_dotenv()
client = genai.Client()

POLICY_PATH = Path(__file__).resolve().parent.parent / "data" / "company_policy.md"
EMBEDDING_MODEL = "gemini-embedding-001"


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    dot_product = np.dot(vec_a, vec_b)

    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return float(dot_product / (norm_a * norm_b))


def load_policy_chunks(file_path: Path = POLICY_PATH) -> list[str]:
    """Read the markdown policy document and split it into section chunks."""
    text = file_path.read_text(encoding="utf-8")
    raw_sections = text.split("\n## ")
    return [f"## {section.strip()}" for section in raw_sections[1:] if section.strip()]


def embed_texts(texts: list[str]) -> list[np.ndarray]:
    """Convert a list of text strings into embedding vectors in one API call."""
    response = call_with_retry(
        client.models.embed_content,
        model=EMBEDDING_MODEL,
        contents=texts,
    )
    return [np.array(item.values, dtype=np.float32) for item in response.embeddings]


class PolicyRetriever:
    """In-memory vector retriever for company policy sections."""

    def __init__(self, file_path: Path = POLICY_PATH) -> None:
        self.chunks = load_policy_chunks(file_path)
        self.chunk_embeddings = embed_texts(self.chunks)

    def search(self, query: str, top_k: int = 2) -> list[dict]:
        """Return the top_k most relevant policy sections for a given query."""
        query_vector = embed_texts([query])[0]

        scored_chunks = []
        for chunk, chunk_vec in zip(self.chunks, self.chunk_embeddings):
            score = cosine_similarity(query_vector, chunk_vec)
            scored_chunks.append({"score": round(score, 4), "content": chunk})

        scored_chunks.sort(key=lambda item: item["score"], reverse=True)
        return scored_chunks[:top_k]


if __name__ == "__main__":
    retriever = PolicyRetriever()
    print(f"Loaded and embedded {len(retriever.chunks)} policy sections.\n")

    test_queries = [
        "I opened my headphones box, can I still return them?",
        "How many days does it take for my card refund to arrive?",
        "My monitor arrived with a cracked screen, what proof do I need?",
    ]

    for q in test_queries:
        print(f"QUERY: {q}")
        matches = retriever.search(q, top_k=2)
        for m in matches:
            title = m["content"].splitlines()[0]
            print(f"  -> [score: {m['score']}] {title}")
        print("-" * 60)
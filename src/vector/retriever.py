from pathlib import Path
from typing import Any

import chromadb
from sentence_transformers import SentenceTransformer


PROJECT_ROOT = Path(__file__).resolve().parents[2]

VECTOR_DB_DIR = PROJECT_ROOT / "vector_db"

COLLECTION_NAME = "retention_knowledge"

EMBEDDING_MODEL = "all-MiniLM-L6-v2"


class RetentionRetriever:
    """Independent ChromaDB semantic search tool."""

    def __init__(
        self,
        vector_db_path: Path = VECTOR_DB_DIR,
        collection_name: str = COLLECTION_NAME,
    ):
        self.vector_db_path = vector_db_path
        self.collection_name = collection_name

        self.client = None
        self.collection = None
        self.embedding_model = None

    def initialize(self):
        """Initialize ChromaDB and the local embedding model."""

        if self.client is None:
            if not self.vector_db_path.exists():
                # No server path in the message: it is shown to users.
                raise RuntimeError(
                    "Vector database not found. Run the ingestion "
                    "script to build it first."
                )

            client = chromadb.PersistentClient(
                path=str(self.vector_db_path)
            )

            try:
                collection = client.get_collection(
                    name=self.collection_name
                )
            except Exception as exc:
                raise RuntimeError(
                    f"ChromaDB collection '{self.collection_name}' "
                    f"was not found."
                ) from exc

            # Only keep the client once the collection is known to
            # exist, so a later call can retry after ingestion.
            self.client = client
            self.collection = collection

        if self.embedding_model is None:
            self.embedding_model = SentenceTransformer(
                EMBEDDING_MODEL
            )

    def search(
        self,
        query: str,
        top_k: int = 3,
    ) -> dict[str, Any]:
        """
        Perform semantic search over the retention knowledge base.
        """

        try:
            if not query or not query.strip():
                return {
                    "success": False,
                    "error": "Search query cannot be empty.",
                }

            if top_k < 1:
                return {
                    "success": False,
                    "error": "top_k must be at least 1.",
                }

            self.initialize()

            query_embedding = self.embedding_model.encode(
                [query],
                normalize_embeddings=True,
            ).tolist()

            results = self.collection.query(
                query_embeddings=query_embedding,
                n_results=top_k,
            )

            documents = results.get("documents", [[]])[0]
            metadatas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]
            ids = results.get("ids", [[]])[0]

            search_results = []

            for index, document in enumerate(documents):
                search_results.append(
                    {
                        "id": ids[index],
                        "document": document,
                        "source": metadatas[index].get(
                            "source",
                            "unknown",
                        ),
                        "distance": round(
                            float(distances[index]),
                            4,
                        ),
                    }
                )

            return {
                "success": True,
                "query": query,
                "results": search_results,
            }

        except Exception as exc:
            return {
                "success": False,
                "error": str(exc),
            }


if __name__ == "__main__":
    retriever = RetentionRetriever()

    test_queries = [
        "What retention offers are available for high churn risk customers?",
        "How should customer retention communication be handled?",
    ]

    for query in test_queries:
        print("\n========================================")
        print(f"QUERY: {query}")
        print("========================================")

        result = retriever.search(
            query=query,
            top_k=3,
        )

        print(result)

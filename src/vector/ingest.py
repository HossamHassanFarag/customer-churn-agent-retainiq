from pathlib import Path

import chromadb
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DOCUMENTS_DIR = PROJECT_ROOT / "documents"
VECTOR_DB_DIR = PROJECT_ROOT / "vector_db"

COLLECTION_NAME = "retention_knowledge"

EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def load_documents() -> list[Document]:
    documents = []

    for file_path in sorted(DOCUMENTS_DIR.glob("*.md")):
        text = file_path.read_text(
            encoding="utf-8"
        )

        documents.append(
            Document(
                page_content=text,
                metadata={
                    "source": file_path.name
                },
            )
        )

    if not documents:
        raise FileNotFoundError(
            f"No Markdown documents found in {DOCUMENTS_DIR}"
        )

    return documents


def split_documents(
    documents: list[Document],
) -> list[Document]:

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=700,
        chunk_overlap=100,
    )

    return splitter.split_documents(documents)


def build_vector_database(
    chunks: list[Document],
):

    VECTOR_DB_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("Loading embedding model...")

    embedding_model = SentenceTransformer(
        EMBEDDING_MODEL
    )

    print("Embedding model loaded.")

    client = chromadb.PersistentClient(
        path=str(VECTOR_DB_DIR)
    )

    # Recreate collection so ingestion is deterministic.
    try:
        client.delete_collection(
            COLLECTION_NAME
        )
    except Exception:
        pass

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME
    )

    texts = [
        chunk.page_content
        for chunk in chunks
    ]

    metadatas = [
        chunk.metadata
        for chunk in chunks
    ]

    ids = [
        f"chunk_{index}"
        for index in range(len(chunks))
    ]

    print(
        f"Creating embeddings for {len(texts)} chunks..."
    )

    embeddings = embedding_model.encode(
        texts,
        normalize_embeddings=True,
    ).tolist()

    collection.add(
        ids=ids,
        documents=texts,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    print("\n========== VECTOR DATABASE ==========")
    print(f"Collection : {COLLECTION_NAME}")
    print(f"Chunks     : {len(chunks)}")
    print(f"Database   : {VECTOR_DB_DIR}")


def main():
    print("Loading documents...")

    documents = load_documents()

    print(
        f"Loaded {len(documents)} source documents."
    )

    chunks = split_documents(documents)

    print(
        f"Created {len(chunks)} document chunks."
    )

    build_vector_database(chunks)


if __name__ == "__main__":
    main()

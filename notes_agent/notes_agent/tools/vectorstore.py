"""
RAG core: chunk scraped documents, embed them locally (no API key needed),
build an in-memory FAISS index, and retrieve the most relevant chunks for
a query. Built fresh per run -- this is a per-subtopic ephemeral index,
not a persistent knowledge base, which keeps things simple and correct
(no stale data, no cross-topic leakage).
"""
from typing import List, Tuple
try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:  # older langchain versions bundle it under langchain.text_splitter
    from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

try:
    from langchain_huggingface import HuggingFaceEmbeddings
except ImportError:
    from langchain_community.embeddings import HuggingFaceEmbeddings

from langchain_community.vectorstores import FAISS

from notes_agent.notes_agent.config import CHUNK_SIZE, CHUNK_OVERLAP, EMBEDDING_MODEL, TOP_K_RETRIEVE

_embeddings = None


def get_embeddings():
    """Lazily instantiate the embedding model (downloads weights on first use)."""
    global _embeddings
    if _embeddings is None:
        _embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    return _embeddings


def chunk_documents(scraped_docs: List[dict]) -> List[Document]:
    """Split scraped page text into overlapping chunks, preserving source metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    docs = []
    for d in scraped_docs:
        for chunk in splitter.split_text(d["content"]):
            docs.append(Document(
                page_content=chunk,
                metadata={"source_url": d["url"], "source_title": d["title"]},
            ))
    return docs


def build_index(chunks: List[Document]):
    """Build an in-memory FAISS vector index from chunked documents."""
    if not chunks:
        return None
    return FAISS.from_documents(chunks, get_embeddings())


def retrieve(vectorstore, query: str, k: int = TOP_K_RETRIEVE) -> List[Tuple[Document, float]]:
    """
    Retrieve top-k chunks for a query, returning (Document, similarity) pairs.
    FAISS's similarity_search_with_score returns L2 distance for the default
    index; we convert to a bounded 0-1 similarity so thresholds in config.py
    are easy to reason about.
    """
    if vectorstore is None:
        return []
    results = vectorstore.similarity_search_with_score(query, k=k)
    converted = []
    for doc, distance in results:
        similarity = 1.0 / (1.0 + distance)  # monotonic decreasing distance -> increasing similarity in (0,1]
        converted.append((doc, similarity))
    return converted

"""
Shared state schema for the LangGraph pipeline.

Every node reads from and writes back a partial dict matching this schema.
Keeping it a flat TypedDict (rather than nested objects) makes it easy to
inspect / log / checkpoint at every step.
"""
from typing import TypedDict, List, Dict, Optional, Any


class SearchResult(TypedDict):
    title: str
    url: str
    snippet: str


class ScrapedDoc(TypedDict):
    url: str
    title: str
    content: str


class RetrievedChunk(TypedDict):
    text: str
    source_url: str
    source_title: str
    score: float


class GroundingReport(TypedDict):
    total_lines: int
    grounded_lines: int
    dropped_lines: List[str]
    grounding_ratio: float


class NotesState(TypedDict, total=False):
    # input
    subtopic: str

    # query planning
    search_queries: List[str]

    # retrieval pipeline
    search_results: List[SearchResult]
    scraped_docs: List[ScrapedDoc]
    num_chunks_indexed: int
    vectorstore: Any            # FAISS index object -- MUST be declared here or LangGraph
                                 # silently drops it between nodes (it only tracks declared keys)
    retrieved_chunks: List[RetrievedChunk]

    # gating / control flow
    status: str                 # "ok" | "insufficient_data" | "error"
    error: Optional[str]

    # generation
    raw_notes: str               # notes straight out of the LLM, pre-grounding-filter
    final_notes: str             # notes after grounding filter, with sources appended
    grounding_report: GroundingReport

    # output
    #output_path: str

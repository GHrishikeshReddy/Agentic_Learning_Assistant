"""
Node functions for the notes-generation graph.

Each function takes the current NotesState and returns a partial dict of
updates (LangGraph merges these into state). Keeping nodes small and
single-purpose makes the pipeline easy to test, log, and swap pieces of.
"""
import json
import os
import re
from datetime import datetime

import numpy as np
from langchain_groq import ChatGroq

from notes_agent.notes_agent.config import (
    GROQ_API_KEY, GENERATION_MODEL, QUERY_PLANNER_MODEL, LLM_TEMPERATURE,
    NUM_SEARCH_QUERIES, MAX_URLS_TO_SCRAPE,
    MIN_CHUNKS_REQUIRED, MIN_RETRIEVAL_SCORE, TOP_K_RETRIEVE,
    GROUNDING_SIM_THRESHOLD, DROP_UNGROUNDED_LINES, 
)
from notes_agent.notes_agent.agent.prompts import (
    QUERY_PLANNER_SYSTEM, QUERY_PLANNER_USER,
    NOTE_GENERATION_SYSTEM, NOTE_GENERATION_USER,
)
from notes_agent.notes_agent.agent.state import NotesState
from notes_agent.notes_agent.tools.web_search import search_multiple
from notes_agent.notes_agent.tools.scraper import scrape_many
from notes_agent.notes_agent.tools.vectorstore import chunk_documents, build_index, retrieve, get_embeddings


def _llm(model: str, temperature: float = LLM_TEMPERATURE) -> ChatGroq:
    if not GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Add it to a .env file or export it as an environment variable."
        )
    return ChatGroq(model=model, temperature=temperature, api_key=GROQ_API_KEY)


# ---------------------------------------------------------------------------
# 1. Query planning
# ---------------------------------------------------------------------------
def plan_queries_node(state: NotesState) -> dict:
    subtopic = state["subtopic"]
    llm = _llm(QUERY_PLANNER_MODEL, temperature=0.3)

    messages = [
        ("system", QUERY_PLANNER_SYSTEM.format(n=NUM_SEARCH_QUERIES)),
        ("user", QUERY_PLANNER_USER.format(subtopic=subtopic, n=NUM_SEARCH_QUERIES)),
    ]
    try:
        resp = llm.invoke(messages)
        raw = resp.content.strip()
        raw = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
        queries = json.loads(raw)
        if not isinstance(queries, list) or not queries:
            raise ValueError("empty/invalid query list")
        queries = [str(q).strip() for q in queries if str(q).strip()][:NUM_SEARCH_QUERIES]
    except Exception:
        # Fallback: simple deterministic query variants, guarantees the pipeline never
        # dies just because the planner LLM returned malformed output.
        queries = [
            subtopic,
            f"{subtopic} explained",
            f"{subtopic} definition and examples",
            f"{subtopic} notes",
        ][:NUM_SEARCH_QUERIES]

    return {"search_queries": queries}


# ---------------------------------------------------------------------------
# 2. Web search
# ---------------------------------------------------------------------------
def web_search_node(state: NotesState) -> dict:
    results, diagnostics = search_multiple(state["search_queries"])
    results = results[:MAX_URLS_TO_SCRAPE]

    if not results:
        reason = "; ".join(diagnostics) if diagnostics else "no results returned for any query"
        return {
            "search_results": [],
            "status": "insufficient_data",
            "error": (
                f"Web search returned no usable results. This is very often DuckDuckGo "
                f"rate-limiting -- wait ~30-60s and try again, or reduce NUM_SEARCH_QUERIES / "
                f"run subtopics one at a time. Details: {reason}"
            ),
        }
    return {"search_results": results}


# ---------------------------------------------------------------------------
# 3. Scrape
# ---------------------------------------------------------------------------
def scrape_node(state: NotesState) -> dict:
    urls = [r["url"] for r in state.get("search_results", [])]
    docs, diagnostics = scrape_many(urls)

    if not docs:
        sample = "; ".join(diagnostics[:5])
        return {
            "scraped_docs": [],
            "status": "insufficient_data",
            "error": (
                f"Found {len(urls)} search result(s) but couldn't extract usable text from any "
                f"of them (sites blocking scrapers, JS-only pages, or paywalls are common causes). "
                f"Sample reasons: {sample}"
            ),
        }
    return {"scraped_docs": docs}


# ---------------------------------------------------------------------------
# 4. Index (chunk + embed + FAISS)
# ---------------------------------------------------------------------------
def index_node(state: NotesState) -> dict:
    scraped = state.get("scraped_docs", [])
    if not scraped:
        return {"num_chunks_indexed": 0, "status": "insufficient_data",
                "error": state.get("error") or "No pages could be scraped for this subtopic."}

    chunks = chunk_documents(scraped)
    vs = build_index(chunks)
    return {"num_chunks_indexed": len(chunks), "vectorstore": vs}


# ---------------------------------------------------------------------------
# 5. Retrieve
# ---------------------------------------------------------------------------
def retrieve_node(state: NotesState) -> dict:
    vs = state.get("vectorstore")
    subtopic = state["subtopic"]

    if vs is None:
        return {"retrieved_chunks": [], "status": "insufficient_data",
                "error": "No index was built (no usable scraped content)."}

    hits = retrieve(vs, subtopic, k=TOP_K_RETRIEVE)
    retrieved = [
        {
            "text": doc.page_content,
            "source_url": doc.metadata.get("source_url", ""),
            "source_title": doc.metadata.get("source_title", ""),
            "score": float(score),
        }
        for doc, score in hits
    ]

    # Sufficiency gate: refuse to proceed to generation on thin/weak evidence
    strong_hits = [r for r in retrieved if r["score"] >= MIN_RETRIEVAL_SCORE]
    if len(strong_hits) < MIN_CHUNKS_REQUIRED:
        return {
            "retrieved_chunks": retrieved,
            "status": "insufficient_data",
            "error": (
                f"Only found {len(strong_hits)} sufficiently relevant chunk(s) "
                f"(need {MIN_CHUNKS_REQUIRED}). Refusing to generate notes to avoid "
                f"guessing at ungrounded content."
            ),
        }

    return {"retrieved_chunks": retrieved, "status": "ok"}


# ---------------------------------------------------------------------------
# 6. Generate notes (grounded)
# ---------------------------------------------------------------------------
def generate_node(state: NotesState) -> dict:
    subtopic = state["subtopic"]
    chunks = state.get("retrieved_chunks", [])

    context_block = "\n\n".join(
        f"[{i+1}] (source: {c['source_url']})\n{c['text']}"
        for i, c in enumerate(chunks)
    )

    llm = _llm(GENERATION_MODEL, temperature=LLM_TEMPERATURE)
    messages = [
        ("system", NOTE_GENERATION_SYSTEM),
        ("user", NOTE_GENERATION_USER.format(subtopic=subtopic, context_block=context_block)),
    ]
    resp = llm.invoke(messages)
    raw_notes = resp.content.strip()

    if raw_notes == "INSUFFICIENT_CONTEXT" or not raw_notes:
        return {
            "raw_notes": "",
            "status": "insufficient_data",
            "error": "The model determined the retrieved context did not sufficiently cover the subtopic.",
        }

    return {"raw_notes": raw_notes, "status": "ok"}


# ---------------------------------------------------------------------------
# 7. Grounding check (post-hoc hallucination filter)
# ---------------------------------------------------------------------------
def _cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


def grounding_check_node(state: NotesState) -> dict:
    raw_notes = state.get("raw_notes", "")
    chunks = state.get("retrieved_chunks", [])
    if not raw_notes or not chunks:
        return {"final_notes": raw_notes, "grounding_report": {
            "total_lines": 0, "grounded_lines": 0, "dropped_lines": [], "grounding_ratio": 0.0,
        }}

    embeddings = get_embeddings()
    chunk_vectors = np.array(embeddings.embed_documents([c["text"] for c in chunks]))

    lines = raw_notes.split("\n")
    kept_lines, dropped_lines = [], []
    checkable_count, grounded_count = 0, 0

    for line in lines:
        stripped = line.strip()
        is_heading = stripped.startswith("#")
        is_bullet_or_prose = bool(stripped) and not is_heading

        # Headings / blank lines pass through untouched -- nothing factual to verify.
        if not is_bullet_or_prose:
            kept_lines.append(line)
            continue

        checkable_count += 1
        line_vec = np.array(embeddings.embed_query(stripped))
        best_sim = max(_cosine_sim(line_vec, cv) for cv in chunk_vectors)

        if best_sim >= GROUNDING_SIM_THRESHOLD:
            grounded_count += 1
            kept_lines.append(line)
        else:
            dropped_lines.append(stripped)
            if not DROP_UNGROUNDED_LINES:
                kept_lines.append(line)  # keep but it's logged as ungrounded in the report

    grounding_ratio = (grounded_count / checkable_count) if checkable_count else 1.0

    sources_section = "\n".join(sorted({f"- {c['source_url']}" for c in chunks}))
    final_notes = "\n".join(kept_lines).strip() + f"\n\n## Sources\n{sources_section}\n"

    report = {
        "total_lines": checkable_count,
        "grounded_lines": grounded_count,
        "dropped_lines": dropped_lines,
        "grounding_ratio": round(grounding_ratio, 3),
    }
    return {"final_notes": final_notes, "grounding_report": report}


# ---------------------------------------------------------------------------
# 8. Finalize / save
# ---------------------------------------------------------------------------
def finalize_node(state: NotesState) -> dict:
    # os.makedirs(OUTPUT_DIR, exist_ok=True)
    # subtopic_slug = re.sub(r"[^a-z0-9]+", "_", state["subtopic"].lower()).strip("_")
    # timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # path = os.path.join(OUTPUT_DIR, f"{subtopic_slug}_{timestamp}.md")

    # with open(path, "w", encoding="utf-8") as f:
    #     f.write(state.get("final_notes", ""))

     return {"status": "ok"}



def insufficient_data_node(state: NotesState) -> dict:
    """Terminal node reached when we refuse to generate due to weak evidence."""
    #os.makedirs(OUTPUT_DIR, exist_ok=True)
    message = (
        f"# {state['subtopic']}\n\n"
        f"**Could not generate grounded notes.**\n\n"
        f"Reason: {state.get('error', 'Insufficient reliable source material was found on the web.')}\n\n"
        f"Try rephrasing the subtopic more specifically, or check your internet connection."
    )
    # subtopic_slug = re.sub(r"[^a-z0-9]+", "_", state["subtopic"].lower()).strip("_")
    # timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # path = os.path.join(OUTPUT_DIR, f"{subtopic_slug}_{timestamp}_FAILED.md")
    # with open(path, "w", encoding="utf-8") as f:
    #     f.write(message)
    return {"final_notes": message}

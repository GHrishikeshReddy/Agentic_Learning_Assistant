# Subtopic Notes Generator Agent (LangGraph + Groq + RAG)

Give it **only a subtopic** (e.g. `"first law of thermodynamics"`) — never the parent subject —
and it searches the live web, builds a fresh retrieval index, and writes grounded markdown notes
for that subtopic alone.

## Why this doesn't hallucinate

Most "RAG agents" just stuff context into a prompt and hope. This one enforces groundedness at
**three separate layers**, so a prompt-following failure at any one layer doesn't sink the output:

1. **Retrieval gate** (`retrieve_node`) — if fewer than `MIN_CHUNKS_REQUIRED` chunks clear the
   similarity bar, the agent refuses to generate at all rather than write thin/guessed notes.
2. **Strict generation prompt** (`agent/prompts.py`) — the LLM is told to use *only* the
   retrieved excerpts, omit anything not covered, and output a sentinel
   (`INSUFFICIENT_CONTEXT`) instead of improvising if the context is too weak.
3. **Post-generation grounding filter** (`grounding_check_node`) — this is the real safety net.
   Every bullet/sentence the LLM wrote is independently re-embedded and compared via cosine
   similarity against the retrieved chunks. Any line that isn't actually supported by the source
   material gets **automatically dropped** before the notes are saved — this doesn't rely on the
   LLM "behaving," it mechanically checks the output.

The final notes always end with a **Sources** section of the exact URLs used, so everything is
independently verifiable.

## How subtopic-only search works

The agent never needs the parent subject. `plan_queries_node` asks a small/fast Groq model to
turn the subtopic into several precise search queries, inferring field context from the wording
itself (e.g. it knows "first law of thermodynamics" is physics without being told), then searches
only those queries — never the broader subject.

## Architecture (LangGraph)

```
plan_queries → web_search → scrape → index → retrieve → generate → grounding_check → finalize
                                        │         │           │
                                        └─────────┴───────────┴──→ insufficient_data (END)
```

| Node | File | Purpose |
|---|---|---|
| `plan_queries` | `agent/nodes.py` | LLM expands subtopic → search queries |
| `web_search` | `tools/web_search.py` | DuckDuckGo search, dedup, domain filtering |
| `scrape` | `tools/scraper.py` | Fetch + clean page text (requests + BeautifulSoup) |
| `index` | `tools/vectorstore.py` | Chunk text, embed locally (MiniLM), build in-memory FAISS index |
| `retrieve` | `tools/vectorstore.py` | Similarity search + sufficiency gate |
| `generate` | `agent/nodes.py` | Groq `llama-3.3-70b-versatile` writes notes strictly from context |
| `grounding_check` | `agent/nodes.py` | Embedding-similarity filter drops any ungrounded line |
| `finalize` | `agent/nodes.py` | Saves markdown to `output/` |

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # then paste your Groq API key into .env
```

Get a free Groq API key at https://console.groq.com

## Run

```bash
python main.py "first law of thermodynamics"
```

or run interactively:

```bash
python main.py
```

Output is saved to `output/<subtopic>_<timestamp>.md` and also printed to the terminal, along
with a grounding report, e.g.:

```
Notes generated -> output/first_law_of_thermodynamics_20260709_121500.md
Grounding check: 14/16 lines kept (88% grounded).
Dropped 2 ungrounded line(s) automatically.
```

## Tuning

All thresholds live in `config.py`:
- `MIN_CHUNKS_REQUIRED` / `MIN_RETRIEVAL_SCORE` — how strict the "enough evidence" gate is.
- `GROUNDING_SIM_THRESHOLD` — how strict the post-generation line filter is.
- `DROP_UNGROUNDED_LINES` — set `False` to keep ungrounded lines but only log them in the report,
  instead of silently removing them.
- `NUM_SEARCH_QUERIES`, `RESULTS_PER_QUERY`, `MAX_URLS_TO_SCRAPE` — breadth of research.

## Notes / limitations

- The vector index is rebuilt fresh per run (per subtopic) — there's no persistent knowledge
  base, so there's no risk of stale or cross-topic contamination.
- Embeddings run locally via `sentence-transformers` (`all-MiniLM-L6-v2`) — free, no API key,
  but the model weights (~90MB) download from Hugging Face on first run, so the machine needs
  general internet access the first time (not just to Groq).
- PDF-only sources are skipped for simplicity/robustness; only HTML pages are scraped.
- If a subtopic is too obscure or ambiguous for search to surface good material, the agent will
  explicitly say so (`output/..._FAILED.md`) rather than fabricate notes.

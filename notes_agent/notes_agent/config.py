"""
Central configuration for the Notes Generator Agent.
All tunable knobs live here so behavior can be adjusted without touching agent logic.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ---- Groq / LLM ----
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GENERATION_MODEL = os.getenv("GROQ_GENERATION_MODEL", "llama-3.3-70b-versatile")
QUERY_PLANNER_MODEL = os.getenv("GROQ_QUERY_MODEL", "llama-3.1-8b-instant")  # cheap/fast for query expansion
LLM_TEMPERATURE = 0.2  # low temperature -> less creative drift -> less hallucination

# ---- Debugging ----
VERBOSE = True  # print per-query/per-URL diagnostics to stdout; set False for quiet runs

# ---- Web search ----
NUM_SEARCH_QUERIES = 3          # how many query variants the LLM should produce (fewer = less rate-limit risk)
RESULTS_PER_QUERY = 5           # search results fetched per query
MAX_URLS_TO_SCRAPE = 12         # dedup cap across all queries (raised: many URLs fail to scrape, so over-provision)
BLOCKED_DOMAINS = [
    "pinterest.", "quora.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "tiktok.com", "reddit.com", "youtube.com",
]

# ---- Scraping ----
REQUEST_TIMEOUT = 10             # seconds
MAX_CHARS_PER_PAGE = 15000       # truncate very long pages
MIN_CHARS_PER_PAGE = 150         # discard pages with too little usable text

# ---- Chunking / embedding / retrieval ----
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # local, free, no API key
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
TOP_K_RETRIEVE = 8

# ---- Sufficiency gate (refuse to generate instead of hallucinating) ----
MIN_CHUNKS_REQUIRED = 3          # need at least this many relevant chunks
MIN_RETRIEVAL_SCORE = 0.30       # cosine similarity floor (FAISS returns distance; converted to sim)

# ---- Grounding check (post-generation hallucination filter) ----
GROUNDING_SIM_THRESHOLD = 0.45   # a note line must be at least this similar to *some* retrieved chunk
DROP_UNGROUNDED_LINES = True     # if True, ungrounded lines are removed from final notes rather than just flagged

# ---- Output ----
#OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

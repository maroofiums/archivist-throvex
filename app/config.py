import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def _b(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


BASE = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---- LLM ----
# "throvex": a local llama.cpp model served through THROVEX (default).
# "openai" : any hosted OpenAI-compatible endpoint (Groq, OpenRouter, Ollama), the original setup.
LLM_BACKEND = os.getenv("LLM_BACKEND", "throvex").strip().lower()
if LLM_BACKEND not in ("throvex", "openai"):
    raise ValueError("LLM_BACKEND must be 'throvex' or 'openai'")

API_KEY = os.getenv("GROQ_API_KEY", "")                      # only used by the "openai" backend
SEND_TEMPERATURE = _b("SEND_TEMPERATURE", True)             # only used by the "openai" backend

if LLM_BACKEND == "throvex":
    THROVEX_URL = os.getenv("THROVEX_URL", "http://127.0.0.1:8100").rstrip("/")
    LLM_BASE_URL = THROVEX_URL + "/v1"
    LLM_MODEL = os.getenv("LLM_MODEL", "local-gguf")        # THROVEX echoes its configured name; any string works
    LLM_ENABLED = True                                      # no key needed; an unreachable server falls back to passages
else:
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")
    LLM_ENABLED = bool(API_KEY)

LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "400" if LLM_BACKEND == "throvex" else "1500"))
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "300" if LLM_BACKEND == "throvex" else "60"))
LLM_CONTEXT_CHARS = int(os.getenv("LLM_CONTEXT_CHARS", "7000"))   # cap on excerpt text sent per question (about 1.8k tokens)

# THROVEX scheduling hints. A lower priority number is served first by THROVEX's "priority" policy.
THROVEX_PRIORITY_CHAT = int(os.getenv("THROVEX_PRIORITY_CHAT", "0"))
THROVEX_PRIORITY_BACKGROUND = int(os.getenv("THROVEX_PRIORITY_BACKGROUND", "5"))
THROVEX_DEADLINE_MS = float(os.getenv("THROVEX_DEADLINE_MS", "0")) or None   # 0 = no deadline

# ---- Embeddings / rerank ----
EMBED_BACKEND = os.getenv("EMBED_BACKEND", "fastembed")      # "fastembed" | "hash" (offline test fallback)
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
RERANK = _b("RERANK", True)
RERANK_MODEL = os.getenv("RERANK_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")

# ---- Vector DB (Qdrant embedded, no server needed) ----
QDRANT_PATH = Path(os.getenv("QDRANT_PATH", DATA_DIR / "qdrant"))
SAMPLE_DOCS_DIR = Path(os.getenv("SAMPLE_DOCS_DIR", BASE / "sample_docs" / "vantora"))

# ---- Chunking ----
CHILD_CHARS = int(os.getenv("CHILD_CHARS", "450"))      # small chunks = precise retrieval
PARENT_CHARS = int(os.getenv("PARENT_CHARS", "1600"))   # bigger window = context given to the LLM
SEMANTIC_CHUNKING = _b("SEMANTIC_CHUNKING", True)
CONTEXT_HEADERS = _b("CONTEXT_HEADERS", True)           # prepend "[type] title (date) > section" to each chunk
LLM_CONTEXT = _b("LLM_CONTEXT", False)                  # Anthropic-style LLM-written chunk context (slow, uses API calls)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))

# ---- Retrieval ----
TOP_K = int(os.getenv("TOP_K", "5"))
POOL = int(os.getenv("POOL", "30"))                     # candidates per retriever
MMR_LAMBDA = float(os.getenv("MMR_LAMBDA", "0.75"))     # 1.0 = pure relevance, lower = more diversity
CRAG_HIGH = float(os.getenv("CRAG_HIGH", "0.55"))       # dense cosine >= this: retrieval judged "correct"
CRAG_LOW = float(os.getenv("CRAG_LOW", "0.40"))         # below this: "incorrect" -> retry / abstain

# ---- Behaviour when the documents do not contain the answer ----
ALLOW_GENERAL = _b("ALLOW_GENERAL", True)   # answer from general knowledge (clearly labelled) instead of refusing

# ---- Agent ----
MAX_TOOL_STEPS = int(os.getenv("MAX_TOOL_STEPS", "4"))

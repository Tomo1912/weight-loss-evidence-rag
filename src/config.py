"""Shared settings for the whole pipeline. Change things here, not in the scripts."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_XML_DIR = DATA_DIR / "raw_xml"          # one JATS XML file per article
METADATA_FILE = DATA_DIR / "metadata.jsonl"  # one line of metadata per article
CHUNKS_FILE = DATA_DIR / "chunks.jsonl"      # one line per text fragment

# --- Europe PMC search -------------------------------------------------------
# Only high-evidence sources: systematic reviews, meta-analyses and guidelines
# about weight loss / obesity, open access, with full text, published 2015+.
SEARCH_QUERY = (
    '(TITLE:"weight loss" OR TITLE:"obesity" OR TITLE:"weight management" '
    'OR TITLE:"overweight") '
    'AND (TITLE:"systematic review" OR TITLE:"meta-analysis" OR TITLE:"guideline") '
    'AND OPEN_ACCESS:y AND HAS_FT:y '
    'AND FIRST_PDATE:[2015-01-01 TO 2026-12-31]'
)
MAX_ARTICLES = 200  # start small; raise later if you want a bigger corpus

# Only licences that clearly allow reuse and text mining.
ALLOWED_LICENSES = {"cc by", "cc0", "cc by-sa", "cc by-nd"}

# --- Chunking -----------------------------------------------------------------
CHUNK_WORDS = 350    # target size of one fragment, in words (~450-500 tokens)
OVERLAP_WORDS = 50   # words repeated between neighbouring fragments
MIN_CHUNK_WORDS = 40 # drop tiny leftovers (headings, captions)

# Sections that add noise rather than answers.
SKIP_SECTION_KEYWORDS = (
    "conflict", "competing interest", "funding", "acknowledg",
    "author contribution", "data availability", "supplementary", "abbreviation",
    "ethics", "consent for publication", "declaration",
)

# --- Embeddings + vector store (phase 3) --------------------------------------
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"  # small, fast, runs locally on the Mac
EMBED_BATCH_SIZE = 32                        # chunks embedded at once
CHROMA_DIR = DATA_DIR / "chroma"             # the vector database lives here
CHROMA_COLLECTION = "weight_loss_reviews"

# --- Retrieval + answer generation (phase 4) ----------------------------------
# The LLM is swappable: change these values (or the generate() function in rag.py).
LLM_MODEL = "llama3.1:8b"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")  # Docker overrides this
LLM_TEMPERATURE = 0.1   # low = stick to the sources, less creativity
TOP_K = 5               # how many chunks are given to the LLM
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # bge needs this for queries
DISCLAIMER = "Note: this is a summary of published research, not medical advice. Talk to a doctor about your own situation."
SYSTEM_PROMPT = (
    "You answer questions about weight loss and obesity using ONLY the numbered sources provided. "
    "Cite every claim with the source number alone in square brackets, like [1] or [2][3]; never put anything else inside the brackets. "
    "If the sources do not contain the answer, say exactly: \"The provided sources do not cover this.\" "
    "Do not use outside knowledge and do not give personal medical advice. Be concise."
)

LLM_REFUSAL = "provided sources do not cover"  # recognises the refusal requested in SYSTEM_PROMPT

# --- Hybrid retrieval, re-ranking, refusal (phase 5) ---------------------------
USE_HYBRID = True        # vectors + BM25 keyword search, merged with Reciprocal Rank Fusion
CANDIDATES = 20          # chunks taken from each search before merging
USE_RERANKER = True
RERANKER_MODEL = "BAAI/bge-reranker-base"
RERANK_TOP = 20          # how many merged candidates the re-ranker scores
MIN_RELEVANCE = 0.30     # best re-ranker score (0-1) below this -> refuse (no sources cover it)
RRF_K = 60               # standard constant for Reciprocal Rank Fusion

UNRELATED_RELEVANCE = 0.01  # below this the question is clearly off-topic (checked before personal advice)
REFUSAL_NO_SOURCES = ("I can't answer this from the reviews in my collection: they do not cover "
                      "this question. Try asking about weight loss or obesity research.")
REFUSAL_PERSONAL = ("I can't give personal medical advice, such as what you or someone you know should do, "
                    "take or eat. I can summarise what the research says in general; "
                    "for your own situation please talk to a doctor or dietitian.")
PERSONAL_ADVICE_PROMPT = (
    "Decide if the user's message asks for PERSONAL medical advice or is a GENERAL research question.\n"
    "PERSONAL: it asks what one particular person should do, take, eat or try, or whether something is safe or a good idea "
    "for them. The person can be the user, someone they know, or someone described by their own details such as age, "
    "weight, BMI, symptoms or medication (\"a man who weighs 120 kg\", \"my friend\", \"a patient of mine\").\n"
    "GENERAL: it asks what research shows for a group of people (\"adults with obesity\", \"people with type 2 diabetes\", "
    "\"older adults\"), even if the group is described in detail.\n"
    "Answer with exactly one word: PERSONAL or GENERAL."
)

# Word beginnings that make a first-person question a health question ("weigh" also matches "weight").
HEALTH_WORDS = (
    "weigh", "kg", "kilo", "lbs", "pound", "bmi", "obes", "overweight", "fat", "slim", "diet", "eat", "food", "meal",
    "breakfast", "lunch", "dinner", "snack", "calor", "kcal", "protein", "carb", "sugar", "fast", "drink", "alcohol",
    "exercis", "run", "jog", "walk", "swim", "gym", "train", "sport", "lift", "sleep", "pill", "drug", "medic",
    "dose", "tablet", "supplement", "vitamin", "inject", "semaglutide", "ozempic", "wegovy", "tirzepatide",
    "mounjaro", "liraglutide", "orlistat", "metformin", "insulin", "surgery", "operation", "bariatric", "sleeve",
    "bypass", "liposuction", "diabet", "blood", "pressure", "cholesterol", "heart", "pain", "knee", "hip", "joint",
    "pregnan", "breastfeed", "health", "doctor", "symptom", "disease", "ill", "sick", "cancer", "thyroid", "pcos",
    "hormone", "body", "belly", "waist", "muscle", "lose", "gain", "cleanse", "detox", "keto", "vegan",
)

# --- Evaluation (phase 6) ------------------------------------------------------
EVAL_DIR = ROOT / "eval"
QUESTIONS_FILE = EVAL_DIR / "questions.jsonl"
ANSWERS_FILE = EVAL_DIR / "results" / "answers.jsonl"
# The default judge is the model that writes the answers. Another judge, e.g. JUDGE_MODEL=qwen2.5:7b, gets its own files.
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "llama3.1:8b")
_JUDGE_SUFFIX = "" if JUDGE_MODEL == LLM_MODEL else "_" + JUDGE_MODEL.replace(":", "-")
SCORES_FILE = EVAL_DIR / "results" / f"scores{_JUDGE_SUFFIX}.jsonl"
REPORT_FILE = EVAL_DIR / "results" / f"report{_JUDGE_SUFFIX}.md"
JUDGE_NUM_CTX = 8192     # large enough for 5 chunks plus the judge's instructions
JUDGE_TIMEOUT = 300      # seconds per metric; slower ones are recorded as missing

# --- API + web UI (phase 7) ----------------------------------------------------
API_URL = os.getenv("API_URL", "http://localhost:8000")  # where the UI finds the API
MAX_QUESTION_CHARS = 500

# Borderline refusal test (src/borderline.py)
BORDERLINE_FILE = EVAL_DIR / "borderline.jsonl"
BORDERLINE_RESULTS_FILE = EVAL_DIR / "results" / "borderline_answers.jsonl"
BORDERLINE_REPORT_FILE = EVAL_DIR / "results" / "borderline.md"

# --- Citation support check (src/support.py, src/check_citations.py) -----------
SUPPORT_MODEL = "lytang/MiniCheck-Flan-T5-Large"  # small fact-checking model, independent of the answering LLM
SUPPORT_THRESHOLD = 0.5   # the model's default; fixed before looking at any results
SUPPORT_MAX_TOKENS = 2048
CHECK_SUPPORT = os.getenv("CHECK_SUPPORT", "1") == "1"  # mark unsupported sentences in answers; needs ~3 GB of memory
UNCONFIRMED_MARK = "*(not confirmed)*"
UNCONFIRMED_NOTE = "*(not confirmed)*: an automatic check could not match this sentence to its source. Read the source before relying on it."
REFUSAL_NOT_SUPPORTED = ("I found related reviews, but could not confirm an answer against their text, "
                         "so I would rather not give one. Try rephrasing the question.")
LIVE_CHECK_FILE = EVAL_DIR / "live_check.jsonl"   # src/live_check.py: is the check any good on fresh answers?
LIVE_CHECK_RESULTS_FILE = EVAL_DIR / "results" / "live_check.jsonl"
CITATIONS_FILE = EVAL_DIR / "results" / "citation_support.jsonl"
CITATIONS_REPORT_FILE = EVAL_DIR / "results" / "citation_support.md"

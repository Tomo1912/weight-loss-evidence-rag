"""Phase 4: retrieve the best chunks and let a local LLM (Ollama) answer with citations.

Run:  python src/rag.py "Does intermittent fasting help with weight loss?"
      python src/rag.py            # interactive: type questions, empty line to quit
"""
import json
import re
import sys

import chromadb
import requests
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

import config
import support
from citations import drop_invalid_citations, strip_references

_model = None
_collection = None
_bm25 = None
_bm25_chunks = None
_reranker = None

STOPWORDS = set("a an the of in on for to and or is are was were be do does did how what which who with by at as it this that "
                "can i my me you your should".split())


def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


def _load():
    """Load the embedding model and the vector store once."""
    global _model, _collection
    if _model is None:
        _model = SentenceTransformer(config.EMBEDDING_MODEL)
        client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
        _collection = client.get_collection(config.CHROMA_COLLECTION)
    return _model, _collection


def _load_bm25():
    """Build the keyword index from chunks.jsonl (takes about a second)."""
    global _bm25, _bm25_chunks
    if _bm25 is None:
        with config.CHUNKS_FILE.open(encoding="utf-8") as f:
            _bm25_chunks = [json.loads(line) for line in f]
        _bm25 = BM25Okapi([tokenize(c["text"]) for c in _bm25_chunks])
    return _bm25, _bm25_chunks


def _load_reranker():
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoder(config.RERANKER_MODEL)
    return _reranker


def vector_search(question, n):
    """Chunks closest in meaning to the question (smaller distance = closer)."""
    model, collection = _load()
    vec = model.encode([config.QUERY_PREFIX + question], normalize_embeddings=True).tolist()
    res = collection.query(query_embeddings=vec, n_results=n)
    return [
        {"chunk_id": cid, "text": doc, "distance": dist, **meta}
        for cid, doc, dist, meta in zip(res["ids"][0], res["documents"][0], res["distances"][0], res["metadatas"][0])
    ]


def keyword_search(question, n):
    """Chunks sharing the most (rare) words with the question: BM25."""
    bm25, chunks = _load_bm25()
    scores = bm25.get_scores(tokenize(question))
    top = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)[:n]
    return [
        {"chunk_id": chunks[i]["chunk_id"], "text": chunks[i]["text"], "distance": None,
         **{k: chunks[i][k] for k in ("pmcid", "title", "section", "year", "journal", "doi", "url")}}
        for i in top if scores[i] > 0
    ]


def merge_rrf(*rankings):
    """Reciprocal Rank Fusion: a chunk ranked high in any list ends up high overall."""
    score, by_id = {}, {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking):
            score[hit["chunk_id"]] = score.get(hit["chunk_id"], 0) + 1 / (config.RRF_K + rank + 1)
            by_id.setdefault(hit["chunk_id"], hit)
    return [by_id[cid] for cid in sorted(score, key=score.get, reverse=True)]


def retrieve(question, k=config.TOP_K):
    """Return the k best chunks. Each has 'relevance' (re-ranker score 0-1) when the re-ranker is on."""
    n = config.CANDIDATES
    vec_hits = vector_search(question, n)
    candidates = merge_rrf(vec_hits, keyword_search(question, n)) if config.USE_HYBRID else vec_hits
    if not config.USE_RERANKER:
        return candidates[:k]
    candidates = candidates[:config.RERANK_TOP]
    scores = _load_reranker().predict([(question, c["text"]) for c in candidates])
    for c, s in zip(candidates, scores):
        c["relevance"] = float(s)
    return sorted(candidates, key=lambda c: c["relevance"], reverse=True)[:k]


def number_sources(hits):
    """Give each distinct article one number, so two chunks of one article share a [n]."""
    numbers, sources = {}, []
    for h in hits:
        if h["pmcid"] not in numbers:
            numbers[h["pmcid"]] = len(numbers) + 1
            sources.append({"n": numbers[h["pmcid"]], "title": h["title"], "year": h["year"], "url": h["url"]})
        h["n"] = numbers[h["pmcid"]]
    return sources


def source_label(hit):
    return f"({hit['title']}, {hit['year']}; section: {hit['section']})"


def drop_source_labels(text, hits):
    """The LLM sometimes copies the label of a source into its answer; the source list already shows it."""
    for hit in hits:
        for label in (source_label(hit), f"({hit['section']})"):
            text = text.replace(f"[{hit['n']}] {label}", f"[{hit['n']}]")
    return re.sub(r"(\[\d+\]) \(section: [^()]*\)", r"\1", text)


def build_prompt(question, hits):
    # The section matters: "women should lose weight" under "Prepregnancy" does not apply during pregnancy.
    context = "\n\n".join(f"[{h['n']}] {source_label(h)}\n{strip_references(h['text'])}" for h in hits)
    return f"Sources:\n\n{context}\n\nQuestion: {question}\n\nAnswer using only the sources above, with [n] citations."


def generate(prompt):
    """Ask the local LLM. To use another LLM, replace only this function."""
    resp = requests.post(
        f"{config.OLLAMA_URL}/api/chat",
        json={
            "model": config.LLM_MODEL,
            "stream": False,
            "options": {"temperature": config.LLM_TEMPERATURE},
            "messages": [
                {"role": "system", "content": config.SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=300,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"].strip()


_WORK = r"(?:thesis|dissertation|essay|paper|report|project|assignment|homework|presentation|article|blog post|class|course|lecture)\b"

# Polite openings that contain "I" or "me" but say nothing about the person asking.
OPENING = re.compile(
    r"^\s*(?:(?:hi|hello|please)\b[\s,!.]*)?(?:"
    r"i(?:'m| am| was)? (?:just )?(?:curious|wondering|wonder)\b(?: about)?"
    r"|i(?:'d| would) (?:like|love) to (?:know|understand|learn)(?: more)?(?: about)?"
    r"|i want to (?:know|understand|learn)(?: more)?(?: about)?"
    r"|i(?:'ve| have)? (?:read|heard) (?:that|about)"
    r"|(?:(?:can|could|would) you )?(?:please )?(?:tell me|explain to me|help me understand)(?: more)?(?: about)?"
    # why the question is asked: "For my thesis, ...", "I'm writing a report on X: ..."
    r"|(?:for|i(?:'m| am) (?:writing|working on|preparing|doing)) (?:my|a|an|our|the) (?:[a-z-]+ )?" + _WORK +
    r"(?: (?:on|about) [^,:;?]+[,:;])?"
    r")[\s,:]*"
)


# After such an opening, "what to eat", "how many calories to eat", "how to lose 5 kg" still asks for instructions.
ASKS_FOR_INSTRUCTIONS = re.compile(
    r"^(?:what|which|when|whether|if|how)\b[^?.!]*?\bto "
    r"(?:eat|drink|take|do|avoid|lose|start|stop|try|use|choose|follow|inject|get)\b"
)


# "Should a 60-year-old man with a bad hip start swimming?": a decision for one person, like a question with "I" or "my".
# Groups ("Should adults with obesity...") and things ("Should a weight loss programme...") do not match.
ONE_PERSON = re.compile(
    r"^(?:should|is it (?:safe|okay|ok|wise|a good idea|right) for) (?:a|an|this|that) (?:[a-z0-9-]+ ){0,3}?"
    r"(?:man|woman|boy|girl|teenager|teen|child|kid|baby|person|patient|mother|father|mum|mom|dad|friend|"
    r"colleague|husband|wife|partner|son|daughter|brother|sister|\d+[- ]year[- ]old)\b")


def strip_opening(question):
    """'Can you tell me if diets work?' -> 'if diets work?'. The rest is what gets checked for I/my/me."""
    return OPENING.sub("", question.lower().replace("\u2019", "'"))


def first_person_rule(question):
    """First-person words (I, my, me...) after any polite opening, a request for instructions after such an opening,
    or a should-question about one person."""
    rest = strip_opening(question)
    return bool(re.search(r"\b(i|i'm|i've|i'd|i'll|my|me|mine|myself)\b", rest) or ONE_PERSON.search(rest)
                or (rest != question.lower().replace("\u2019", "'") and ASKS_FOR_INSTRUCTIONS.search(rest)))


HEALTH_WORDS = re.compile(r"\b(?:" + "|".join(config.HEALTH_WORDS) + ")", re.I)


def is_personal_advice(question):
    """True if the question wants health advice for a specific person.
    A rule match counts only if the question uses a health word: "How do I bake bread?" matches the rule but is not.
    Without a rule match, the LLM decides ("Is it okay for a patient of mine to...")."""
    if first_person_rule(question):
        return bool(HEALTH_WORDS.search(question))
    return llm_says_personal(question)


def ask_llm(system_prompt, question):
    resp = requests.post(
        f"{config.OLLAMA_URL}/api/chat",
        json={"model": config.LLM_MODEL, "stream": False, "options": {"temperature": 0},
              "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": question}]},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"].upper()


def llm_says_personal(question):
    """The LLM part of the personal-advice check, for questions without first-person words."""
    return "PERSONAL" in ask_llm(config.PERSONAL_ADVICE_PROMPT, question)


def answer(question):
    """Returns a dict; 'refused' is None, 'personal_advice', 'no_sources' or 'not_supported'.
    When the LLM was asked, 'draft' is its text before the support check, 'unconfirmed' lists the sentences marked
    as such and 'removed' the LLM's own conclusions that were taken out."""
    hits = retrieve(question)
    best = max((h.get("relevance", 1.0) for h in hits), default=0.0)
    # For clearly unrelated questions the first-person rule is skipped: "How do I fix my car?" is not a request for
    # medical advice. The LLM check still runs, because "Should a woman with knee pain start running?" is.
    if config.USE_RERANKER and best < config.UNRELATED_RELEVANCE:
        if llm_says_personal(question):
            return {"answer": config.REFUSAL_PERSONAL, "sources": [], "hits": [], "refused": "personal_advice",
                    "disclaimer": config.DISCLAIMER}
        return {"answer": config.REFUSAL_NO_SOURCES, "sources": [], "hits": hits, "refused": "no_sources",
                "disclaimer": config.DISCLAIMER}
    # A first-person question without any health word ("How do I bake sourdough bread?") is declined as not covered.
    # It is never answered: a health question whose words are missing from the list must not slip through.
    if first_person_rule(question) and not HEALTH_WORDS.search(question):
        return {"answer": config.REFUSAL_NO_SOURCES, "sources": [], "hits": hits, "refused": "no_sources",
                "disclaimer": config.DISCLAIMER}
    if is_personal_advice(question):
        return {"answer": config.REFUSAL_PERSONAL, "sources": [], "hits": [], "refused": "personal_advice",
                "disclaimer": config.DISCLAIMER}
    if config.USE_RERANKER and best < config.MIN_RELEVANCE:
        return {"answer": config.REFUSAL_NO_SOURCES, "sources": [], "hits": hits, "refused": "no_sources",
                "disclaimer": config.DISCLAIMER}
    sources = number_sources(hits)
    text = drop_source_labels(generate(build_prompt(question, hits)), hits)
    text = drop_invalid_citations(text, len(sources))
    result = {"answer": text, "sources": sources, "hits": hits, "refused": None, "disclaimer": config.DISCLAIMER,
              "draft": text, "unconfirmed": [], "removed": []}
    if config.CHECK_SUPPORT:
        result["answer"], result["unconfirmed"], result["removed"] = support.review_answer(text, hits)
        if not result["answer"]:
            result.update(answer=config.REFUSAL_NOT_SUPPORTED, sources=[], refused="not_supported")
    return result


def show(result):
    print("\n" + result["answer"])
    if result.get("unconfirmed") and not result["refused"]:
        print("\n" + config.UNCONFIRMED_NOTE)
    if result["sources"]:
        print("\nSources:")
        for s in result["sources"]:
            print(f"  [{s['n']}] {s['title']} ({s['year']}) {s['url']}")
    print("\n" + result["disclaimer"] + "\n")


def main():
    if len(sys.argv) > 1:
        show(answer(" ".join(sys.argv[1:])))
        return
    while True:
        q = input("Question (empty line to quit): ").strip()
        if not q:
            break
        show(answer(q))


if __name__ == "__main__":
    main()

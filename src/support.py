"""Check whether the source passages support each sentence of an answer.

Used by rag.answer() to mark unsupported sentences, and by check_citations.py to measure them.

A citation number can be valid and still point at a passage that does not say what the sentence claims.
Each sentence is compared with the retrieved chunks of the article it cites. A sentence without a citation
is compared with all retrieved chunks, because an uncited claim can be wrong too.
The judge is MiniCheck, a small model trained for this task, not the LLM that wrote the answer.
"""
import re

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

import config
from citations import strip_references

CITATION = re.compile(r"\[(\d+)\]")
# "...weight loss. [1] This review..." -> the citation belongs to the sentence before it
TRAILING_CITATION = re.compile(r"([.!?][\"”]?)\s+((?:\[\d+\]\s*)+)(?=[A-Z]|$)")
SENTENCE_END = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"”]))(?<!\bal\.)(?<!\bvs\.)(?<!e\.g\.)(?<!i\.e\.)(?<!^\d\.)\s+(?=[A-Z\[])")
LIST_MARK = re.compile(r"^(?:[*•-]|\d\.)\s+")
# The LLM's own conclusion. The checker cannot be trusted with these: a passage about weight loss before pregnancy
# "supported" the conclusion that it should be advised during pregnancy. The cited facts stay in the answer.
CONCLUSION = re.compile(
    r"^(?:therefore|thus|hence|so,|in conclusion|in summary|to summari[sz]e|to conclude|overall,? based on|"
    r"based on (?:the|these|this) |the answer is)", re.I)
VERDICT = re.compile(r"^(?:yes|no)[.!]$", re.I)
# "Additionally, [2] states that X" -> "X": attribution is not part of the claim
LEAD_IN = re.compile(
    r"^(?:(?:yes|no|additionally|however|furthermore|also)\s*,\s*)*"
    r"(?:according to \[\d+\]\s*,\s*|\[\d+\]\s+(?:also |further )?"
    r"(?:states|notes|mentions|suggests|confirms|recommends|supports this, stating)(?: that)?\s+)?", re.I)
MIN_CLAIM_WORDS = 4  # skips a bare "Yes."; shorter sentences are checked only when they cite a source

_tokenizer = None
_model = None


def split_sentences(answer):
    """Return the answer as a list of lines, each a list of sentences."""
    text = TRAILING_CITATION.sub(lambda m: f" {m.group(2).strip()}{m.group(1)} ", answer)
    return [[s.strip() for s in SENTENCE_END.split(line) if s.strip()] for line in text.split("\n")]


def split_claims(answer):
    """Return [{'sentence', 'claim', 'cited'}] for every checkable sentence."""
    claims = []
    for sentence in (s for line in split_sentences(answer) for s in line):
        claim = CITATION.sub("", LEAD_IN.sub("", LIST_MARK.sub("", sentence)))
        claim = re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s{2,}", " ", claim)).strip(' "“”')
        cited = sorted({int(n) for n in CITATION.findall(sentence)})
        if len(claim.split()) >= MIN_CLAIM_WORDS or (cited and claim):
            claims.append({"sentence": sentence, "claim": claim[0].upper() + claim[1:], "cited": cited})
    return claims


def _load():
    global _tokenizer, _model
    if _model is None:
        device = "mps" if torch.backends.mps.is_available() else "cpu"
        _tokenizer = AutoTokenizer.from_pretrained(config.SUPPORT_MODEL)
        _model = AutoModelForSeq2SeqLM.from_pretrained(config.SUPPORT_MODEL, dtype=torch.float32).to(device).eval()
    return _tokenizer, _model


def support_score(passages, claim):
    """Highest probability (0-1) that any one of the passages supports the claim."""
    tokenizer, model = _load()
    best = 0.0
    for passage in passages:
        inputs = tokenizer(f"predict: {passage}{tokenizer.eos_token}{claim}", return_tensors="pt",
                           truncation=True, max_length=config.SUPPORT_MAX_TOKENS).to(model.device)
        with torch.no_grad():
            start = torch.zeros((1, 1), dtype=torch.long, device=model.device)
            logits = model(**inputs, decoder_input_ids=start).logits[0, 0]
        # MiniCheck answers with token 209 ("1", supported) or 3 ("0", not supported)
        best = max(best, torch.softmax(logits[[3, 209]].float().cpu(), dim=0)[1].item())
    return best


def review_answer(answer, hits):
    """Return (text, unconfirmed, removed). Text is the answer with unsupported sentences marked and the LLM's own
    conclusions removed; it is empty when no sentence could be confirmed.

    Unsupported sentences stay visible because the checker raises false alarms: in a test it flagged "the IOM does not
    recommend weight loss during pregnancy", and silently deleting such a warning is worse than marking it."""
    claims = {c["sentence"]: c for c in split_claims(answer)}
    lines, unconfirmed, removed, kept, confirmed = [], [], [], 0, 0
    for line in split_sentences(answer):
        keep = []
        for sentence in line:
            claim = claims.get(sentence)
            if VERDICT.match(sentence):  # a bare "Yes." cannot be checked; the sentences after it carry the answer
                continue
            if kept and CONCLUSION.match(sentence):
                removed.append(sentence)
                continue
            if config.LLM_REFUSAL in sentence.lower():  # about the sources, not from them
                confirmed += 1
            elif claim:
                if support_score(passages_for(hits, claim["cited"]), claim["claim"]) >= config.SUPPORT_THRESHOLD:
                    confirmed += 1
                else:
                    unconfirmed.append(sentence)
                    sentence = f"{sentence} {config.UNCONFIRMED_MARK}"
            kept += bool(claim)
            keep.append(sentence)
        if keep or not line:
            lines.append(" ".join(keep))
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return (text if confirmed else ""), unconfirmed, removed


def passages_for(hits, cited):
    """Text of the cited articles' chunks, or of all chunks when nothing is cited. hits need 'n', 'title', 'section', 'text'."""
    return [f"{h['title']}. {h['section']}. {strip_references(h['text'])}" for h in hits if not cited or h["n"] in cited]

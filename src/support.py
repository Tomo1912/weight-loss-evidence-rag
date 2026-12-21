"""Check whether the source passages support each sentence of an answer.

A citation number can be valid and still point at a passage that does not say what the sentence claims.
Each sentence is compared with the retrieved chunks of the article it cites. A sentence without a citation
is compared with all retrieved chunks, because an uncited claim can be wrong too.
The judge is MiniCheck, a small model trained for this task, not the LLM that wrote the answer.
"""
import re

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

import config
from rag import strip_references

CITATION = re.compile(r"\[(\d+)\]")
# "...weight loss. [1] This review..." -> the citation belongs to the sentence before it
TRAILING_CITATION = re.compile(r"([.!?][\"”]?)\s+((?:\[\d+\]\s*)+)(?=[A-Z]|$)")
SENTENCE_END = re.compile(r"(?<=[.!?])(?<!al\.)(?<!vs\.)(?<!e\.g\.)(?<!i\.e\.)[\"”]?\s+(?=[A-Z\[])")
# "Additionally, [2] states that X" -> "X": attribution is not part of the claim
LEAD_IN = re.compile(
    r"^(?:(?:yes|no|additionally|however|furthermore|also)\s*,\s*)*"
    r"(?:according to \[\d+\]\s*,\s*|\[\d+\]\s+(?:also |further )?"
    r"(?:states|notes|mentions|suggests|confirms|recommends|supports this, stating)(?: that)?\s+)?", re.I)
MIN_CLAIM_WORDS = 4  # skips a bare "Yes."

_tokenizer = None
_model = None


def split_claims(answer):
    """Return [{'sentence', 'claim', 'cited'}] for every checkable sentence."""
    text = TRAILING_CITATION.sub(lambda m: f" {m.group(2).strip()}{m.group(1)} ", answer)
    claims = []
    for sentence in (s.strip() for line in text.split("\n") for s in SENTENCE_END.split(line)):
        claim = CITATION.sub("", LEAD_IN.sub("", sentence))
        claim = re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s{2,}", " ", claim)).strip(' "“”')
        if len(claim.split()) >= MIN_CLAIM_WORDS:
            cited = sorted({int(n) for n in CITATION.findall(sentence)})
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


def passages_for(hits, cited):
    """Text of the cited articles' chunks, or of all chunks when nothing is cited. hits need 'n', 'title', 'text'."""
    return [f"{h['title']}. {strip_references(h['text'])}" for h in hits if not cited or h["n"] in cited]

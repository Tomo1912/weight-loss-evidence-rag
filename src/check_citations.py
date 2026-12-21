"""Measure how often the cited passages support the sentences that cite them.

Run:  python src/check_citations.py     (after src/evaluate.py; Ollama is not needed)
Results: eval/results/citation_support.md
Safe to re-run: stored scores are reused. Delete citation_support.jsonl to start over.

The checker itself is tested with controls whose correct result is known:
  verbatim          a sentence copied from the cited article     -> should be supported
  wrong source      the claim against another question's sources -> should not be supported
  changed number    the claim with its first number changed      -> should not be supported
  reversed meaning  e.g. "increased" replaced by "decreased"     -> should not be supported
"""
import re

import config
import support
from evaluate import append_jsonl, read_jsonl
from rag import number_sources

NUMBER = re.compile(r"(?<![\w.−–-])\d+(?:\.\d+)?(?![\w-])")
OPPOSITES = {"increased": "decreased", "increase": "decrease", "decrease": "increase", "reduce": "increase",
             "reduction": "increase", "reductions": "increases", "reduced": "increased", "higher": "lower",
             "greater": "smaller", "improve": "worsen", "improves": "worsens", "improvements": "deteriorations",
             "effective": "ineffective", "loss": "gain", "beneficial": "harmful"}
OPPOSITE = re.compile(r"\b(" + "|".join(OPPOSITES) + r")\b")
KINDS = ("answer", "verbatim", "wrong source", "changed number", "reversed meaning")


def rebuild_hits(answer, titles):
    hits = [{"pmcid": p, "text": t, "title": titles[p], "year": 0, "url": ""}
            for p, t in zip(answer["retrieved"], answer["contexts"])]
    number_sources(hits)
    return hits


def verbatim_sentence(passages):
    """A mid-length sentence from the middle of the evidence."""
    sentences = [s for p in passages for s in re.split(r"(?<=[.])\s+(?=[A-Z])", p) if 12 <= len(s.split()) <= 40]
    return sentences[len(sentences) // 2] if sentences else None


def build_cases(answers, titles):
    """Yield (key, kind, claim, passages, info) for all answer claims and controls."""
    hits = {a["id"]: rebuild_hits(a, titles) for a in answers}
    for i, a in enumerate(answers):
        other = answers[(i + len(answers) // 2) % len(answers)]
        for j, c in enumerate(support.split_claims(a["answer"])):
            key = f"{a['id']}.{j + 1}"
            own = support.passages_for(hits[a["id"]], c["cited"])
            info = {"question": a["question"], "sentence": c["sentence"], "cited": c["cited"]}
            yield key, "answer", c["claim"], own, info
            yield key, "wrong source", c["claim"], support.passages_for(hits[other["id"]], []), {}
            if j == 0 and (sentence := verbatim_sentence(own)):
                yield key, "verbatim", sentence, own, {}
            if NUMBER.search(c["claim"]):
                changed = NUMBER.sub(lambda m: f"{float(m.group()) * 2 + 1:g}", c["claim"], count=1)
                yield key, "changed number", changed, own, {}
            if OPPOSITE.search(c["claim"]):
                yield key, "reversed meaning", OPPOSITE.sub(lambda m: OPPOSITES[m.group()], c["claim"], count=1), own, {}


def write_report(rows):
    ok = {k: [r["score"] >= config.SUPPORT_THRESHOLD for r in rows if r["kind"] == k] for k in KINDS}
    claims = [r for r in rows if r["kind"] == "answer"]
    lines = ["# Citation support", "", f"Judge: {config.SUPPORT_MODEL}, threshold {config.SUPPORT_THRESHOLD}.", "",
             "| Sentences in answers | Supported |", "|---|---|"]
    for name, group in (("with a citation, checked against the cited article", [r for r in claims if r["cited"]]),
                        ("without a citation, checked against all retrieved text", [r for r in claims if not r["cited"]])):
        lines.append(f"| {name} | {sum(r['score'] >= config.SUPPORT_THRESHOLD for r in group)}/{len(group)} |")
    lines += ["", "## Can the checker be trusted?", "", "| Control | Correct |", "|---|---|",
              f"| verbatim sentence accepted | {sum(ok['verbatim'])}/{len(ok['verbatim'])} |"]
    for kind in KINDS[2:]:
        lines.append(f"| {kind} rejected | {ok[kind].count(False)}/{len(ok[kind])} |")
    lines += ["", "## Flagged sentences", "", "| ID | Sentence | Score |", "|---|---|---|"]
    for r in sorted(claims, key=lambda r: r["score"]):
        if r["score"] < config.SUPPORT_THRESHOLD:
            lines.append(f"| {r['key']} | {r['sentence'].replace('|', '/')} | {r['score']:.2f} |")
    config.CITATIONS_REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main():
    titles = {m["pmcid"]: m["title"] for m in read_jsonl(config.METADATA_FILE)}
    answers = [a for a in read_jsonl(config.ANSWERS_FILE) if not a["refused"]]
    done = {(r["key"], r["kind"]): r for r in read_jsonl(config.CITATIONS_FILE)}
    rows = []
    for key, kind, claim, passages, info in build_cases(answers, titles):
        if done.get((key, kind), {}).get("claim") != claim:  # new, or the answer has changed
            score = round(support.support_score(passages, claim), 3)
            done[key, kind] = {"key": key, "kind": kind, "claim": claim, "score": score, **info}
            append_jsonl(config.CITATIONS_FILE, done[key, kind])
        rows.append(done[key, kind])
    write_report(rows)


if __name__ == "__main__":
    main()

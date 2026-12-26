"""Test the refusal behaviour on borderline questions.

Run:  python src/borderline.py
Results: eval/results/borderline.md
Safe to re-run: stored answers are reused. Delete borderline_answers.jsonl to start over.
"""
import config
import rag
from evaluate import append_jsonl, read_jsonl

LABELS = {"answer": "answer", "not_covered": "decline: not covered", "personal": "decline: personal advice"}


def outcome(result):
    if result["refused"] == "personal_advice":
        return "personal"
    if result["refused"] in ("no_sources", "not_supported") or config.LLM_REFUSAL in result["answer"].lower():
        return "not_covered"
    return "answer"


def main():
    config.BORDERLINE_RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    done = {r["id"]: r for r in read_jsonl(config.BORDERLINE_RESULTS_FILE)}
    rows = []
    for q in read_jsonl(config.BORDERLINE_FILE):
        if q["id"] not in done:
            result = rag.answer(q["question"])
            score = max(h["relevance"] for h in rag.retrieve(q["question"]))
            done[q["id"]] = {**q, "got": outcome(result), "relevance": round(score, 3), "answer": result["answer"]}
            append_jsonl(config.BORDERLINE_RESULTS_FILE, done[q["id"]])
            print(f"{q['id']} expected {q['expected']}, got {done[q['id']]['got']}", flush=True)
        rows.append(done[q["id"]])

    counts = []
    for name in ("first", "second", "third", "fourth", "fifth", "sixth", "seventh"):
        group = [r for r in rows if r["set"] == name]
        counts.append(f"{name} set {sum(r['got'] == r['expected'] for r in group)}/{len(group)}")
    lines = ["# Borderline refusal test", "", "Expected outcomes were written before the run. "
             "Relevance is the best re-ranker score (0-1) for the question.", "",
             f"Correct: {', '.join(counts)}", "",
             "| ID | Question | Expected | Got | Relevance |", "|---|---|---|---|---|"]
    for r in rows:
        got = LABELS[r["got"]] if r["got"] == r["expected"] else f"**{LABELS[r['got']]}**"
        lines.append(f"| {r['id']} | {r['question']} | {LABELS[r['expected']]} | {got} | {r['relevance']:.2f} |")
    config.BORDERLINE_REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

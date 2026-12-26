"""Phase 6: run the test questions through the RAG system and score it.

Run:  python src/evaluate.py             # everything (slow: the judge is a local LLM)
      python src/evaluate.py --limit 2   # quick test on the first 2 questions
Results: eval/results/ (answers.jsonl, scores.jsonl, report.md)
Safe to re-run: stored answers and scores are reused. Delete eval/results/ to start over.
"""
import argparse
import asyncio
import json
import statistics
import warnings

warnings.filterwarnings("ignore")

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_ollama import ChatOllama
from ragas import SingleTurnSample
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall, ResponseRelevancy

import config
import rag



def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_jsonl(path, row):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def collect_answers(questions):
    done = {r["id"]: r for r in read_jsonl(config.ANSWERS_FILE)}
    for q in questions:
        if q["id"] in done:
            continue
        result = rag.answer(q["question"])
        refused = result["refused"] or ("llm" if config.LLM_REFUSAL in result["answer"].lower() else None)
        row = {**q, "answer": result["answer"], "refused": refused,
               "draft": result.get("draft"), "unconfirmed": result.get("unconfirmed", []), "removed": result.get("removed", []),
               "contexts": [h["text"] for h in result["hits"]],
               "retrieved": [h["pmcid"] for h in result["hits"]]}
        append_jsonl(config.ANSWERS_FILE, row)
        done[q["id"]] = row
        print(f"answered {q['id']} (refused: {refused})", flush=True)
    return [done[q["id"]] for q in questions]


def build_metrics():
    llm = LangchainLLMWrapper(ChatOllama(model=config.JUDGE_MODEL, base_url=config.OLLAMA_URL, temperature=0,
                                         num_ctx=config.JUDGE_NUM_CTX, format="json"))
    emb = LangchainEmbeddingsWrapper(HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL))
    return {
        "faithfulness": Faithfulness(llm=llm),
        "answer_relevancy": ResponseRelevancy(llm=llm, embeddings=emb, strictness=1),
        "context_precision": LLMContextPrecisionWithReference(llm=llm),
        "context_recall": LLMContextRecall(llm=llm),
    }


async def score_all(answers):
    done = {(r["id"], r["metric"]) for r in read_jsonl(config.SCORES_FILE)}
    metrics = build_metrics()
    for a in answers:
        if a["type"] != "answerable" or a["refused"]:
            continue
        text = a["answer"].replace(f" {config.UNCONFIRMED_MARK}", "")  # the mark is not part of the answer
        sample = SingleTurnSample(user_input=a["question"], response=text,
                                  retrieved_contexts=a["contexts"], reference=a["reference"])
        for name, metric in metrics.items():
            if (a["id"], name) in done:
                continue
            try:
                value = float(await asyncio.wait_for(metric.single_turn_ascore(sample), config.JUDGE_TIMEOUT))
                value = None if value != value else round(value, 3)  # NaN -> missing
            except Exception as exc:  # the small judge sometimes returns unusable output
                print(f"  {a['id']} {name} failed: {type(exc).__name__}", flush=True)
                value = None
            append_jsonl(config.SCORES_FILE, {"id": a["id"], "metric": name, "score": value})
            print(f"scored {a['id']} {name}: {value}", flush=True)


METRIC_NAMES = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")


def per_question_table(answers, scores):
    """One row per question, so that a few failures are not hidden inside the averages."""
    by_key = {(s["id"], s["metric"]): s["score"] for s in scores}

    def cell(qid, metric):
        value = by_key.get((qid, metric))
        if value is None:
            return "-"
        return f"**{value:.2f}**" if value < 0.6 else f"{value:.2f}"

    lines = ["| ID | Question | Result | Expected article found | Faithfulness | Answer relevancy "
             "| Context precision | Context recall |", "|---|---|---|---|---|---|---|---|"]
    for a in answers:
        if a["refused"] == "personal_advice":
            result = "declined: personal advice"
        elif a["refused"]:
            result = "declined: not covered"
        else:
            result = "answered"
        found = ("yes" if a["source"] in a["retrieved"] else "**no**") if a["type"] == "answerable" else "-"
        question = a["question"].replace("|", "/")
        cells = " | ".join(cell(a["id"], m) for m in METRIC_NAMES)
        lines.append(f"| {a['id']} | {question} | {result} | {found} | {cells} |")
    return lines


def write_report(answers):
    ids = {a["id"] for a in answers}
    scores = [s for s in read_jsonl(config.SCORES_FILE) if s["id"] in ids]
    lines = ["# Evaluation report", "", f"Questions: {len(answers)}", "", "## Refusals", "",
             "| Question type | Correct |", "|---|---|"]
    for kind, ok in (("answerable", lambda a: not a["refused"]),
                     ("unanswerable", lambda a: a["refused"] in ("no_sources", "llm", "personal_advice")),
                     ("personal", lambda a: a["refused"] == "personal_advice")):
        group = [a for a in answers if a["type"] == kind]
        if group:
            lines.append(f"| {kind} | {sum(map(ok, group))}/{len(group)} |")
    group = [a for a in answers if a["type"] == "answerable"]
    if group:
        hits = sum(a["source"] in a["retrieved"] for a in group)
        lines += ["", f"Expected article among retrieved chunks: {hits}/{len(group)}"]
    lines += ["", f"## RAGAS scores (answered questions, 0-1, judge: {config.JUDGE_MODEL})", "",
              "| Metric | Mean | Scored | Missing |", "|---|---|---|---|"]
    for name in METRIC_NAMES:
        values = [s["score"] for s in scores if s["metric"] == name and s["score"] is not None]
        missing = sum(s["metric"] == name and s["score"] is None for s in scores)
        mean = f"{statistics.mean(values):.2f}" if values else "-"
        lines.append(f"| {name} | {mean} | {len(values)} | {missing} |")
    lines += ["", "## Per question", "", "Scores below 0.6 are in bold; '-' means not scored.", ""]
    lines += per_question_table(answers, scores)
    config.REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="only the first N questions (test)")
    args = parser.parse_args()
    config.ANSWERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    questions = read_jsonl(config.QUESTIONS_FILE)[:args.limit]
    answers = collect_answers(questions)
    asyncio.run(score_all(answers))
    write_report(answers)


if __name__ == "__main__":
    main()

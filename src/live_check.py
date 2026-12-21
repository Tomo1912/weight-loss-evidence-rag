"""Ask questions again, some several times, to see how the support check behaves on fresh answers.

The LLM words its answer differently each time, so catching an error once does not mean it is always caught.
Run:  python src/live_check.py
Results: eval/results/live_check.jsonl (the draft, the final answer, the unconfirmed and the removed sentences; read them by hand)
Safe to re-run: stored answers are reused. Delete the results file to start over.
"""
import config
import rag
from evaluate import append_jsonl, read_jsonl


def main():
    config.LIVE_CHECK_RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["id"], r["run"]) for r in read_jsonl(config.LIVE_CHECK_RESULTS_FILE)}
    for q in read_jsonl(config.LIVE_CHECK_FILE):
        for run in range(1, q["repeat"] + 1):
            if (q["id"], run) in done:
                continue
            result = rag.answer(q["question"])
            append_jsonl(config.LIVE_CHECK_RESULTS_FILE, {
                "id": q["id"], "run": run, "question": q["question"], "refused": result["refused"],
                "draft": result.get("draft"), "answer": result["answer"],
                "unconfirmed": result.get("unconfirmed", []), "removed": result.get("removed", [])})
            print(f"{q['id']} run {run}: {len(result.get('unconfirmed', []))} unconfirmed, {len(result.get('removed', []))} removed", flush=True)


if __name__ == "__main__":
    main()

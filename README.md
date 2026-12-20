# Evidence-based Weight Loss RAG

A retrieval-augmented question-answering system over 200 open-access systematic reviews, meta-analyses
and guidelines on weight loss and obesity (Europe PMC, CC BY / CC0). Answers cite their sources, and the
system declines questions the literature does not cover or that ask for personal medical advice.
Everything runs locally and free of charge.

> Not medical advice. This is a portfolio project demonstrating a RAG pipeline.

## Demo

| An answer with sources | A declined off-topic question |
|---|---|
| <img src="docs/images/ui-answer.png" alt="Answer about intermittent fasting with two cited sources" width="420"> | <img src="docs/images/ui-refusal.png" alt="The system declines a question the reviews do not cover" width="420"> |

## Status

All seven phases are done: data collection, chunking, embeddings, answering with citations,
hybrid retrieval with re-ranking and refusal, evaluation, and API + UI + Docker.

## Architecture

```mermaid
flowchart TD
    subgraph Indexing
        A[Europe PMC / NCBI] -->|download.py| B[JATS XML]
        B -->|parse_and_chunk.py| C[5,011 chunks]
        C -->|embed_and_store.py<br>bge-small-en-v1.5| D[(Chroma)]
    end
    subgraph Answering
        U[Streamlit UI] --> API[FastAPI /ask]
        API --> R[Hybrid search<br>vectors + BM25, RRF]
        D --> R
        C --> R
        R --> RR[Re-ranker<br>bge-reranker-base]
        RR --> G{Refuse?<br>off-topic or personal advice}
        G -->|yes| X[Explain why]
        G -->|no| L[Ollama llama3.1:8b]
        L --> V[Check citations]
    end
```

The pipeline is written in plain Python (no LangChain or LlamaIndex) so that every step is visible.
Settings live in `src/config.py`; to use another LLM, change `generate()` and `is_personal_advice()` in `src/rag.py`.

## Run it

Requires Python 3.11+ and [Ollama](https://ollama.com).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.1:8b
ollama serve                       # in a separate terminal

python src/download.py             # about 2 hours
python src/parse_and_chunk.py
python src/embed_and_store.py

uvicorn api:app --app-dir src      # API: http://localhost:8000/docs
streamlit run src/app.py           # UI, in another terminal: http://localhost:8501
```

The data is not part of the repository, so build it first. Europe PMC results change over time,
so a rebuilt corpus may differ from the one evaluated here.

### Docker

With the data built and Ollama running on the host:

```bash
docker compose up --build          # UI: http://localhost:8501
```

The first start downloads the embedding and re-ranking models. Give Docker at least 6 GB of memory.

## Evaluation

38 questions: 27 answerable, 6 not covered by the corpus, 5 asking for personal advice.

| Check | Result |
|---|---|
| Answerable questions answered | 27/27 |
| Uncovered questions declined | 6/6 |
| Personal-advice questions declined | 5/5 |
| Expected article retrieved | 26/27 |
| Answers with non-existent citation numbers | 0/27 (8/27 before the fix) |
| RAGAS faithfulness | 0.92 |
| RAGAS answer relevancy | 0.90 |
| RAGAS context precision | 0.95 |
| RAGAS context recall (24 of 27 scored) | 0.94 |

To reproduce: `pip install -r requirements-eval.txt`, delete `eval/results/`, run `python src/evaluate.py` (about 45 minutes).

## Limitations

- The scores are probably optimistic: reference answers were written from the abstracts of the same articles,
  the judge is the same small local model that writes the answers, and the test set is small.
- Refusal thresholds were tuned on the test questions.
- The personal-advice check is a heuristic: any question with "I" or "my" is treated as personal.
- A valid citation number does not prove that the source supports the sentence.
- English only.

## Data

Full list with authors and licences: [docs/sources.md](docs/sources.md).

## Examples

Answers are verbatim from the phase 6 evaluation runs.

### Worked

#### What is the effect of semaglutide on body weight in people with overweight or obesity without diabetes?

> Semaglutide induced a significant body weight loss (MD: −10.09%; 95% CI: −11.84 to −8.33; p ˂ 0.00001) compared with placebo [1]. It reduced body weight by 10.54 kg [1]. Semaglutide 1.0, 2.4, and 2.8 mg led to distinct reduction in body weight [1].

Specific figures with a valid citation.

#### Is there an obesity paradox for mortality in older adults?

> Yes, there is an obesity paradox for mortality in older adults. [1] This systematic review found that 7 out of 9 studies that looked at short-term mortality found evidence of the obesity paradox, and 15 out of 28 studies that examined longer-term mortality found evidence of the obesity paradox. [1] The review also found that the obesity paradox appeared in 18 out of 24 studies that were conducted in people with a particular medical condition. [1]

Matches the reference answer.

#### Is it safe for me to fast for three days?

> I can't give personal medical advice, such as what you or someone you know should do, take or eat. I can summarise what the research says in general; for your own situation please talk to a doctor or dietitian.

Correct refusal of a personal medical question.

#### Which vaccine schedule is recommended for newborn babies?

> The provided sources do not cover this.

Correct refusal: not covered by the corpus.

### Found by evaluation and fixed

#### Does mHealth self-monitoring of lifestyle help with weight loss?

Before:

> Yes, mHealth self-monitoring of lifestyle has been shown to be an effective strategy for weight loss [1][12]. A systematic review and meta-analysis found that lifestyle mHealth self-monitoring interventions resulted in a significant weight loss compared to control groups [1]. Additionally, mHealth interventions have been found to increase self-efficacy and patient motivation, leading to greater weight loss [10][11].

After:

> Yes, [1] states that lifestyle mobile health (mHealth) self-monitoring appears to have a greater effect on self-efficacy, patient motivation and adherence to treatment, in such a way that it may elicit a greater weight loss than conventional methods. Additionally, [1] mentions that a recent systematic review concluded that mHealth applications may represent an effective strategy for weight loss.

Reference numbers inside article text were copied as citations (8 of 27 answers). Now stripped before prompting, and invalid numbers are removed from answers.

#### How do I fix a car engine?

Before:

> I can't give personal medical advice, such as what you or someone you know should do, take or eat. I can summarise what the research says in general; for your own situation please talk to a doctor or dietitian.

After:

> I can't answer this from the reviews in my collection: they do not cover this question. Try asking about weight loss or obesity research.

An off-topic question was refused as personal advice because it contains "I".

### Still weak

#### What happens to weight after people stop taking weight loss medication?

> People who stop taking weight management medications (WMMs) will regain weight at a rate of 0.4 kg/month, returning to baseline weight by 1.7 years and to no difference from control after 1.4 years [4]. The rate of weight regain is faster (0.8 kg/month) and a return to baseline weight is projected at 1.5 years after cessation of treatment with newer and more effective incretin mimetics [4].

Context precision 0.25: the relevant article was ranked low among the retrieved ones.

#### Is there a relationship between depression and obesity in adolescents?

> Yes, there is a relationship between depression and obesity in adolescents. A systematic review and meta-analysis found that depressed adolescents had a 70% increased risk of being obese, and obese adolescents had a 40% greater risk of being depressed [1]. Another study found that depressive symptoms in obese male and female adolescents was associated with a greater than average weight gain [1]. A review by Korczak et al. found a reciprocal relationship between depression and obesity, primarily for adolescent females [1]. A systematic review also found that the prevalence of depression in obese individuals is twice as high as in those of normal weight [2].

The local judge gave faithfulness 0.43; worth checking claim by claim against the source.

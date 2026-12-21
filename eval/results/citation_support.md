# Citation support

Judge: lytang/MiniCheck-Flan-T5-Large, threshold 0.5.

| Sentences in answers | Supported |
|---|---|
| with a citation, checked against the cited article | 63/66 |
| without a citation, checked against all retrieved text | 7/8 |

## Can the checker be trusted?

| Control | Correct |
|---|---|
| verbatim sentence accepted | 26/27 |
| wrong source rejected | 70/74 |
| changed number rejected | 23/26 |
| reversed meaning rejected | 48/50 |

## Flagged sentences

| ID | Sentence | Score |
|---|---|---|
| q03.3 | [1] also mentions that the Look AHEAD study, which provides the best example of what can be achieved by a concentrated and continuing process of an intensive lifestyle intervention, achieved approximately 15% EWL at 8 years, which is lower than the weight loss achieved by bariatric surgery. | 0.05 |
| q18.2 | The rate of weight regain is faster (0.8 kg/month) and a return to baseline weight is projected at 1.5 years after cessation of treatment with newer and more effective incretin mimetics [4]. | 0.06 |
| q03.2 | [1] also notes that the durability of weight loss is the key difference between medical weight loss programs and bariatric surgery, with most publications of outcomes after bariatric surgery covering the short term (1–3 years) and some covering the medium term (3–10 years), but many providing data on long-term weight loss (10 or more years). | 0.41 |
| q11.5 | Therefore, based on the sources, weight loss during pregnancy should be advised for women with obesity, as it can improve maternal health and reduce risk of pregnancy complications. | 0.47 |

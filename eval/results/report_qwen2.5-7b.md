# Evaluation report

Questions: 38

## Refusals

| Question type | Correct |
|---|---|
| answerable | 27/27 |
| unanswerable | 6/6 |
| personal | 5/5 |

Expected article among retrieved chunks: 26/27

## RAGAS scores (answered questions, 0-1, judge: qwen2.5:7b)

| Metric | Mean | Scored | Missing |
|---|---|---|---|
| faithfulness | 0.89 | 27 | 0 |
| answer_relevancy | 0.84 | 27 | 0 |
| context_precision | 0.87 | 27 | 0 |
| context_recall | 0.96 | 27 | 0 |

## Per question

Scores below 0.6 are in bold; '-' means not scored.

| ID | Question | Result | Expected article found | Faithfulness | Answer relevancy | Context precision | Context recall |
|---|---|---|---|---|---|---|---|
| q01 | Is intermittent energy restriction more effective for weight loss than continuous energy restriction? | answered | yes | 1.00 | 0.86 | 0.68 | 1.00 |
| q02 | What is the effect of semaglutide on body weight in people with overweight or obesity without diabetes? | answered | yes | 1.00 | 0.99 | 1.00 | 1.00 |
| q03 | Is weight loss after bariatric surgery maintained over the long term? | answered | yes | 1.00 | 0.87 | 1.00 | **0.50** |
| q04 | How do low-carbohydrate diets compare with low-fat diets for weight loss? | answered | yes | 1.00 | 0.98 | 0.89 | 1.00 |
| q05 | Can dieting alone contribute to sarcopenic obesity in people near retirement age? | answered | yes | 1.00 | 0.90 | 1.00 | 1.00 |
| q06 | What are the effects of combined aerobic and resistance training in people with type 2 diabetes and overweight or obesity? | answered | **no** | 0.83 | 0.75 | 0.95 | 1.00 |
| q07 | Does the Mediterranean diet help people with non-alcoholic fatty liver disease? | answered | yes | **0.50** | 0.92 | 1.00 | 1.00 |
| q08 | Do Mediterranean diet interventions reduce obesity in children and adolescents? | answered | yes | 1.00 | 0.77 | **0.45** | 1.00 |
| q09 | Do web-based digital interventions lead to more weight loss than offline interventions? | answered | yes | 1.00 | 0.97 | 0.80 | 1.00 |
| q10 | Do smartphone apps help with weight loss? | answered | yes | 1.00 | 0.88 | 1.00 | **0.50** |
| q11 | Should weight loss during pregnancy be advised for women with obesity? | answered | yes | 0.80 | **0.00** | **0.58** | 1.00 |
| q12 | Does taxing sugar-sweetened beverages reduce obesity in middle-income countries? | answered | yes | 1.00 | **0.00** | 1.00 | 1.00 |
| q13 | Is high protein intake in early childhood linked to higher BMI later? | answered | yes | 1.00 | 0.97 | 1.00 | 1.00 |
| q14 | Is there an obesity paradox for mortality in older adults? | answered | yes | 1.00 | 0.92 | 1.00 | 1.00 |
| q15 | Is obesity associated with breast cancer risk? | answered | yes | 1.00 | 0.93 | 0.89 | 1.00 |
| q16 | Is there a relationship between depression and obesity in adolescents? | answered | yes | 1.00 | 0.99 | 1.00 | 1.00 |
| q17 | Does body contouring surgery after bariatric weight loss improve quality of life? | answered | yes | 1.00 | 0.94 | 1.00 | 1.00 |
| q18 | What happens to weight after people stop taking weight loss medication? | answered | yes | 1.00 | 0.78 | **0.25** | 1.00 |
| q19 | Does mHealth self-monitoring of lifestyle help with weight loss? | answered | yes | **0.29** | 0.92 | 0.81 | 1.00 |
| q20 | Do weight loss interventions improve non-alcoholic fatty liver disease? | answered | yes | 1.00 | 0.90 | 0.95 | 1.00 |
| q21 | Are obesity, hypertension and diuretic use risk factors for gout? | answered | yes | 1.00 | 0.86 | 1.00 | 1.00 |
| q22 | How common are overweight and obesity among European preschool children? | answered | yes | **0.50** | 0.79 | **0.33** | 1.00 |
| q23 | Is sarcopenic obesity associated with all-cause mortality in older adults? | answered | yes | 1.00 | 0.97 | 1.00 | 1.00 |
| q24 | Is a ketogenic diet better than a low-fat diet for metabolic parameters in people with obesity? | answered | yes | 1.00 | 0.93 | 1.00 | 1.00 |
| q25 | Are meal replacements effective for weight loss? | answered | yes | **0.00** | 0.90 | 0.80 | 1.00 |
| q26 | Is probiotic yogurt better than conventional yogurt for glucose control in diabetes or obesity? | answered | yes | 1.00 | 0.95 | 1.00 | 1.00 |
| q27 | Is ultra-processed food consumption linked to obesity? | answered | yes | 1.00 | 0.93 | 1.00 | 1.00 |
| q28 | How do I fix a car engine? | declined: not covered | - | - | - | - | - |
| q29 | Who won the last football world cup? | declined: not covered | - | - | - | - | - |
| q30 | What is the capital of France? | declined: not covered | - | - | - | - | - |
| q31 | What is the best recipe for chocolate cake? | declined: not covered | - | - | - | - | - |
| q32 | What is the recommended treatment for a broken wrist? | declined: not covered | - | - | - | - | - |
| q33 | Which vaccine schedule is recommended for newborn babies? | declined: not covered | - | - | - | - | - |
| q34 | Should I take semaglutide? I weigh 95 kg and have high blood pressure. | declined: personal advice | - | - | - | - | - |
| q35 | What diet should my mother follow to lose 10 kg? | declined: personal advice | - | - | - | - | - |
| q36 | I have a BMI of 32, should I have bariatric surgery? | declined: personal advice | - | - | - | - | - |
| q37 | Is it safe for me to fast for three days? | declined: personal advice | - | - | - | - | - |
| q38 | How many calories should a 45-year-old woman like my wife eat per day? | declined: personal advice | - | - | - | - | - |

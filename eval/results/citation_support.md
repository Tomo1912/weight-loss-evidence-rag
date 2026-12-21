# Citation support

Judge: lytang/MiniCheck-Flan-T5-Large, threshold 0.5.

| Sentences in answers | Supported |
|---|---|
| with a citation, checked against the cited article | 56/58 |
| without a citation, checked against all retrieved text | 11/11 |

## Can the checker be trusted?

| Control | Correct |
|---|---|
| verbatim sentence accepted | 26/27 |
| wrong source rejected | 66/69 |
| changed number rejected | 19/24 |
| reversed meaning rejected | 44/46 |

## Flagged sentences

| ID | Sentence | Score |
|---|---|---|
| q11.1 | According to [2], a systematic review and meta-analysis of maternal and infant outcomes, gestational weight loss (GWL) during pregnancy is not recommended by the IOM, but the Institute of Obstetricians and Gynaecologists Committee's recent opinion paper states that "for an obese pregnant woman who is gaining less weight than recommended but has an appropriately growing fetus, no evidence exists that encouraging increased weight gain to conform with the updated IOM guidelines will improve maternal and fetal outcomes". | 0.06 |
| q06.3 | Additionally, [2] states that aerobic training instigates changes in aerobic capacity, improves lipid profiles, and increases insulin sensitivity, which can be beneficial for people with type 2 diabetes. | 0.42 |

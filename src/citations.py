"""Helpers for the [n] citation numbers, shared by rag.py and support.py."""
import re

# Reference numbers inside article text, e.g. [3], [1,2], [4-6]. Decimals such as [2.1, 3.4] are kept.
REF_NUMBERS = re.compile(r"\[\s*\d{1,3}(?:\s*[,;\u2013-]\s*\d{1,3})*\s*\]")


def strip_references(text):
    """Remove the article's own reference numbers so the LLM cannot mistake them for our [n] citations."""
    text = REF_NUMBERS.sub("", text)
    text = re.sub(r"\[[\s,;\u2013-]*\]", "", text)     # leftovers of nested ones like [[2], [3]]
    text = re.sub(r"\s+([.,;:)])", r"\1", text)
    return re.sub(r"\s{2,}", " ", text)


def drop_invalid_citations(answer_text, n_sources):
    """Safety net: keep only citation numbers that exist in the source list."""
    def fix(match):
        numbers = []
        for part in re.split(r"[,;]", match.group(0).strip("[] ")):
            ends = [int(x) for x in re.findall(r"\d+", part)]
            numbers += range(ends[0], ends[-1] + 1)
        return "".join(f"[{n}]" for n in numbers if 1 <= n <= n_sources)

    text = REF_NUMBERS.sub(fix, answer_text)
    return re.sub(r" +([.,;:])", r"\1", text).strip()

"""Citation numbers: the bug where article reference numbers became fake citations (8 of 27 answers)."""
from citations import drop_invalid_citations, strip_references


def test_reference_numbers_are_removed_from_article_text():
    assert strip_references("Obesity is common [3]. It rose [1,2] and fell [4-6].") == "Obesity is common. It rose and fell."


def test_decimal_numbers_in_brackets_are_kept():
    assert "[2.1, 3.4]" in strip_references("The interval was [2.1, 3.4] kg.")


def test_nested_reference_leftovers_are_removed():
    assert strip_references("as shown [[2], [3]].") == "as shown."


def test_citations_to_missing_sources_are_dropped():
    assert drop_invalid_citations("Diets work [1][7]. Apps help [12].", 3) == "Diets work [1]. Apps help."


def test_citation_ranges_and_lists_are_split_and_checked():
    assert drop_invalid_citations("Both agree [1-3].", 2) == "Both agree [1][2]."
    assert drop_invalid_citations("Both agree [1, 3].", 3) == "Both agree [1][3]."

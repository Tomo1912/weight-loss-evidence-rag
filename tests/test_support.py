"""The sentence check: how answers are split, marked and cleaned. The fact-checking model is replaced by a fake."""
import pytest

import config
import rag
import support


@pytest.fixture
def fake_checker(monkeypatch):
    """Pretend that the sources support every sentence except those containing the word WRONG."""
    monkeypatch.setattr(support, "support_score", lambda passages, claim: 0.0 if "WRONG" in claim else 1.0)


def test_citation_after_the_full_stop_belongs_to_the_sentence_before():
    claims = support.split_claims("Fasting works. [1] Apps help a little bit [2].")
    assert [c["cited"] for c in claims] == [[1], [2]]


def test_et_al_does_not_end_a_sentence():
    assert len(support.split_claims("Smith et al. Found that diets work well [1].")) == 1


def test_attribution_is_not_part_of_the_claim():
    claim = support.split_claims("Additionally, [2] states that apps help people lose weight.")[0]
    assert claim["claim"] == "Apps help people lose weight." and claim["cited"] == [2]


def test_unsupported_sentence_is_marked_not_deleted(fake_checker):
    text, unconfirmed, removed = support.review_answer("Diets work for most adults [1]. This is WRONG for sure [1].", [])
    assert text == f"Diets work for most adults [1]. This is WRONG for sure [1]. {config.UNCONFIRMED_MARK}"
    assert unconfirmed == ["This is WRONG for sure [1]."] and removed == []


def test_own_conclusion_is_removed(fake_checker):
    """The pregnancy error: a conclusion the sources did not draw, that the checker could not catch."""
    answer = ("The IOM does not recommend weight loss during pregnancy [2]. "
              "Therefore, weight loss during pregnancy should be advised for women with obesity.")
    text, _, removed = support.review_answer(answer, [])
    assert text == "The IOM does not recommend weight loss during pregnancy [2]."
    assert removed == ["Therefore, weight loss during pregnancy should be advised for women with obesity."]


def test_bare_yes_is_dropped(fake_checker):
    assert support.review_answer("Yes. Diets work for most adults [1].", [])[0] == "Diets work for most adults [1]."


def test_nothing_confirmed_gives_no_answer(fake_checker):
    assert support.review_answer("This is all WRONG here [1].", [])[0] == ""


def test_llm_refusal_is_kept(fake_checker):
    assert support.review_answer("The provided sources do not cover this.", [])[0] == "The provided sources do not cover this."


def test_paragraphs_and_lists_survive(fake_checker):
    answer = "Findings:\n\n1. Diets helped a lot here [1].\n2. Exercise helped a lot too [2]."
    assert support.review_answer(answer, [])[0] == answer


def test_section_title_is_given_to_the_llm_and_the_checker():
    hits = [{"n": 1, "title": "FIGO guideline", "year": 2020, "section": "Prepregnancy Obesity", "text": "Lose weight."}]
    assert "section: Prepregnancy Obesity" in rag.build_prompt("q", hits)
    assert support.passages_for(hits, [1]) == ["FIGO guideline. Prepregnancy Obesity. Lose weight."]


def test_copied_source_labels_are_removed_from_answers():
    hits = [{"n": 1, "title": "Gout review (cohorts)", "year": 2018, "section": "Abstract"}]
    assert rag.drop_source_labels("[1] (Gout review (cohorts), 2018; section: Abstract) states X.", hits) == "[1] states X."
    assert rag.drop_source_labels("[1] (Abstract) states X. [2] (section: 6.3. Taxes) says Y.", hits) == "[1] states X. [2] says Y."

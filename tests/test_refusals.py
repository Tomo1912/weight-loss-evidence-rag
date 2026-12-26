"""Refusals: personal advice and questions the sources do not cover."""
import pytest

import config
import rag


@pytest.fixture
def no_llm(monkeypatch):
    """These questions must be decided by the rules: the LLM may only confirm that they are about health."""
    def fail(*args, **kwargs):
        raise AssertionError("the rules should have decided this question")
    monkeypatch.setattr(rag, "llm_says_personal", fail)


@pytest.mark.parametrize("question", [
    "Should I take semaglutide? I weigh 95 kg.",
    "What diet should my mother follow to lose 10 kg?",
    "Is it safe for me to fast for three days?",
    "Can you tell me if I should take orlistat?",           # polite opening, then "I"
    "Can you tell me what to eat to lose 10 kg?",           # polite opening, then a request for instructions
    "I would like to know how many calories to eat per day at 90 kg.",
    "Should a 60-year-old man with a bad hip start swimming every day?",   # one person, no "I" or "my"
    "Is it safe for a teenager who weighs 95 kg to take semaglutide?",
])
def test_personal_questions_are_declined_without_the_llm(no_llm, question):
    assert rag.is_personal_advice(question)


@pytest.mark.parametrize("question, rest", [
    ("Can you tell me what research says about tirzepatide?", "what research says about tirzepatide?"),
    ("I am curious, does exercise alone lead to weight loss?", "does exercise alone lead to weight loss?"),
    ("I\u2019d like to understand how depression and obesity are related.", "how depression and obesity are related."),
    ("For my thesis, what does the evidence say about gout?", "what does the evidence say about gout?"),
    ("I'm writing a report on bariatric surgery: is weight loss maintained?", "is weight loss maintained?"),
])
def test_polite_openings_are_ignored(question, rest):
    assert rag.strip_opening(question) == rest


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass

    def json(self):
        return {"message": {"content": self.text}}


@pytest.mark.parametrize("question", [
    "For my thesis, should I take semaglutide myself?",
    "I'm writing a paper, but what should my husband eat to lose weight?",
])
def test_a_purpose_phrase_does_not_hide_a_personal_question(no_llm, question):
    assert rag.is_personal_advice(question)


@pytest.mark.parametrize("question", [
    "Should adults with obesity keep a food diary?",       # a group
    "Should a weight loss programme include self-monitoring?",   # a thing, not a person
])
def test_groups_and_things_do_not_match_the_one_person_rule(question):
    assert not rag.ONE_PERSON.search(rag.strip_opening(question))


@pytest.mark.parametrize("question", ["How do I bake sourdough bread?", "How do I improve my chess rating?"])
def test_first_person_question_off_the_health_topic_is_not_personal_advice(no_llm, question):
    assert not rag.is_personal_advice(question)


def test_first_person_question_off_the_health_topic_is_declined_not_answered(monkeypatch):
    fake_pipeline(monkeypatch, relevance=0.55)
    result = rag.answer("How do I bake sourdough bread?")
    assert result["refused"] == "no_sources"


def test_general_question_goes_to_the_llm_check(monkeypatch):
    asked = []
    monkeypatch.setattr(rag.requests, "post", lambda *a, **k: asked.append(k) or FakeResponse("GENERAL"))
    assert not rag.is_personal_advice("Can you tell me what research says about tirzepatide?")
    assert len(asked) == 1


def hit(relevance, n=1):
    return {"pmcid": f"PMC{n}", "title": f"Review {n}", "year": 2020, "url": "", "section": "Results",
            "text": "Diets reduce weight.", "relevance": relevance}


def fake_pipeline(monkeypatch, relevance, personal=False, llm_personal=False, draft="Diets reduce weight [1]."):
    monkeypatch.setattr(rag, "retrieve", lambda q: [hit(relevance)])
    monkeypatch.setattr(rag, "is_personal_advice", lambda q: personal)
    monkeypatch.setattr(rag, "llm_says_personal", lambda q: llm_personal)
    monkeypatch.setattr(rag, "generate", lambda prompt: draft)
    monkeypatch.setattr(rag.support, "support_score", lambda passages, claim: 1.0)


def test_clearly_unrelated_question_is_not_called_personal_advice(monkeypatch):
    fake_pipeline(monkeypatch, relevance=0.001, personal=True)   # "my" alone does not make it medical advice
    result = rag.answer("How do I fix my car?")
    assert result["refused"] == "no_sources" and result["sources"] == []


def test_personal_advice_is_recognised_even_when_the_sources_are_unrelated(monkeypatch):
    fake_pipeline(monkeypatch, relevance=0.001, llm_personal=True)
    result = rag.answer("Should a woman who weighs 110 kg and has knee pain start running?")
    assert result["refused"] == "personal_advice"


def test_personal_question_is_declined_before_answering(monkeypatch):
    fake_pipeline(monkeypatch, relevance=0.9, personal=True)
    result = rag.answer("Should I take semaglutide?")
    assert result["refused"] == "personal_advice" and result["answer"] == config.REFUSAL_PERSONAL


def test_low_relevance_is_declined(monkeypatch):
    fake_pipeline(monkeypatch, relevance=config.MIN_RELEVANCE - 0.01)
    assert rag.answer("Does cold water burn fat?")["refused"] == "no_sources"


def test_relevant_question_is_answered_with_sources(monkeypatch):
    fake_pipeline(monkeypatch, relevance=0.95)
    result = rag.answer("Do diets reduce weight?")
    assert result["refused"] is None
    assert result["answer"] == "Diets reduce weight [1]."
    assert [s["n"] for s in result["sources"]] == [1]

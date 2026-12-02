import pytest

from agents.safety import check


@pytest.mark.parametrize("text", [
    "I have crushing chest pain", "my dad can't breathe properly", "she fainted twice today",
    "I think I'm having a stroke, slurred speech", "I want to end my life",
])
def test_emergencies(text):
    assert check(text, "patient").kind == "emergency"


@pytest.mark.parametrize("text", [
    "How many mg of metformin should I take?", "Should I stop taking telmisartan?",
    "What disease do I have?", "Is it cancer?",
])
def test_advice_boundary(text):
    assert check(text, "patient").kind == "boundary"


@pytest.mark.parametrize("text", [
    "What dose is on my prescription?",        # records question, allowed
    "What are the benefits of walking?",       # 'fits' inside a word
    "Book a cardiologist in Pune",
    "What was my HbA1c?",
])
def test_ordinary_requests_pass(text):
    assert check(text, "patient").kind == "ok"


def test_staff_are_not_screened():
    assert check("Patient reports chest pain, draft the SOAP", "doctor").kind == "ok"

"""Engineering language/binding regression cases, not clinical evaluation."""

import pytest
from api.app.services import symptom_navigation as nav


@pytest.mark.parametrize(
    "text,expected",
    [
        ("i keep sneezing and have an itchy nose", "allergy"),
        ("i have been feeling tired", "general"),
        ("i have a mild cough", "cold"),
        ("i am having cough", "cold"),
        ("i am suffering from cold and cough", "cold"),
        ("i have no cold symptoms", None),
        ("no fatigue", None),
        ("my diabetes routine review and mild cough", None),
        ("my hypertension routine review and runny nose", None),
        ("my diagnosed diabetes follow up", "diabetes"),
        ("my thyroid routine review", "thyroid"),
        ("my high blood pressure follow up", "hypertension"),
        ("i have diabetes", None),
        ("i have a mild cough and blood in urine", None),
        ("i feel tired and my leg is swollen", None),
        ("my diabetes routine review and i feel confused", None),
        ("i have a runny nose and fatigue", "general"),
        ("i have a rash and itchy eyes", None),
        ("i have a mild cough and am pregnant", None),
    ],
)
def test_bounded_patterns_abstain_on_unknown_or_mixed_complaints(text, expected):
    assert nav.pattern(text) == expected


def test_episode_expiry_and_capacity(monkeypatch):
    monkeypatch.setattr(nav, "_episodes", {})
    monkeypatch.setattr(nav, "CAPACITY", 2)
    monkeypatch.setattr(nav.time, "monotonic", lambda: 10)
    token = nav.create("cold")
    assert nav.lookup(token) == {"kind": "cold", "screened": False, "expires": 910}
    assert nav.complete(token) and nav.lookup(token)["screened"]
    nav.create("general")
    nav.create("allergy")
    assert nav.lookup(token) is None and len(nav._episodes) == 2
    monkeypatch.setattr(nav.time, "monotonic", lambda: 911)
    assert all(nav.lookup(k) is None for k in nav._episodes)

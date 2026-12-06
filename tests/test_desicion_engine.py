import pytest

from decision_engine import decide_action, decide_with_reason


def test_routine_request_is_auto_resolved():
    assert decide_action("delivery", "neutral", "low") == "auto_resolve"


def test_unknown_intent_is_escalated():
    assert decide_action("other", "neutral", "low") == "escalate"


def test_high_priority_goes_to_human_review():
    assert decide_action("delivery", "neutral", "high") == "human_review"


def test_high_priority_unknown_intent_is_escalated():
    # Unknown AND urgent is the most serious case, so it escalates
    assert decide_action("other", "negative", "high") == "escalate"


@pytest.mark.parametrize("priority", ["high", "urgent", "critical", "HIGH", " High "])
def test_all_high_priority_labels_need_review(priority):
    assert decide_action("delivery", "neutral", priority) == "human_review"


@pytest.mark.parametrize("intent", ["refund", "payment", "billing"])
def test_money_requests_always_need_review(intent):
    assert decide_action(intent, "neutral", "low") == "human_review"


def test_negative_sentiment_goes_to_human_review():
    assert decide_action("delivery", "negative", "low") == "human_review"


def test_low_confidence_goes_to_human_review():
    assert decide_action("delivery", "neutral", "low", confidence=0.40) == "human_review"


def test_high_confidence_allows_auto_resolve():
    assert decide_action("delivery", "neutral", "low", confidence=0.90) == "auto_resolve"


@pytest.mark.parametrize("confidence", [None, "not-a-number"])
def test_missing_or_invalid_confidence_is_ignored(confidence):
    assert decide_action("delivery", "neutral", "low", confidence=confidence) == "auto_resolve"


def test_decision_comes_with_a_reason():
    action, reason = decide_with_reason("refund", "neutral", "low")
    assert action == "human_review"
    assert isinstance(reason, str) and reason
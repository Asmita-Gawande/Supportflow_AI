from decision_engine import decide_action


def test_high_priority_goes_to_human_review():
    assert decide_action("refund", "neutral", "high") == "human_review"


def test_unknown_intent_is_escalated():
    assert decide_action("other", "neutral", "low") == "escalate"


def test_negative_sentiment_goes_to_human_review():
    assert decide_action("refund", "negative", "low") == "human_review"


def test_routine_request_is_auto_resolved():
    assert decide_action("refund", "neutral", "low") == "auto_resolve"


def test_high_priority_beats_unknown_intent():
    # The high-priority rule comes first in decide_action
    assert decide_action("other", "neutral", "high") == "human_review"


def test_unknown_intent_beats_negative_sentiment():
    # The "other" rule comes before the sentiment rule
    assert decide_action("other", "negative", "low") == "escalate"
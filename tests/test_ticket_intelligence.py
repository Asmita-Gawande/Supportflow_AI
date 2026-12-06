import pytest

from decision_engine import decide_action
from ticket_intelligence import analyze_ticket


def test_refund_message_is_detected_with_good_confidence():
    result = analyze_ticket("I want a refund for my order")

    assert result["intent"] == "refund"
    assert result["confidence"] == 0.80


def test_message_with_no_keywords_is_other_with_zero_confidence():
    result = analyze_ticket("Hello there")

    assert result["intent"] == "other"
    assert result["confidence"] == 0.0


def test_late_inside_another_word_is_not_matched():
    # "chocolate" contains the letters "late" but is not the word "late"
    result = analyze_ticket("I love your chocolate")

    assert result["intent"] == "other"
    assert result["sentiment"] == "neutral"


def test_late_order_is_delivery_and_negative():
    result = analyze_ticket("My order is late")

    assert result["intent"] == "delivery"
    assert result["sentiment"] == "negative"


def test_more_matching_keywords_give_higher_confidence():
    result = analyze_ticket("My order arrived late")

    assert result["intent"] == "delivery"
    assert result["confidence"] == 0.85


def test_word_endings_are_understood():
    assert analyze_ticket("I returned the item")["intent"] == "return"
    assert analyze_ticket("My order was cancelled")["intent"] == "cancellation"


def test_urgent_words_set_high_priority():
    result = analyze_ticket("Please cancel my order immediately")

    assert result["priority"] == "high"


def test_normal_message_has_medium_priority():
    result = analyze_ticket("Where is my delivery")

    assert result["priority"] == "medium"


def test_competing_intents_give_low_confidence():
    result = analyze_ticket("Please cancel my order, I need delivery details")

    assert result["intent"] == "cancellation"
    assert result["confidence"] == 0.40


def test_low_confidence_changes_the_decision():
    result = analyze_ticket("Please cancel my order, I need delivery details")

    without_confidence = decide_action(
        result["intent"], result["sentiment"], result["priority"]
    )
    with_confidence = decide_action(
        result["intent"], result["sentiment"], result["priority"],
        result["confidence"],
    )

    assert without_confidence == "auto_resolve"
    assert with_confidence == "human_review"


@pytest.mark.parametrize(
    "message",
    ["refund please", "late delivery arrived", "hello", "cancel and return"],
)
def test_confidence_is_always_between_0_and_1(message):
    assert 0.0 <= analyze_ticket(message)["confidence"] <= 1.0
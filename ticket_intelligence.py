import re

# Each intent has patterns that look for it in the message.
# The ORDER matters: if two intents tie, the earlier one wins.
INTENT_PATTERNS = {
    "return": [r"\breturn\w*"],
    "refund": [r"\brefund\w*"],
    "cancellation": [r"\bcancel\w*"],
    "delivery": [r"\bdeliver\w*", r"\barriv\w*", r"\blate\b"],
}

NEGATIVE_PATTERNS = [
    r"\bangry\b",
    r"\bfrustrated\b",
    r"\bworst\b",
    r"\bterrible\b",
    r"\blate\b",
    r"\bdisappointed\b",
    r"\bproblems?\b",
    r"\bnot working\b",
]

HIGH_PRIORITY_PATTERNS = [
    r"\burgent\b",
    r"\bemergency\b",
    r"\bangry\b",
    r"\bfrustrated\b",
    r"\bterrible\b",
    r"\bcritical\b",
    r"\bimmediately\b",
    r"\bas soon as possible\b",
    r"\basap\b",
]


def _count_matches(message, patterns):
    """How many of the patterns appear in the message."""
    return sum(1 for pattern in patterns if re.search(pattern, message))


def _any_match(message, patterns):
    return _count_matches(message, patterns) > 0


def analyze_ticket(message):
    message = str(message).lower()

    # ---- Intent ----
    scores = {
        intent: _count_matches(message, patterns)
        for intent, patterns in INTENT_PATTERNS.items()
    }
    total_matches = sum(scores.values())

    if total_matches == 0:
        intent = "other"
        confidence = 0.0
    else:
        best = max(scores.values())
        # First intent (in the order above) that has the best score
        intent = next(name for name, score in scores.items() if score == best)

        # Confidence = how strong and how clear the keyword evidence is.
        # More matching keywords raise it; competing intents lower it.
        share = best / total_matches
        confidence = round(min(0.95, 0.75 + 0.05 * best) * share, 2)

    # ---- Sentiment ----
    sentiment = "negative" if _any_match(message, NEGATIVE_PATTERNS) else "neutral"

    # ---- Priority ----
    priority = "high" if _any_match(message, HIGH_PRIORITY_PATTERNS) else "medium"

    return {
        "intent": intent,
        "sentiment": sentiment,
        "priority": priority,
        "confidence": confidence,
    }
"""
Decision engine for SupportFlow AI.

Decides what should happen to a ticket:
  - "auto_resolve" : safe, routine request, send the drafted reply
  - "human_review" : a human agent must check the reply first
  - "escalate"     : unknown or serious case, needs a human to investigate
"""

# Priority labels that count as "high". Your dashboard already treats
# high, urgent and critical the same way, so the engine now does too.
HIGH_PRIORITY_LEVELS = {"high", "urgent", "critical"}

# Requests involving money are never auto-resolved.
# Change these names to match the intent labels your analyzer returns.
MONEY_INTENTS = {"refund", "payment", "billing"}

# Intent labels that mean "we do not understand this request".
UNKNOWN_INTENTS = {"other", "unknown", ""}

# If the analyzer gives a confidence score below this, a human checks it.
CONFIDENCE_THRESHOLD = 0.60


def _clean(value):
    """Turn any value into a lowercase, trimmed string."""
    return str(value or "").strip().lower()


def _to_confidence(value):
    """Convert confidence to a float, or None if it is missing or invalid."""
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def decide_with_reason(intent, sentiment, priority, confidence=None):
    """Return (action, reason). The reason explains the decision in words."""
    intent = _clean(intent)
    sentiment = _clean(sentiment)
    priority = _clean(priority)
    confidence = _to_confidence(confidence)

    # 1. We do not understand the request, so investigate it.
    if intent in UNKNOWN_INTENTS:
        return "escalate", "The request type is unknown, so it needs investigation."

    # 2. Urgent cases always need a person.
    if priority in HIGH_PRIORITY_LEVELS:
        return "human_review", "High-priority ticket, so a human must review it."

    # 3. Money is risky, so a person approves it.
    if intent in MONEY_INTENTS:
        return "human_review", "The request involves money, so a human must approve it."

    # 4. The analyzer is not sure about its own answer.
    if confidence is not None and confidence < CONFIDENCE_THRESHOLD:
        return "human_review", "The analysis confidence is low, so a human must check it."

    # 5. Unhappy customers get human attention.
    if sentiment == "negative":
        return "human_review", "The customer sounds upset, so a human should respond."

    # 6. Everything else is routine.
    return "auto_resolve", "A routine request, so it can be resolved automatically."


def decide_action(intent, sentiment, priority, confidence=None):
    """Return only the action. Works with the old 3-argument calls too."""
    action, _reason = decide_with_reason(intent, sentiment, priority, confidence)
    return action
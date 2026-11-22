
def decide_action(intent, sentiment, priority):
    # High-priority complaints need a human
    if priority == "high":
        return "human_review"

    # Unknown issues need further investigation
    if intent == "other":
        return "escalate"

    # Negative customer sentiment needs human attention
    if sentiment == "negative":
        return "human_review"

    # Recognized, routine requests can be handled automatically
    return "auto_resolve"

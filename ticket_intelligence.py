def analyze_ticket(message):
    message = message.lower()

    # Detect intent
    if "return" in message:
        intent = "return"
    elif "refund" in message:
        intent = "refund"
    elif "cancel" in message:
        intent = "cancellation"
    elif "delivery" in message or "arrived" in message or "late" in message:
        intent = "delivery"
    else:
        intent = "other"

    # Detect sentiment
    negative_words = [
        "angry",
        "frustrated",
        "worst",
        "terrible",
        "late",
        "disappointed",
        "problem",
        "not working"
    ]

    if any(word in message for word in negative_words):
        sentiment = "negative"
    else:
        sentiment = "neutral"

    # Detect priority
    high_priority_words = [
        "urgent",
        "emergency",
        "angry",
        "frustrated",
        "terrible",
        "critical",
        "immediately",
        "as soon as possible"
    ]

    if any(word in message for word in high_priority_words):
        priority = "high"
    else:
        priority = "medium"

    return {
            "intent": intent,
            "sentiment": sentiment,
            "priority": priority
        }
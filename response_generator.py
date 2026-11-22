
def generate_response(message, intent, decision, policy_results):
    if decision == "human_review":
        return (
            "Thank you for contacting ShopEase. Your request needs "
            "additional review by our support team. We will check the "
            "relevant details before confirming the next steps."
        )

    if decision == "escalate":
        return (
            "Thank you for contacting ShopEase. We need to review your "
            "request further to ensure you receive the correct guidance."
        )

    if not policy_results:
        return (
            "Thank you for contacting ShopEase. We could not find a "
            "sufficiently relevant policy section, so our support team "
            "will need to review your request."
        )

    policy_names = {item["policy"] for item in policy_results}

    if intent == "refund" and "refund_policy" in policy_names:
        return (
            "Thank you for contacting ShopEase. We understand your "
            "concern about your refund. Refund status and timing must "
            "be verified against the applicable payment and order "
            "records. Please allow our support team to check the "
            "details before we confirm the status."
        )

    if intent == "return" and "return_policy" in policy_names:
        return (
            "Thank you for contacting ShopEase. We can help check "
            "whether your order is eligible for a return. Eligibility "
            "depends on the applicable return policy and verified "
            "order details."
        )

    if intent == "delivery" and "shipping_policy" in policy_names:
        return (
            "Thank you for contacting ShopEase. We understand your "
            "delivery concern. Our team needs to verify the tracking "
            "and order details before confirming the delivery status."
        )

    return (
        "Thank you for contacting ShopEase. We have received your "
        "message and will check the applicable policy before "
        "confirming the next steps."
    )

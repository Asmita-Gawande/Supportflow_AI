
from pathlib import Path

# Find the knowledge_base folder
BASE_DIR = Path(__file__).parent
POLICY_DIR = BASE_DIR / "knowledge_base"


def load_policies():
    policies = {}

    for file_path in POLICY_DIR.glob("*.txt"):
        policy_name = file_path.stem

        with open(file_path, "r", encoding="utf-8") as file:
            policies[policy_name] = file.read()

    return policies


def search_policies(keyword):
    policies = load_policies()
    results = []

    # Words to ignore while searching
    stop_words = {
        "my", "the", "a", "an", "is", "has", "have",
        "not", "i", "when", "where", "what", "how"
    }

    # Extract useful words from the customer's message
    keywords = [
        word.strip(".,!?")
        for word in keyword.lower().split()
        if word.strip(".,!?") not in stop_words
    ]

    # Map customer intents to relevant policy files
    intent_policy_map = {
        "refund": ["refund_policy"],
        "return": ["return_policy"],
        "cancellation": ["cancellation_policy"],
        "cancel": ["cancellation_policy"],
        "delivery": ["shipping_policy"],
        "shipping": ["shipping_policy"],
        "arrived": ["shipping_policy"],
        "warranty": ["warranty_policy"]
    }

    relevant_policies = set()

    for word in keywords:
        if word in intent_policy_map:
            relevant_policies.update(intent_policy_map[word])

    # Search only relevant policies when an intent is recognized
    for policy_name, content in policies.items():
        if relevant_policies and policy_name not in relevant_policies:
            continue

        sections = content.split("\n## ")

        for section in sections:
            section_text = section.lower()

            if keywords and any(
                word in section_text for word in keywords
            ):
                results.append({
                    "policy": policy_name,
                    "section": section.strip()
                })

    return results

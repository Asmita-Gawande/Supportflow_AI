import pytest
import requests
from fastapi.testclient import TestClient

import main
import response_generator


# ---------- Fake database and fake AI pieces ----------

class FakeSession:
    def __init__(self):
        self.committed = False

    def add(self, obj):
        pass

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = 1

    def rollback(self):
        pass

    def close(self):
        pass


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "SessionLocal", lambda: FakeSession())
    monkeypatch.setattr(
        main,
        "analyze_ticket",
        lambda message: {
            "intent": "delivery",
            "sentiment": "neutral",
            "priority": "low",
        },
    )
    monkeypatch.setattr(
        main,
        "search_similar_policies",
        lambda message, limit=3: [
            {"policy": "shipping_policy", "section": "Orders ship in 2 days."}
        ],
    )
    monkeypatch.setattr(main, "generate_response", lambda *args: "Draft reply")
    return TestClient(main.app)


# ---------- Webhook tests ----------

def test_webhook_creates_a_ticket(client):
    response = client.post(
        "/webhook/inbound",
        json={"customer_name": "Asha", "message": "Where is my order delivery", "order_id": "ORD-1"},
    )
    body = response.json()

    assert response.status_code == 200
    assert body["ticket_id"] == 1
    assert body["decision"] == "auto_resolve"


def test_webhook_uses_defaults_for_missing_name_and_order(client):
    response = client.post("/webhook/inbound", json={"message": "Where is my delivery"})
    body = response.json()

    assert response.status_code == 200
    assert body["customer_name"] == "Customer"
    assert body["order_id"] == "N/A"


def test_webhook_rejects_blank_message(client):
    response = client.post("/webhook/inbound", json={"message": "   "})

    assert response.status_code == 400


def test_webhook_secret_is_required_when_set(client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "s3cret")
    payload = {"message": "Where is my delivery"}

    assert client.post("/webhook/inbound", json=payload).status_code == 401

    wrong = client.post(
        "/webhook/inbound", json=payload, headers={"X-Webhook-Secret": "nope"}
    )
    assert wrong.status_code == 401

    right = client.post(
        "/webhook/inbound", json=payload, headers={"X-Webhook-Secret": "s3cret"}
    )
    assert right.status_code == 200


def test_webhook_does_not_need_the_dashboard_api_key(client, monkeypatch):
    monkeypatch.setenv("SUPPORTFLOW_API_KEY", "admin-key")

    response = client.post("/webhook/inbound", json={"message": "Where is my delivery"})

    assert response.status_code == 200


# ---------- LLM reply tests (the network is always faked) ----------

POLICIES = [
    {"policy": "refund_policy", "section": "Refunds take 5 to 7 business days after approval."}
]
GOOD_REPLY = (
    "Thank you for contacting ShopEase. Our policy says refunds take 5 to 7 "
    "business days after approval. Our support team will verify your order "
    "details and get back to you."
)


class FakeHttpResponse:
    def __init__(self, text="", status=200):
        self.text = text
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError("bad status")

    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": self.text}]}}]}


def patch_post(monkeypatch, reply):
    """Replace requests.post and record every call made."""
    calls = []

    def fake_post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(response_generator.requests, "post", fake_post)
    return calls


def template_for(decision, policies=POLICIES):
    return response_generator._template_reply("msg", "refund", decision, policies)


def test_without_key_the_template_is_used(monkeypatch):
    calls = patch_post(monkeypatch, FakeHttpResponse(GOOD_REPLY))

    result = response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )

    assert result == template_for("auto_resolve")
    assert calls == []


def test_with_key_the_llm_reply_is_used(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = patch_post(monkeypatch, FakeHttpResponse(GOOD_REPLY))

    result = response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )

    assert result == GOOD_REPLY
    assert len(calls) == 1
    assert "generateContent" in calls[0]["url"]
    assert calls[0]["headers"]["x-goog-api-key"] == "test-key"


def test_prompt_contains_policy_text_and_customer_message(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = patch_post(monkeypatch, FakeHttpResponse(GOOD_REPLY))

    response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )

    body = calls[0]["json"]
    user_text = body["contents"][0]["parts"][0]["text"]

    assert "Refunds take 5 to 7 business days" in user_text
    assert "Where is my refund" in user_text
    assert "systemInstruction" in body


def test_human_review_drafts_can_use_the_llm(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    patch_post(monkeypatch, FakeHttpResponse(GOOD_REPLY))

    result = response_generator.generate_response(
        "Refund please", "refund", "human_review", POLICIES
    )

    assert result == GOOD_REPLY


def test_escalated_tickets_never_call_the_llm(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = patch_post(monkeypatch, FakeHttpResponse(GOOD_REPLY))

    result = response_generator.generate_response(
        "Strange request", "other", "escalate", POLICIES
    )

    assert result == template_for("escalate")
    assert calls == []


def test_http_error_falls_back_to_template(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    patch_post(monkeypatch, FakeHttpResponse(status=500))

    result = response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )

    assert result == template_for("auto_resolve")


def test_network_error_falls_back_to_template(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    patch_post(monkeypatch, requests.ConnectionError("no internet"))

    result = response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )

    assert result == template_for("auto_resolve")


def test_reply_that_promises_a_refund_is_rejected(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    patch_post(
        monkeypatch,
        FakeHttpResponse("Good news, your refund has been approved and sent to you today."),
    )

    result = response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )

    assert result == template_for("auto_resolve")


@pytest.mark.parametrize("bad_text", ["", "Ok."])
def test_empty_or_too_short_reply_is_rejected(monkeypatch, bad_text):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    patch_post(monkeypatch, FakeHttpResponse(bad_text))

    result = response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )

    assert result == template_for("auto_resolve")


def test_no_policy_text_means_no_llm_call(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = patch_post(monkeypatch, FakeHttpResponse(GOOD_REPLY))
    names_only = [{"policy": "refund_policy"}]

    result = response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", names_only
    )

    assert result == template_for("auto_resolve", names_only)
    assert calls == []
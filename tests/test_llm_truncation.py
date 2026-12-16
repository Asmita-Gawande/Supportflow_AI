import pytest

import response_generator

POLICIES = [
    {"policy": "refund_policy", "section": "Refunds take 5 to 7 business days after approval."}
]
GOOD_REPLY = (
    "Thank you for contacting ShopEase. Our policy says refunds take 5 to 7 "
    "business days after approval. Our support team will verify your order "
    "details and get back to you."
)


class FakeHttpResponse:
    def __init__(self, text, finish_reason="STOP"):
        self.text = text
        self.finish_reason = finish_reason

    def raise_for_status(self):
        pass

    def json(self):
        candidate = {"content": {"parts": [{"text": self.text}]}}
        if self.finish_reason is not None:
            candidate["finishReason"] = self.finish_reason
        return {"candidates": [candidate]}


def run_with(monkeypatch, fake_response):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        response_generator.requests, "post", lambda url, **kwargs: fake_response
    )
    return response_generator.generate_response(
        "Where is my refund", "refund", "auto_resolve", POLICIES
    )


def template():
    return response_generator._template_reply("msg", "refund", "auto_resolve", POLICIES)


def test_finished_reply_is_used(monkeypatch):
    assert run_with(monkeypatch, FakeHttpResponse(GOOD_REPLY, "STOP")) == GOOD_REPLY


def test_reply_with_no_finish_reason_is_still_used(monkeypatch):
    assert run_with(monkeypatch, FakeHttpResponse(GOOD_REPLY, None)) == GOOD_REPLY


def test_cut_off_reply_is_rejected(monkeypatch):
    cut_off = FakeHttpResponse(
        "Under our policy, a damaged product may require additional evidence "
        "and refund eligibility must be",
        "MAX_TOKENS",
    )

    assert run_with(monkeypatch, cut_off) == template()


@pytest.mark.parametrize("finish_reason", ["MAX_TOKENS", "SAFETY", "RECITATION", "OTHER"])
def test_any_unfinished_reason_is_rejected(monkeypatch, finish_reason):
    assert run_with(monkeypatch, FakeHttpResponse(GOOD_REPLY, finish_reason)) == template()


def test_text_without_sentence_ending_is_rejected(monkeypatch):
    unfinished = FakeHttpResponse(
        "Thank you for contacting ShopEase and our support team will", "STOP"
    )

    assert run_with(monkeypatch, unfinished) == template()
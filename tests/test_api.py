from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import main


# ---------- Fake database (so no real PostgreSQL is needed) ----------

class FakeQuery:
    def __init__(self, ticket):
        self.ticket = ticket

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def offset(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def first(self):
        return self.ticket

    def all(self):
        return [self.ticket] if self.ticket else []


class FakeSession:
    def __init__(self, ticket=None):
        self.ticket = ticket
        self.added = []
        self.committed = False

    def add(self, obj):
        self.added.append(obj)

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        # A real database would assign an id; we do it by hand
        if getattr(obj, "id", None) is None:
            obj.id = 1

    def rollback(self):
        pass

    def close(self):
        pass

    def query(self, *args):
        return FakeQuery(self.ticket)


def make_ticket(**changes):
    """Build a fake ticket that is waiting for human review."""
    data = {
        "id": 5,
        "decision": "human_review",
        "review_status": "pending_review",
        "status": "pending_review",
        "customer_response": "Draft reply",
        "reviewer_response": None,
    }
    data.update(changes)
    return SimpleNamespace(**data)


def boom(*args, **kwargs):
    """A function that always fails, used to test error handling."""
    raise RuntimeError("simulated failure")


# ---------- Fixtures (setup shared by the tests) ----------

@pytest.fixture(autouse=True)
def no_api_key(monkeypatch):
    """Login is OFF in every test unless the test turns it on."""
    monkeypatch.delenv("SUPPORTFLOW_API_KEY", raising=False)


@pytest.fixture
def make_client(monkeypatch):
    """Returns a function that builds a test client with a fake database."""

    def build(ticket=None):
        fake_db = FakeSession(ticket)
        monkeypatch.setattr(main, "SessionLocal", lambda: fake_db)
        return TestClient(main.app), fake_db

    return build


@pytest.fixture
def fake_ai(monkeypatch):
    """Returns a function that fakes ticket analysis, policy search and reply."""

    def setup(intent="delivery", sentiment="neutral", priority="low", confidence=None):
        analysis = {
            "intent": intent,
            "sentiment": sentiment,
            "priority": priority,
        }
        if confidence is not None:
            analysis["confidence"] = confidence

        monkeypatch.setattr(main, "analyze_ticket", lambda message: analysis)
        monkeypatch.setattr(
            main,
            "search_similar_policies",
            lambda message, limit=3: [
                {"policy": "Refund Policy"},
                {"policy": "Refund Policy"},
                {"policy": "Shipping Policy"},
            ],
        )
        monkeypatch.setattr(
            main, "generate_response", lambda *args: "Draft reply"
        )

    return setup


NEW_TICKET = {
    "customer_name": "Asha",
    "message": "Where is my order delivery",
    "order_id": "ORD-1",
}


# ---------- Tests for the home page ----------

def test_home_page_works(make_client):
    client, _ = make_client()
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "SupportFlow AI is running!"}


# ---------- Tests for creating tickets ----------

def test_create_ticket_auto_resolve(make_client, fake_ai):
    fake_ai(intent="delivery", sentiment="neutral", priority="low")
    client, fake_db = make_client()

    response = client.post("/tickets", json=NEW_TICKET)
    body = response.json()

    assert response.status_code == 200
    assert body["decision"] == "auto_resolve"
    assert body["status"] == "new"
    assert body["review_status"] == "not_required"
    assert fake_db.committed is True


def test_create_ticket_returns_a_decision_reason(make_client, fake_ai):
    fake_ai()
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert isinstance(body["decision_reason"], str)
    assert body["decision_reason"]


def test_create_ticket_needs_human_review(make_client, fake_ai):
    fake_ai(intent="delivery", sentiment="neutral", priority="high")
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert body["decision"] == "human_review"
    assert body["status"] == "pending_review"
    assert body["review_status"] == "pending_review"


def test_refund_requests_always_need_human_review(make_client, fake_ai):
    fake_ai(intent="refund", sentiment="neutral", priority="low")
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert body["decision"] == "human_review"
    assert body["review_status"] == "pending_review"


def test_unknown_intent_is_escalated(make_client, fake_ai):
    fake_ai(intent="other", sentiment="neutral", priority="low")
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert body["decision"] == "escalate"
    assert body["status"] == "pending_review"


def test_low_confidence_needs_human_review(make_client, fake_ai):
    fake_ai(intent="delivery", confidence=0.40)
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert body["decision"] == "human_review"


def test_create_ticket_removes_duplicate_policies(make_client, fake_ai):
    fake_ai()
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert body["matched_policies"] == ["Refund Policy", "Shipping Policy"]


def test_create_ticket_missing_field_is_rejected(make_client):
    client, _ = make_client()
    bad_ticket = {"customer_name": "Asha", "message": "Hello"}  # no order_id

    response = client.post("/tickets", json=bad_ticket)

    assert response.status_code == 422


def test_whitespace_only_message_is_rejected(make_client):
    client, _ = make_client()
    bad_ticket = {"customer_name": "Asha", "message": "   ", "order_id": "ORD-1"}

    response = client.post("/tickets", json=bad_ticket)

    assert response.status_code == 400


def test_too_long_message_is_rejected(make_client):
    client, _ = make_client()
    bad_ticket = {"customer_name": "Asha", "message": "x" * 2001, "order_id": "ORD-1"}

    response = client.post("/tickets", json=bad_ticket)

    assert response.status_code == 422


# ---------- Tests for failures inside the pipeline ----------

def test_analysis_failure_returns_500(make_client, fake_ai, monkeypatch):
    fake_ai()
    monkeypatch.setattr(main, "analyze_ticket", boom)
    client, _ = make_client()

    response = client.post("/tickets", json=NEW_TICKET)

    assert response.status_code == 500


def test_policy_search_failure_sends_ticket_to_human(make_client, fake_ai, monkeypatch):
    fake_ai()
    monkeypatch.setattr(main, "search_similar_policies", boom)
    client, fake_db = make_client()

    response = client.post("/tickets", json=NEW_TICKET)
    body = response.json()

    assert response.status_code == 200
    assert body["decision"] == "human_review"
    assert body["matched_policies"] == []
    assert fake_db.committed is True


def test_no_matching_policy_sends_ticket_to_human(make_client, fake_ai, monkeypatch):
    fake_ai()
    monkeypatch.setattr(main, "search_similar_policies", lambda message, limit=3: [])
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert body["decision"] == "human_review"


def test_reply_failure_uses_safe_fallback(make_client, fake_ai, monkeypatch):
    fake_ai()
    monkeypatch.setattr(main, "generate_response", boom)
    client, _ = make_client()

    response = client.post("/tickets", json=NEW_TICKET)
    body = response.json()

    assert response.status_code == 200
    assert body["customer_response"] == main.FALLBACK_RESPONSE
    assert body["decision"] == "human_review"


# ---------- Tests for pagination ----------

def test_get_tickets_works_with_pagination(make_client):
    client, _ = make_client(ticket=None)

    response = client.get("/tickets?skip=0&limit=2")

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("query", ["limit=0", "limit=501", "skip=-1"])
def test_invalid_pagination_is_rejected(make_client, query):
    client, _ = make_client()

    response = client.get(f"/tickets?{query}")

    assert response.status_code == 422


def test_pending_review_supports_pagination(make_client):
    client, _ = make_client(ticket=None)

    response = client.get("/tickets/pending-review?skip=0&limit=5")

    assert response.status_code == 200


# ---------- Tests for login (API key) ----------

def test_missing_api_key_is_rejected(make_client, monkeypatch):
    monkeypatch.setenv("SUPPORTFLOW_API_KEY", "secret")
    client, _ = make_client()

    assert client.get("/tickets").status_code == 401


def test_wrong_api_key_is_rejected(make_client, monkeypatch):
    monkeypatch.setenv("SUPPORTFLOW_API_KEY", "secret")
    client, _ = make_client()

    response = client.get("/tickets", headers={"X-API-Key": "wrong"})

    assert response.status_code == 401


def test_correct_api_key_is_accepted(make_client, monkeypatch):
    monkeypatch.setenv("SUPPORTFLOW_API_KEY", "secret")
    client, _ = make_client()

    response = client.get("/tickets", headers={"X-API-Key": "secret"})

    assert response.status_code == 200


def test_creating_ticket_needs_api_key_when_login_is_on(make_client, fake_ai, monkeypatch):
    fake_ai()
    monkeypatch.setenv("SUPPORTFLOW_API_KEY", "secret")
    client, _ = make_client()

    assert client.post("/tickets", json=NEW_TICKET).status_code == 401

    ok = client.post("/tickets", json=NEW_TICKET, headers={"X-API-Key": "secret"})
    assert ok.status_code == 200


def test_review_needs_api_key_when_login_is_on(make_client, monkeypatch):
    monkeypatch.setenv("SUPPORTFLOW_API_KEY", "secret")
    client, _ = make_client(make_ticket())

    response = client.patch("/tickets/5/review", json={"action": "approve"})

    assert response.status_code == 401


def test_home_page_stays_public_when_login_is_on(make_client, monkeypatch):
    monkeypatch.setenv("SUPPORTFLOW_API_KEY", "secret")
    client, _ = make_client()

    assert client.get("/").status_code == 200


# ---------- Tests for reviewing tickets ----------

def test_review_ticket_not_found(make_client):
    client, _ = make_client(ticket=None)

    response = client.patch("/tickets/99/review", json={"action": "approve"})

    assert response.status_code == 404


def test_review_ticket_that_needs_no_review(make_client):
    ticket = make_ticket(decision="auto_resolve", review_status="not_required")
    client, _ = make_client(ticket)

    response = client.patch("/tickets/5/review", json={"action": "approve"})

    assert response.status_code == 400


def test_review_ticket_already_reviewed(make_client):
    ticket = make_ticket(review_status="approved")
    client, _ = make_client(ticket)

    response = client.patch("/tickets/5/review", json={"action": "approve"})

    assert response.status_code == 400


def test_approve_with_edited_response(make_client):
    ticket = make_ticket()
    client, fake_db = make_client(ticket)

    response = client.patch(
        "/tickets/5/review",
        json={"action": "approve", "edited_response": "  Edited reply  "},
    )
    body = response.json()

    assert response.status_code == 200
    assert body["review_status"] == "approved"
    assert body["status"] == "approved"
    assert body["customer_response"] == "Edited reply"
    assert fake_db.committed is True


def test_approve_uses_original_draft_when_not_edited(make_client):
    ticket = make_ticket(customer_response="Original draft")
    client, _ = make_client(ticket)

    body = client.patch("/tickets/5/review", json={"action": "approve"}).json()

    assert body["customer_response"] == "Original draft"


def test_approve_with_blank_response_is_rejected(make_client):
    ticket = make_ticket(customer_response="")
    client, _ = make_client(ticket)

    response = client.patch("/tickets/5/review", json={"action": "approve"})

    assert response.status_code == 400


def test_reject_ticket(make_client):
    ticket = make_ticket()
    client, _ = make_client(ticket)

    response = client.patch(
        "/tickets/5/review",
        json={"action": "reject", "edited_response": "Not valid"},
    )
    body = response.json()

    assert response.status_code == 200
    assert body["review_status"] == "rejected"
    assert body["status"] == "rejected"
    assert body["reviewer_response"] == "Not valid"


def test_review_with_invalid_action_is_rejected(make_client):
    client, _ = make_client(make_ticket())

    response = client.patch("/tickets/5/review", json={"action": "maybe"})

    assert response.status_code == 422
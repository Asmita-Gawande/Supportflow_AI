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


# ---------- Fixtures (setup shared by the tests) ----------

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

    def setup(intent="refund", sentiment="neutral", priority="low"):
        monkeypatch.setattr(
            main,
            "analyze_ticket",
            lambda message: {
                "intent": intent,
                "sentiment": sentiment,
                "priority": priority,
            },
        )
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
    "message": "I want a refund for my order",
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
    fake_ai(intent="refund", sentiment="neutral", priority="low")
    client, fake_db = make_client()

    response = client.post("/tickets", json=NEW_TICKET)
    body = response.json()

    assert response.status_code == 200
    assert body["decision"] == "auto_resolve"
    assert body["status"] == "new"
    assert body["review_status"] == "not_required"
    assert fake_db.committed is True


def test_create_ticket_needs_human_review(make_client, fake_ai):
    fake_ai(intent="refund", sentiment="neutral", priority="high")
    client, _ = make_client()

    body = client.post("/tickets", json=NEW_TICKET).json()

    assert body["decision"] == "human_review"
    assert body["status"] == "pending_review"
    assert body["review_status"] == "pending_review"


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
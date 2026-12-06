import logging
import os
import secrets
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import SessionLocal, init_db
from models import Ticket as TicketModel
from ticket_intelligence import analyze_ticket
from decision_engine import decide_with_reason
from semantic_search import search_similar_policies
from response_generator import generate_response

logger = logging.getLogger("supportflow")

FALLBACK_RESPONSE = (
    "Thank you for contacting ShopEase. Your request has been received "
    "and a support agent will get back to you shortly."
)


# ---------- Login helpers ----------
def _keys_match(provided, expected):
    return secrets.compare_digest(
        provided.encode("utf-8"), expected.encode("utf-8")
    )


# Dashboard / admin login. Turn it ON by setting SUPPORTFLOW_API_KEY.
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(api_key: str | None = Security(api_key_header)):
    expected = os.getenv("SUPPORTFLOW_API_KEY")

    if not expected:
        return  # login is switched off

    if not api_key or not _keys_match(api_key, expected):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key.",
        )


# Secret for outside systems (email, chat, n8n) that call the webhook.
# Turn it ON by setting WEBHOOK_SECRET.
webhook_secret_header = APIKeyHeader(name="X-Webhook-Secret", auto_error=False)


def require_webhook_secret(provided: str | None = Security(webhook_secret_header)):
    expected = os.getenv("WEBHOOK_SECRET")

    if not expected:
        return  # webhook is open (development only)

    if not provided or not _keys_match(provided, expected):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing webhook secret.",
        )


# ---------- Database session ----------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the real server starts
    init_db()
    if not os.getenv("SUPPORTFLOW_API_KEY"):
        logger.warning("SUPPORTFLOW_API_KEY is not set: the API is open (no login).")
    if not os.getenv("WEBHOOK_SECRET"):
        logger.warning("WEBHOOK_SECRET is not set: the webhook is open.")
    yield


app = FastAPI(
    title="SupportFlow AI",
    description="Intelligent Customer Support and Order Resolution Decision Engine",
    version="1.2.0",
    lifespan=lifespan
)


class Ticket(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=2000)
    order_id: str = Field(..., min_length=1, max_length=50)


class InboundMessage(BaseModel):
    """What an email or chat platform sends to the webhook."""
    message: str = Field(..., min_length=1, max_length=2000)
    customer_name: str | None = Field(default=None, max_length=100)
    order_id: str | None = Field(default=None, max_length=50)


class ReviewRequest(BaseModel):
    action: Literal["approve", "reject"]
    edited_response: str | None = Field(default=None, max_length=5000)


@app.get("/")
def home():
    return {"message": "SupportFlow AI is running!"}


# ---------- The main pipeline (shared by both entry points) ----------
def process_ticket(db: Session, customer_name: str, message: str, order_id: str):
    # Step 1: analyze the message
    try:
        analysis = analyze_ticket(message)
        intent = analysis["intent"]
        sentiment = analysis["sentiment"]
        priority = analysis["priority"]
        confidence = analysis.get("confidence")  # optional, used if present
    except Exception as error:
        logger.exception("Message analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Could not analyze the customer message.",
        ) from error

    # Step 2: first decision
    decision, decision_reason = decide_with_reason(
        intent, sentiment, priority, confidence
    )

    # Step 3: find matching policies (the system must survive if this fails)
    try:
        policy_results = search_similar_policies(message, limit=3)
    except Exception:
        logger.exception("Policy search failed")
        policy_results = []

    # No policy found means we cannot answer safely on our own
    if not policy_results and decision == "auto_resolve":
        decision = "human_review"
        decision_reason = "No matching policy was found, so a human must check it."

    matched_policies = list(
        dict.fromkeys(result["policy"] for result in policy_results)
    )

    # Step 4: draft the reply (use a safe fallback if this fails)
    try:
        customer_response = generate_response(
            message, intent, decision, policy_results
        )
    except Exception:
        logger.exception("Response generation failed")
        customer_response = FALLBACK_RESPONSE
        if decision == "auto_resolve":
            decision = "human_review"
            decision_reason = "The reply could not be generated, so a human must check it."

    needs_review = decision in ("human_review", "escalate")

    # Step 5: save the ticket
    try:
        new_ticket = TicketModel(
            customer_name=customer_name,
            message=message,
            order_id=order_id,
            intent=intent,
            sentiment=sentiment,
            priority=priority,
            decision=decision,
            status="pending_review" if needs_review else "new",
            customer_response=customer_response,
            review_status="pending_review" if needs_review else "not_required",
            reviewer_response=None
        )

        db.add(new_ticket)
        db.commit()
        db.refresh(new_ticket)

    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Could not save ticket")
        raise HTTPException(
            status_code=500,
            detail="A database error occurred while processing the ticket."
        ) from error

    return {
        "ticket_id": new_ticket.id,
        "customer_name": new_ticket.customer_name,
        "customer_message": new_ticket.message,
        "order_id": new_ticket.order_id,
        "intent": new_ticket.intent,
        "sentiment": new_ticket.sentiment,
        "status": new_ticket.status,
        "priority": new_ticket.priority,
        "decision": new_ticket.decision,
        "decision_reason": decision_reason,
        "matched_policies": matched_policies,
        "customer_response": new_ticket.customer_response,
        "review_status": new_ticket.review_status
    }


# ---------- Entry point 1: the dashboard form ----------
@app.post("/tickets", dependencies=[Depends(require_api_key)])
def create_ticket(ticket: Ticket, db: Session = Depends(get_db)):
    customer_name = ticket.customer_name.strip()
    message = ticket.message.strip()
    order_id = ticket.order_id.strip()

    # Fields that contain only spaces are not valid
    if not customer_name or not message or not order_id:
        raise HTTPException(
            status_code=400,
            detail="Customer name, message and order ID cannot be empty.",
        )

    return process_ticket(db, customer_name, message, order_id)


# ---------- Entry point 2: automatic intake (email, chat, n8n) ----------
@app.post("/webhook/inbound", dependencies=[Depends(require_webhook_secret)])
def inbound_message(inbound: InboundMessage, db: Session = Depends(get_db)):
    message = inbound.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="The message cannot be empty.",
        )

    # Outside platforms often do not know these, so we use safe defaults
    customer_name = (inbound.customer_name or "").strip() or "Customer"
    order_id = (inbound.order_id or "").strip() or "N/A"

    return process_ticket(db, customer_name, message, order_id)


@app.get("/tickets", dependencies=[Depends(require_api_key)])
def get_tickets(
    skip: int = Query(0, ge=0, description="How many tickets to skip"),
    limit: int = Query(100, ge=1, le=500, description="Max tickets to return"),
    db: Session = Depends(get_db),
):
    try:
        return (
            db.query(TicketModel)
            .order_by(TicketModel.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    except SQLAlchemyError as error:
        logger.exception("Could not read tickets")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve tickets from the database."
        ) from error


@app.get("/tickets/pending-review", dependencies=[Depends(require_api_key)])
def get_pending_review(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    try:
        return (
            db.query(TicketModel)
            .filter(TicketModel.review_status == "pending_review")
            .order_by(TicketModel.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    except SQLAlchemyError as error:
        logger.exception("Could not read pending tickets")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve tickets awaiting review."
        ) from error


@app.patch("/tickets/{ticket_id}/review", dependencies=[Depends(require_api_key)])
def review_ticket(
    ticket_id: int,
    review: ReviewRequest,
    db: Session = Depends(get_db),
):
    try:
        ticket = (
            db.query(TicketModel)
            .filter(TicketModel.id == ticket_id)
            .first()
        )

        if ticket is None:
            raise HTTPException(status_code=404, detail="Ticket not found.")

        if ticket.decision not in ("human_review", "escalate"):
            raise HTTPException(
                status_code=400,
                detail="This ticket does not require human review."
            )

        if ticket.review_status in ("approved", "rejected"):
            raise HTTPException(
                status_code=400,
                detail="This ticket has already been reviewed."
            )

        if review.action == "approve":
            response_text = (
                review.edited_response
                if review.edited_response is not None
                else ticket.customer_response
            )

            if not response_text or not response_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="A customer response is required for approval."
                )

            ticket.customer_response = response_text.strip()
            ticket.reviewer_response = response_text.strip()
            ticket.review_status = "approved"
            ticket.status = "approved"

        else:
            ticket.reviewer_response = review.edited_response
            ticket.review_status = "rejected"
            ticket.status = "rejected"

        db.commit()
        db.refresh(ticket)

        return {
            "ticket_id": ticket.id,
            "decision": ticket.decision,
            "review_status": ticket.review_status,
            "status": ticket.status,
            "customer_response": ticket.customer_response,
            "reviewer_response": ticket.reviewer_response
        }

    except SQLAlchemyError as error:
        db.rollback()
        logger.exception("Could not save review")
        raise HTTPException(
            status_code=500,
            detail="Could not save the review decision."
        ) from error
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from database import SessionLocal, init_db
from models import Ticket as TicketModel
from ticket_intelligence import analyze_ticket
from decision_engine import decide_action
from semantic_search import search_similar_policies
from response_generator import generate_response


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the real server starts
    init_db()
    yield


app = FastAPI(
    title="SupportFlow AI",
    description="Intelligent Customer Support and Order Resolution Decision Engine",
    version="1.0.0",
    lifespan=lifespan
)


class Ticket(BaseModel):
    customer_name: str
    message: str
    order_id: str


class ReviewRequest(BaseModel):
    action: Literal["approve", "reject"]
    edited_response: str | None = None


@app.get("/")
def home():
    return {"message": "SupportFlow AI is running!"}


@app.post("/tickets")
def create_ticket(ticket: Ticket):
    db = SessionLocal()

    try:
        analysis = analyze_ticket(ticket.message)

        intent = analysis["intent"]
        sentiment = analysis["sentiment"]
        priority = analysis["priority"]

        decision = decide_action(
            intent,
            sentiment,
            priority
        )

        policy_results = search_similar_policies(
            ticket.message,
            limit=3
        )

        matched_policies = list(
            dict.fromkeys(
                result["policy"] for result in policy_results
            )
        )

        customer_response = generate_response(
            ticket.message,
            intent,
            decision,
            policy_results
        )

        needs_review = decision in ("human_review", "escalate")

        new_ticket = TicketModel(
            customer_name=ticket.customer_name,
            message=ticket.message,
            order_id=ticket.order_id,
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
            "matched_policies": matched_policies,
            "customer_response": new_ticket.customer_response,
            "review_status": new_ticket.review_status
        }

    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="A database error occurred while processing the ticket."
        ) from error

    finally:
        db.close()


@app.get("/tickets")
def get_tickets():
    db = SessionLocal()

    try:
        return (
            db.query(TicketModel)
            .order_by(TicketModel.id.desc())
            .all()
        )

    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve tickets from the database."
        ) from error

    finally:
        db.close()


@app.get("/tickets/pending-review")
def get_pending_review():
    db = SessionLocal()

    try:
        return (
            db.query(TicketModel)
            .filter(TicketModel.review_status == "pending_review")
            .order_by(TicketModel.id.desc())
            .all()
        )

    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve tickets awaiting review."
        ) from error

    finally:
        db.close()


@app.patch("/tickets/{ticket_id}/review")
def review_ticket(ticket_id: int, review: ReviewRequest):
    db = SessionLocal()

    try:
        ticket = (
            db.query(TicketModel)
            .filter(TicketModel.id == ticket_id)
            .first()
        )

        if ticket is None:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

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
        raise HTTPException(
            status_code=500,
            detail="Could not save the review decision."
        ) from error

    finally:
        db.close()
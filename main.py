from fastapi import FastAPI
from pydantic import BaseModel
from database import SessionLocal
from models import Ticket as TicketModel

app = FastAPI()


class Ticket(BaseModel):
    customer_name: str
    message: str
    order_id: str


@app.get("/")
def home():
    return {"message": "SupportFlow AI is running!"}


@app.post("/tickets")
def create_ticket(ticket: Ticket):
    db = SessionLocal()

    new_ticket = TicketModel(
        customer_name=ticket.customer_name,
        message=ticket.message,
        order_id=ticket.order_id,
        status="new",
        priority="medium"
    )

    db.add(new_ticket)
    db.commit()
    db.refresh(new_ticket)
    db.close()

    return {
        "ticket_id": new_ticket.id,
        "customer_name": new_ticket.customer_name,
        "customer_message": new_ticket.message,
        "order_id": new_ticket.order_id,
        "status": new_ticket.status,
        "priority": new_ticket.priority
    }

@app.get("/tickets")
def get_tickets():
    db = SessionLocal()

    tickets = db.query(TicketModel).all()

    db.close()

    return tickets
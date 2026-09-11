from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()


class Ticket(BaseModel):
    customer_name: str
    message: str


@app.get("/")
def home():
    return {"message": "SupportFlow AI is running!"}


@app.post("/tickets")
def create_ticket(ticket: Ticket):
    return {
        "ticket_id": 1,
        "customer_name": ticket.customer_name,
        "customer_message": ticket.message,
        "status": "new",
        "priority": "medium"
    }
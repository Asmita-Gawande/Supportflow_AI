from sqlalchemy import Column, Integer, String, Text
from base import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    customer_name = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    order_id = Column(String(50), nullable=True)

    status = Column(String(50), default="new")
    priority = Column(String(50), default="medium")
    decision = Column(String(50), nullable=True)
    intent = Column(String(50), nullable=True)
    sentiment = Column(String(50), nullable=True)

    customer_response = Column(Text, nullable=True)

    # Human-review tracking
    review_status = Column(
        String(50),
        nullable=False,
        default="not_required"
    )
    reviewer_response = Column(Text, nullable=True)
from typing import Literal, Optional
from pydantic import BaseModel, Field

class CustomerRequest(BaseModel):
    order_id: Optional[str] = Field(
        default=None,
        description="Order ID if mentioned in the message (e.g., ORD-4821), otherwise null."
    )
    intent: Literal["refund", "delivery_delay", "damaged_item", "policy_question", "other"] = Field(
        description="Main reason why the customer is writing."
    )
    urgency: Literal["low", "medium", "high"] = Field(
        description="Urgency level of request"
    )
    summary: str = Field(
        description="Short one-sentence summary of the customer's issue in English."
    )
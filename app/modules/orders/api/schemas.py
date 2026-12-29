from decimal import Decimal

from pydantic import BaseModel, Field


class CreateOrderRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)

from typing import List

from pydantic import BaseModel
from enum import Enum

class BuyType(str, Enum):
    BUY="BUY"
    SELL="SELL"

class OptionType(str, Enum):
    CE = "CE"
    PE = "PE"

class TradeSymbol(str,Enum):
    NIFTY = "NIFTY"
    SENSEX = "SENSEX"
    BANKNIFTY = "BANKNIFTY"

class Order(BaseModel):
    strikePrice: int
    quantity: int
    limitPrice: int
    buy: BuyType
    optionType: OptionType
    tradeSymbol: TradeSymbol

class PlaceOrderPayload(BaseModel):
    order: List[Order]
    account_id: str
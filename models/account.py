# Pydantic models for user/account data
from typing import List, Dict
from pydantic import BaseModel, field_validator

class AccountDetails(BaseModel):
    userId: str
    isActive: bool
    multiplier: float
    broker: str

class ConfigPayload(BaseModel):
    # dynamic keys like XTS, ZERODHA, etc.
    RootModel: Dict[str, List[AccountDetails]]

class InitialiseAccountPayload(BaseModel):
    config: List[AccountDetails]

class DeleteAccountPayload(BaseModel):
    account_id: str

class NewAccountPayload(BaseModel):
    broker: str
    provider: str
    userId: str
    isActive: bool
    multiplier: float
    model_config = {"extra": "allow"}  # ✅ allow dynamic fields at root level

    @field_validator("*", mode="before")
    def validate_dynamic_fields(cls, value, info):
        """Ensure that all dynamic fields have string values."""
        if info.field_name in {"broker", "provider", "userId", "isActive", "multiplier"}:
            return value

        # check dynamic fields
        if not isinstance(value, str):
            raise TypeError(f"Dynamic field '{info.field_name}' must be a string")
        return value
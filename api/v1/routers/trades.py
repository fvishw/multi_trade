# FastAPI router for /trades endpoints
from fastapi import APIRouter, HTTPException
from brokers.broker_manager import get_broker_adapter, place_order_by_account_id
from db.redis import RedisService
from models.order import PlaceOrderPayload

redis_service = RedisService()

router = APIRouter(
    prefix="/trades",
    tags=["Trading"]
)

# need to change its definition
@router.get("/search-instrument")
async def search_instrument_from_cache(user_id: str, symbol: str):
    """
    Performs a high-speed instrument search using the pre-populated Redis cache.

    This endpoint is called by the frontend when a user types a symbol
    to get the exact instrument details before placing a trade.
    """
    adapter = get_broker_adapter(user_id)
    if not adapter:
        raise HTTPException(status_code=404, detail=f"No active adapter found for user_id: {user_id}")

    broker_name = adapter.account['broker']

    instrument = await redis_service.get_instrument_by_symbol(
        broker=broker_name,
        symbol=symbol
    )

    if not instrument:
        raise HTTPException(
            status_code=404,
            detail=f"Instrument '{symbol}' not found in cache for broker {broker_name}."
        )

    return instrument

@router.post("/place-order")
async def place_order(payload: PlaceOrderPayload):
    """
    Places an order for the specified user.
    """
    # 0. parsed payload
    # 1. Validate the order with account_id
    # 2. get list of active account
    # 3. place order to respective account with Order Payload
    parsed_payload = payload.model_dump(mode="json")
    account_id = parsed_payload['account_id']
    order_payload = parsed_payload['order']


    await place_order_by_account_id(account_id,order_payload)
    


    return {"status": "accepted", "message": 'order placed Successfully'}


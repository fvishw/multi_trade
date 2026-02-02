from typing import List

from fastapi import APIRouter, HTTPException

from brokers.broker_manager import initialize_all_active_brokers, login_all_accounts, load_all_instruments_task
from db.mongodb.account_service import account_service
from models.account import InitialiseAccountPayload, DeleteAccountPayload, NewAccountPayload
from db.redis import RedisService
import traceback

router = APIRouter(
    prefix="/accounts",
    tags=["accounts"]
)

redis_service = RedisService()


@router.patch("/")
async def initialise_account(account_payload: InitialiseAccountPayload):
    """
    Update only existing accounts (no new entries are added).
    """
    try:
        parsed_payload = account_payload.model_dump(mode="json")
        incoming_broker_configs = parsed_payload.get("config", {})

        # Fetch existing Redis data
        existing_broker_configs = await account_service.get_all_accounts()

        if not isinstance(existing_broker_configs, List):
            raise ValueError("Mongodb data is not in expected list format")

        # print("Incoming payload:", incoming_broker_configs)
        # print("Existing Redis data:", existing_broker_configs)



        for incoming_account in incoming_broker_configs:
            for account in existing_broker_configs:
                if incoming_account['userId'].upper() ==account['userId'] :
                    # ✅ Update only existing fields
                    account['isActive'] = incoming_account['isActive']
                    account['multiplier'] = incoming_account['multiplier']

                # await redis_service.set_all_accounts(existing_broker_configs)

        await account_service.bulk_update_users(existing_broker_configs)

        print("✅ Updated broker configurations",existing_broker_configs )

        # now initialize account from this end point now on not on startup

        print("Application startup...")
        await initialize_all_active_brokers()
        await login_all_accounts()
        await load_all_instruments_task()

        return {"message": "Account configurations updated and initialized successfully"}

    except Exception as e:
        print("❌ Error in initialise_account:", str(e))
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to update accounts: {str(e)}")


@router.post("/")
async def add_account(payload: NewAccountPayload):
    """
    Add a new account to an existing broker.
    """
    try:
        parsed_payload = payload.model_dump(mode="json")
        broker = parsed_payload.get("broker")

        if not broker:
            raise HTTPException(401, detail="Broker name not found")

        account = await account_service.add_account(parsed_payload)

        if not account:
            raise HTTPException(401, detail="Account creation failed")

        return {"message": f"Account for '{broker}' added successfully"}

    except Exception as e:
        print("❌ Error in add_account:", str(e))
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to add account: {str(e)}")


@router.delete("/")
async def delete_account(payload: DeleteAccountPayload):
    """
    Delete an account from all brokers by userId.
    """
    try:
        account_id = payload.account_id

        is_deleted = await account_service.delete_account(account_id)

        return {"message": f"userId '{account_id}' has been deleted successfully"}

    except Exception as e:
        print("❌ Error in delete_account:", str(e))
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to delete account: {str(e)}")


@router.get("/")
async def get_accounts():
    """
    Fetch all broker accounts (only userIds for each broker).
    """
    try:
        accounts = await account_service.get_all_accounts()
        if not accounts:
            return {"message": "No accounts found", "data": {}}

        account_ids = [account['userId'] for account in accounts]

        return {"data": account_ids}

    except Exception as e:
        print("❌ Error in get_accounts:", str(e))
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to fetch accounts: {str(e)}")

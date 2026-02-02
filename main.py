from fastapi import FastAPI

from api.v1.routers import accounts
from brokers.broker_manager import initialize_all_active_brokers, login_all_accounts, get_all_cached_adapters, load_all_instruments_task

# Create the FastAPI app instance
app = FastAPI(title="Unified Trading Platform")

# @app.on_event("startup")
# async def startup_event():
#     """
#     This function is executed when the application starts.
#     It's the perfect place to initialize our broker connections.
#     """
#


# all routes mounts here
import api.v1.routers.trades as trades

# --- Your API Routers Would Be Included Here ---
from api.v1.routers import trades, accounts
app.include_router(trades.router, prefix="/api/v1")
app.include_router(accounts.router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {"message": "Welcome to the Unified Trading Platform API"}

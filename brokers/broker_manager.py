from typing import List

from models.order import Order
from utils.logger import get_logger
from db.redis import RedisService
from .xts_adapter import XTSAdapter
from .zerodha_adapter import ZerodhaKiteAdapter
from utils.account import get_active_accounts

log = get_logger(__name__)

redis_service = RedisService()

# This dictionary maps the 'broker' string from the JSON to the actual Adapter class
# Using .upper() on keys ensures case-insensitivity (e.g., "zerodha" vs "ZERODHA")
BROKER_ADAPTER_MAP = {
    "XTS": XTSAdapter,
    "ZERODHA": ZerodhaKiteAdapter,
}

# Cache to hold initialized adapter instances for reuse
# Key: userId, Value: Adapter instance
_adapter_cache = {}


# --- Factory and Cache Functions ---

def get_broker_adapter(account_details: dict):
    """
    Factory to get an initialized broker adapter instance from account data.
    """
    broker_name = account_details.get('broker')
    if not broker_name:
        raise ValueError("Account details must contain a 'broker' field.")

    adapter_class = BROKER_ADAPTER_MAP.get(broker_name.upper())

    if not adapter_class:
        log.error(f"No adapter implemented for broker: {broker_name}")
        raise NotImplementedError(f"No adapter implemented for broker: {broker_name}")

    # Create a new instance, which initializes the broker's client SDK
    return adapter_class(account_details)


async def initialize_all_active_brokers():
    """
    Loads all active accounts, initializes their broker adapters, and populates the cache.
    This should be called on application startup.
    """
    log.info("--- Initializing All Active Broker Adapters ---")
    active_accounts = await get_active_accounts()
    print(f"Active accounts: {active_accounts}")
    if not active_accounts:
        log.warning("No active accounts found to initialize.")
        return

    for account in active_accounts:
        user_id = account.get('userId')
        if not user_id:
            log.warning(f"Skipping account with no userId: {account}")
            continue

        if user_id in _adapter_cache:
            log.debug(f"Adapter for user {user_id} already in cache. Skipping initialization.")
            continue
        try:
            log.info(f"Initializing adapter for: {user_id} (Broker: {account.get('broker')})")
            adapter_instance = get_broker_adapter(account)

            _adapter_cache[user_id] = adapter_instance
            print("broker_adapter",_adapter_cache)
            log.debug(f"Successfully initialized and cached adapter for {user_id}")
        except Exception as e:
            log.error(f"Failed to initialize adapter for {user_id}", exc_info=True)

    log.info("--- Broker Initialization Process Finished ---")


def get_cached_adapter(user_id: str):
    """
    Retrieves a pre-initialized adapter instance from the cache.
    """
    adapter = _adapter_cache.get(user_id)
    if not adapter:
        log.error(f"Attempted to access non-existent or inactive adapter for user: {user_id}")
        raise ConnectionError(f"No active or initialized adapter found for user: {user_id}")
    return adapter


def get_all_cached_adapters() -> list:
    """Returns a list of all active, cached adapter instances."""
    return list(_adapter_cache.values())

async def login_all_accounts():
    """
    Asynchronously connects all initialized clients.
    This process is fault-tolerant; a failure in one account will not stop others.
    """
    log.info("--- Starting Login Process for All Cached Adapters ---")
    clients = get_all_cached_adapters()
    if not clients:
        log.warning("No cached adapters found to log in.")
        return

    # Create a list of connection tasks to run them concurrently

    for client in clients:
        broker_id = f"{client.account.get('broker', 'UnknownBroker')}_{client.account.get('userId', 'UnknownUser')}"
        if await is_client_initialized(client):
            continue
        await connect_client(client, broker_id)


    log.info("--- Login Process for All Adapters Finished ---")

async def connect_client(client_instance, broker_id: str):
    """
    A helper function to connect a single client and handle errors.
    """
    try:
        log.info(f"Attempting to connect: {broker_id}")
        await client_instance.connect()

        if client_instance.is_connected:
            log.info(f"✅ Connection SUCCESSFUL for {broker_id}")
        else:
            log.warning(f"Connection attempt finished for {broker_id}, but client is not in a connected state.")
    except Exception as e:
        # Using exc_info=True will log the full stack trace for detailed debugging
        log.error(f"❌ Connection FAILED for {broker_id}. Reason: {e}", exc_info=True)

async def is_client_initialized(client):
    if not client:
        raise ConnectionError(f"No client found for {client.account.get('broker', 'UnknownBroker')}")
    provider = client.account['provider']
    broker =  client.account['broker']
    user_id = client.account['userId']
    session_token = await redis_service.get_session_token(provider, broker, user_id)
    if not session_token:
        log.info(f"No session token found in Redis for {broker}/{user_id}")
        return False
    try:
        client.set_initialized_client_token(session_token)
        log.info(f"client {client.account.get('broker', 'UnknownBroker')} is initialised from Redis token")
        return True
    except Exception as e:
        log.error(f"Failed to set initialised client token for {broker}/{user_id}: {e}", exc_info=True)
        return False

async def load_all_instruments_task():
    """
    A task that iterates through all active brokers, fetches their
    full instrument lists, and populates the Redis cache.
    """
    print("🚀 --- Kicking off background task: Load All Instruments --- 🚀")

    # --- 2. Correct function call ---
    adapters = get_all_cached_adapters()
    print("adapters:", adapters)

    # --- 3. loop for a list of adapters ---
    for adapter in adapters:
        broker_name = adapter.account['broker']
        print(adapter.is_connected)
        try:
            print(f"-> Now loading instruments for broker: {broker_name}")
            instrument_list = await adapter.build_active_options_cache(
                num_strikes_each_side= 6
            )

            if not instrument_list:
                print(f"⚠️ No instruments found for {broker_name}, skipping cache population.")
                continue

        except Exception as e:
            print(f"🚨 FAILED to load instruments for {broker_name}: {e}")

    print("✅ --- Background task: Load All Instruments Finished --- ✅")

async def place_order_by_account_id(account_id:str,order_payload:List[Order]):
    account_instance = get_cached_adapter(account_id)
    if not account_instance:
        log.error(f"Attempted to access non-existent or inactive adapter for account: {account_id}")
        raise ConnectionError(f"No active or initialized adapter found for account: {account_id}")
    order_response = await account_instance.place_order(order_payload)
    return order_response
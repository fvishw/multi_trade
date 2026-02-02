import asyncio
import logging
import orjson  # Assuming you have these imports
from .task_load_all_ticks import process_and_store_tick
from kiteconnect import KiteTicker

from db.redis import  RedisService

from utils.account import get_active_accounts

# --- Configure logging, redis_service, api_key, access_token etc. ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

redis_service = RedisService()

async def main():
    active_accounts =await get_active_accounts()
    zerodha_accounts = [account for account in active_accounts if account['broker'] == 'ZERODHA']
    active_account = zerodha_accounts[0]
    api_key = active_account['apiKey']
    access_token = await redis_service.get_session_token(active_account['provider'], "ZERODHA",
                                                         active_account['userId'])

    instrument_token_mapping = await redis_service.get_subscribe_instrument_list()
    instrument_tokens = [int(key) for key in instrument_token_mapping.keys()]
    print("instrument tokens:", instrument_tokens)
    logging.basicConfig(level=logging.INFO)
    # --- Initialize Kite Ticker ---
    kws = KiteTicker(api_key, access_token)

    # --- Your existing callbacks ---
    def on_ticks(ws, ticks):
        logging.info(f"Received {len(ticks)} ticks.")
        for tick in ticks:
            # Using orjson for high-performance JSON operations
            parsed_tick = orjson.dumps(tick).decode()
            print(parsed_tick)
            process_and_store_tick.delay(parsed_tick)

    def on_connect(ws, response):
        logging.info("WebSocket connected. Subscribing to instruments...")
        ws.subscribe(instrument_tokens)
        # ws.set_mode(ws.MODE_FULL, instrument_tokens)

    def on_close(ws, code, reason):
        """On connection close, stop the event loop."""
        logging.warning(f"Connection closed: {code} - {reason}")
        ws.stop()

    def on_order_update(ws,data):
        """on order update, update the broker."""
        logging.info(f"Received {data} ticks.")

    def on_error(ws, code, reason):
        logging.error(f"Connection error: {code} - {reason}")

    # Assign the callbacks.
    kws.on_ticks = on_ticks
    kws.on_connect = on_connect
    kws.on_close = on_close
    kws.on_error = on_error
    kws.on_order_update= on_order_update

    # --- Start the WebSocket connection ---
    # This is a blocking call that runs an infinite loop.
    print("Starting WebSocket manager...")
    await asyncio.to_thread(kws.connect)


if __name__ == "__main__":
    asyncio.run(main())
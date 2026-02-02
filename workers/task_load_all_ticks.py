# task_load_all_ticks.py
import logging
from typing import Dict, Optional
import asyncio

import orjson
from celery.signals import worker_process_init

from .celery_app import celery_app
from db.redis import RedisService  # Import the class
from core.config import settings  # Your Redis connection URL

# This variable will hold our in-memory cache.
_instrument_map_cache: Optional[Dict] = None
REDIS_URL = settings.REDIS_URL

async def load_instrument_map():
    """
    Loads the instrument map from Redis and caches it in memory.
    """
    global _instrument_map_cache
    if _instrument_map_cache is None:
        print("Instrument map cache is empty. Loading from Redis...")

        # Create a fresh Redis service for this operation
        redis_service = RedisService(redis_url=REDIS_URL)

        try:
            instruments = await redis_service.get_subscribe_instrument_list()
            print(instruments)
            _instrument_map_cache = instruments
            print("Instrument map successfully loaded and cached.")
        finally:
            await redis_service.close()

    return _instrument_map_cache


def get_instrument_map() -> Dict:
    """
    Returns the cached instrument map.
    """
    if _instrument_map_cache is None:
        raise RuntimeError(
            "Instrument map cache has not been initialized.")
    return _instrument_map_cache


async def store_tick_data(tick: str):
    """
    Processes a single tick and stores relevant data in Redis.
    """
    parsed_tick = orjson.loads(tick)
    token = str(parsed_tick.get('instrument_token'))
    ltp = parsed_tick.get('last_price')

    if not token:
        return

    instrument_map = get_instrument_map()

    if instrument_map:
        key = instrument_map[token]
        redis_key = f"LTP:{key}"

        # Create a fresh Redis service for this operation
        redis_service = RedisService(redis_url=REDIS_URL)

        try:
            await redis_service.set_ticks_ltp(redis_key, ltp)
            logging.info(f"Stored data: Key='{redis_key}', Value='{ltp}'")
        finally:
            await redis_service.close()
    else:
        logging.warning(f"Warning: Received tick for unknown instrument_token: {token}")

    logging.info(f"Stored raw tick for {token} in Redis.")


@worker_process_init.connect
def on_worker_startup(**kwargs):
    """
    Initializes the instrument map cache when a Celery worker process starts.
    """
    print("Celery worker process starting up. Initializing instrument map...")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(load_instrument_map())
    finally:
        loop.close()


@celery_app.task
def process_and_store_tick(tick: str):
    """Celery task to process a single tick."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        loop.run_until_complete(store_tick_data(tick))
    finally:
        loop.close()
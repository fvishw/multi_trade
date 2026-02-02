# utils/redis.py
import asyncio
import json
import orjson
from typing import Dict, Any, Optional
import redis.asyncio as redis

class RedisService:
    """
    A high-level utility class for interacting with Redis.
    It encapsulates common operations like JSON serialization and
    provides business-logic-specific methods for instruments and sessions.
    """

    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.redis_url = redis_url
        self._pool = None
        self._pool_loop = None  # Track which event loop owns the pool

    async def _get_client(self) -> redis.Redis:
        """Helper to get a client from the pool, creating pool if needed."""
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        # Create a new pool if we don't have one or if we're in a different event loop
        if self._pool is None or self._pool_loop != current_loop:
            if self._pool is not None:
                await self._pool.disconnect()

            self._pool = redis.ConnectionPool.from_url(
                self.redis_url,
                decode_responses=True,
                max_connections=10
            )
            self._pool_loop = current_loop

        return redis.Redis(connection_pool=self._pool)

    async def close(self):
        """Close the connection pool."""
        if self._pool is not None:
            await self._pool.disconnect()
            self._pool = None
            self._pool_loop = None

    # --- Session/Token Management ---
    async def set_session_token(self, provider: str, broker: str, user_id: str, token: str, ttl_seconds: int = 86400):
        """
        Stores a session token for a specific user and broker.
        """
        key = f"{provider}:{broker}:{user_id}"
        client = await self._get_client()
        await client.set(key, token, ex=ttl_seconds)
        print(f"Stored session token for {broker}/{user_id}.")

    async def get_session_token(self, provider: str, broker: str, user_id: str) -> Optional[str]:
        """
        Retrieves a session token for a specific user and broker.
        """
        key = f"{provider}:{broker}:{user_id}"
        client = await self._get_client()
        print("redis_client" ,client)
        session_token =  await client.get(key)
        if not session_token :
            return None
        return session_token

    async def store_instruments(self, broker: str, provider: str, instruments: Dict[str, Any]):
        """
        Stores the entire instrument list for a broker in a Redis Hash.
        """
        client = await self._get_client()
        db_name = broker
        redis_key = f"INSTRUMENTS:{provider}:{broker}"
        if not instruments:
            print(f"⚠️ No valid instruments to store for {broker}.")
            return

        async with client.pipeline() as pipe:
            await pipe.delete(redis_key)
            await pipe.hset(redis_key, mapping=instruments)
            await pipe.execute()

        print(f"✅ Stored {len(instruments)} instruments for {broker} in Redis key '{db_name}'.")

    async def set_instruments_list(self, instruments: Dict[str, Any]):
        """
        Stores the entire instrument list for a broker in Redis.
        """
        client = await self._get_client()

        if not instruments:
            print(f"⚠️ No valid instruments for websocket")
            return

        await client.hset(name="INSTRUMENT_SUBSCRIBE_LIST", mapping=instruments)

    async def get_instruments_list(self):
        """
        Retrieves the instrument list.
        """
        client = await self._get_client()

        instruments = await client.get(name="INSTRUMENTS")
        if not instruments:
            return []
        return json.loads(instruments)

    async def get_initial_instrument_data(self, broker: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves the JSON string from Redis and deserializes it back into a dictionary.
        """
        client = await self._get_client()
        json_data = await client.hget(broker, "instruments")

        if json_data:
            return orjson.loads(json_data)

        return None

    async def get_subscribe_instrument_list(self):
        """Retrieve instrument list to subscribe for Zerodha Ticker"""
        client = await self._get_client()

        instrument_tokens = await client.hgetall(name="INSTRUMENT_SUBSCRIBE_LIST")

        if not instrument_tokens:
            return []
        return instrument_tokens

    async def set_ticks_ltp(self, key: str, value: str):
        """Store live instrument data"""
        client = await self._get_client()
        instrument_tokens = await client.set(key, value)

        if not instrument_tokens:
            return []
        return instrument_tokens

    async def get_all_accounts(self):
        """Retrieve all account details from Redis."""
        client = await self._get_client()
        accounts = await client.get("ACCOUNTS")
        if not accounts:
            return {}
        return json.loads(accounts)

    async def set_all_accounts(self, accounts: Dict[str, Any]):
        """Store account details"""
        client = await self._get_client()
        await client.set("ACCOUNTS", json.dumps(accounts))
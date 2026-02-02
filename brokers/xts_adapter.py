from abc import ABC

from celery.bin.amqp import exchange_delete
from xts_api_client.xts_connect_async import XTSConnect
from .base import AbstractBroker
from db.redis import RedisService
from utils.logger import get_logger

# Get a logger instance for this module
log = get_logger(__name__)
redis_service = RedisService()

class XTSAdapter(AbstractBroker, ABC):
    def __init__(self, account_details: dict):
        super().__init__(account_details)
        self.client = XTSConnect(
            apiKey=self.account['apiKey'],
            secretKey=self.account['apiSecret'],
            source="WEBAPI",
            root=self.account['base_url']
        )
        self.is_connected = False
        log.info(f"Initialized XTSAdapter for user: {self.account['userId']}")

    async def connect(self):
        """
        Logs into the XTS platform and stores the session token in Redis.
        """
        user_id = self.account['userId']
        try:
            log.info(f"Attempting XTS interactive login for user: {user_id}...")
            print(self.client)
            response = await self.client.interactive_login()
            log.debug(f"XTS login response for {user_id}: {response}")

            if response and response.get('type') == 'success':
                log.info(f"Async login successful for user: {user_id}")
                self.is_connected = True
                session_token = response.get('result', {}).get('token')

                if session_token:
                    await redis_service.set_session_token(
                        broker=self.account['broker'],
                        provider=self.account['provider'],
                        user_id=user_id,
                        token=session_token
                    )
                    log.info(f"Session token for {user_id} stored in Redis.")
                else:
                    log.warning(f"No session token found in login response for {user_id}.")

            else:
                log.error(f"Login FAILED for user: {user_id}. Response: {response}")
                raise ConnectionError(f"Failed to log in to XTS for user {user_id}")

        except Exception as e:
            log.error(f"An exception occurred during XTS async login for {user_id}", exc_info=True)
            raise

    async def build_active_options_cache(self, num_strikes_each_side:int) -> list[dict]:
        """
        Fetches the full instrument master list using a native async call.
        """
        exchange_segment = "NSEFO"
        log.info(f"Fetching full instrument master for segment {exchange_segment} from XTS...")
        segment_map = {"NSECM": 1, "NSEFO": 2, "NSECD": 3, "MCXFO": 51}
        segment_id = segment_map.get(exchange_segment, 2) # Default to NSEFO

        try:
            response = await self.client.get_master(exchangeSegmentList=[segment_id])

            if not response or response.get('type') != 'success':
                log.error(f"Failed to fetch master contract from XTS. Response: {response}")
                return []

            # The response['result'] is a pipe-separated string that needs parsing.
            # This logic will depend on the exact format provided by the broker.
            # instrument_data_str = response.get('result', "")
            # parsed_instruments = self._parse_instrument_data(instrument_data_str)
            log.info(f"Successfully fetched instrument master for {exchange_segment}. Data requires parsing.")
            return []  # Placeholder for your parsing logic

        except Exception as e:
            log.error(f"An exception occurred while fetching XTS master contract: {e}", exc_info=True)
            return []

    # ... other abstract methods that need to be implemented ...

    async def get_holdings(self) -> list:
        log.warning("get_holdings is not yet implemented for XTSAdapter.")
        # Example implementation:
        # response = await self.client.get_holdings()
        # return response.get('result', [])
        return []

    async def place_order(self, order_details: dict) -> dict:
        log.warning("place_order is not yet implemented for XTSAdapter.")
        # Example implementation:
        # response = await self.client.place_order(**order_details)
        # return response
        return {}

    async def get_positions(self) -> list:
        log.warning("get_positions is not yet implemented for XTSAdapter.")
        # Example implementation:
        # response = await self.client.get_position()
        # return response.get('result', {}).get('positionList', [])
        return []

    async def _translate_order_payload(self, payload: dict) -> dict:
        pass

    async def _enrich_order_payload(self, payload: dict) -> dict:
        pass
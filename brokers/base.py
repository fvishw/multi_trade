# Defines the AbstractBroker base class (the contract)
from abc import ABC, abstractmethod
from db.redis import RedisService
from models.order import Order

redis_service = RedisService()

# from models.order import Order # Your Pydantic order model

class AbstractBroker(ABC):
    """
    An abstract base class that defines the standard interface
    for all broker integrations.
    """
    def __init__(self, account_details):
        self.account = account_details
        # Initialize the broker-specific client here (in child class)
        # e.g., self.client = XTSClient(...)

    @abstractmethod
    async def place_order(self,oder_details:Order) -> dict:
        """Places an order."""
        pass

    @abstractmethod
    async def get_positions(self) -> list:
        """Retrieves current positions."""
        pass

    @abstractmethod
    async def get_holdings(self) -> list:
        """Retrieves holdings."""
        pass
    
    # You could also add methods for websockets
    # @abstractmethod
    # def connect_websocket(self, on_tick_callback):
    #     """Connects to the market data websocket."""
    #     pass

    @abstractmethod
    async def build_active_options_cache(
            self,
            num_strikes_each_side: int,  # e.g., 6
    ):
        pass

    @abstractmethod
    async def _translate_order_payload(self, payload: dict) -> dict:
        pass

    @abstractmethod
    async def _enrich_order_payload(self, payload: dict) -> dict:
        pass


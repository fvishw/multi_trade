from motor.motor_asyncio import AsyncIOMotorClient
from core.config import settings


class MongoDBService:
    _client = None

    def __init__(self):
        if not MongoDBService._client:
            MongoDBService._client = AsyncIOMotorClient(settings.MONGODB_URI)
        self.client = MongoDBService._client
        self.db = self.client[settings.MONGO_DATABASE]

    def get_collection(self, name: str):
        """Return a MongoDB collection."""
        return self.db[name]


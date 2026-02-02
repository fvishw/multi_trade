from db.mongodb.mongodb import MongoDBService
from pymongo import UpdateOne

class MongoDBAccountService(MongoDBService):
    def __init__(self):
        super().__init__()
        self.collection = self.get_collection("accounts")
        print('mongodb account service initialized')

    async def get_all_accounts(self):
        """Retrieve all accounts as a list of dicts."""
        accounts_cursor = self.collection.find({})
        accounts = await accounts_cursor.to_list(length=None)
        return accounts

    async def bulk_update_users(self, updates: list[dict]):
        """Update multiple users in a single bulk operation based on userId."""
        bulk_ops = []

        for update in updates:
            user_id = update.get("userId")
            if not user_id:
                continue  # skip if no identifier

            # remove userId from data being updated
            update_data = {k: v for k, v in update.items() if k != "userId"}

            if not update_data:
                continue

            bulk_ops.append(
                UpdateOne(
                    {"userId": user_id},  # filter condition
                    {"$set": update_data},  # update fields
                    upsert=False  # don't insert if not found
                )
            )

        if not bulk_ops:
            return {"matched": 0, "modified": 0}

        result = await self.collection.bulk_write(bulk_ops)
        return {
            "matched": result.matched_count,
            "modified": result.modified_count
        }

    async def get_account(self, account_id: str):
        """Fetch a single account by userId."""
        account = await self.collection.find_one({"userId": account_id})
        return account

    async def add_account(self, account_data: dict):
        """Insert one account."""
        result = await self.collection.insert_one(account_data)
        return str(result.inserted_id)

    async def delete_account(self, account_id: str):
        """Delete one account by userId."""
        result = await self.collection.delete_one({"userId": account_id})
        return str(result.deleted_count)

account_service = MongoDBAccountService()
from typing import List

from db.mongodb.account_service import account_service


async def load_accounts_by_broker() -> List:
    """Loads all accounts from mongodb"""
    accounts = await account_service.get_all_accounts()
    if not accounts:
        return []
    return accounts


async def get_active_accounts() -> list[dict]:
    """
    Loads all accounts from the mongodb and returns a
    flat list containing only the accounts marked as 'isActive: true'.

    Crucially, it injects the 'broker' name (the key from the JSON) into each
    account dictionary so that downstream components know which adapter to use.
    """
    all_accounts = await load_accounts_by_broker()

    active_accounts = []
    # need to change

    for account in all_accounts:
        if account.get("isActive", False):
            active_accounts.append(account)

    print(f"Found {len(active_accounts)} active accounts to load across all brokers.")
    return active_accounts

# def get_account_details(user_id: str) -> dict | None:
#     """Finds a specific account by its userId across all brokers."""
#     all_accounts_by_broker = load_accounts_by_broker()
#     for broker, accounts_list in all_accounts_by_broker.items():
#         for account in accounts_list:
#             if account.get("userId") == user_id:
#                 account['broker'] = broker
#                 return account
#     return None
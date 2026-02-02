# Zerodha-specific implementation
from datetime import date
from typing import List, Dict

from models.order import Order
from utils.broker import broker_utils
from .base import AbstractBroker
from db.redis import RedisService
from urllib.parse import urlparse
from utils.logger import get_logger
from utils.broker_order_mapper import BROKER_MAPPERS

import asyncio
import urllib.parse
import pyotp
from kiteconnect import KiteConnect
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as ec

import pandas as pd
log = get_logger(__name__)

redis_service = RedisService()

class ZerodhaKiteAdapter(AbstractBroker):

    def __init__(self, account_details: dict):
        super().__init__(account_details)
        self.client = KiteConnect(api_key=self.account['apiKey'],debug=True)
        self.is_connected = False
        print(f"✅ Initialized ZerodhaKiteAdapter for user: {self.account['userId']}")

    async def get_positions(self  ) -> list:
        """Retrieves current day and net positions."""
        if not self.is_connected:
            raise ConnectionError("Zerodha client is not connected. Cannot get positions.")

        try:
            positions_data = await asyncio.to_thread(self.client.positions)
            # The 'net' key contains the list of net positions
            return positions_data.get('net', [])
        except Exception as e:
            print(f"🚨 Failed to retrieve positions from Zerodha: {e}")
            return []

    async def get_holdings(self) -> list:
        """Retrieves long-term holdings from demat."""
        if not self.is_connected:
            raise ConnectionError("Zerodha client is not connected. Cannot get holdings.")

        try:
            holdings_data = await asyncio.to_thread(self.client.holdings)
            return holdings_data
        except Exception as e:
            print(f"🚨 Failed to retrieve holdings from Zerodha: {e}")
            return []

    @staticmethod
    def _get_next_weekly_expiry(instruments_df: pd.DataFrame, indices: List[str]) -> Dict[str, date]:
        """
        Dynamically finds the nearest available weekly expiry from the instruments list for multiple indices.

        Args:
            instruments_df: DataFrame containing all NFO instruments
            indices: List of index names (e.g., ['NIFTY', 'SENSEX', 'BANKNIFTY'])

        Returns:
            Dictionary mapping index name to its nearest expiry date
            Example: {'NIFTY': date(2025, 10, 31), 'BANKNIFTY': date(2025, 10, 30), ...}
        """
        expiry_map = {}
        today = date.today()

        # Filter for all requested indices at once and CREATE A COPY
        filtered = instruments_df[
            (instruments_df['name'].isin(indices)) &
            (instruments_df['instrument_type'].isin(['CE', 'PE']))
            ].copy()

        if filtered.empty:
            log.warning(f"No expiry data found for any of the indices: {indices}")
            return expiry_map

        # Convert expiry to datetime.date
        filtered['expiry'] = pd.to_datetime(filtered['expiry']).dt.date

        # Process each index
        for index in indices:
            index_data = filtered[filtered['name'] == index]

            if index_data.empty:
                log.warning(f"No expiry data found for {index}")
                continue

            # Get upcoming expiries for this index
            upcoming = index_data[index_data['expiry'] >= today]['expiry'].unique()

            if len(upcoming) == 0:
                log.warning(f"No upcoming expiries for {index}")
                continue

            # Sort and pick the earliest
            nearest_expiry = sorted(upcoming)[0]
            expiry_map[index] = nearest_expiry
            log.info(f"Nearest expiry for {index}: {nearest_expiry}")

        return expiry_map

    async def build_active_options_cache(
            self,
            num_strikes_each_side: int = 6,
    ):
        """
        Fetches, structures, and enriches option chains for multiple indices around their ATM strikes.
        Only subscribes to instruments with the nearest weekly expiry for live ticks.
        """
        # this will get in params afterwards and num_strikes too
        indices = ["NIFTY", "SENSEX", "BANKNIFTY"]

        if not self.is_connected:
            raise ConnectionError("Zerodha client is not connected.")

        try:
            # 1. Get ATM strikes for all indices
            all_strikes = await self.get_atm_strike_price()
            log.info(f"ATM strikes for all indices: {all_strikes}")

            # 2. Fetch all NFO instruments once
            all_instruments = await asyncio.to_thread(self.client.instruments)
            instruments_df = pd.DataFrame(all_instruments)
            instruments_df = instruments_df[instruments_df['name'].isin(indices)]
            nearest_expires = self._get_next_weekly_expiry(instruments_df, indices)
            log.info(f"Nearest expires: {nearest_expires}")

            # Storage
            instruments_payload = {}
            instrument_to_subscribe = {}  # Only nearest expiry
            broker = self.account['broker']
            provider = self.account['provider']

            # 3. Process each index
            for index in indices:
                if index not in all_strikes:
                    log.warning(f"ATM strike not found for {index}, skipping...")
                    continue

                atm_strike = all_strikes[index]
                log.info(f"Processing {index}: ATM strike is {atm_strike}")

                # 5. Get target strikes
                target_strikes = broker_utils.get_target_strikes(
                    atm_strike,
                    index,
                    num_strikes_each_side
                )
                log.info(f"{index} target strikes: {sorted(target_strikes)}")

                # 6. Filter instruments for this index and target strikes
                index_filtered_df = instruments_df[
                    (instruments_df['name'] == index) &
                    (instruments_df['strike'].isin(target_strikes))
                    ]

                if index_filtered_df.empty:
                    log.warning(f"No instruments found for {index}")
                    continue

                # 7. Process instruments
                for _, option in index_filtered_df.iterrows():
                    strike = int(option['strike'])
                    option_type = option['instrument_type']
                    instrument_name = option['name']
                    expiry_date_obj = option['expiry']
                    current_expiry_date = expiry_date_obj.strftime('%Y-%m-%d')
                    instrument_token = str(option['instrument_token'])
                    nearest_expiry = nearest_expires[str(instrument_name)]

                    # Construct Redis key
                    redis_key = f"{instrument_name}:{strike}:{option_type}:{current_expiry_date}"
                    value_data =  instrument_token

                    # Always store all expires in payload
                    instruments_payload[redis_key] = value_data

                    # 8. ⭐ Only add to subscription list if it matches nearest expiry
                    if expiry_date_obj == nearest_expiry:
                        instrument_to_subscribe[instrument_token] = redis_key

            # 9. Store in Redis
            if instruments_payload:
                log.info(f"Total instruments stored: {len(instruments_payload)}")
                log.info(f"Instruments to subscribe (nearest expiry only): {len(instrument_to_subscribe)}")

                # Set live subscription (only nearest expiry)
                await redis_service.set_instruments_list(instrument_to_subscribe)

                # Store all instruments (all expiries)
                await redis_service.store_instruments(broker, provider, instruments_payload)

                log.info("✅ Successfully built option cache for all indices")
                return instruments_payload
            else:
                log.warning("No instruments found for any index")
                return {}

        except Exception as e:
            log.exception(f"Failed to build structured option chain: {e}")
            return {}

    async def place_order(self, payload: Order):
        """
            payload (dict): The raw order details from the frontend UI.
        """
        print("Placing Zerodha order with payload:", payload)
        # try:
            # 1. Map frontend keys to a consistent internal format
            # internal_order = self._map_to_internal(payload)
            # print(f"Step 1: Mapped to internal format -> {internal_order}")
            #
            # # 2. Enrich the payload with full instrument data from Redis
            # instrument_details = await self._enrich_payload("ZERODHA",internal_order)
            # print(f"Step 2: Enriched with instrument data -> {instrument_details}")
            #
            # # 3. Translate the internal format to the final broker-specific payload
            # final_params = self._translate_order(internal_order, instrument_details)
            # print(f"Step 3: Translated to final Zerodha params -> {final_params}")
            #
            # # 4. Execute the order using the Kite Connect client
            # print("Step 4: Placing order with Kite Connect API...")

            # This is the actual API call
            # order_response = await asyncio.to_thread(self.client.place_order, **final_params)

            # print(f"--- Order placed successfully! Response: {order_response} ---")

            # return order_response

        # except Exception as e:
        #     print(f"🚨 Order placement failed: {e}")
        #     raise  # Re-raise the exception to be handled by the API endpoint

    @staticmethod
    def _map_to_internal_order(payload: Order) -> dict:
        """
        Translates the frontend payload into our
        """
        return {
            "side": payload['buy'],
            "quantity": payload['quantity'],
            "price": payload.get('limitPrice'),
            "trigger_price": payload.get('triggerPrice'),  # For SL orders
            "validity": payload.get('validity', 'DAY'),  # Default to DAY
            "product": "NRML",
            # Raw data needed for enrichment
            "trade_symbol": payload['tradeSymbol'],
            "strike_price": payload['strikePrice'],
            "option_type": payload['optionType']
        }
    @staticmethod
    def _translate_order(internal_order: dict, instrument: dict) -> dict:
        """
        PRIVATE HELPER: Uses the BROKER_MAPPER to build the final API payload.
        """
        print("Translating internal order to Zerodha's format...")
        mapper = BROKER_MAPPERS['zerodha']
        param_map = mapper['param_map']
        value_map = mapper['value_map']

        # have to work more on symbol as zerodha accept NIFTY159500CE symbol to be in this format
        # Start building the final parameters
        zerodha_params = {
            param_map['symbol']: instrument['tradingsymbol'],
            param_map['exchange']: instrument['exchange'],
            param_map['quantity']: internal_order['quantity'],
            param_map['side']: value_map['side'][internal_order['side']],
            param_map['product']: internal_order['product'],
            param_map['order_type']: "LIMIT" if internal_order.get('price') else "MARKET",
        }

        # --- Add OPTIONAL parameters only if they exist ---
        if internal_order.get('price'):
            zerodha_params[param_map['price']] = internal_order['price']

        if internal_order.get('trigger_price'):
            zerodha_params[param_map['trigger_price']] = internal_order['trigger_price']
            # For SL orders, order_type must be SL or SL-M
            zerodha_params[param_map['order_type']] = 'SL'

        if internal_order.get('validity'):
            zerodha_params[param_map['validity']] = internal_order['validity']

        return zerodha_params

    async def connect(self):
        """
        Connects to Kite by performing a Selenium login to get a request_token,
        then generates a session to get the final access_token.
        """
        try:
            log.info(f"Initiating connection for account: {self.account['userId']}")

            # Step 1: Run the synchronous Selenium login in a separate thread
            request_token = self._get_request_token_with_selenium()


            # Step 2: Generate the session using the obtained request_token.
            log.info("Generating session with request_token...")
            print("client" , self.client)
            session_data = self.client.generate_session(request_token,api_secret=self.account['apiSecret'])

            access_token = session_data.get("access_token")
            self.is_connected = True
            if not access_token:
                raise Exception(f"Could not get access_token from session data: {session_data}")

            # Step 3: Set the access token on the main client instance
            self.client.set_access_token(access_token)
            log.info(f"Successfully connected and set access_token for {self.account['userId']}")

            await redis_service.set_session_token(self.account['provider'],"ZERODHA", self.account['userId'], access_token)
            # You can now use self.client for authenticated API calls
            # Example: Fetching profile
            profile = await asyncio.to_thread(self.client.profile)
            log.info(f"Profile fetched: {profile['user_name']}")

        except Exception as e:
            log.error(f"Failed to connect Kite account {self.account['userId']}: {e}", exc_info=True)
            raise  # Re-raise the exception if you want the caller to handle it

    def _get_request_token_with_selenium(self) -> str:
        """
        Performs the login using Selenium and returns the request_token.
        This is a synchronous, blocking function.
        """
        log.info(f"Starting Selenium login for {self.account['userId']}...")

        # 2. Initialize WebDriver
        service = Service(ChromeDriverManager().install())
        # To run headless (without opening a UI window), uncomment the following lines
        # options = webdriver.ChromeOptions()
        # options.add_argument('--headless')
        # options.add_argument('--disable-gpu')
        # driver = webdriver.Chrome(service=service, options=options)
        driver = webdriver.Chrome(service=service)

        try:
            # 3. Navigate and perform login steps
            login_url = f"https://kite.zerodha.com/connect/login?api_key={self.account['apiKey']}"
            driver.get(login_url)
            wait = WebDriverWait(driver,15)      # Enter User ID
            userid_box = wait.until(ec.presence_of_element_located((By.ID, "userid")))
            userid_box.send_keys(self.account['userId'])
            userid_box.send_keys(Keys.RETURN)


            # Enter Password
            password_box = wait.until(ec.presence_of_element_located((By.ID, "password")))
            password_box.send_keys(self.account['password'])
            password_box.send_keys(Keys.RETURN)

            # 1. Generate OTP
            try:
                totp = pyotp.TOTP(self.account['totp_secret'])
                otp = totp.now()
                log.info(f"Generated OTP: {otp}")
            except Exception as e:
                log.error(f"Failed to generate OTP: {e}")
                raise

            # Enter OTP
            otp_box = wait.until(ec.presence_of_element_located((By.CSS_SELECTOR, 'input[label="External TOTP"]'))) # Kite uses 'userid' for the TOTP field
            otp_box.send_keys(otp)
            otp_box.send_keys(Keys.RETURN)

            # 4. Capture Redirect URL and Extract Token
            wait.until(ec.url_contains("request_token"))
            redirect_url = driver.current_url
            log.info(f"Successfully redirected to: {redirect_url}")
            print('redirect_url:', redirect_url)
            parsed = urllib.parse.urlparse(redirect_url)
            params = urllib.parse.parse_qs(parsed.query)
            request_token = params.get("request_token", [None])[0]

            if not request_token:
                raise Exception("Failed to extract request_token from the redirect URL.")

            log.info(f"Successfully extracted request_token: {request_token}")
            return request_token

        finally:
            # Ensure the browser is always closed
            log.info("Closing Selenium browser.")
            driver.quit()


    # this method is more focus on dev time environment
    def set_initialized_client_token(self,session_token):
        if not session_token:
            raise ValueError("Empty session token provided")
        # Set the token properly on KiteConnect client
        try:
            self.client.set_access_token(session_token)
            self.is_connected = True
        except Exception as e:
            # Re-raise for caller to handle and keep state unchanged on failure
            raise e

    async def _translate_order_payload(self, payload: dict) -> dict:
        pass

    async def _enrich_order_payload(self, payload: dict) -> dict:
        pass

    def get_account_id(self):
        return self.account['userId']

    async def get_atm_strike_price(self):
        atm_strike = {}
        ltp_instruments = ["NSE:NIFTY 50", "BSE:SENSEX", "NSE:NIFTY BANK"]
        ltp_data = await asyncio.to_thread(self.client.ltp, ltp_instruments)
        log.info(f'ltp_data: {ltp_data}')
        for instrument in ltp_data:
            instrument_mapper  = {
                "NSE:NIFTY 50": "NIFTY",
                "BSE:SENSEX": "SENSEX",
                "NSE:NIFTY BANK": "BANKNIFTY"
            }
            index_name = instrument_mapper[instrument]
            ltp = ltp_data[instrument]["last_price"]
            
            strike_interval = broker_utils.get_index_interval(index_name)
            atm_strike[index_name] = round(ltp / strike_interval) * strike_interval
        return atm_strike

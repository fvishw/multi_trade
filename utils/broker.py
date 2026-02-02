class BrokerUtils:

    def __init__(self):
        pass

    INDEX_INTERVAL_MAPPER = {
        "NIFTY": 50,
        "SENSEX": 100,
        "BANKNIFTY": 100,
    }
    @staticmethod
    def get_index_interval(index:str):
        """
        Get the strike interval for a given index.

        Args:
            index (str): The index name (e.g., "NIFTY", "SENSEX", "BANKNIFTY").
        Returns:
            int: The strike interval for the index.
        """
        return BrokerUtils.INDEX_INTERVAL_MAPPER[index.upper()]

    @staticmethod
    def get_target_strikes(atm_strike:int,index:str,num_strikes_each_side:int):
        """
        Get target strike prices around the ATM strike for a given index.

        Args:
            atm_strike (int): The at-the-money strike price.

            num_strikes_each_side (int): Number of strikes to include on each side of the ATM strike.
        """

        strike_interval = BrokerUtils.INDEX_INTERVAL_MAPPER[index.upper()]

        target_strikes = {
            atm_strike + (i * strike_interval)
            for i in range(-num_strikes_each_side, num_strikes_each_side + 1)
        }

        return target_strikes

broker_utils = BrokerUtils()
# Central configuration for all broker translations
BROKER_MAPPERS = {
    "zerodha": {
        # Maps YOUR standard param names to Zerodha's param names
        "param_map": {
            "symbol": "tradingsymbol", #NIFTY
            "exchange": "exchange", #NFO
            "side": "transaction_type", #BUY/SELL
            "order_type": "order_type", #LIMIT
            "quantity": "quantity", #500
            "product": "product", #MIS
            "validity": "validity", #DAY/IOC
            "price": "price", #LTP
        },
        # Maps YOUR standard values to Zerodha's values
        "value_map": {
            "side": {
                "BUY": "BUY",
                "SELL": "SELL"
            },
            "product": {
                "NRML": "NRML",
                "MIS": "MIS"
            },
            # Add other value mappings as needed
        }
    },
    "xts": {
        "param_map": {
            "symbol_id": "exchangeInstrumentID",
            "exchange": "exchangeSegment",
            "product": "productType",
            "order_type": "orderType",
            "side": "orderSide",
            "validity": "timeInForce",
            "quantity": "orderQuantity",
            "price": "limitPrice",
            "trigger_price": "stopPrice",
            "disclosed_quantity": "disclosedQuantity"
        },
        "value_map": {
            "product": {
                "NRML": "NRML",
                "MIS": "MIS"
                # Add other product mappings if your internal names differ
            },
            "side": {
                "BUY": "BUY",
                "SELL": "SELL"
            },
            "validity": {
                "DAY": "DAY"
                # Add mappings for IOC, etc.
            }
        }
    },
    "multitrade": {
        "param_map": {
            "symbol_id": "tradingsecurity", # Multitrade uses an ID
            "exchange": "exchange",
            "side": "transaction_type",
            "order_type": "order_type",
            "quantity": "quantity",
            "product": "product",
            "validity": "validity",
            "price": "price"
        },
        "value_map": {
            "side": {
                "BUY": "BUY",
                "SELL": "SELL"
            },
            "product": {
                "NRML": "NRML",
                "MIS": "INTRADAY"
            }
        }
    }
}
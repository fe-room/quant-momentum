from rqalpha import run
from strategy.momentum_strategy import MomentumStrategy

if __name__ == "__main__":
    config = {
        "base": {
            "start_date": "2023-01-01",
            "end_date": "2025-01-01",
            "benchmark": "000300.XSHG",
            "accounts": {"stock": 100000},
        },
        "mod": {
            "sys_analyser": {
                "enabled": True,
                "plot": True,
            }
        },
        "extra": {
            "log_level": "info"
        },
        "strategy": {
            "class": MomentumStrategy
        }
    }

    run(config)


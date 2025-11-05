from rqalpha import run_file
from strategy.momentum_strategy import MomentumStrategy
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

if __name__ == "__main__":
    config = {
        "base": {
            "start_date": "2023-01-01",
            "end_date": "2025-01-01",
            "accounts": {"stock": 100000},
        },
        "mod": {
            "sys_analyser": {
                "benchmark": "000300.XSHG",
                "enabled": True,
                "plot": True,
            }
        },
        "extra": {
            "log_level": "verbose",
        }
    }
    strategy_file_path = "./strategy/momentum_strategy_1.py"

    run_file(strategy_file_path, config)


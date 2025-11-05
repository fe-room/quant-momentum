from rqalpha.api import *
import numpy as np
import pandas as pd
from datetime import timedelta

class MomentumStrategy:
    """
    基于RQAlpha的周度动量策略（回测阶段不依赖 AkShare）
    特点：
      - 每周一调仓（scheduler）
      - 在沪深300成分股里选取动量前 top_n
      - 过滤流动性（20日均量门槛）
      - 止损：跌破10日均线清仓
      - 最大持仓数控制
    """

    def __init__(self, config):
        # 可通过配置文件或构造函数调整参数
        self.top_n = 20
        self.max_positions = 20
        self.min_avg_volume = 1e5   # 20日均量（手/股）阈值，按需要调（示例：100k手）
        self.momentum_lookback = 20  # 计算动量的窗口（交易日）
        self.stop_ma = 10            # 止损均线周期
        self.rebalance_weekday = 1   # 周一调仓（1=Monday）
        self.allowed_universe_index = "000300.XSHG"  # 沪深300

    def init(self, context):
        """
        初始化：使用 scheduler 在每周一触发 rebalance
        """
        # schedule 也可直接用 if weekday check，但 scheduler 更清晰
        from rqalpha import scheduler
        scheduler.run_weekly(self.rebalance, tradingday=self.rebalance_weekday)
        logger.info("MomentumStrategy initialized. top_n=%s, max_pos=%s", self.top_n, self.max_positions)

    def rebalance(self, context, bar_dict):
        """
        调仓入口（由 scheduler 调用）
        """
        # 获取候选池
        universe = self.get_universe()
        if not universe:
            logger.warn("Universe empty, skip rebalance.")
            return

        # 计算动量并筛选 top N
        scores = []
        for sym in universe:
            try:
                # 请求历史：momentum_lookback + 1 保证有足够数据
                hist = history_bars(sym, self.momentum_lookback + 1, '1d', fields=["close", "volume"])
                if hist is None or len(hist) < self.momentum_lookback + 1:
                    continue

                close = np.array([bar['close'] for bar in hist])
                volume = np.array([bar['volume'] for bar in hist], dtype=float)

                # 流动性过滤：20日均量
                avg_vol = volume[-self.momentum_lookback:].mean()
                if avg_vol < self.min_avg_volume:
                    continue

                # 动量 = (t - t-N) / t-N
                mom = (close[-1] - close[-(self.momentum_lookback+1)]) / max(1e-8, close[-(self.momentum_lookback+1)])
                scores.append((sym, float(mom), float(avg_vol)))
            except Exception as e:
                # 某些品种可能停牌或无数据，忽略
                continue

        if not scores:
            logger.warn("No scored symbols found.")
            return

        # 排序并取 top_n
        scores.sort(key=lambda x: x[1], reverse=True)
        top_symbols = [s[0] for s in scores[:self.top_n]]

        # 如果超过 max_positions，则截断
        if len(top_symbols) > self.max_positions:
            top_symbols = top_symbols[:self.max_positions]

        logger.info("Rebalance target top symbols: %s", top_symbols)

        # 卖出不在top中的持仓（含止损检查）
        current_positions = list(context.portfolio.positions.keys())
        for pos in current_positions:
            if pos not in top_symbols:
                order_target_percent(pos, 0)

        # 等权买入目标（简单版）
        if top_symbols:
            weight = 1.0 / len(top_symbols)
            for sym in top_symbols:
                # 再次安全检查（停牌/涨跌停等）可通过 order_shares 的返回值判断
                try:
                    order_target_percent(sym, weight)
                except Exception as e:
                    logger.warn("Order failed for %s: %s", sym, e)

    def handle_bar(self, context, bar_dict):
        """
        日内检查止损（跌破10日均线清仓）
        也可用于其他日内风控逻辑
        """
        # 遍历当前持仓
        for sym in list(context.portfolio.positions.keys()):
            try:
                hist = history_bars(sym, self.stop_ma + 1, '1d', fields=["close"])
                if hist is None or len(hist) < self.stop_ma + 1:
                    continue
                close = np.array([bar['close'] for bar in hist])
                ma10 = close[-self.stop_ma:].mean()
                last_price = close[-1]
                # 如果收盘价 < 10日均线，清仓
                if last_price < ma10:
                    logger.info("Stop-loss triggered for %s: price %.2f < MA%d %.2f", sym, last_price, self.stop_ma, ma10)
                    order_target_percent(sym, 0)
            except Exception as e:
                continue

    def get_universe(self):
        """
        获取候选股票池（使用 RQAlpha 的 index 接口）
        """
        try:
            # get_index_stocks 返回列表，参数可使用 "000300.XSHG"
            universe = get_index_stocks(self.allowed_universe_index)
            # RQAlpha 返回的标的格式通常是 '000001.XSHE' 或 '600000.XSHG'
            # 若返回为空或异常则返回空列表
            return universe or []
        except Exception as e:
            logger.warn("Failed to get index stocks: %s", e)
            return []

from rqalpha.api import *
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
import os

DATA_DIR = "data"
HIST_DIR = os.path.join(DATA_DIR, "stock_hist")
os.makedirs(HIST_DIR, exist_ok=True)

class MomentumStrategy:
    """
    RQAlpha 5.x 风格的策略类（带数据缓存）
    """

    def __init__(self, config):
        self.top_n = 20

    def init(self, context):
        pass

    def handle_bar(self, context, bar_dict):
        # 每周一调仓
        if context.now.isoweekday() != 1:
            return

        top_stocks = self.get_top_stocks()
        if not top_stocks:
            return

        # 清仓旧仓
        for stock in list(context.portfolio.positions.keys()):
            if stock not in top_stocks:
                order_target_percent(stock, 0)

        # 等权买入新仓
        weight = 1 / len(top_stocks)
        for stock in top_stocks:
            order_target_percent(stock, weight)

    def get_hs300(self):
        """获取沪深300成分股，并缓存到 csv"""
        hs300_path = os.path.join(DATA_DIR, "hs300.csv")
        if os.path.exists(hs300_path):
            hs300 = pd.read_csv(hs300_path)["品种代码"].tolist()
        else:
            hs300 = ak.index_stock_cons_em("000300")["品种代码"].tolist()
            pd.DataFrame({"品种代码": hs300}).to_csv(hs300_path, index=False)
        return hs300

    def get_stock_history(self, code, start_date, end_date):
        """获取股票历史行情，缓存到本地"""
        file_path = os.path.join(HIST_DIR, f"{code}.csv")
        if os.path.exists(file_path):
            df = pd.read_csv(file_path, index_col=0)
            # 检查日期是否覆盖所需范围
            if df.index.min() <= start_date and df.index.max() >= end_date:
                return df
        # 下载最新数据
        df = ak.stock_zh_a_hist(symbol=code, period="daily",
                                start_date=start_date, end_date=end_date)
        if df is not None:
            df.to_csv(file_path)
        return df

    def get_top_stocks(self):
        """获取沪深300成分股动量前N"""
        try:
            hs300 = self.get_hs300()
        except:
            print("获取沪深300成分股失败")
            return []

        stock_momentum = []
        end_date = datetime.now().strftime("%Y%m%d")
        start_date = (datetime.now() - timedelta(days=30)).strftime("%Y%m%d")

        for code in hs300[:50]:  # 示例：前50只股票
            try:
                df = self.get_stock_history(code, start_date, end_date)
                if df is None or len(df) < 21:
                    continue
                close = df["收盘"]
                momentum = (close.iloc[-1] - close.iloc[-20]) / close.iloc[-20]
                stock_momentum.append((code, momentum))
            except:
                continue

        ranked = sorted(stock_momentum, key=lambda x: x[1], reverse=True)
        top_codes = [s[0] for s in ranked[:self.top_n]]
        print(f"Top {self.top_n} 动量股票: {top_codes}")
        return top_codes

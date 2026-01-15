import os
import shioaji as sj
from shioaji import TickFOPv1, TickSTKv1, Exchange
from decimal import Decimal
from db.redis import get_redis_connection
from dotenv import load_dotenv
load_dotenv()

class ShioajiClient():
    def __init__(self, redis=None) -> None:
        if redis is None:
            redis = get_redis_connection()
        
        self.redis = redis
        self.api = sj.Shioaji()
        self.api.login(
            api_key=os.getenv('API_KEY'),
            secret_key=os.getenv('SECRET_KEY'),
            fetch_contract=False,
        )
        self.api.fetch_contracts(contract_download=True)
        
    def subscribe_stock(self, code):
        try:
            self.api.quote.subscribe(
                self.api.Contracts.Stocks[code],
                quote_type=sj.constant.QuoteType.Tick,
                version=sj.constant.QuoteVersion.v1
            )
        
            print(f"Subscribed to stock: {code} in shioaji client")
            return self.api.quote.set_on_tick_stk_v1_callback(self.process_stock_tick)
        except Exception as e:
            print(f'The Error occur in subscribe stock: {e}')

    def subscribe_index(self, code):
        try:
            self.api.quote.subscribe(
                self.api.Contracts.Indexs.TSE[code],
                quote_type=sj.constant.QuoteType.Tick,
                version=sj.constant.QuoteVersion.v1
            )
            print(f"Subscribed to index: {code['code']} in shioaji client")
        except Exception as e:
            print(f'The Error occur in subscribe index: {e}')
        
    def subscribe_future(self, code):
        try:
            self.api.quote.subscribe(
                self.api.Contracts.Futures[code],
                quote_type=sj.constant.QuoteType.Tick,
                version=sj.constant.QuoteVersion.v1
            )

            print(f"Subscribed to future: {code} in shioaji client")
            return self.api.quote.set_on_tick_fop_v1_callback(self.process_future_tick)
        except Exception as e:
            print(f"The Error occur in subscribe future: {e}")
        
    def subscribe_option(self, code):
        try:
            self.api.quote.subscribe(
                self.api.Contracts.Options[code],
                quote_type=sj.constant.QuoteType.Tick,
                version=sj.constant.QuoteVersion.v1
            )
            print(f"Subscribed to option: {code} in shioaji client")
        except Exception as e:
            print(f'The Error occur in subscribe option: {e}')
        
    def process_stock_tick(self, exchange: Exchange, tick: TickSTKv1):
        stock_tick = {
            'ts': tick.datetime.strftime('%Y-%m-%d %H:%M:%S'),  # 確保 datetime 轉為 ISO 格式的字符串
            'code': tick.code,
            'open': str(tick.open) if isinstance(tick.open, Decimal) else tick.open,
            'close': str(tick.close) if isinstance(tick.close, Decimal) else tick.close,
            'high': str(tick.high) if isinstance(tick.high, Decimal) else tick.high,
            'low': str(tick.low) if isinstance(tick.low, Decimal) else tick.low,
            'volume': tick.volume,
            'total_volume': tick.total_volume,
            'amount': str(tick.amount) if isinstance(tick.amount, Decimal) else tick.amount,
            'total_amount': str(tick.total_amount) if isinstance(tick.total_amount, Decimal) else tick.total_amount,
            'tick_type': tick.tick_type,
            'chg_type': tick.chg_type,
            'price_chg': str(tick.price_chg) if isinstance(tick.price_chg, Decimal) else tick.price_chg,
            'percent_chg': round(float(tick.pct_chg), 2),  # 確保百分比是浮點數並保留兩位小數
            'simtrade': tick.simtrade,
            'suspend': tick.suspend,
            'intraday_odd': tick.intraday_odd,
            'bid_side_total_vol': tick.bid_side_total_vol,
            'ask_side_total_vol': tick.ask_side_total_vol,
            'bid_side_total_cnt': tick.bid_side_total_cnt,
            'ask_side_total_cnt': tick.ask_side_total_cnt,
            'closing_oddlot_shares': tick.closing_oddlot_shares,
            'fixed_trade_vol': tick.fixed_trade_vol
        }
        
        # XADD: 新增一個 Stream 條目
        self.redis.xadd('stock_stream', stock_tick)
        return
    
    def process_future_tick(self, exchange: Exchange, tick: TickFOPv1):
        future_tick = {
            'ts': tick.datetime.strftime('%Y-%m-%d %H:%M:%S'),  # 確保 datetime 轉為 ISO 格式的字符串
            'code': tick.code,
            'open': str(tick.open) if isinstance(tick.open, Decimal) else tick.open,
            'close': str(tick.close) if isinstance(tick.close, Decimal) else tick.close,
            'high': str(tick.high) if isinstance(tick.high, Decimal) else tick.high,
            'low': str(tick.low) if isinstance(tick.low, Decimal) else tick.low,
            'volume': tick.volume,
            'total_volume': tick.total_volume,
            'amount': str(tick.amount) if isinstance(tick.amount, Decimal) else tick.amount,
            'total_amount': str(tick.total_amount) if isinstance(tick.total_amount, Decimal) else tick.total_amount,
            'tick_type': tick.tick_type,
            'chg_type': tick.chg_type,
            'price_chg': str(tick.price_chg) if isinstance(tick.price_chg, Decimal) else tick.price_chg,
            'percent_chg': round(float(tick.pct_chg), 2),  # 確保百分比是浮點數並保留兩位小數
            'simtrade': tick.simtrade,
            'ask_side_total_vol': tick.ask_side_total_vol,
            'bid_side_total_vol': tick.bid_side_total_vol,
            'avg_price': str(tick.avg_price) if isinstance(tick.avg_price, Decimal) else tick.avg_price,
            'underlying_price': str(tick.underlying_price) if isinstance(tick.underlying_price, Decimal) else tick.underlying_price
        }

        # XADD: 新增一個 Stream 條目
        self.redis.xadd('future_stream', future_tick)
        return

    def place_order(self, item):
        print('the item to place order', item)
        pass
    
       
  
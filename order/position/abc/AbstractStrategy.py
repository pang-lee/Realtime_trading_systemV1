from abc import ABC, abstractmethod
from db.redis import get_redis_connection
from datetime import datetime
import math, json

class AbstractStrategy(ABC):
    def __init__(self):
        self.cur_time =  datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.redis = get_redis_connection()
        self.bid_list = []
        self.ask_list = []
        self.tax = 0.003
        self.commision = 0.001425
    
    # 部位計算
    def sizer(self, init_cash, entry_price, unit_size=1000):
        """
        計算能買入的整數張數（1000股為一張）
        :param init_cash: 可用資金
        :param entry_price: 進場價格
        :param unit_size: 每張股票的單位股數 (默認為1000股)
        :return: (可買入整數張數的股數, 總成本)
        """
        # 計算能買入的整數張數
        return (init_cash // (entry_price * unit_size)) * unit_size
    
    # 價格依照tick級距進行調整
    def adjust_price(self, price):
        """ 根據給定的百分比調整價格。 """
        # 修正價格的邏輯
        if 10 <= price < 50:
            return round(math.floor(price / 0.05) * 0.05, 2)
        elif 50 <= price < 100:
            return round(math.floor(price / 0.1) * 0.1, 2)
        elif price >= 100:
            return round(math.floor(price / 0.5) * 0.5, 1)
        else:
            return round(price, 2)
        
    # 百分比進場
    def pct_entry(self, price, pct, type='long'):
        if type == 'short':
            price = price * (1 - pct)

             # 根据当前价格判断 tick_size
            if price > 100:
                tick_size = 0.5
            elif 50 <= price <= 100:
                tick_size = 0.1
            else:
                tick_size = 0.05

            price = math.ceil(price / tick_size) * tick_size

        elif type =='long':
            price = price * (1 + pct)

            # 根据当前价格判断 tick_size
            if price > 100:
                tick_size = 0.5
            elif 50 <= price <= 100:
                tick_size = 0.1
            else:
                tick_size = 0.05       

            price = math.floor(price / tick_size) * tick_size

        return round(price, 2)

    # tick進場(獲取價格相對應的tick)
    def ticks_entry(self, price, ticks, type='long'):
        result_price = price
        remaining_ticks = ticks

        while remaining_ticks > 0: # 获取当前价格对应的 tick_size
            if result_price > 100:
                tick_size = 0.5
            elif 50 <= result_price <= 100:
                tick_size = 0.1
            else:
                tick_size = 0.05

            # 计算下一个跳动的价格
            if type == 'short':
                result_price -= tick_size
            elif type =='long':
                result_price += tick_size
            remaining_ticks -= 1

        return round(result_price, 2)

    def bid_ask_sort(self, datas):
        # 提取并去重 bid_price 和 ask_price，并排序
        self.bid_list = sorted(set(data['bid_price'] for data in datas), reverse=True)
        self.ask_list = sorted(set(data['ask_price'] for data in datas), reverse=True)

        return

    def decide_entry(self, params, price, type):
        if params.get('is_pct') is True:
            target = self.pct_entry(price, params.get('pct'), type)
        else:
            target = self.ticks_entry(price, params.get('ticks'), type)
            
        return target
    
    def short(self, entry_short, high_price, limit_up, limit_down, params, type='short'):
        if True:
            print('In order/position/abc/Abstrategy is set True, pls modify when it work')
        # if entry_short <= self.bid_list[0]:
            bid_price = self.bid_list[0]
            init_cash = params.get('cash', 10000)
            shares = self.sizer(init_cash, high_price)
            
            # 確認實際買入的價格與股數, 進場價格 = bid_price * 股數
            trade_value = bid_price * shares
            
            if params.get('dynamic') is True:
                loss, profit = self.dynamic_pl_calculation(
                    price1=bid_price, 
                    price2=bid_price, 
                    limit_up=limit_up, 
                    limit_down=limit_down, 
                    type=type,
                    **params
                )
                
                if loss > high_price: loss = high_price
            else:
                profit, loss = self.static_pl_calculation(params, bid_price, limit_up, limit_down, type)

            # 從初始資金中扣除
            init_cash -= trade_value
            
            return {
                "share": shares,
                "entry_price": bid_price, 
                "total_value": round(trade_value, 2), 
                "remain_cash": round(init_cash, 2),
                "profit": profit,
                "loss": loss
            }
            
        else: # 未進場
            return False
    
    def long(self, entry_long, low_price, limit_up, limit_down, params, type='long'):
        pass
  
    def entry_calculation(self, datas, pv, limit_up, limit_down, redis_key, position_type, params):
        entry_long, entry_short = 0, 0
        
        if params.get('long') is True:
            price = pv[-1][0]
            entry_long = self.decide_entry(params, price, 'long')
            self.long(entry_long, price, limit_up, limit_down, params, 'long')
        
        if params.get('short') is True:
            price = pv[0][0]
            entry_short = self.decide_entry(params, price, 'short')
            is_entry = self.short(entry_short, price, limit_up, limit_down, params, 'short')
            
            if is_entry is not False: # 進場
                is_entry['ts'] = datas[0]['ts']
                self.redis.rpush(redis_key, json.dumps(is_entry))
                is_entry['type'] = 'short'
                is_entry['position_type'] = position_type
                return is_entry
            
        return None
       
    def static_pl_calculation(self, params, entry_price, limit_up, limit_down, type='long'):
        if type == 'short': # 計算空單止盈和止損的價格
            stop_profit_price = max(self.adjust_price(entry_price * (1 - params.get('profit_ratio'))), limit_down) # 止盈價    
            stop_loss_price = min(self.adjust_price(entry_price * (1 + params.get('loss_ratio'))), limit_up) # 止損價
        else: # 計算多單止盈和止損的價格
            stop_profit_price = max(self.adjust_price(entry_price * (1 - params.get('profit_ratio'))), limit_up) # 止盈價    
            stop_loss_price = min(self.adjust_price(entry_price * (1 + params.get('loss_ratio'))), limit_down) # 止損價
        
        return stop_profit_price, stop_loss_price       
   
    def dynamic_pl_calculation(self, price1, price2, limit_up, limit_down, type, **params):
       return None
        
    @abstractmethod
    def calculate_position(self, params, data):
        pass
    
    
    
  
    
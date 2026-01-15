from .abc.AbstractStrategy import AbstractStrategy
import math

class Dynamic(AbstractStrategy):
    # tick進場(獲取價格相對應的tick)
    def calculate_ticks(self, price, ticks, type='long'):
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
    
    # 获取動態止盈止損tick數值
    def calculate_price_with_dynamic_ticks(self, target_price, direction='up'):
        """
        根据价格区间动态调整价格，考虑 tick_size 的变化。
        :param target_price: 目标价格
        :param direction: 调整方向，'up'為空 表示向上调整，'down'為多, 表示向下调整
        :return: 动态调整后的价格
        """
        current_price = target_price

        while True:
            # 根据当前价格判断 tick_size
            if current_price > 100:
                tick_size = 0.5
            elif 50 <= current_price <= 100:
                tick_size = 0.1
            else:
                tick_size = 0.05

            # 根据方向进行价格调整
            if direction == 'up':
                new_price = math.ceil(current_price / tick_size) * tick_size # 空
            else:
                new_price = math.floor(current_price / tick_size) * tick_size # 多

            # 如果价格不再变化，退出循环
            if new_price == current_price:
                break

            current_price = new_price

        return round(current_price, 2)
    
    # 動態止盈止損計算
    def dynamic_order_caculate(self, price1, price2, limit_up, limit_down, type='long', **params):
        """
        动态计算止损与止盈价格，考虑不同价格区间的 tick_size。
        :param price1: 止損金額
        :param price2: 止盈金額
        :param type: 'long' or 'short' 方向
        :return: 止损价格，止盈价格
        """
        if type == 'long':
            # 动态计算止损价格，向上调整
            stop_loss_price = self.calculate_price_with_dynamic_ticks(price1 * (1 - params.get('loss_ratio', 0.01)), 'up')
            # 动态计算止盈价格，向下调整
            profit_stop_price = self.calculate_price_with_dynamic_ticks(price2 * (1 + params.get('profit_ratio', 0.03)), 'down')
            return stop_loss_price, min(limit_up, profit_stop_price)
        else:
            # 动态计算止损价格，向下调整
            stop_loss_price = self.calculate_price_with_dynamic_ticks(price1 * (1 + params.get('loss_ratio', 0.01)), 'down')
            # 动态计算止盈价格，向上调整
            profit_stop_price = self.calculate_price_with_dynamic_ticks(price2 * (1 - params.get('profit_ratio', 0.03)), 'up')
            return stop_loss_price, max(limit_down, profit_stop_price)

    def dynamic_pl_calculation(self, price1, price2, limit_up, limit_down, type='long', **params):
        return self.dynamic_order_caculate(price1, price2, limit_up, limit_down, type, **params)

    def calculate_position(self, params, datas, pv, limit_up, limit_down):
        super().bid_ask_sort(datas)
        
        position_type = 'dynamic' if params.get('dynamic') else 'static'
        redis_key = f"{datas[0]['code']}_{position_type}_entry"
        
        return super().entry_calculation(datas, pv, limit_up, limit_down, redis_key, position_type , params)
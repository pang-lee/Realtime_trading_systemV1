from .abc.AbstractStrategy import AbstractStrategy

class InOut(AbstractStrategy):
    def execute(self, params, datas):
        print("Executing Bid Ask calculation with data and prams: ", self.cur_time, self.redis, datas)
        print('~~~~~~~~~~~~~~~~\n')
        # 在这里加入实际的 bid_ask 计算逻辑
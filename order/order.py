import importlib

class Order:
    def __init__(self, params, datas, pv_list, limit_up, limit_down):
        self.params = params
        self.data = datas
        self.pv = pv_list
        self.limit_up = limit_up
        self.limit_down = limit_down
        self.mode = self.load_strategy(params)
        
    def load_strategy(self, position_type):
        # 根据 params 中的 is_dynamic 值确定是加载 dynamic 还是 static 策略
        is_dynamic = position_type.get('dynamic', False)
        strategy_type = 'dynamic' if is_dynamic else 'static'
        module_name = f"order.position.{strategy_type}"  # 模块名保持小写
        class_name = strategy_type.capitalize()          # 类名首字母大写
        
        try:
            # 使用 importlib 加载模块和类
            module = importlib.import_module(module_name)
            strategy_class = getattr(module, class_name)
            return strategy_class()  # 实例化策略类
        except (ModuleNotFoundError, AttributeError) as e:
            raise ImportError(f"Failed to load strategy for dynamic value {position_type}: {e}")
    
    def execute(self):
        '''调用策略的 calculate_position 方法执行仓位计算, 並回傳推播的訊息'''
        msg = self.mode.calculate_position(self.params, self.data, self.pv, self.limit_up, self.limit_down)
        return msg if msg is not None else {}
        
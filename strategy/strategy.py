import importlib

class Strategy:
    def __init__(self, calculation_types, params, datas):
        """
        初始化 Strategy 类，并根据指定的 calculation_types 动态加载子策略。
        :param calculation_types: 要加载的计算策略类型列表，例如 ['price_volume', 'bid_ask']
        :param params: 策略所需的参数，传递给各个策略类
        :param kwargs: 可选的关键字参数，例如 redis 连接
        """
        self.strategies = []
        self.load_strategy(calculation_types)
        self.params = params
        self.data = datas
        
    def load_strategy(self, calculation_types):
        for calc_type in calculation_types:
            try:
                # 动态生成类名：将下划线分隔的字符串转换为标题格式
                class_name = ''.join(part.title() for part in calc_type.split('_'))
                print(f'Loading module: strategy.calculation.{calc_type}, class: {class_name}')
                
                module = importlib.import_module(f'strategy.calculation.{calc_type}')
                strategy_class = getattr(module, class_name)
                strategy_instance = strategy_class()
                self.strategies.append(strategy_instance)
            except ImportError:
                raise ValueError(f"Calculation type '{calc_type}' does not exist.")
            except AttributeError:
                raise ValueError(f"Calculation class '{calc_type.capitalize()}' not found in module '{calc_type}'.")

    def execute(self):
        """执行所有子策略"""
        short_signals = []
        long_signals = []
        
        for strategy in self.strategies:
            short_signal, long_signal, dict_data = strategy.execute(self.params, self.data)
            short_signals.append(short_signal)
            long_signals.append(long_signal)
            
        # 判斷所有 short_signal 是否都是 -1
        all_short_negative = all(signal == -1 for signal in short_signals)
        
        # 判斷所有 long_signal 是否都是 1
        all_long_positive = all(signal == 1 for signal in long_signals)

        # 根據條件返回相應的組合(short, long, dict_data)
        if all_short_negative and all_long_positive:
            return -1, 1, dict_data
        elif all_short_negative:
            return -1, 0, dict_data
        elif all_long_positive:
            return 0, 1, dict_data
        else:
            return 0, 0, dict_data

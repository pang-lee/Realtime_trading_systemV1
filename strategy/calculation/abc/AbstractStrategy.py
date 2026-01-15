from abc import ABC, abstractmethod
from db.redis import get_redis_connection
from datetime import datetime
import json

class AbstractStrategy(ABC):
    def __init__(self):
        self.cur_time =  datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.redis = get_redis_connection()

    def pop_from_redis(self, redis_key):
        """從Redis讀取"""
        # 尝试从 Redis 中取出现有的 order_dict，若没有则初始化为空字典
        existing_data = self.redis.rpop(redis_key)
        order_list = json.loads(existing_data) if existing_data else None
        return order_list
    
    def save_to_redis(self, redis_key, dict_data):
        """執行寫入Redis"""
        # 将最终的 order_list 转换为 JSON 字符串, 将排序后的数据存回 Redis
        return self.redis.rpush(redis_key, json.dumps(dict_data))
    
    def check_redis_pop(self, redis_key):
        pop = self.pop_from_redis(redis_key)
        if pop is None: pop = {"ts": "0", "pv_list": [], "short_counter": 0, "long_counter": 0}
        return pop
        
    @abstractmethod
    def execute(self):
        """抽象方法，執行策略"""
        pass
    
    @abstractmethod
    def calculation(self):
        """抽象方法，執行計算"""
        pass
    
    @abstractmethod
    def short_signal(self):
        pass
    
    @abstractmethod
    def long_signal(self):
        pass
    
    
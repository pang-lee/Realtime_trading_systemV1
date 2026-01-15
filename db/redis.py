import os
import redis
from dotenv import load_dotenv
load_dotenv()

_redis_instance = None  # 用於存儲 Redis 單例實例

def get_redis_connection():
    global _redis_instance
    if _redis_instance is None:  # 如果尚未創建連線，則創建
        _redis_instance = redis.StrictRedis(host=os.getenv('REDIS_HOST'), port=os.getenv('REDIS_PORT'), decode_responses=True)
    return _redis_instance  # 返回已存在的連線實例
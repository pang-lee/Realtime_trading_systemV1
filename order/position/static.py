from .abc.AbstractStrategy import AbstractStrategy

class Static(AbstractStrategy):
    def calculate_position(self, params, datas, pv, limit_up, limit_down):
        super().bid_ask_sort(datas)
        
        position_type = 'dynamic' if params.get('dynamic') else 'static'
        redis_key = f"{datas[0]['code']}_{position_type}_entry"
        
        return super().entry_calculation(datas, pv, limit_up, limit_down, redis_key, position_type , params)
    
    
import os, time, signal, sys, json, threading
from queue import Queue
from db.redis import get_redis_connection
from concurrent.futures import ProcessPoolExecutor, as_completed, ThreadPoolExecutor
from strategy import Strategy
from order import Order
from broker import ShioajiClient
from notify import DC

class Realtime:
    def __init__(self):
        self.redis = get_redis_connection()
        self.shioaji = ShioajiClient()
        
    def subscribe(self, item):
        for key, codes in item.items():
            if not codes:  # 检查列表是否为空
                print(f'{key}列表为空')
                continue  # 若列表为空则跳过
            
            if key == 'stock':
                self.subscribe_stocks(codes)
            elif key == 'index':
                self.subscribe_indexes(codes)
            elif key == 'future':
                self.subscribe_futures(codes)
            elif key == 'option':
                self.subscribe_options(codes)

    def subscribe_stocks(self, codes):
        for code in codes:
            self.shioaji.subscribe_stock(code['code'])

    def subscribe_indexes(self, codes):
        for code in codes:
            self.shioaji.subscribe_index(code['code'])

    def subscribe_futures(self, codes):
        for code in codes:
            self.shioaji.subscribe_future(code['code'])

    def subscribe_options(self, codes):
        for code in codes:
            self.shioaji.subscribe_option(code['code'])
   
    @staticmethod
    def run_strategy(item):
        print(f"Calculating for {item['code']}")
            
        if 'calculation' not in item: # 檢查是否有 'calculation' key
            print(f"Skipping item {item['code']} - No calculation key.")
            return  # 跳過該項目

        try: # 创建主计算类并传入需要的子策略
            # short_singal, long_signal, pv_list = Strategy(item['calculation'], item['params'], item['data']).execute()
            short_signal = -1
            pv_list = [[26.25, 3], [26.2, 3], (26.1, 968)]
            limit_up = 100000
            limit_down = 10
            if short_signal == -1:
                return ({
                        'code': item['code'],
                        'calculation': item['calculation'],
                        'params': item['params'],
                        'data': item['data'],
                        'pv_list': pv_list,
                        'limit_up': limit_up,
                        'limit_down': limit_down
                    },
                    {
                        'title': "股票Signal訊號通知",
                        'description': f"{item['code']}出現訊號",
                        'footer': f"{item['code']}",
                        'notify_params': {'股票名稱': '台積電'}
                    })
            else:
                ({}, {})

        except Exception as e:
            print(f"run_strategy Error: {e}")
            raise RuntimeError(f"run_strategy Error: {e}")

    @staticmethod
    def run_entry(item):
        print(f"entry check for {item['code']}")
        
        try:
            msg = Order(item['params'], item['data'], item['pv_list'], item['limit_up'], item['limit_down']).execute()
            
            if msg:
                return (
                    {
                        'code': item['code'],
                        'quantity': int(msg.get('share') // 1000),
                        'profit': msg.get('profit'),
                        'loss': msg.get('loss'),
                        'params': item['params'],
                        'limit_up': item['limit_up'],
                        'limit_down': item['limit_down']
                    },
                    {
                        'title': '股票可進場通知(尚未下單)',
                        'description': f"{item['code']}價格合適可進場",
                        'footer': f"{item['code']}",
                        'color': 0xFFFF00,
                        'notify_params': {
                            '當前時間': msg.get('ts', item['data'][0]['ts']),
                            '股數': msg.get('share', 0),
                            '進場金額': msg.get('entry_price', 0.0),
                            '總價值': msg.get('total_value', 0.0),
                            '剩餘資金': msg.get('remain_cash', 0.0),
                            '進場類型': '空' if msg.get('type') == 'short' else '多',
                            '倉位類型': '動態倉位' if msg.get('position_type') == 'dynamic' else '靜態倉位',
                            '止盈': msg.get('profit', 0),
                            '止損': msg.get('loss', 0)
                        }
                    })
                
            else:
                return ({}, {})
        except Exception as e:
            print(f"run_entry Error: {e}")
            raise RuntimeError(f"run_entry Error: {e}")
        
    def run_order(self, item):
        print('run_order to place order', item)
        try:
            print('cal me test here', self.shioaji.place_order(item))
        except Exception as e:
            print(f"run_order Error: {e}")
            raise RuntimeError(f"run_order Error: {e}")
        
        
    def signal_calculation(self, p_pool, tasks, queue):
        # 多進程進行訊號計算
        signal_futures = [p_pool.submit(Realtime.run_strategy, task) for task in tasks]
        signal_notify, signal_entry = [], []
        for f in as_completed(signal_futures):
            signal_entry.append(f.result()[0])
            signal_notify.append(f.result()[1])
            
        # 過濾空字典組合
        non_empty_notify = [notify for notify in signal_notify if notify]
            
        if non_empty_notify:  # 如果 signal_notify 中有非空字典
            queue.put(('signal', signal_notify))  # 将非空结果放入队列
            return [signal for signal in signal_entry if signal]  # 返回 signal_entry
        else:
            return []  # 或者其他你想返回的值
    
    def order_calculation(self, p_pool, tasks, queue):
        # 多進程進行進場判斷
        entry_exit_futures = [p_pool.submit(Realtime.run_entry, task) for task in tasks]
        et_order, et_notify = [], []
        for et in as_completed(entry_exit_futures):
            et_order.append(et.result()[0])
            et_notify.append(et.result()[1])

        # 過濾空字典組合
        non_empty_notify = [entry for entry in et_notify if entry]

        if non_empty_notify:
            queue.put(('order', non_empty_notify))
            return [entry for entry in et_order if entry]
        else:
            return []

    def order_place(self, t_pool, tasks, queue):
        order_futures = [t_pool.submit(self.run_order, task) for task in tasks]  # 用來存儲每個線程的結果
        order_notify = []
        for order in as_completed(order_futures):
            order_notify.append(order.result())
        
        if order_notify:
            queue.put(('order', order_notify))

    def read_from_redis(self, items, p_pool, t_pool, **params):
        code='3550'

        import pandas as pd
        df = pd.read_csv(f"{code}_2024-10-01_ticks.csv")

        # 將時間戳轉換為 datetime 格式
        df['ts'] = pd.to_datetime(df['ts'])
        df['code'] = code
        
        # 將時間戳依秒分組
        df['ts'] = df['ts'].dt.floor('s')  # 將時間戳向下取整到秒

        tasks = []

        # 使用 groupby 來按秒分組
        grouped = df.groupby('ts')

        # 按秒分組並模擬每秒處理一次資料
        for second, group in grouped:
            print(f"Processing data for second: {second}")

            # 將 group 轉換為字典並格式化 'ts' 欄位
            group_dict = group.to_dict(orient='records')

            # 遍歷 group_dict，將 'ts' 欄位格式化為所需的字符串格式
            for record in group_dict:
                record['ts'] = record['ts'].strftime('%Y-%m-%d %H:%M:%S')

            # 使用列表推導式查找
            matching_item = next((item for item in items['stock'] if item['code'] == code), None)
            if matching_item is None:
                print(f"No matching item found for code {code}")

            tasks.append({
                'code': code,
                'calculation': matching_item['calculation'],
                'params': matching_item['params'],
                'data': group_dict,
            })

            # 使用进程池处理任务
            if tasks: # 有資料進行訊號計算
                # signal_entry = self.signal_calculation(p_pool, tasks, params['queue'])
                # if signal_entry: # 有訊號的商品進行進場計算
                #     order2place = self.order_calculation(p_pool, signal_entry, params['queue'])
                #     if order2place: # 價格可進場準備下單
                #         order_place = self.order_place(t_pool, order2place, params['queue'])
                #         print('here is the order_palce', order_place)

                order2place = [{'code': '3550', 'quantity': 3, 'profit': 25.55, 'loss': 26.35}]
                
                if order2place: # 價格可進場準備下單
                    order_place = self.order_place(t_pool, order2place, params['queue'])
                    print('here is the order_palce', order_place)

                tasks.clear()

            # 每秒鐘等待一次
            time.sleep(1)
            breakpoint()
        
        
        # streams_key = {f'{key}_stream': '0' for key in items.keys()} # 初始相對應的redis stream起始key
                
        # while True:
        #     # self.subscribe(items)
            
        #     tasks = []
        #     try:
        #         # 从 Redis 的多个 stream 中读取数据
        #         redis_streams = self.redis.xread(streams_key, block=1000)  # 每次读取数据并等待1秒
            
        #         for key, messages in redis_streams:
        #             for message_id, message_data in messages:
        #                 code = message_data.get('code')
        #                 print(f'Retrieved data for {code} from {key} stream.')
                        
        #                 prefix = key.split('_')[0]  # 提取前缀
        #                 matching_item = next((item for item in items[prefix] if item['code'] == code), None)
        #                 if matching_item is None:
        #                     print(f"Skipping item {code} - No matching item found.")
        #                     continue
                        
        #                 tasks.append({
        #                     'code': code,
        #                     'calculation': matching_item['calculation'],
        #                     'params': matching_item['params'],
        #                     'data': message_data
        #                 })
        #                 streams_key[key] = message_id # 更新起始ID
        #     except Exception as e:
        #         print(f"Read Redis stream Error: {e}")
        #         raise RuntimeError(f"Read Redis stream Error: {e}")
            
        #     # 使用进程池处理任务
        #     if tasks:
        #         pool.map(Realtime.run_strategy, tasks)

        #     time.sleep(1)  # 每秒读取一次数据


if __name__ == "__main__":
    # 读取 JSON 文件
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'setting.json'), 'r') as f:
        settings = json.load(f)

    # 解析 $ref 引用并应用共享参数
    params = settings['params']
    for category, items in settings['items'].items():
        for item in items:
            # 如果 `params` 使用了 `$ref`，则将其替换为全局共享参数, 否则保留单独定义的参数
            if item['params'].get('$ref') == '#/params':
                item['params'] = params
    
    # 創建Queue通訊對列, 使用 lambda 來啟動 Discord bot
    queue = Queue()
    # bot_thread = threading.Thread(target=lambda: DC(queue).start_bot())
    # bot_thread.daemon = True  # 設置為守護線程，這樣主程序結束時 bot 也會退出
    # bot_thread.start()

    # # 等待 DC 完成初始化
    # print("Waiting for DC bot to be ready...")
    # DC._ready_event.wait()  # 阻塞直到 bot 初始化完成
        
    # if not isinstance(DC.is_ready(), DC):
    #     raise RuntimeError("DC cannot Init")

    realtime = Realtime()
    
    # 使用 ProcessPoolExecutor 並將其傳入 read_from_redis
    p_pool = ProcessPoolExecutor(max_workers=2)
    t_pool = ThreadPoolExecutor(max_workers=2)

    signal.signal(signal.SIGINT, lambda _, __: (print('Terminating process...'), p_pool.shutdown(), t_pool.shutdown(), sys.exit(0)))

    try:
        realtime.read_from_redis(items=settings['items'], p_pool=p_pool, t_pool=t_pool, queue=queue)  # 启动读取 Redis 的循环
    except KeyboardInterrupt:
        print("Terminating...")
        p_pool.shutdown()
        t_pool.shutdown()
    except Exception as e:
        print(f"An error occurred In Realtime: {str(e)}")
        p_pool.shutdown()
        t_pool.shutdown()







# ,
# {
#     "code": "2317",
#     "calculation": ["price_volume", "in_out"],
#     "params": {
#         "$ref": "#/params"
#     }
# },
# {
#     "code": "8111",
#     "calculation": ["price_volume", "in_out"],
#     "params": {
#         "$ref": "#/params"
#     }
# }


# {
#     "code": "TXFK4",
#     "calculation": ["price_volume"],
#     "params": {
#         "$ref": "#/params"
#     }
# }
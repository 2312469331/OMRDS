import time
import functools
from contextlib import contextmanager, asynccontextmanager
from pathlib import Path
import csv
from typing import Dict, List, Optional, Callable
from threading import Lock
from datetime import datetime
import asyncio

class TimerManager:
    def __init__(self, csv_path: str = None):
        self.csv_path = csv_path or "logs/timing_records.csv"
        self.records: List[Dict] = []
        self.lock = Lock()
        self._ensure_csv_file()
        self._start_times: Dict[str, float] = {}
    
    def _ensure_csv_file(self):
        Path(self.csv_path).parent.mkdir(parents=True, exist_ok=True)
        if not Path(self.csv_path).exists():
            with open(self.csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['timestamp', 'function_name', 'elapsed_time', 'iteration', 'extra_info'])
    
    def record(self, function_name: str, elapsed_time: float, iteration: int = None, extra_info: str = None):
        with self.lock:
            record = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f'),
                'function_name': function_name,
                'elapsed_time': elapsed_time,
                'iteration': iteration or '',
                'extra_info': extra_info or ''
            }
            self.records.append(record)
            
            with open(self.csv_path, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    record['timestamp'],
                    record['function_name'],
                    f"{record['elapsed_time']:.4f}",
                    record['iteration'],
                    record['extra_info']
                ])
    
    def start_timer(self, function_name: str):
        self._start_times[function_name] = time.time()
    
    def end_timer(self, function_name: str, iteration: int = None, extra_info: str = None):
        if function_name in self._start_times:
            elapsed_time = time.time() - self._start_times[function_name]
            self.record(function_name, elapsed_time, iteration, extra_info)
            del self._start_times[function_name]
            return elapsed_time
        return 0.0
    
    def get_statistics(self, function_name: str = None) -> Dict:
        with self.lock:
            filtered_records = self.records
            if function_name:
                filtered_records = [r for r in self.records if r['function_name'] == function_name]
            
            if not filtered_records:
                return {}
            
            times = [r['elapsed_time'] for r in filtered_records]
            return {
                'count': len(times),
                'total_time': sum(times),
                'avg_time': sum(times) / len(times),
                'min_time': min(times),
                'max_time': max(times),
                'function_name': function_name or 'all'
            }
    
    def print_summary(self):
        with self.lock:
            if not self.records:
                print("没有耗时记录")
                return
            
            print("\n========== 耗时统计摘要 ==========")
            function_groups = {}
            for record in self.records:
                func_name = record['function_name']
                if func_name not in function_groups:
                    function_groups[func_name] = []
                function_groups[func_name].append(record['elapsed_time'])
            
            for func_name, times in sorted(function_groups.items()):
                print(f"{func_name}:")
                print(f"  调用次数: {len(times)}")
                print(f"  总耗时: {sum(times):.4f}s")
                print(f"  平均耗时: {sum(times)/len(times):.4f}s")
                print(f"  最短耗时: {min(times):.4f}s")
                print(f"  最长耗时: {max(times):.4f}s")
            print("=" * 40)

timer_manager = TimerManager()

def time_it(function_name: str = None, iteration: int = None, extra_info: str = None):
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            name = function_name or func.__name__
            iter_num = iteration or kwargs.get('iteration')
            info = extra_info
            
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                elapsed_time = time.time() - start_time
                timer_manager.record(name, elapsed_time, iter_num, info)
                print(f"[耗时] {name} 耗时: {elapsed_time:.4f}s")
        
        return wrapper
    return decorator

@contextmanager
def time_context(function_name: str, iteration: int = None, extra_info: str = None):
    start_time = time.time()
    try:
        yield
    finally:
        elapsed_time = time.time() - start_time
        timer_manager.record(function_name, elapsed_time, iteration, extra_info)
        print(f"[耗时] {function_name} 耗时: {elapsed_time:.4f}s")

@asynccontextmanager
async def async_time_context(function_name: str, iteration: int = None, extra_info: str = None):
    start_time = time.time()
    try:
        yield
    finally:
        elapsed_time = time.time() - start_time
        timer_manager.record(function_name, elapsed_time, iteration, extra_info)
        print(f"[耗时] {function_name} 耗时: {elapsed_time:.4f}s")

def async_time_it(function_name: str = None, iteration: int = None, extra_info: str = None):
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            name = function_name or func.__name__
            iter_num = iteration or kwargs.get('iteration')
            info = extra_info
            
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                elapsed_time = time.time() - start_time
                timer_manager.record(name, elapsed_time, iter_num, info)
                print(f"[耗时] {name} 耗时: {elapsed_time:.4f}s")
        
        return wrapper
    return decorator
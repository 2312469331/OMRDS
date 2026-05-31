# utils/logger.py
import logging
from pathlib import Path
from config import LOG_DIR, LOG_LEVEL

def setup_logger(name: str, log_file: Path = None):
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, LOG_LEVEL))
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # 控制台输出
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)
    
    # 文件输出：确保 log_file 是 Path 对象
    if log_file is None:
        log_file = LOG_DIR / f"{name}.log"
    else:
        # 如果是字符串，转换为 Path
        if not isinstance(log_file, Path):
            log_file = Path(log_file)
    
    log_file.parent.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    

    
    return logger
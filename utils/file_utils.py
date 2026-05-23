# utils/file_utils.py
import os
import errno
from pathlib import Path

def ensure_dir(path: Path):
    """确保目录存在，若不存在则创建"""
    path.mkdir(parents=True, exist_ok=True)

def safe_remove(file_path: Path):
    """安全删除文件，不存在也不报错"""
    try:
        file_path.unlink()
    except FileNotFoundError:
        pass
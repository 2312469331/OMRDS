"""
Discovery 仿真模块
提供基于 Ansys Discovery 的体积计算功能
"""

from .simulator import (
    init_pool,
    shutdown_pool,
    run_batch_volume_calculation,
    DiscoveryPool
)

__all__ = [
    'init_pool',
    'shutdown_pool', 
    'run_batch_volume_calculation',
    'DiscoveryPool'
]
# test_async_doe.py
import asyncio
from apis.doe_api import run_doe_batch_async
from utils.logger import setup_logger

logger = setup_logger("test_async_doe")

async def main():
    """测试异步DOE"""
    logger.info("开始测试异步DOE")
    
    try:
        # 运行异步DOE
        results_df = await run_doe_batch_async(
            n_samples=10,  # 测试10个样本
            export_root=r"F:\code\solid\biye\OMRDS\src\system2\output\nx_export",
            n_workers=4
        )
        
        logger.info(f"测试完成，结果: {len(results_df)} 行")
        print(results_df.head())
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
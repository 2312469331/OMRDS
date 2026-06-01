import torch

def test_pytorch():
    print("=" * 50)
    print("PyTorch 环境测试")
    print("=" * 50)
    
    # 打印 PyTorch 版本
    print(f"PyTorch version: {torch.__version__}")
    
    # 检查 CUDA 是否可用
    print(f"CUDA available: {torch.cuda.is_available()}")
    
    if torch.cuda.is_available():
        # 打印 GPU 信息
        print(f"GPU name: {torch.cuda.get_device_name(0)}")
        print(f"GPU count: {torch.cuda.device_count()}")
        print(f"CUDA version: {torch.version.cuda}")
        
        # 测试 GPU 计算
        device = torch.device("cuda")
        x = torch.randn(1000, 1000).to(device)
        y = torch.randn(1000, 1000).to(device)
        z = torch.matmul(x, y)
        print(f"GPU matrix multiplication test: {z.shape}")
    else:
        print("Warning: CUDA is not available, using CPU only")
        
        # 测试 CPU 计算
        x = torch.randn(1000, 1000)
        y = torch.randn(1000, 1000)
        z = torch.matmul(x, y)
        print(f"CPU matrix multiplication test: {z.shape}")
    
    print("=" * 50)
    print("测试完成")
    print("=" * 50)

if __name__ == "__main__":
    test_pytorch()
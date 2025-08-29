#!/usr/bin/env python3
"""
Test script to verify all dependencies are working in the local on-prem environment (Python 3.10).
"""

def test_imports():
    """Test all critical imports for the university verification system"""
    print("🔄 Testing Python 3.10 Local Environment Setup...")
    print("=" * 60)

    # Test Python version
    import sys
    print(f"✅ Python Version: {sys.version}")

    # Test FastAPI
    import fastapi
    print(f"✅ FastAPI: {fastapi.__version__}")

    # Test PyTorch
    import torch
    print(f"✅ PyTorch: {torch.__version__}")
    device = "GPU" if torch.cuda.is_available() else "CPU"
    print(f"   → Device: {device}")

    # Test torchvision
    import torchvision
    print(f"✅ TorchVision: {torchvision.__version__}")

    # Test OpenCV
    import cv2
    print(f"✅ OpenCV: {cv2.__version__}")

    # Test FaceNet-PyTorch
    from facenet_pytorch import MTCNN, InceptionResnetV1
    print("✅ FaceNet-PyTorch: Models imported successfully")

    # Local-only: no Firebase
    print("✅ Firebase Admin SDK: Not used (on-prem mode)")

    # Test other key libraries
    import numpy as np
    print(f"✅ NumPy: {np.__version__}")

    import pandas as pd
    print(f"✅ Pandas: {pd.__version__}")

    from PIL import Image
    print("✅ Pillow (PIL): Available")

    import uvicorn
    print("✅ Uvicorn: Available")

    # Test Ultralytics YOLO (optional heavy import but should work)
    from ultralytics import YOLO
    _ = YOLO  # reference to avoid linter removing import
    print("✅ Ultralytics: Available")

    # Test MediaPipe (pose module)
    import mediapipe as mp
    _ = mp.solutions.pose.Pose
    print("✅ MediaPipe: Available")

    print("=" * 60)
    print("🎉 ALL CORE DEPENDENCIES INSTALLED!")
    print("🚀 Your Python 3.10 local environment is ready!")
    print("=" * 60)

    print("\n📋 Next Steps:")
    print("1. Start backend server (run: python main.py)")
    print("2. Open docs at http://localhost:8000/docs")
    print("3. Use /violence/test-trigger to create a sample violation")

    return True

if __name__ == "__main__":
    success = test_imports()
    exit(0 if success else 1)

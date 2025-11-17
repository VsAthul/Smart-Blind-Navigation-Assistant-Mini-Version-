from ultralytics import YOLO
import os

def download_models():
    """Download required YOLO models"""
    print("Downloading YOLOv8n model...")
    model = YOLO('yolov8n.pt')
    print("Model downloaded successfully!")
    
    # Test the model
    print("Testing model...")
    results = model(['https://ultralytics.com/images/bus.jpg'])
    print("Model test completed!")

if __name__ == '__main__':
    download_models()
import cv2
import time

def test_camera():
    print("Testing camera with simple approach...")
    
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("❌ Cannot open camera")
        return False
    
    print("✅ Camera opened successfully")
    
    # Try to read frames for 5 seconds
    start_time = time.time()
    frame_count = 0
    
    while (time.time() - start_time) < 5:
        ret, frame = cap.read()
        
        if ret:
            frame_count += 1
            print(f"✅ Frame {frame_count}: {frame.shape}")
            cv2.imshow('Camera Test', frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        else:
            print("❌ Failed to grab frame")
            break
    
    cap.release()
    cv2.destroyAllWindows()
    print(f"Test completed: {frame_count} frames captured")
    return frame_count > 0

if __name__ == "__main__":
    test_camera()
import cv2
import torch
import numpy as np
import threading
import time
import logging
import os
import subprocess
from ultralytics import YOLO
from collections import deque

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SmartBlindAssistant:
    def __init__(self, model_name='yolov8n.pt'):
        # Initialize YOLO model
        try:
            self.model = YOLO(model_name)
            self.model.classes = [0, 1, 2, 3, 5, 6, 7, 8, 9]  # Common obstacles
            logger.info("YOLO model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise
        
        # Voice system - USING WORKING POWERSHELL SCRIPT APPROACH
        self.tts_enabled = True
        self.alert_cooldown = 3
        self.last_alert_time = 0
        
        # Camera
        self.cap = None
        self.is_running = False
        
        # Detection parameters
        self.detection_history = deque(maxlen=5)
        
        # Distance estimation
        self.known_widths = {
            'person': 0.5, 'chair': 0.4, 'car': 1.8, 'truck': 2.5,
            'motorcycle': 0.8, 'bicycle': 0.7
        }
        self.focal_length = 800
        
        logger.info("✅ Smart Blind Assistant initialized")
    
    def speak_alert(self, message):
        """Use PowerShell script approach that we confirmed WORKS"""
        if not self.tts_enabled or not message:
            return False
        
        def speak_thread():
            try:
                logger.info(f"🔊 SPEAKING: '{message}'")
                
                # Create a PowerShell script file (this worked in our test)
                ps_script = f'''
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speaker.Speak("{message}")
'''
                # Write to temporary file
                script_path = 'speak_temp.ps1'
                with open(script_path, 'w', encoding='utf-8') as f:
                    f.write(ps_script)
                
                # Execute the PowerShell script
                result = subprocess.run([
                    'powershell', 
                    '-ExecutionPolicy', 'Bypass', 
                    '-File', script_path
                ], capture_output=True, text=True, timeout=10)
                
                # Clean up
                if os.path.exists(script_path):
                    os.remove(script_path)
                
                if result.returncode == 0:
                    logger.info(f"✅ SUCCESS: Spoke '{message}'")
                else:
                    logger.error(f"❌ PowerShell error: {result.stderr}")
                    
            except subprocess.TimeoutExpired:
                logger.error("❌ Speech timeout")
            except Exception as e:
                logger.error(f"❌ Speech error: {e}")
        
        thread = threading.Thread(target=speak_thread)
        thread.daemon = True
        thread.start()
        return True
    
    def test_voice(self):
        """Test voice"""
        return self.speak_alert("Voice test successful")
    
    def initialize_camera(self):
        """Initialize camera"""
        try:
            if self.cap:
                self.cap.release()
            
            self.cap = cv2.VideoCapture(0)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            
            if not self.cap.isOpened():
                return False
            
            ret, frame = self.cap.read()
            return ret
            
        except Exception as e:
            logger.error(f"Camera error: {e}")
            return False
    
    def start_detection(self):
        """Start detection"""
        if not self.initialize_camera():
            return False
        
        self.is_running = True
        
        def detection_loop():
            logger.info("🚀 Detection started - Voice alerts ACTIVE")
            while self.is_running and self.cap and self.cap.isOpened():
                try:
                    ret, frame = self.cap.read()
                    if not ret:
                        continue
                    
                    # Process frame
                    detections, processed_frame = self.process_frame(frame)
                    
                    # Store results
                    self.detection_history.append({
                        'detections': detections,
                        'frame': processed_frame
                    })
                    
                    time.sleep(0.033)
                    
                except Exception as e:
                    logger.error(f"Detection error: {e}")
                    time.sleep(0.1)
        
        self.detection_thread = threading.Thread(target=detection_loop)
        self.detection_thread.daemon = True
        self.detection_thread.start()
        return True
    
    def process_frame(self, frame):
        """Process frame with voice alerts"""
        try:
            results = self.model(frame, verbose=False)
            
            detections = []
            annotated_frame = frame.copy()
            
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        confidence = box.conf[0].cpu().numpy()
                        class_id = int(box.cls[0].cpu().numpy())
                        class_name = self.model.names[class_id]
                        
                        if confidence < 0.6:
                            continue
                        
                        # Calculate position and distance
                        frame_width = frame.shape[1]
                        x_center = (x1 + x2) / 2
                        position = self.get_position_direction(x_center, frame_width)
                        box_width = x2 - x1
                        distance = self.calculate_distance(box_width, class_name)
                        
                        detection = {
                            'class_name': class_name,
                            'confidence': confidence,
                            'position': position,
                            'distance': distance,
                            'bbox': [x1, y1, x2, y2]
                        }
                        detections.append(detection)
                        
                        # Draw bounding box
                        color = (0, 255, 0) if distance and distance > 2.0 else (0, 0, 255)
                        cv2.rectangle(annotated_frame, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
                        
                        # Label
                        label = f"{class_name} {confidence:.1f}"
                        if distance:
                            label += f" | {distance}m"
                        cv2.putText(annotated_frame, label, (int(x1), int(y1-10)), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            # VOICE ALERTS - ACTIVE
            current_time = time.time()
            if (detections and 
                self.tts_enabled and 
                (current_time - self.last_alert_time) > self.alert_cooldown):
                
                # Use the most important detection
                detection = self.get_most_important_detection(detections)
                alert_msg = self.generate_alert(detection)
                
                if alert_msg:
                    logger.info(f"🎯 DETECTION ALERT: {alert_msg}")
                    self.speak_alert(alert_msg)
                    self.last_alert_time = current_time
            
            return detections, annotated_frame
            
        except Exception as e:
            logger.error(f"Process error: {e}")
            return [], frame
    
    def get_most_important_detection(self, detections):
        """Get the most important detection for alerting"""
        if not detections:
            return None
        
        # Priority: person > vehicles > other objects
        for detection in detections:
            if detection['class_name'] == 'person':
                return detection
        
        for detection in detections:
            if detection['class_name'] in ['car', 'truck', 'bus', 'motorcycle']:
                return detection
        
        return detections[0]  # Return first detection
    
    def generate_alert(self, detection):
        """Generate the exact voice alerts you wanted"""
        class_name = detection['class_name']
        position = detection['position']
        
        # Exact format you requested
        if class_name == 'person':
            if position == 'ahead':
                return "Person ahead"
            elif position == 'left':
                return "Person on left"
            else:  # right
                return "Person on right"
        
        elif class_name in ['car', 'truck', 'bus', 'motorcycle']:
            if position == 'ahead':
                return "Vehicle ahead"
            elif position == 'left':
                return "Vehicle on left"
            else:  # right
                return "Vehicle on right"
        
        else:  # All other objects
            if position == 'ahead':
                return "Object ahead"
            elif position == 'left':
                return "Object on left"
            else:  # right
                return "Object on right"
    
    def calculate_distance(self, box_width, object_class):
        """Estimate distance using bounding box size"""
        if object_class in self.known_widths and box_width > 0:
            known_width = self.known_widths[object_class]
            distance = (known_width * self.focal_length) / box_width
            return round(distance, 2)
        return None
    
    def get_position_direction(self, x_center, frame_width):
        """Determine object position"""
        third = frame_width / 3
        if x_center < third:
            return "left"
        elif x_center > 2 * third:
            return "right"
        else:
            return "ahead"
    
    def stop_detection(self):
        """Stop detection"""
        self.is_running = False
        if self.cap:
            self.cap.release()
        logger.info("🛑 Detection stopped")
    
    def get_latest_detections(self):
        """Get latest detections"""
        if self.detection_history:
            return self.detection_history[-1]
        return {'detections': [], 'frame': None}
    
    def toggle_voice(self):
        """Toggle voice"""
        self.tts_enabled = not self.tts_enabled
        status = "ENABLED" if self.tts_enabled else "DISABLED"
        logger.info(f"🔊 Voice alerts {status}")
        return self.tts_enabled
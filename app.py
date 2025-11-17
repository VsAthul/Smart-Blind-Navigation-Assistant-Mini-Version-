from flask import Flask, render_template, Response, jsonify, request
import cv2
import threading
import time
import logging
import numpy as np
from navigation_core import SmartBlindAssistant

app = Flask(__name__)
assistant = SmartBlindAssistant()

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global variables
current_frame = None
current_detections = []
frame_lock = threading.Lock()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

def generate_frames():
    """Generate video frames"""
    while True:
        with frame_lock:
            if current_frame is not None:
                # Convert frame to JPEG
                ret, buffer = cv2.imencode('.jpg', current_frame)
                frame_bytes = buffer.tobytes()
                
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            else:
                # Send placeholder
                placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(placeholder, "Click 'Start Detection'", (150, 240), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                ret, buffer = cv2.imencode('.jpg', placeholder)
                frame_bytes = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        
        time.sleep(0.033)

@app.route('/start_detection', methods=['POST'])
def start_detection():
    """Start detection"""
    global current_frame, current_detections
    
    try:
        success = assistant.start_detection()
        
        if success:
            # Start frame update thread
            def update_frames():
                global current_frame, current_detections
                while assistant.is_running:
                    latest = assistant.get_latest_detections()
                    if latest:
                        with frame_lock:
                            current_frame = latest['frame']
                            current_detections = latest['detections']
                    time.sleep(0.033)  # ~30 FPS
            
            thread = threading.Thread(target=update_frames)
            thread.daemon = True
            thread.start()
            
            return jsonify({'success': True, 'message': 'Detection started'})
        else:
            return jsonify({'success': False, 'message': 'Failed to start detection'})
            
    except Exception as e:
        logger.error(f"Start detection error: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/stop_detection', methods=['POST'])
def stop_detection():
    """Stop detection"""
    try:
        assistant.stop_detection()
        with frame_lock:
            current_frame = None
        return jsonify({'success': True, 'message': 'Detection stopped'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/toggle_voice', methods=['POST'])
def toggle_voice():
    """Toggle voice alerts"""
    try:
        voice_status = assistant.toggle_voice()
        return jsonify({'voice_enabled': voice_status})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/get_detections', methods=['GET'])
def get_detections():
    """Get current detections"""
    return jsonify({'detections': current_detections})

@app.route('/get_status', methods=['GET'])
def get_status():
    """Get system status"""
    return jsonify({
        'is_running': assistant.is_running,
        'voice_enabled': assistant.tts_enabled,
        'camera_connected': assistant.cap.isOpened() if assistant.cap else False
    })

@app.route('/force_alert', methods=['POST'])
def force_alert():
    """Force a voice alert for testing"""
    try:
        # Get the latest detections
        latest = assistant.get_latest_detections()
        if latest and latest['detections']:
            detection = latest['detections'][0]  # Use first detection
            alert_msg = assistant.generate_alert(detection)
            if alert_msg:
                assistant.speak_alert(alert_msg)
                return jsonify({'success': True, 'message': f'Forced alert: {alert_msg}'})
            else:
                return jsonify({'success': False, 'message': 'No alert generated from current detection'})
        else:
            # Create a test alert
            assistant.speak_alert("Test alert. Object on left")
            return jsonify({'success': True, 'message': 'Test alert spoken'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/test_object_detection', methods=['POST'])
def test_object_detection():
    """Test object detection with different scenarios"""
    try:
        test_scenarios = [
            {'class_name': 'person', 'distance': 2.0, 'position': 'ahead'},
            {'class_name': 'chair', 'distance': 1.5, 'position': 'left'},
            {'class_name': 'car', 'distance': 5.0, 'position': 'right'},
            {'class_name': 'bottle', 'distance': 0.8, 'position': 'ahead'},
        ]
        
        for scenario in test_scenarios:
            detection = {
                'class_name': scenario['class_name'],
                'confidence': 0.8,
                'position': scenario['position'],
                'distance': scenario['distance']
            }
            alert_msg = assistant.generate_alert(detection)
            if alert_msg:
                assistant.speak_alert(alert_msg)
                time.sleep(2)  # Wait between alerts
        
        return jsonify({'success': True, 'message': 'Object detection test completed'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/get_voice_status', methods=['GET'])
def get_voice_status():
    """Get detailed voice status"""
    return jsonify({
        'voice_enabled': assistant.tts_enabled,
        'engine_available': assistant.tts_engine is not None,
        'alert_cooldown': assistant.alert_cooldown
    })

@app.route('/test_voice', methods=['POST'])
def test_voice():
    """Test voice"""
    try:
        assistant.speak_alert("Test message. Voice is working!")
        return jsonify({'success': True, 'message': 'Voice test started'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

if __name__ == '__main__':
    logger.info("Starting Smart Blind Assistant...")
    app.run(debug=True, host='0.0.0.0', port=5000)
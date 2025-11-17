import subprocess
import os
import time

def test_powershell_tts():
    print("🎯 TESTING FIXED POWERSHELL TTS")
    print("=" * 50)
    
    test_messages = [
        "Person ahead",
        "Object on left", 
        "Vehicle on right",
        "Person on left",
        "Object ahead",
        "Vehicle on left"
    ]
    
    for i, message in enumerate(test_messages):
        print(f"\n🔊 Test {i+1}: '{message}'")
        
        # Create PowerShell script
        ps_script = f'''
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speaker.Speak("{message}")
'''
        
        # Write to file
        script_path = f'test_speak_{i}.ps1'
        with open(script_path, 'w') as f:
            f.write(ps_script)
        
        try:
            # Execute PowerShell
            result = subprocess.run([
                'powershell', 
                '-ExecutionPolicy', 'Bypass', 
                '-File', script_path
            ], capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                print(f"✅ SUCCESS: Should have spoken '{message}'")
            else:
                print(f"❌ FAILED: {result.stderr}")
                
        except Exception as e:
            print(f"❌ ERROR: {e}")
        finally:
            # Clean up
            if os.path.exists(script_path):
                os.remove(script_path)
        
        time.sleep(2)  # Wait between messages
    
    print("\n" + "=" * 50)
    print("🎯 TEST COMPLETED")

if __name__ == "__main__":
    test_powershell_tts()
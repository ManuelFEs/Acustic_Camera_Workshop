import serial
import struct
import sys
import time
import io
from pydub import AudioSegment

# Configuration
SERIAL_PORT = '/dev/ttyACM0'  # Default, can be overridden
BAUD_RATE = 250000
SAMPLE_RATE = 4000  # Adjusted for actual Arduino timing (was 8000)

def main():
    port = SERIAL_PORT
    if len(sys.argv) > 1:
        port = sys.argv[1]

    print(f"Connecting to {port} at {BAUD_RATE} baud...")
    
    try:
        ser = serial.Serial(port, BAUD_RATE)
        time.sleep(2)  # Wait for Arduino to reset
    except serial.SerialException as e:
        print(f"Error connecting to serial port: {e}")
        sys.exit(1)

    print("Recording... Press Ctrl+C to stop and save.")
    
    raw_samples = bytearray()

    try:
        while True:
            if ser.in_waiting >= 2:
                # Read 2 bytes (16-bit sample)
                data = ser.read(2)
                # Convert to integer (big-endian as sent by Arduino)
                sample_val = (data[0] << 8) | data[1]
                
                # Normalize 0-1023 to -32768 to 32767 (16-bit signed PCM)
                norm = sample_val / 1023.0
                pcm_val = int((norm * 65535) - 32768)
                
                # Pack as 16-bit signed little-endian
                packed_data = struct.pack('<h', pcm_val)
                raw_samples.extend(packed_data)
                
    except KeyboardInterrupt:
        print("\nStopping recording...")
    finally:
        ser.close()
        
        if len(raw_samples) > 0:
            print(f"Captured {len(raw_samples)} bytes of audio data.")
            print("Processing and saving to output.m4a...")
            
            try:
                # Create AudioSegment from raw data
                audio_segment = AudioSegment(
                    data=raw_samples,
                    sample_width=2,  # 16-bit = 2 bytes
                    frame_rate=SAMPLE_RATE,
                    channels=1
                )
                
                # Export to m4a
                audio_segment.export("output.m4a", format="mp4")
                print("Saved to output.m4a")
                
            except Exception as e:
                print(f"Error saving file: {e}")
                # Fallback: save raw wav
                try:
                    import wave
                    with wave.open("output.wav", "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(SAMPLE_RATE)
                        wf.writeframes(raw_samples)
                    print("Fallback: Saved to output.wav")
                except Exception as e2:
                    print(f"Error saving fallback wav: {e2}")

        else:
            print("No data captured.")

if __name__ == "__main__":
    main()

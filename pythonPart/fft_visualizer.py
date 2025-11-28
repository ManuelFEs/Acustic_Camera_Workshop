import serial
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import sys
import struct
import collections
import matplotlib

matplotlib.use('Qt5Agg')
# Configuration
SERIAL_PORT = '/dev/ttyACM0'
BAUD_RATE = 250000
SAMPLE_RATE = 4000  # Matches audio_receiver.py
BUFFER_SIZE = 1024  # Size of the window for FFT

# Initialize Serial
try:
    port = sys.argv[1] if len(sys.argv) > 1 else SERIAL_PORT
    ser = serial.Serial(port, BAUD_RATE)
    print(f"Connected to {port} at {BAUD_RATE} baud.")
except Exception as e:
    print(f"Error connecting to serial: {e}")
    sys.exit(1)

# Data buffer
data_buffer = collections.deque([0] * BUFFER_SIZE, maxlen=BUFFER_SIZE)

# Setup Plot
fig, ax = plt.subplots()
x_freq = np.fft.rfftfreq(BUFFER_SIZE, d=1/SAMPLE_RATE)
line, = ax.plot(x_freq, np.zeros(len(x_freq)))

ax.set_ylim(0, 1000)  # Adjust based on signal strength
ax.set_xlim(0, SAMPLE_RATE/2)
ax.set_xlabel('Frequency (Hz)')
ax.set_ylabel('Amplitude')
ax.set_title('Real-time FFT Audio Spectrum')

def update(frame):
    # Read all available data
    while ser.in_waiting >= 2:
        try:
            raw = ser.read(2)
            val = (raw[0] << 8) | raw[1]
            
            # Normalize to signed 16-bit (same logic as receiver)
            norm = val / 1023.0
            pcm_val = int((norm * 65535) - 32768)
            
            data_buffer.append(pcm_val)
        except:
            pass
    
    # Compute FFT
    if len(data_buffer) == BUFFER_SIZE:
        # Windowing (Hanning) to reduce spectral leakage
        windowed_data = np.array(data_buffer) * np.hanning(BUFFER_SIZE)
        fft_val = np.abs(np.fft.rfft(windowed_data)) / BUFFER_SIZE
        
        # Update plot
        line.set_ydata(fft_val)
        
        # Dynamic Y-axis adjustment (optional)
        # peak = np.max(fft_val)
        # if peak > ax.get_ylim()[1]:
        #     ax.set_ylim(0, peak * 1.2)
            
    return line,

ani = FuncAnimation(fig, update, interval=50, blit=True)

try:
    plt.show()
except KeyboardInterrupt:
    print("Exiting...")
finally:
    ser.close()

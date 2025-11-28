import serial
import numpy as np
import matplotlib
matplotlib.use('Qt5Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import sys
import collections

# Configuration
SERIAL_PORT = '/dev/ttyACM0'
BAUD_RATE = 250000
SAMPLE_RATE = 4000
BUFFER_SIZE = 1024
RANGE_SIZE = 200 # Range of the FFT HZ
START_FREQ = 900 # Start of the FFT RANGE

# Initialize Serial
try:
    port = sys.argv[1] if len(sys.argv) > 1 else SERIAL_PORT
    ser = serial.Serial(port, BAUD_RATE)
    print(f"Connected to {port} at {BAUD_RATE} baud.")
except Exception as e:
    print(f"Error connecting to serial: {e}")
    sys.exit(1)

# Data buffers
mic1_buffer = collections.deque([0] * BUFFER_SIZE, maxlen=BUFFER_SIZE)
mic2_buffer = collections.deque([0] * BUFFER_SIZE, maxlen=BUFFER_SIZE)

# Setup Plot
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
plt.subplots_adjust(hspace=0.4)

x_freq = np.fft.rfftfreq(BUFFER_SIZE, d=1/SAMPLE_RATE)

# Mic 1 Plot
line1, = ax1.plot(x_freq, np.zeros(len(x_freq)), color='blue')
ax1.set_ylim(0, 1000)
ax1.set_xlim(0, SAMPLE_RATE/2)
ax1.set_title('Mic 1 FFT')
ax1.set_ylabel('Amplitude')

# Mic 2 Plot
line2, = ax2.plot(x_freq, np.zeros(len(x_freq)), color='orange')
ax2.set_ylim(0, 1000)
ax2.set_xlim(0, SAMPLE_RATE/2)
ax2.set_title('Mic 2 FFT')
ax2.set_ylabel('Amplitude')
ax2.set_xlabel('Frequency (Hz)')

# Status Text
status_text = fig.text(0.5, 0.95, "Initializing...", ha='center', fontsize=14, weight='bold')

def update(frame):
    # Read all available data (4 bytes per frame)
    while ser.in_waiting >= 4:
        try:
            raw = ser.read(4)
            
            # Mic 1
            val1 = (raw[0] << 8) | raw[1]
            norm1 = val1 / 1023.0
            pcm1 = int((norm1 * 65535) - 32768)
            mic1_buffer.append(pcm1)
            
            # Mic 2
            val2 = (raw[2] << 8) | raw[3]
            norm2 = val2 / 1023.0
            pcm2 = int((norm2 * 65535) - 32768)
            mic2_buffer.append(pcm2)
            
        except:
            pass
    
    # Compute FFTs
    if len(mic1_buffer) == BUFFER_SIZE:
        window = np.hanning(BUFFER_SIZE)
        
        # Mic 1
        data1 = np.array(mic1_buffer) * window
        fft1 = np.abs(np.fft.rfft(data1)) / BUFFER_SIZE
        line1.set_ydata(fft1)
        
        # Mic 2
        data2 = np.array(mic2_buffer) * window
        fft2 = np.abs(np.fft.rfft(data2)) / BUFFER_SIZE
        line2.set_ydata(fft2)
        
        # Compare Amplitude in specific frequency range
        # Find the indices corresponding to START_FREQ and START_FREQ + RANGE_SIZE
        end_freq = START_FREQ + RANGE_SIZE
        freq_mask = (x_freq >= START_FREQ) & (x_freq <= end_freq)
        
        # Sum the FFT amplitudes in the target frequency range
        amp1 = np.sum(fft1[freq_mask])
        amp2 = np.sum(fft2[freq_mask])
        
        if amp1 > amp2 * 1.1: # 10% hysteresis
            status_text.set_text(f"MIC 1 IS LOUDER ({int(amp1)} vs {int(amp2)}) [{START_FREQ}-{end_freq} Hz]")
            status_text.set_color('blue')
        elif amp2 > amp1 * 1.1:
            status_text.set_text(f"MIC 2 IS LOUDER ({int(amp2)} vs {int(amp1)}) [{START_FREQ}-{end_freq} Hz]")
            status_text.set_color('orange')
        else:
            status_text.set_text(f"BALANCED ({int(amp1)} vs {int(amp2)}) [{START_FREQ}-{end_freq} Hz]")
            status_text.set_color('black')
            
    return line1, line2, status_text

ani = FuncAnimation(fig, update, interval=50, blit=False, cache_frame_data=False)

try:
    plt.show()
except KeyboardInterrupt:
    print("Exiting...")
finally:
    ser.close()

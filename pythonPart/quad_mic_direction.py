import serial
import numpy as np
import matplotlib
matplotlib.use('Qt5Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Slider
import sys
import collections

# Configuration
SERIAL_PORT = '/dev/ttyACM0'
BAUD_RATE = 250000
SAMPLE_RATE = 1000 # Adjusted to match actual Arduino speed (approx 1kHz)
BUFFER_SIZE = 512
START_FREQ = 230 # Target 500 Hz signal
RANGE_SIZE = 50 

# Initialize Serial
try:
    port = sys.argv[1] if len(sys.argv) > 1 else SERIAL_PORT
    ser = serial.Serial(port, BAUD_RATE)
    print(f"Connected to {port} at {BAUD_RATE} baud.")
except Exception as e:
    print(f"Error connecting to serial: {e}")
    sys.exit(1)

# Data buffers
buffers = [collections.deque([0] * BUFFER_SIZE, maxlen=BUFFER_SIZE) for _ in range(4)]

# Setup Plot with GridSpec
fig = plt.figure(figsize=(12, 9))
plt.subplots_adjust(bottom=0.25)
gs = fig.add_gridspec(2, 2)

# Direction Plot (Left Half)
ax_dir = fig.add_subplot(gs[:, 0])
ax_dir.set_xlim(-1.5, 1.5)
ax_dir.set_ylim(-1.5, 1.5)
ax_dir.set_aspect('equal')
ax_dir.axis('off')
ax_dir.set_title("Sound Direction")

# FFT Plots (Right Half - 2x2 grid)
gs_right = gs[:, 1].subgridspec(2, 2)
ax_fft = [
    fig.add_subplot(gs_right[0, 0]), # Mic 1 (TL)
    fig.add_subplot(gs_right[0, 1]), # Mic 2 (TR)
    fig.add_subplot(gs_right[1, 0]), # Mic 3 (BL)
    fig.add_subplot(gs_right[1, 1])  # Mic 4 (BR)
]

# Mic positions (Top-Left, Top-Right, Bottom-Left, Bottom-Right)
positions = [(-1, 1), (1, 1), (-1, -1), (1, -1)]
labels = ['Mic 1', 'Mic 2', 'Mic 3', 'Mic 4']
circles = []

# Setup Direction Visuals
for pos, label in zip(positions, labels):
    circle = matplotlib.patches.Circle(pos, 0.3, color='gray', alpha=0.5)
    ax_dir.add_patch(circle)
    circles.append(circle)
    ax_dir.text(pos[0], pos[1], label, ha='center', va='center', fontweight='bold')

arrow = ax_dir.arrow(0, 0, 0, 0, head_width=0.1, head_length=0.1, fc='blue', ec='blue')
status_text = ax_dir.text(0, 0, "Listening...", ha='center', va='center', fontsize=12, bbox=dict(facecolor='white', alpha=0.8))

# Setup FFT Visuals
fft_lines = []
x_freq = np.fft.rfftfreq(BUFFER_SIZE, d=1/SAMPLE_RATE)
freq_mask = (x_freq >= START_FREQ) & (x_freq <= (START_FREQ + RANGE_SIZE))

for i, ax in enumerate(ax_fft):
    line, = ax.plot(x_freq, np.zeros(len(x_freq)))
    fft_lines.append(line)
    ax.set_title(f"Mic {i+1} FFT")
    ax.set_ylim(0, 500) # Adjust based on expected amplitude
    ax.set_xlim(200, SAMPLE_RATE/2)
    if i >= 2: ax.set_xlabel("Hz")

def update(frame):
    global arrow
    
    # Read all available data (8 bytes per frame)
    while ser.in_waiting >= 8:
        try:
            raw = ser.read(8)
            for i in range(4):
                val = (raw[i*2] << 8) | raw[i*2+1]
                norm = val / 1023.0
                pcm = int((norm * 65535) - 32768)
                buffers[i].append(pcm)
        except:
            pass
    
    # Compute Amplitudes & Update FFTs
    amps = []
    if len(buffers[0]) == BUFFER_SIZE:
        window = np.hanning(BUFFER_SIZE)
        for i in range(4):
            data = np.array(buffers[i]) * window
            fft = np.abs(np.fft.rfft(data)) / BUFFER_SIZE
            
            # Update FFT Plot
            fft_lines[i].set_ydata(fft)
            
            # Calculate Amp for Direction
            amp = np.sum(fft[freq_mask])
            amps.append(amp)
            
        # Normalize amplitudes for color intensity (0 to 1)
        max_amp = max(amps) if max(amps) > 0 else 1
        norm_amps = [a / max_amp for a in amps]
        
        # Update Circle Colors
        for i, circle in enumerate(circles):
            circle.set_color((norm_amps[i], 0, 0))
            circle.set_alpha(0.5 + 0.5 * norm_amps[i])
            
        # Calculate Vector Sum for Direction
        vec_x = sum(amps[i] * positions[i][0] for i in range(4))
        vec_y = sum(amps[i] * positions[i][1] for i in range(4))
        
        # Normalize vector length
        mag = np.sqrt(vec_x**2 + vec_y**2)
        if mag > 0:
            vec_x /= mag
            vec_y /= mag
            
        # Update Arrow
        arrow.remove()
        arrow = ax_dir.arrow(0, 0, vec_x, vec_y, head_width=0.1, head_length=0.1, fc='blue', ec='blue', width=0.02)
        
        status_text.set_text(f"Max Amp: {int(max_amp)}")

    return circles + [arrow, status_text] + fft_lines

# Slider Axes
ax_freq = plt.axes([0.25, 0.1, 0.65, 0.03], facecolor='lightgoldenrodyellow')
ax_range = plt.axes([0.25, 0.05, 0.65, 0.03], facecolor='lightgoldenrodyellow')

slider_freq = Slider(ax_freq, 'Start Freq', 0, SAMPLE_RATE/2, valinit=START_FREQ, valstep=1)
slider_range = Slider(ax_range, 'Range Size', 1, 200, valinit=RANGE_SIZE, valstep=1)

def update_sliders(val):
    global START_FREQ, RANGE_SIZE, freq_mask
    START_FREQ = slider_freq.val
    RANGE_SIZE = slider_range.val
    # Recompute mask
    freq_mask = (x_freq >= START_FREQ) & (x_freq <= (START_FREQ + RANGE_SIZE))

slider_freq.on_changed(update_sliders)
slider_range.on_changed(update_sliders)

ani = FuncAnimation(fig, update, interval=50, blit=False, cache_frame_data=False)

try:
    plt.show()
except KeyboardInterrupt:
    print("Exiting...")
finally:
    ser.close()

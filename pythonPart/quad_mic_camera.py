import serial
import numpy as np
import matplotlib
matplotlib.use('Qt5Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Slider
import cv2
import sys
import argparse
import collections
import urllib.request
import re
import time
import threading

# Configuration
SERIAL_PORT = '/dev/ttyACM0'
BAUD_RATE = 250000
SAMPLE_RATE = 1000 # Adjusted to match actual Arduino speed (approx 1kHz)
BUFFER_SIZE = 512
START_FREQ = 230 # Target 500 Hz signal
RANGE_SIZE = 50 
ip_camera = '192.168.0.8'
port_camera = 4747
url_camera = f"http://{ip_camera}:{port_camera}/video"

# Initialize Serial
# Initialize Serial and Camera
parser = argparse.ArgumentParser()
parser.add_argument('--port', default=SERIAL_PORT, help='Serial port')
parser.add_argument('--camera', default=url_camera, help='Camera URL (e.g. http://ip:4747/video)')
args = parser.parse_args()

try:
    ser = serial.Serial(args.port, BAUD_RATE)
    print(f"Connected to {args.port} at {BAUD_RATE} baud.")
except Exception as e:
    print(f"Error connecting to serial: {e}")
    sys.exit(1)

def find_stream_url(base_url):
    """Try to find the actual stream URL from the base URL."""
    print(f"Probing {base_url} for video stream...")
    
    # List of common suffixes to try
    suffixes = [
        '/video',
        '/mjpegfeed',
        '/?action=stream',
        '/video.mjpg',
        '/videofeed',
        '/stream'
    ]
    
    # 1. Try the base URL directly (in case it IS the stream)
    candidates = [base_url] + [base_url.rstrip('/') + s for s in suffixes]
    
    # 2. Try to fetch HTML and look for img src or video src
    try:
        print(f"Fetching {base_url} to look for embedded streams...")
        with urllib.request.urlopen(base_url, timeout=2) as response:
            html = response.read().decode('utf-8', errors='ignore')
            # Look for <img src="..."> patterns which often hold mjpeg streams
            imgs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html)
            for img in imgs:
                if not img.startswith('http'):
                    # Handle relative URLs
                    if img.startswith('/'):
                        img = base_url.rstrip('/') + img
                    else:
                        img = base_url.rstrip('/') + '/' + img
                print(f"Found embedded image source: {img}")
                candidates.append(img)
    except Exception as e:
        print(f"Could not scrape {base_url}: {e}")

    # 3. Test candidates with OpenCV
    for url in candidates:
        print(f"Testing stream URL: {url}")
        cap = cv2.VideoCapture(url)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                print(f"Success! Connected to {url}")
                cap.release()
                return url
            cap.release()
    
    return None

class CameraStream:
    def __init__(self, url):
        self.url = url
        self.cap = cv2.VideoCapture(url)
        self.ret = False
        self.frame = None
        self.stopped = False
        self.lock = threading.Lock()
        
        if self.cap.isOpened():
            self.ret, self.frame = self.cap.read()
            # Start background frame reading
            self.t = threading.Thread(target=self.update_frame, args=())
            self.t.daemon = True
            self.t.start()

    def update_frame(self):
        while not self.stopped:
            if self.cap.isOpened():
                ret, frame = self.cap.read()
                with self.lock:
                    self.ret = ret
                    self.frame = frame
            else:
                time.sleep(0.1)

    def read(self):
        with self.lock:
            return self.ret, self.frame

    def release(self):
        self.stopped = True
        if self.t.is_alive():
            self.t.join()
        self.cap.release()
        
    def isOpened(self):
        return self.cap.isOpened()

# Try to connect
final_url = args.camera
# Use CameraStream instead of direct VideoCapture
camera_stream = CameraStream(final_url)

if not camera_stream.isOpened() or not camera_stream.read()[0]:
    print(f"Direct connection to {final_url} failed. Attempting to discover stream URL...")
    camera_stream.release() # Release failed attempt
    discovered = find_stream_url(final_url)
    if discovered:
        final_url = discovered
        camera_stream = CameraStream(final_url)

if not camera_stream.isOpened():
    print(f"Error: Could not connect to camera at {args.camera} or any discovered endpoints.")
else:
    print(f"Camera connected successfully at {final_url}")



# Data buffers
buffers = [collections.deque([0] * BUFFER_SIZE, maxlen=BUFFER_SIZE) for _ in range(4)]

# Setup Plot with GridSpec
fig = plt.figure(figsize=(12, 9))
plt.subplots_adjust(bottom=0.25)
gs = fig.add_gridspec(2, 2)

# Direction Plot (Left Half)
# Direction Plot (Left Half)
ax_dir = fig.add_subplot(gs[:, 0])
# Setup Camera Image Placeholder
# We use extent to map the image to the coordinate system [-1.5, 1.5]
im_display = ax_dir.imshow(np.zeros((480, 640, 3)), extent=[-1.5, 1.5, -1.5, 1.5], origin='upper')
ax_dir.set_xlim(-1.5, 1.5)
ax_dir.set_ylim(-1.5, 1.5)
ax_dir.set_aspect('equal')
ax_dir.axis('off')
ax_dir.set_title("Sound Source Heatmap")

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

arrow = ax_dir.arrow(0, 0, 0, 0, head_width=0.1, head_length=0.1, fc='blue', ec='blue', alpha=1.0   )
# Heatmap blob
heat_blob = matplotlib.patches.Circle((0, 0), 0.4, color='red', alpha=0.0) # Start invisible
ax_dir.add_patch(heat_blob)
status_text = ax_dir.text(0, 0, "Listening...", ha='center', va='center', fontsize=12, bbox=dict(facecolor='white', alpha=0.8))

# Setup FFT Visuals
fft_lines = []
x_freq = np.fft.rfftfreq(BUFFER_SIZE, d=1/SAMPLE_RATE)
freq_mask = (x_freq >= START_FREQ) & (x_freq <= (START_FREQ + RANGE_SIZE))

for i, ax in enumerate(ax_fft):
    line, = ax.plot(x_freq, np.zeros(len(x_freq)))
    fft_lines.append(line)
    ax.set_title(f"Mic {i+1} FFT")
    ax.set_ylim(0, 300) # Adjust based on expected amplitude
    ax.set_xlim(200, SAMPLE_RATE/2)
    ax.set_ylabel("Amplitude")
    if i >= 2: ax.set_xlabel("Hz")

def update(frame):
    global arrow
    
    # Update Camera Feed
    if camera_stream.isOpened():
        ret, cam_frame = camera_stream.read()
        if ret and cam_frame is not None:
            # Convert BGR to RGB
            cam_frame = cv2.cvtColor(cam_frame, cv2.COLOR_BGR2RGB)
            # Flip horizontally (mirror)
            #cam_frame = cv2.flip(cam_frame, 1)
            # Flip vertically
            cam_frame = cv2.flip(cam_frame, 0)
            im_display.set_data(cam_frame)

    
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
            #circle.set_color((norm_amps[i], 0, 0))
            circle.set_alpha(0.2)
            
        # Calculate Weighted Average (Centroid) for Direction
        total_amp = sum(amps)
        if total_amp > 0:
            vec_x = sum(amps[i] * positions[i][0] for i in range(4)) / total_amp
            vec_y = sum(amps[i] * positions[i][1] for i in range(4)) / total_amp
            # Scale up slightly to reach corners if needed, or keep as is for true centroid
            # vec_x *= 1.2 
            # vec_y *= 1.2
        else:
            vec_x, vec_y = 0, 0
            
        # Update Arrow (Hidden by user preference, but logic remains)
        arrow.remove()
        arrow = ax_dir.arrow(0, 0, vec_x, vec_y, head_width=0.1, head_length=0.1, fc='blue', ec='blue', width=0.02, alpha=0.0)
        
        # Update Heatmap Blob
        heat_blob.center = (vec_x, vec_y)
        # Intensity based on max_amp (normalized)
        intensity = min(1.0, max_amp / 500.0) # Rough scaling
        heat_blob.set_alpha(0.6 * intensity)
        heat_blob.set_radius(0.3 + 0.2 * intensity)
        
        status_text.set_text(f"Max Amp: {int(max_amp)}")

    return circles + [arrow, status_text, im_display, heat_blob] + fft_lines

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
    if 'camera_stream' in locals():
        camera_stream.release()

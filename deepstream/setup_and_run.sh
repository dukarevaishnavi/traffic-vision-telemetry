#!/usr/bin/env bash
set -euo pipefail

echo "=== [1/4] Checking NVIDIA GPU & DeepStream ==="
nvidia-smi || { echo "NVIDIA GPU not found!"; exit 1; }
deepstream-app --version || echo "DeepStream CLI not in PATH yet; check /opt/nvidia/deepstream/deepstream"

echo "=== [2/4] Setting up PostgreSQL ==="
sudo apt-get update -y
sudo apt-get install -y postgresql postgresql-contrib ffmpeg wget
sudo service postgresql start

sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'postgres';"
sudo -u postgres psql -c "CREATE DATABASE vehicle_analytics;" || true
sudo -u postgres psql -d vehicle_analytics -c "
CREATE TABLE IF NOT EXISTS vehicle_events (
    id SERIAL PRIMARY KEY,
    vehicle_id INT NOT NULL,
    vehicle_type VARCHAR(50) NOT NULL,
    color VARCHAR(50) NOT NULL,
    direction VARCHAR(10) NOT NULL,
    timestamp TIMESTAMP DEFAULT NOW()
);"

echo "=== [3/4] Downloading MediaMTX (Linux amd64) ==="
mkdir -p /tmp/mediamtx && cd /tmp/mediamtx
if [ ! -f mediamtx ]; then
  wget -q https://github.com/bluenviron/mediamtx/releases/latest/download/mediamtx_v1.9.3_linux_amd64.tar.gz -O mediamtx.tar.gz || \
  wget -q https://github.com/bluenviron/mediamtx/releases/download/v1.9.0/mediamtx_v1.9.0_linux_amd64.tar.gz -O mediamtx.tar.gz
  tar -xzf mediamtx.tar.gz
fi

echo "=== [4/4] Ready to Run ==="
echo "1. Start MediaMTX:   /tmp/mediamtx/mediamtx &"
echo "2. Stream MP4:       ffmpeg -re -stream_loop -1 -i traffic.mp4 -c copy -f rtsp rtsp://localhost:8554/traffic &"
echo "3. Run DeepStream:   python3 deepstream/deepstream_pipeline.py"
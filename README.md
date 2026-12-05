# Real-Time Vehicle Analytics Pipeline

A real-time vehicle analytics system that processes traffic video, detects and tracks vehicles, classifies vehicle colors, identifies vehicle movement direction, and stores vehicle events in a PostgreSQL database.

The project uses YOLOv8 for vehicle detection, OpenCV for video processing, MediaMTX for RTSP video streaming, FastAPI for backend APIs, PostgreSQL for data storage, and React.js for the analytics dashboard.

---

## 1. Project Overview

The system processes traffic video through the following workflow:

1. A traffic video is loaded.
2. FFmpeg streams the video to MediaMTX using RTSP over TCP.
3. The Python computer vision pipeline reads the RTSP stream.
4. YOLOv8 detects vehicles.
5. The tracking algorithm assigns IDs to detected vehicles.
6. Vehicle color is classified.
7. A virtual counting line determines whether a vehicle moves IN or OUT.
8. Vehicle events are stored in PostgreSQL.
9. FastAPI retrieves analytics and event information from PostgreSQL.
10. The React dashboard displays live video stream, vehicle statistics, and recent events.

### System Architecture

              TRAFFIC VIDEO
                    |
                    v
                  FFmpeg
                    |
                    v
                 MediaMTX
               RTSP :8554
                    |
                    v
          Python Vision Pipeline
                    |
             YOLOv8 Detection
                    |
             Vehicle Tracking
                    |
             Color Classification
                    |
             IN / OUT Detection
                    |
                    v
                PostgreSQL
                Port 5432
                    |
                    v
                 FastAPI
                Port 8000
                    |
                    v
              React Dashboard
                Port 5173

---

## 2. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main computer vision processing |
| YOLOv8 | Vehicle detection |
| OpenCV | Video capture and image processing |
| MediaMTX | RTSP video streaming |
| FFmpeg | Sends traffic video to RTSP |
| PostgreSQL | Stores vehicle events |
| Docker | Runs PostgreSQL |
| FastAPI | Backend REST API |
| React.js | Frontend dashboard |
| Vite | React development server |
| Ultralytics | YOLO model implementation |

---

## 3. Project Folder Structure

traffic-vision-telemetry/
│
├── backend/
│   ├── main.py
│   └── requirements.txt
│
├── deepstream/
│   ├── config_infer_primary.txt
│   ├── config_infer_secondary_color.txt
│   ├── config_nvdsanalytics.txt
│   ├── config_tracker_NvDCF.yml
│   ├── deepstream_pipeline.py
│   └── setup_and_run.sh
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   ├── index.css
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
│
├── mediamtx/
│   ├── mediamtx.exe
│   ├── mediamtx.yml
│   ├── traffic.mp4
│   ├── auto.crt
│   └── auto.key
│
├── pipeline/
│   └── vision_pipeline.py
│
├── start_clean.ps1
├── yolov8n.pt
├── check_db.py
├── README.md
└── .gitignore

---

## 4. Requirements

Install the following software before running the project:

- Windows 10/11
- Python 3.10 or compatible version
- Node.js and npm
- Docker Desktop
- Git
- FFmpeg (added to system PATH)

Check the installations:

    python --version
    node --version
    npm --version
    docker --version
    ffmpeg -version

---

## 5. Initial Setup (One-Time)

Open a PowerShell terminal in the project root folder (`<project-root>`).

### Step 1: Create & Activate Python Virtual Environment

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1

### Step 2: Install Python Dependencies

    python -m pip install --upgrade pip
    pip install -r backend\requirements.txt

### Step 3: Install Frontend Dependencies

    cd frontend
    npm install
    cd ..

---

## 6. PostgreSQL Database Setup

PostgreSQL runs inside Docker.

### First-Time Database Creation

Run this command only if the database container does not already exist:

    docker run --name vehicle-postgres -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=YOUR_DB_PASSWORD -e POSTGRES_DB=vehicle_analytics -p 5432:5432 -v vehicle_pgdata:/var/lib/postgresql/data -d postgres:16

Replace `YOUR_DB_PASSWORD` with your chosen password.

### Starting the Database

For subsequent runs:

    docker start vehicle-postgres
    docker ps

### Database Table

Create the `vehicle_events` table if it does not exist:

    docker exec -it vehicle-postgres psql -U postgres -d vehicle_analytics -c "CREATE TABLE IF NOT EXISTS vehicle_events (id SERIAL PRIMARY KEY, vehicle_id VARCHAR(100), vehicle_type VARCHAR(50), color VARCHAR(50), direction VARCHAR(10), timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"

---

## 7. Environment Configuration

Create a `.env` file in the project root:

    DB_HOST=localhost
    DB_PORT=5432
    DB_NAME=vehicle_analytics
    DB_USER=postgres
    DB_PASSWORD=YOUR_DB_PASSWORD
    RTSP_URL=rtsp://localhost:8554/traffic

> **Important:** Add `.env` to `.gitignore`. Never upload your database password to GitHub.

---

## 8. How to Run the Project

### Option A: Quick One-Command Startup (Recommended)

1. Start the PostgreSQL container:

    docker start vehicle-postgres

2. Run the portable startup script from the project root:

    powershell -ExecutionPolicy Bypass -File .\start_clean.ps1

This starts MediaMTX, FFmpeg, the Python Vision Pipeline, FastAPI Backend, and React Frontend in the background and automatically opens `http://localhost:5173` in your browser. Press `Ctrl + C` in the terminal to stop all services cleanly.

---

### Option B: Manual Startup (5 Separate Terminals)

Ensure PostgreSQL is running (`docker start vehicle-postgres`) before starting the terminals.

#### Terminal 1: Start MediaMTX RTSP Server

    cd <project-root>\mediamtx
    .\mediamtx.exe

#### Terminal 2: Start FFmpeg Video Streaming

    cd <project-root>
    ffmpeg -re -stream_loop -1 -i "mediamtx\traffic.mp4" -an -vf "scale=960:540,fps=10" -c:v libx264 -preset ultrafast -tune zerolatency -g 10 -f rtsp -rtsp_transport tcp rtsp://localhost:8554/traffic

#### Terminal 3: Run the Vehicle Detection Pipeline

    cd <project-root>
    .\.venv\Scripts\Activate.ps1
    $env:OPENCV_FFMPEG_CAPTURE_OPTIONS = "rtsp_transport;tcp"
    python pipeline\vision_pipeline.py

#### Terminal 4: Start FastAPI Backend

    cd <project-root>
    .\.venv\Scripts\Activate.ps1
    python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

#### Terminal 5: Start React Dashboard

    cd <project-root>\frontend
    npm run dev

Open `http://localhost:5173` in your browser.

---

## 9. API Endpoints

| Endpoint | Purpose |
|---|---|
| `/health` | Checks backend and database connectivity |
| `/api/summary` | Returns vehicle analytics |
| `/api/events` | Returns recent vehicle events |
| `/docs` | Opens interactive API documentation |

---

## 10. Useful Troubleshooting Commands

- **Check Docker:** `docker ps`
- **Restart PostgreSQL:** `docker restart vehicle-postgres`
- **Check Database Records:**

    docker exec -it vehicle-postgres psql -U postgres -d vehicle_analytics -c "SELECT * FROM vehicle_events ORDER BY id DESC LIMIT 10;"

- **Check RTSP Stream:**

    ffmpeg -rtsp_transport tcp -i rtsp://localhost:8554/traffic -t 10 -f null -

- **Check Backend Health:** `http://127.0.0.1:8000/health`
- **Check Frontend Dashboard:** `http://localhost:5173`

---

## 11. How to Stop the Project

- **If started with `start_clean.ps1`:** Press `Ctrl + C` in the running PowerShell terminal.
- **If started manually:** Press `Ctrl + C` in each of the 5 terminals in reverse order (Frontend → Backend → Vision Pipeline → FFmpeg → MediaMTX).
- **Stop PostgreSQL (optional):**

    docker stop vehicle-postgres

---

## 12. Hardware and DeepStream Notes

The current local development pipeline uses YOLOv8, OpenCV, and Python. The `deepstream/` folder contains NVIDIA DeepStream configuration and pipeline files, which require a compatible NVIDIA GPU environment to execute.

--
## 11. How to Stop the Project

Press `Ctrl + C` in the terminal running `.\start_clean.ps1` to stop the background services cleanly.

To stop PostgreSQL (optional):

    docker stop vehicle-postgres

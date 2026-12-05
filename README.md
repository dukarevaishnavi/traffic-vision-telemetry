# Real-Time Vehicle Analytics Pipeline

A real-time vehicle analytics system that processes traffic video, detects and tracks vehicles, classifies vehicle colors, identifies vehicle movement direction, and stores vehicle events in a PostgreSQL database.

The project uses YOLOv8 for vehicle detection, OpenCV for video processing, MediaMTX for RTSP video streaming, FastAPI for backend APIs, PostgreSQL for data storage, and React.js for the analytics dashboard.

---

## 1. Project Overview

The system processes traffic video through the following workflow:

1. A traffic video is loaded.
2. FFmpeg streams the video to MediaMTX using RTSP.
3. The Python computer vision pipeline reads the RTSP stream.
4. YOLOv8 detects vehicles.
5. The tracking algorithm assigns IDs to detected vehicles.
6. Vehicle color is classified.
7. A virtual counting line determines whether a vehicle moves IN or OUT.
8. Vehicle events are stored in PostgreSQL.
9. FastAPI retrieves analytics and event information from PostgreSQL.
10. The React dashboard displays vehicle statistics and recent events.

### System Architecture

```text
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
```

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

```text
real-time-vehicle-analytics-pipeline/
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
├── yolov8n.pt
├── check_db.py
├── README.md
└── .gitignore
```

---

## 4. Requirements

Install the following software before running the project:

- Windows 10/11
- Python 3.10 or compatible version
- Node.js and npm
- Docker Desktop
- Git
- FFmpeg

Check the installations:

```powershell
python --version
```

```powershell
node --version
```

```powershell
npm --version
```

```powershell
docker --version
```

```powershell
ffmpeg -version
```

---

## 5. Initial Setup

Open the project folder in VS Code.

Open a PowerShell terminal in the project root:

```powershell
cd E:\Vaishnavi\real-time-vehicle-analytics-pipeline
```

### Step 1: Create Python Virtual Environment

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 2: Install Python Dependencies

```powershell
python -m pip install --upgrade pip
```

```powershell
pip install -r backend\requirements.txt
```

### Step 3: Install Frontend Dependencies

Open a terminal:

```powershell
cd frontend
```

Install packages:

```powershell
npm install
```

Return to the project root when finished:

```powershell
cd ..
```

These installation steps normally need to be performed only once, unless dependencies change.

---

## 6. PostgreSQL Database Setup

PostgreSQL runs inside Docker.

### First-Time Database Creation

Run this command only if the database container does not already exist:

```powershell
docker run --name vehicle-postgres -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=YOUR_DB_PASSWORD -e POSTGRES_DB=vehicle_analytics -p 5432:5432 -v vehicle_pgdata:/var/lib/postgresql/data -d postgres:16
```

Replace `YOUR_DB_PASSWORD` with your chosen password.

### Starting the Database

For subsequent runs:

```powershell
docker start vehicle-postgres
```

Check whether the container is running:

```powershell
docker ps
```

### Database Table

The pipeline uses the following table:

`vehicle_events`

| Column | Description |
|---|---|
| id | Unique event ID |
| vehicle_id | Tracked vehicle ID |
| vehicle_type | Vehicle category |
| color | Detected vehicle color |
| direction | IN or OUT |
| timestamp | Event creation time |

The table can be created with:

```powershell
docker exec -it vehicle-postgres psql -U postgres -d vehicle_analytics -c "CREATE TABLE IF NOT EXISTS vehicle_events (id SERIAL PRIMARY KEY, vehicle_id VARCHAR(100), vehicle_type VARCHAR(50), color VARCHAR(50), direction VARCHAR(10), timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
```

---

## 7. Environment Configuration

Create a `.env` file in the project root.

Example:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=vehicle_analytics
DB_USER=postgres
DB_PASSWORD=YOUR_DB_PASSWORD

RTSP_URL=rtsp://localhost:8554/traffic
```

Use the same database password that you configured when creating the Docker container.

**Important:** Add `.env` to `.gitignore`. Never upload your database password to GitHub.

---

# 8. HOW TO RUN THE PROJECT

## Important: Startup Order

You need **5 terminals running simultaneously** in VS Code, plus the PostgreSQL Docker container running in the background.

Start the components in this order:

| Order | Terminal | Component | Purpose |
|---|---|---|---|
| 1 | Terminal 1 | MediaMTX | Receives RTSP video |
| 2 | Terminal 2 | FFmpeg | Sends traffic video to MediaMTX |
| 3 | Terminal 3 | Python Pipeline | Detects and tracks vehicles |
| 4 | Terminal 4 | FastAPI | Provides backend APIs |
| 5 | Terminal 5 | React | Displays analytics dashboard |

Before starting the five terminals, start PostgreSQL.

---

## TERMINAL 0: Start PostgreSQL

Open PowerShell:

```powershell
docker start vehicle-postgres
```

Verify:

```powershell
docker ps
```

PostgreSQL should be running on:

`localhost:5432`

This command exits after starting the container. PostgreSQL continues running in Docker.

---

## TERMINAL 1: Start MediaMTX

Open the first VS Code terminal.

Navigate to the MediaMTX folder:

```powershell
cd E:\Vaishnavi\real-time-vehicle-analytics-pipeline\mediamtx
```

Start MediaMTX:

```powershell
.\mediamtx.exe
```

MediaMTX starts the streaming server.

Important ports:

| Protocol | Port |
|---|---|
| RTSP | 8554 |
| HLS | 8888 |
| WebRTC | 8889 |

Expected output includes messages indicating that RTSP and HLS servers have started.

**Keep this terminal open.**

MediaMTX receives the video stream from FFmpeg and makes it available to other applications.

---

## TERMINAL 2: Start FFmpeg Video Streaming

Open the second VS Code terminal.

Navigate to the project root:

```powershell
cd E:\Vaishnavi\real-time-vehicle-analytics-pipeline
```

Run:

```powershell
ffmpeg -re -stream_loop -1 -i mediamtx/traffic.mp4 -vf "scale=1280:-2,fps=30" -c:v libx264 -preset veryfast -tune zerolatency -b:v 2500k -maxrate 2500k -bufsize 5000k -g 30 -pix_fmt yuv420p -an -rtsp_transport tcp -f rtsp rtsp://localhost:8554/traffic
```

### What does this command do?

- `-re`: Reads the video at approximately real-time speed.
- `-stream_loop -1`: Repeats the video continuously.
- `-i`: Specifies the input traffic video.
- `scale=1280:-2`: Resizes the video to 1280 pixels wide while preserving its aspect ratio.
- `fps=30`: Sets the output frame rate to 30 FPS.
- `libx264`: Encodes the video using H.264.
- `veryfast`: Uses a faster encoding preset.
- `zerolatency`: Reduces streaming delay.
- `rtsp_transport tcp`: Uses TCP transport.
- `rtsp://localhost:8554/traffic`: Publishes the stream to MediaMTX.

Your RTSP stream URL is:

```text
rtsp://localhost:8554/traffic
```

**Keep this terminal open.**

---

## TERMINAL 3: Run the Vehicle Detection Pipeline

Open the third VS Code terminal.

Navigate to the project root:

```powershell
cd E:\Vaishnavi\real-time-vehicle-analytics-pipeline
```

Activate the Python environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Run the vision pipeline:

```powershell
python pipeline\vision_pipeline.py
```

### What happens here?

The Python pipeline:

1. Connects to the RTSP stream.
2. Reads traffic video frames.
3. Uses YOLOv8 to detect vehicles.
4. Identifies vehicle classes such as:
   - Car
   - Motorcycle
   - Bus
   - Truck
5. Tracks vehicles using persistent tracking IDs.
6. Estimates vehicle colors.
7. Detects when vehicles cross the virtual counting line.
8. Determines IN or OUT direction.
9. Saves vehicle events into PostgreSQL.
10. Displays the annotated video in an OpenCV window.

### Expected Output

An OpenCV window titled:

`Vehicle Analytics Pipeline`

The video window displays:

- Traffic video
- Green vehicle bounding boxes
- Vehicle tracking IDs
- Vehicle types
- Yellow counting line
- IN count
- OUT count

Example:

```text
IN: 1    OUT: 3
```

The terminal may also display database messages:

```text
[DB SAVED] ID=1 | Type=motorcycle | Color=blue | Dir=IN
[DB SAVED] ID=2 | Type=car | Color=gray | Dir=OUT
```

**Keep this terminal and the OpenCV video window running.**

---

## TERMINAL 4: Start FastAPI Backend

Open the fourth VS Code terminal.

Navigate to the project root:

```powershell
cd E:\Vaishnavi\real-time-vehicle-analytics-pipeline
```

Activate the Python environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Start FastAPI:

```powershell
uvicorn backend.main:app --reload
```

The backend starts at:

```text
http://127.0.0.1:8000
```

### Available API Endpoints

| Endpoint | Purpose |
|---|---|
| `/health` | Checks backend and database connectivity |
| `/api/summary` | Returns vehicle analytics |
| `/api/events` | Returns recent vehicle events |
| `/docs` | Opens interactive API documentation |

Test the backend:

```text
http://127.0.0.1:8000/health
```

Expected response:

```json
{
  "status": "ok",
  "database": "vehicle_analytics"
}
```

View analytics:

```text
http://127.0.0.1:8000/api/summary
```

View vehicle events:

```text
http://127.0.0.1:8000/api/events
```

**Keep this terminal running.**

---

## TERMINAL 5: Start React Dashboard

Open the fifth VS Code terminal.

Navigate to the frontend:

```powershell
cd E:\Vaishnavi\real-time-vehicle-analytics-pipeline\frontend
```

Start the development server:

```powershell
npm run dev
```

Vite displays a local development URL, usually:

```text
http://localhost:5173
```

Open that address in your browser.

### Dashboard Features

The React dashboard displays:

- Total vehicle events
- Total vehicles IN
- Total vehicles OUT
- Vehicle-type statistics
- Detected vehicle-color statistics
- Recent vehicle events
- Event direction filters
- Vehicle-type filters
- Vehicle-color filters
- Automatic refresh and manual refresh

The dashboard retrieves information from FastAPI, which retrieves the data from PostgreSQL.

**Keep this terminal running.**

---

# 9. How the Complete System Works

Once all components are running:

### Video Ingestion

FFmpeg reads `traffic.mp4` and continuously publishes it to MediaMTX.

### Video Streaming

MediaMTX makes the traffic video available through RTSP.

### Vehicle Detection

The Python pipeline connects to the RTSP URL and uses YOLOv8 to identify vehicles.

### Vehicle Tracking

The tracking functionality assigns persistent IDs to detected vehicles to help prevent repeated counting.

### Color Classification

The pipeline estimates vehicle colors from detected vehicle regions.

### Vehicle Counting

A virtual horizontal line is drawn over the video.

When a tracked vehicle crosses the line, the pipeline determines its direction:

- IN
- OUT

### Database Storage

The detected vehicle event is saved in PostgreSQL.

### Backend Processing

FastAPI reads database records and provides analytics through REST APIs.

### Dashboard Visualization

React fetches the API data and displays vehicle counts, color statistics, vehicle types, and recent events.

---

# 10. Important: Video Window vs Dashboard

The current implementation displays the annotated video using an OpenCV window.

The React dashboard displays analytics and database events.

These are currently separate interfaces.

The dashboard does not yet embed the OpenCV detection window as a live video panel. That requires an additional video-stream publishing and frontend playback integration.

MediaMTX also provides an HLS endpoint that can be used for a browser video player.

---

# 11. Useful Troubleshooting Commands

### Check Docker

```powershell
docker ps
```

### Restart PostgreSQL

```powershell
docker restart vehicle-postgres
```

### Check PostgreSQL Database

```powershell
docker exec -it vehicle-postgres psql -U postgres -d vehicle_analytics -c "SELECT * FROM vehicle_events ORDER BY id DESC LIMIT 10;"
```

### Check RTSP Stream

```powershell
ffmpeg -rtsp_transport tcp -i rtsp://localhost:8554/traffic -t 10 -f null -
```

### Check Backend

Open:

```text
http://127.0.0.1:8000/health
```

### Check Frontend

Open:

```text
http://localhost:5173
```

### Common Problems

| Problem | Possible Solution |
|---|---|
| Docker is not running | Start Docker Desktop |
| PostgreSQL connection refused | Run `docker start vehicle-postgres` |
| RTSP connection failed | Start MediaMTX before FFmpeg |
| No video in OpenCV | Check whether FFmpeg is publishing the RTSP stream |
| No vehicle detections | Check YOLO model path and input video |
| Dashboard shows zero events | Check pipeline logs and PostgreSQL records |
| Backend does not start | Activate `.venv` and install requirements |
| Frontend does not start | Run `npm install` inside `frontend` |
| Port already in use | Stop the other process using that port |

---

# 12. How to Stop the Project

Stop the running components in the following order:

1. Stop the React server using `Ctrl + C` in Terminal 5.
2. Stop FastAPI using `Ctrl + C` in Terminal 4.
3. Close the OpenCV window and stop the Python pipeline in Terminal 3.
4. Stop FFmpeg using `Ctrl + C` in Terminal 2.
5. Stop MediaMTX using `Ctrl + C` in Terminal 1.

To stop PostgreSQL:

```powershell
docker stop vehicle-postgres
```

---

# 13. Hardware and DeepStream Notes

The current local development pipeline uses YOLOv8, OpenCV, and Python.

The laptop used for local development does not have an NVIDIA GPU, so the standard NVIDIA DeepStream GPU pipeline cannot be executed locally on that hardware.

The `deepstream/` folder contains DeepStream configuration and pipeline files, but their presence does not mean that the DeepStream pipeline has been successfully executed.

For the NVIDIA DeepStream implementation, a compatible NVIDIA GPU environment is required.

The current YOLOv8 pipeline is used for local development and testing of:

- RTSP video ingestion
- Vehicle detection
- Vehicle tracking
- Color estimation
- IN/OUT counting
- PostgreSQL event storage
- FastAPI backend
- React dashboard

---

# 14. Final Startup Checklist

Before demonstrating the project, verify the following:

- [ ] Docker Desktop is running.
- [ ] PostgreSQL container is running.
- [ ] MediaMTX is running.
- [ ] FFmpeg is publishing traffic video.
- [ ] RTSP stream is accessible.
- [ ] Python vehicle detection pipeline is running.
- [ ] OpenCV window displays vehicle detections.
- [ ] Vehicle IDs and bounding boxes are visible.
- [ ] IN/OUT counting is working.
- [ ] Vehicle events are being saved in PostgreSQL.
- [ ] FastAPI backend is running.
- [ ] Backend health endpoint returns successful status.
- [ ] React dashboard is running.
- [ ] Dashboard displays updated vehicle analytics.

---

## Project Summary

This project demonstrates a real-time vehicle analytics workflow using computer vision, video streaming, object tracking, database storage, backend APIs, and frontend visualization.

It combines video ingestion, vehicle detection, tracking, color estimation, directional counting, and event analytics into one integrated application.
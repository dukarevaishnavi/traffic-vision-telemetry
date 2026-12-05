# Vehicle Analytics Pipeline - Architecture

Video Source -> MediaMTX (RTSP) -> Vision Pipeline (Detection, Tracking, Color, Line-Crossing)
                                          |
                        +-----------------+-----------------+
                        v                                   v
           pipeline/latest_frame.jpg             PostgreSQL (vehicle_events)
                        |                                   |
                        +-----------------+-----------------+
                                          v
                           FastAPI Backend (backend/main.py)
                     (/api/summary, /api/sources, /api/events, /api/stream)
                                          |
                                          v
                         React Dashboard (frontend/src/App.jsx)

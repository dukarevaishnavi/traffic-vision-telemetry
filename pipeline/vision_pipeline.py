import os
import time
from datetime import datetime
import cv2
import numpy as np
import psycopg2
from ultralytics import YOLO

RTSP_URL = os.getenv("RTSP_URL", "rtsp://localhost:8554/traffic")
FALLBACK_VIDEO = os.getenv("FALLBACK_VIDEO", "")
SOURCE_LABEL = os.getenv("SOURCE_LABEL", "traffic_stream")
RUN_ID = os.getenv("RUN_ID") or datetime.now().strftime("%Y%m%d_%H%M%S")
SESSION_TAG = f"{SOURCE_LABEL}#{RUN_ID}"

VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
LINE_Y_RATIO = float(os.getenv("LINE_Y_RATIO", "0.55"))
LINE_BAND = int(os.getenv("LINE_BAND", "16"))
FRAME_WIDTH = int(os.getenv("FRAME_WIDTH", "640"))
FRAME_HEIGHT = int(os.getenv("FRAME_HEIGHT", "360"))
IMG_SIZE = int(os.getenv("IMG_SIZE", "512"))
CONF_THRES = float(os.getenv("CONF_THRES", "0.28"))
IOU_THRES = float(os.getenv("IOU_THRES", "0.50"))
MODEL_PATH = os.getenv("MODEL_PATH", "yolov8n.pt")
SHOW_OPENCV_WINDOW = os.getenv("SHOW_OPENCV_WINDOW", "0") == "1"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LATEST_FRAME_PATH = os.path.join(BASE_DIR, "latest_frame.jpg")
TMP_FRAME_PATH = os.path.join(BASE_DIR, "latest_frame.tmp.jpg")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "vehicle_analytics"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "vaish8485"),
}


def detect_color(bgr_crop: np.ndarray) -> str:
    if bgr_crop.size == 0:
        return "unknown"

    h, w, _ = bgr_crop.shape
    y1, y2 = int(h * 0.2), int(h * 0.8)
    x1, x2 = int(w * 0.2), int(w * 0.8)
    center_crop = bgr_crop[y1:y2, x1:x2]
    if center_crop.size == 0:
        center_crop = bgr_crop

    hsv = cv2.cvtColor(center_crop, cv2.COLOR_BGR2HSV)
    mean_h, mean_s, mean_v = cv2.mean(hsv)[:3]

    if mean_v < 55:
        return "black"
    if mean_s < 45 and mean_v > 175:
        return "white"
    if mean_s < 50:
        return "gray"
    if mean_h < 10 or mean_h >= 170:
        return "red"
    if 10 <= mean_h < 25:
        return "orange"
    if 25 <= mean_h < 35:
        return "yellow"
    if 35 <= mean_h < 85:
        return "green"
    if 85 <= mean_h < 130:
        return "blue"
    return "other"


def get_db_connection(existing_conn=None):
    if existing_conn is not None and existing_conn.closed == 0:
        return existing_conn
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


def ensure_schema(conn):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            ALTER TABLE vehicle_events
            ADD COLUMN IF NOT EXISTS source_label VARCHAR(120) DEFAULT 'legacy_data';
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_vehicle_events_source_label
            ON vehicle_events (source_label);
            """
        )
    conn.commit()


def insert_vehicle_event(
    conn,
    vehicle_id: int,
    vehicle_type: str,
    color: str,
    direction: str,
    source_label: str,
):
    query = """
        INSERT INTO vehicle_events (vehicle_id, vehicle_type, color, direction, source_label)
        VALUES (%s, %s, %s, %s, %s);
    """
    with conn.cursor() as cursor:
        cursor.execute(query, (vehicle_id, vehicle_type, color, direction, source_label))
    conn.commit()


def publish_frame(frame: np.ndarray):
    try:
        ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
        if ok:
            with open(TMP_FRAME_PATH, "wb") as f:
                f.write(buf.tobytes())
            os.replace(TMP_FRAME_PATH, LATEST_FRAME_PATH)
    except Exception:
        pass


def open_capture(source: str):
    if source.startswith("rtsp://"):
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|stimeout;5000000"
    cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 8000)
        if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
            cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 8000)
    return cap


def main():
    conn = get_db_connection()
    ensure_schema(conn)
    model = YOLO(MODEL_PATH)

    active_source = RTSP_URL
    cap = open_capture(active_source)

    if not cap.isOpened() and FALLBACK_VIDEO:
        print(f"RTSP unavailable, switching to fallback video: {FALLBACK_VIDEO}")
        active_source = FALLBACK_VIDEO
        cap = open_capture(active_source)

    if not cap.isOpened():
        print("Error: Could not open video/RTSP stream:", RTSP_URL)
        conn.close()
        return

    prev_centers = {}
    counted_ids = set()
    in_count = 0
    out_count = 0
    missed_frames = 0
    last_publish = 0.0

    print(f"Pipeline running on {active_source} | Session={SESSION_TAG}")

    try:
        while True:
            grabbed = cap.grab()
            if not grabbed:
                missed_frames += 1
                if missed_frames >= 12:
                    print("Stream interrupted or looped, reconnecting...")
                    cap.release()
                    time.sleep(1.0)
                    cap = open_capture(active_source)
                    missed_frames = 0
                continue

            ret, frame = cap.retrieve()
            if not ret or frame is None:
                missed_frames += 1
                continue

            missed_frames = 0
            frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT))
            frame_h, frame_w, _ = frame.shape
            line_y = int(frame_h * LINE_Y_RATIO)

            results = model.track(
                frame,
                persist=True,
                classes=list(VEHICLE_CLASSES.keys()),
                imgsz=IMG_SIZE,
                conf=CONF_THRES,
                iou=IOU_THRES,
                verbose=False,
            )

            cv2.line(frame, (0, line_y), (frame_w, line_y), (0, 255, 255), 2)
            cv2.putText(
                frame,
                f"IN: {in_count}  OUT: {out_count}  |  {SESSION_TAG}",
                (14, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (0, 255, 255),
                2,
            )

            active_ids = set()

            if results and results[0].boxes is not None and results[0].boxes.id is not None:
                boxes = results[0].boxes.xyxy.cpu().numpy()
                track_ids = results[0].boxes.id.int().cpu().tolist()
                cls_ids = results[0].boxes.cls.int().cpu().tolist()

                for box, track_id, cls_id in zip(boxes, track_ids, cls_ids):
                    active_ids.add(track_id)
                    x1, y1, x2, y2 = map(int, box)
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2
                    v_type = VEHICLE_CLASSES.get(cls_id, "vehicle")

                    if track_id in prev_centers and track_id not in counted_ids:
                        prev_cy = prev_centers[track_id]
                        direction = None

                        if prev_cy < (line_y - LINE_BAND) and cy >= (line_y - LINE_BAND):
                            direction = "IN"
                            in_count += 1
                        elif prev_cy > (line_y + LINE_BAND) and cy <= (line_y + LINE_BAND):
                            direction = "OUT"
                            out_count += 1

                        if direction:
                            crop = frame[max(0, y1):max(0, y2), max(0, x1):max(0, x2)]
                            color = detect_color(crop)
                            try:
                                conn = get_db_connection(conn)
                                insert_vehicle_event(
                                    conn, track_id, v_type, color, direction, SESSION_TAG
                                )
                            except Exception as db_err:
                                print(f"[DB ERROR] {db_err}, reconnecting...")
                                try:
                                    conn.rollback()
                                    conn.close()
                                except Exception:
                                    pass
                                conn = get_db_connection()
                                ensure_schema(conn)
                                insert_vehicle_event(
                                    conn, track_id, v_type, color, direction, SESSION_TAG
                                )

                            counted_ids.add(track_id)
                            print(
                                f"[DB SAVED] Session={SESSION_TAG} | ID={track_id} | "
                                f"Type={v_type} | Color={color} | Dir={direction}"
                            )

                    prev_centers[track_id] = cy

                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.circle(frame, (cx, cy), 4, (0, 0, 255), -1)
                    cv2.putText(
                        frame,
                        f"#{track_id} {v_type}",
                        (x1, max(18, y1 - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 0),
                        2,
                    )

            # Cleanup stale tracks so memory stays low on 7.3GB RAM
            if len(prev_centers) > 500:
                stale = [k for k in prev_centers if k not in active_ids and k not in counted_ids]
                for k in stale[:200]:
                    prev_centers.pop(k, None)

            now = time.time()
            if now - last_publish >= 0.08:
                publish_frame(frame)
                last_publish = now

            if SHOW_OPENCV_WINDOW:
                cv2.imshow("Vehicle Analytics Pipeline", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            else:
                time.sleep(0.01)
    finally:
        cap.release()
        if SHOW_OPENCV_WINDOW:
            cv2.destroyAllWindows()
        if conn and conn.closed == 0:
            conn.close()


if __name__ == "__main__":
    main()
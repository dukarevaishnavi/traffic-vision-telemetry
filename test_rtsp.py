import cv2

url = "rtsp://localhost:8554/traffic"

cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)

if not cap.isOpened():
    print("ERROR: Cannot connect to RTSP")
    exit()

print("RTSP connected. Reading frames...")

count = 0

while count < 300:
    ret, frame = cap.read()

    if not ret:
        print("Frame read failed at:", count)
        break

    count += 1

    if count % 50 == 0:
        print(f"Successfully read {count} frames")

cap.release()

print("Test finished. Total frames:", count)
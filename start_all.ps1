$root = "C:\Users\HP\Downloads\vehicle-analytics-pipeline"
$video = "C:\Users\HP\Downloads\traffic.mp4"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; python -m uvicorn backend.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root'; `$env:FALLBACK_VIDEO='$video'; python pipeline\vision_pipeline.py"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"

Start-Sleep -Seconds 3
Start-Process "http://localhost:5173"

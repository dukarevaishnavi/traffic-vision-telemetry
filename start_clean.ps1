$root = $PSScriptRoot
$jobs = @()

$jobs += Start-Job -Name "mediamtx" -ScriptBlock {
    param($r)
    Set-Location (Join-Path $r "mediamtx")
    .\mediamtx.exe
} -ArgumentList $root
Start-Sleep -Seconds 2

$jobs += Start-Job -Name "ffmpeg" -ScriptBlock {
    param($r)
    $videoPath = Join-Path $r "mediamtx\traffic.mp4"
    ffmpeg -re -stream_loop -1 -i $videoPath -an -vf "scale=960:540,fps=10" -c:v libx264 -preset ultrafast -tune zerolatency -g 10 -f rtsp -rtsp_transport tcp rtsp://localhost:8554/traffic
} -ArgumentList $root
Start-Sleep -Seconds 2

$jobs += Start-Job -Name "vision" -ScriptBlock {
    param($r)
    Set-Location $r
    $env:OPENCV_FFMPEG_CAPTURE_OPTIONS = "rtsp_transport;tcp"
    python pipeline\vision_pipeline.py
} -ArgumentList $root

$jobs += Start-Job -Name "backend" -ScriptBlock {
    param($r)
    Set-Location $r
    python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
} -ArgumentList $root

$jobs += Start-Job -Name "frontend" -ScriptBlock {
    param($r)
    Set-Location (Join-Path $r "frontend")
    npm run dev
} -ArgumentList $root

Write-Host "All services are running in the background -> http://localhost:5173" -ForegroundColor Green
Start-Sleep -Seconds 4
Start-Process "http://localhost:5173"
Write-Host "Press Ctrl + C to stop..." -ForegroundColor Yellow

try {
    while ($true) {
        Start-Sleep -Seconds 5
        Get-Job | Format-Table Name, State -AutoSize
    }
} finally {
    Stop-Job -Job $jobs -ErrorAction SilentlyContinue
    Remove-Job -Job $jobs -Force -ErrorAction SilentlyContinue
}
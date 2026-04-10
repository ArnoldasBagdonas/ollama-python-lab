@echo off
REM This script rebuilds the Podman machine cleanly if the API endpoint refuses connections.

REM Stop Podman machine
podman machine stop

REM Shutdown WSL
wsl --shutdown

REM Wait for 10 seconds
powershell -Command "Start-Sleep -Seconds 10"

REM Start Podman machine
podman machine start

REM List Podman system connections
podman system connection list

REM Show Podman info
podman info

@echo off
echo Starting Team IQ Attendance Server...
cd /d %~dp0..
python main\attendance_server.py

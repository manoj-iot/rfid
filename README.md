# RFID Attendance System

A real-time RFID/NFC attendance system built with an ESP32, PN532 reader, I2C LCD, and Flask dashboard.

## Overview

The ESP32 reads MIFARE card UIDs with a PN532 module, displays scan feedback on an LCD1602, and sends attendance events to a Flask server over Wi-Fi. The web dashboard updates immediately using Server-Sent Events.

## Features

- PN532 HSU communication with startup retries
- LCD1602 status and card feedback
- Wi-Fi attendance reporting
- Check-in/check-out detection
- User and card registration
- Live dashboard updates
- Local JSON storage
- Vercel-compatible Flask API

## Hardware

| Component | Details |
| --- | --- |
| Controller | ESP32 |
| NFC reader | PN532 in HSU mode |
| Display | LCD1602 with PCF8574 I2C backpack |
| Buzzer | Optional piezo/buzzer |

## Wiring

| Component pin | ESP32 |
| --- | --- |
| LCD SDA | GPIO 8 |
| LCD SCL | GPIO 9 |
| PN532 TXD | GPIO 5 |
| PN532 RXD | GPIO 4 |
| Buzzer | GPIO 12 |
| Common ground | GND |

Set PN532 DIP switches `SW1=OFF` and `SW2=OFF` for HSU mode. Verify the LCD backpack I2C address before flashing; the firmware currently uses `0x27`.

## Firmware Setup

1. Install ESP-IDF and activate its environment.
2. Run `idf.py menuconfig`.
3. Open `RFID Attendance Configuration`.
4. Set the Wi-Fi SSID, Wi-Fi password, and attendance server base URL.
5. Build and flash:

```bash
idf.py build
idf.py -p COM3 flash monitor
```

The server URL must be reachable from the ESP32 and should not include `/api/scan`.

## Web Server

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main\attendance_server.py
```

Open `http://localhost:5000`.

On Windows, `scripts\start_server.bat` can start the local server.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | Live dashboard |
| `GET` | `/api/logs` | Attendance log entries |
| `GET` | `/api/users` | UID-to-name mappings |
| `POST` | `/api/scan` | Record a card scan |
| `POST` | `/api/register` | Register or update a card |
| `GET` | `/api/live-stream` | Server-Sent Events stream |

## Project Structure

```text
api/                   Vercel server entry
components/lcd1602_i2c LCD I2C component
components/pn532       PN532 UART/HSU driver
data/                  Runtime attendance database
main/                  ESP-IDF firmware and Flask server
scripts/               Local helper scripts
web/                   Flask templates and static assets
```

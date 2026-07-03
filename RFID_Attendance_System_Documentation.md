# TEAM IQ
## IoT-Based Live RFID Attendance System
### A Comprehensive System Architecture, Implementation, and Troubleshooting Manual

**Author:** Team IQ  
**Target Hardware:** ESP32-S3 & PN532 RFID Module  
**Date:** June 30, 2026

---

## 1. Table of Contents & System Objectives

| Chapter | Page |
|---|---|
| 1. Table of Contents & System Objectives | 2 |
| 2. Introduction to IoT-Based Attendance Systems | 3 |
| 3. Detailed Hardware Component Specifications | 4 |
| 4. Hardware Wiring & Communication Protocols | 5 |
| 5. Pin Configurations & Level Shifting | 6 |
| 6. ESP-IDF v6.0 Firmware Architecture Overview | 7 |
| 7. Wi-Fi Configuration and Connection Management | 8 |
| 8. Asynchronous Network Task Scheduling | 9 |
| 9. PN532 Driver & Passive Target Initialization | 10 |
| 10. LEDC PWM Driver Design for Audible Beep Notification | 11 |
| 11. LCD1602 Display Controller Integration | 12 |
| 12. Local Web Server Architecture (Flask) | 13 |
| 13. Server-Sent Events (SSE) for Real-Time UI Broadcasting | 14 |
| 14. Database Design & File-System Serialization | 15 |
| 15. Web Dashboard Frontend Interface Details | 16 |
| 16. Network Integration, Hotspots, and DHCP Settings | 17 |
| 17. Windows Defender Firewall Debugging & Security Configuration | 18 |
| 18. Permission Errors & Database Write ACL Resolution | 19 |
| 19. Future Security Enhancements & HTTPS/TLS Support | 20 |
| 20. Project Summary, Verification, and Next Steps | 21 |

---

## 2. Introduction to IoT-Based Attendance Systems

Traditional attendance methods—such as manual signature sheets, sheet roll calls, and paper cards—are highly inefficient, prone to human error, and easily falsified via proxy attendance. To modernize this workflow, organizations are increasingly turning to IoT-enabled biometric and RFID systems. These systems capture check-in and check-out logs digitally, log them instantly, and present them in a centralized web interface.

This project is a bespoke implementation of an RFID-based attendance system designed for Team IQ. By utilizing the low-cost, high-performance ESP32-S3 microcontroller, we have created an autonomous hardware terminal that connects to standard local Wi-Fi networks and logs attendance data directly to a local server. The entire system operates in real-time, allowing administrators to monitor check-ins as they happen.

The primary objectives of this project are:
* **Real-time synchronization:** Logs must appear on the supervisor's dashboard within 1 second of the physical card scan.
* **Audible and Visual Feedback:** Users must receive immediate visual confirmation via an LCD and audible notification via a buzzer tone.
* **Robust Network Recovery:** The terminal must automatically reconnect to the configured Wi-Fi hotspot in case of drops, ensuring continuous operability.

---

## 3. Detailed Hardware Component Specifications

To meet the real-time requirements of the project, we selected components that balance cost, power consumption, and developer integration ease.

* **ESP32-S3 Microcontroller:** Built on an Xtensa 32-bit LX7 dual-core processor operating at up to 240 MHz, the ESP32-S3 is a powerhouse. It includes 384 KB of ROM, 512 KB of SRAM, and supports external flash sizes up to 1 GB. It features native 2.4 GHz Wi-Fi (802.11 b/g/n) and Bluetooth 5 (LE) connectivity. Its rich GPIO matrix makes it ideal for interfacing with diverse hardware modules simultaneously.
* **PN532 RFID Reader:** The NXP PN532 is a highly integrated transceiver module for Near Field Communication (NFC) operating at 13.56 MHz. It supports read/write mode (ISO/IEC 14443A/MIFARE), card emulation mode, and peer-to-peer communication. The module features on-board antenna design, supports UART (HSU), I2C, and SPI communication protocols, and operates on a 3.3V to 5V power supply.
* **LCD1602 with I2C Backpack:** The LCD1602 features 2 rows of 16 characters. Running it in raw 8-bit or 4-bit mode requires 6 to 10 digital GPIO pins. To optimize the ESP32's pin usage, we use an PCF8574 I2C adapter backpack, reducing the interface requirement to only 2 pins (SDA and SCL) sharing the main I2C bus.
* **LEDC PWM Passive Buzzer:** Instead of a simple GPIO high/low buzzer which sounds a flat click, we use a passive electromagnetic buzzer. By driving the buzzer with Pulse-Width Modulation (PWM), we can generate arbitrary audio frequencies and adjust volume by modifying the duty cycle.

---

## 4. Hardware Wiring & Communication Protocols

The system components communicate using two primary serial communication protocols: I2C and UART.

* **High-Speed UART (HSU) for PN532:** UART is an asynchronous serial communication protocol. It uses separate transmit (TX) and receive (RX) wires to enable full-duplex communication. In this project, we configure the PN532 for UART High-Speed Mode (115200 baud) using physical DIP switches. The ESP32's hardware UART1 controller is mapped to GPIO pins 4 (TX) and 5 (RX). The PN532 Tx pin is connected to the ESP32 Rx pin, and the PN532 Rx pin is connected to the ESP32 Tx pin.
* **Inter-Integrated Circuit (I2C) for LCD1602:** I2C is a synchronous, multi-master, multi-slave, packet-switched, single-ended serial communication bus. It uses two bidirectional open-drain lines: Serial Data Line (SDA) and Serial Clock Line (SCL), pulled up with resistors. The ESP32-S3's hardware I2C master controller is mapped to SDA (GPIO 8) and SCL (GPIO 9). The LCD1602 I2C backpack is assigned the default address 0x27.

The sharing of these protocols allows the microcontroller to maintain clean serial separation, ensuring that communications with the high-speed RFID reader do not interfere with character updates on the LCD screen.

---

## 5. Pin Configurations & Level Shifting

The ESP32-S3 pins must be mapped carefully to avoid conflicts with strapping pins or low-power RTC pins. The physical connections are defined in detail below:

| Peripheral | Module Pin | ESP32-S3 Pin | Direction | Electrical Level |
|---|---|---|---|---|
| PN532 Reader | VCC | 5V / VBUS | Input | 5.0V |
| PN532 Reader | GND | GND | Common | 0V Reference |
| PN532 Reader | TXD | GPIO 5 (RX1) | From PN532 | 3.3V TTL |
| PN532 Reader | RXD | GPIO 4 (TX1) | To PN532 | 3.3V TTL |
| LCD1602 I2C | VCC | 5V / VBUS | Input | 5.0V |
| LCD1602 I2C | GND | GND | Common | 0V Reference |
| LCD1602 I2C | SDA | GPIO 8 | Bidirectional | 3.3V Open-Drain |
| LCD1602 I2C | SCL | GPIO 9 | To Slave | 3.3V Open-Drain |
| PWM Buzzer | VCC / Sig | GPIO 12 | To Buzzer | 3.3V PWM Output |
| PWM Buzzer | GND | GND | Common | 0V Reference |

**Electrical Power Considerations:** The ESP32-S3 is a 3.3V logic device. Swiping the RFID tag requires the PN532's RF transmitter coil to emit a 13.56 MHz field. This operation consumes up to 120mA during card detection, causing power rail spikes. If the 3.3V rail sags below 3.0V, the microcontroller will trigger a brownout reset. Therefore, we power the PN532 and the LCD1602 from the 5V VBUS rail, while their logic lines remain safely at 3.3V.

---

## 6. ESP-IDF v6.0 Firmware Architecture Overview

The ESP-IDF v6.0 (Espressif IoT Development Framework) is the official development framework for the ESP32-S3. Built on top of FreeRTOS, it utilizes a preemptive multitasking kernel to manage hardware operations via distinct threads (tasks).

Our firmware adopts an asynchronous, event-driven multi-tasking architecture. By splitting execution into dedicated tasks, we ensure that slow Wi-Fi transmissions never block the real-time card polling loop.

The tasks running in our FreeRTOS environment include:
1. **Main Task (`app_main`):** Runs at priority 1. It acts as the initialization coordinator, setting up NVS, configuring TCP/IP, initializing the LCD and buzzer, starting the Wi-Fi subsystem, verifying the PN532 UART handshake, and then starting the polling loop.
2. **Wi-Fi Task:** System task managed by the ESP-IDF driver. Handles internal packet processing, associations, and DHCP handshakes.
3. **HTTP POST Task (`http_post_task`):** Dynamic task spawned with priority 5. Whenever a card is scanned, the main thread creates this task dynamically, passes it the card UID, and lets it manage the network sockets. This task terminates itself immediately after the request completes.

---

## 7. Wi-Fi Configuration and Connection Management

The ESP32-S3 connects to the network using the `esp_wifi` component configured in station mode (STA). The connection sequence is designed to run in a robust loop, recovering automatically from temporary signal loss or router reboots.

At boot, `wifi_init_sta` allocates network interfaces, initializes the TCP/IP stack (`esp_netif_init`), and registers event handlers for `WIFI_EVENT` and `IP_EVENT`. The handler catches events asynchronously:
* **WIFI_EVENT_STA_START:** Calls `esp_wifi_connect()` to initiate the association.
* **WIFI_EVENT_STA_DISCONNECTED:** Logs the disconnect reason code and triggers an automatic retry after a 2-second delay. It also posts a clear status update to the LCD screen.
* **IP_EVENT_STA_GOT_IP:** Fired once the router DHCP server allocates an IP address (e.g., `172.23.12.236`). This event sets a bit flag in the FreeRTOS event group, signaling that network operations are ready.

By using event groups (`xEventGroupWaitBits`), the firmware blocks network-dependent startup calls (like time synchronization) until the `WIFI_CONNECTED_BIT` is set, ensuring no socket errors occur.

---

## 8. Asynchronous Network Task Scheduling

Connecting to a remote web server over TCP/IP is a slow blocking operation. If signal strength is weak, a connection handshake can take up to 3 seconds. If we ran this HTTP client request inside the main card-reading loop, the reader would freeze during transmission, preventing subsequent card scans.

To solve this, we implemented asynchronous post triggers. When the PN532 detects a card, the main loop allocates a string copy of the card UID in heap memory and passes it to a new FreeRTOS task:

```c
xTaskCreate(http_post_task, "http_post_task", 4096, uid_copy, 5, NULL);
```

How `http_post_task` operates:
1. Retrieves the UID string copy from the task parameter pointer.
2. Assembles the JSON payload: `{"uid":"BA CD 61 16"}`.
3. Configures `esp_http_client_config_t` with the server URL (`http://172.23.12.62:5000/api/scan`).
4. Performs a POST request. If the server is unreachable, it logs `ESP_ERR_HTTP_CONNECT` and retries or logs the error without freezing the main loop.
5. Once finished, it releases the dynamically allocated heap memory (`free(uid_copy)`) and self-destructs via `vTaskDelete(NULL)`.

---

## 9. PN532 Driver & Passive Target Initialization

The PN532 requires a precise handshake sequence over UART before it can start scanning for Mifare cards. The initialization routine in `team_IQ.c` operates as follows:

1. **Wakeup Sequence:** The ESP32 sends a pre-formatted HSU adafruit wakeup preamble (`0x55 0x55 0x00 ...`) to wake the PN532 from low-power standby mode.
2. **Firmware Check:** Sends the `GetFirmwareVersion` command. The PN532 responds with its chip signature (`0x32`), version, and support bytes. This confirms that the wiring is correct.
3. **SAM Configuration:** Sends the `SAMConfiguration` command to configure the Secure Access Module in Normal Mode, enabling the internal RF antenna fields.
4. **RF Config Retries:** Configures the passive activation retry limit to `0xFF` (retry forever) so the reader polls continuously for incoming cards without timing out.

Once verified, the chip enters the main scanning loop. It calls `pn532_read_passive_target()` at a 100ms interval. If a card enters the 13.56 MHz magnetic field, the PN532 reads its 4-byte unique ID (UID) and returns it to the main application task.

---

## 10. LEDC PWM Driver Design for Audible Beep Notification

To generate an audible beep, the ESP32-S3's LEDC (LED Controller) peripheral is configured to drive a passive buzzer. The LEDC driver is designed to control LEDs via PWM, but it is equally suited for audio tone generation because it allows configuring frequency and duty cycle on the fly.

* **Timer Configuration:** We configure `LEDC_TIMER_0` in low-speed mode with a **13-bit duty resolution** (values range from `0` to `2^13 - 1 = 8191`). The frequency is set to **2700 Hz**.
* **Channel Configuration:** `LEDC_CHANNEL_0` is linked to `LEDC_TIMER_0` and mapped to physical **GPIO 12**. The default duty cycle is set to `0` (silent).

**Beep Tone Execution:** When a card is scanned, `play_buzzer_beep(150)` is called:
1. Sets the duty cycle to **4096** (50% volume, producing a clean square wave at 2700 Hz) via `ledc_set_duty()`.
2. Activates the PWM output using `ledc_update_duty()`.
3. Blocks execution for **150 milliseconds** using FreeRTOS delays (`vTaskDelay`).
4. Resets the duty cycle back to **0** and updates the channel to silence the buzzer.

---

## 11. LCD1602 Display Controller Integration

The LCD1602 display uses a Hitachi HD44780 driver chip. To communicate over I2C, it is connected to a PCF8574 I2C I/O expander board. The expander converts the 8-bit serial I2C data packets into 8 parallel output pins to drive the HD44780.

The LCD initialization routine (`lcd_init`) sends the following commands to configure the screen:
1. **Function Set:** Sets the display to 4-bit mode, 2-line mode, and 5x8 dot font matrix.
2. **Display ON/OFF:** Turns the display ON, disables the cursor, and disables cursor blinking.
3. **Entry Mode Set:** Configures the cursor to move right automatically after printing a character, without shifting the display window.
4. **Clear Display:** Clears the DDRAM contents and returns the cursor to home position.

**Custom Helper Functions:** In `lcd1602_i2c.c`, functions like `lcd_put_str()` split a C string into individual characters and send them sequentially. If a card is detected, the LCD clears, prints 'Card Detected!' on line 0, and prints the card's hex UID on line 1, providing clear visual confirmation.

---

## 12. Local Web Server Architecture (Flask)

The host PC runs a web server built on the Flask microframework in Python. Flask is a WSGI-compliant web application framework that is highly lightweight and easy to extend.

The server listens on all network interfaces (`0.0.0.0`) on port **5000**. It serves three main functions:
1. **Serving Static Assets:** Serves the root dashboard page `index.html` and its associated styling file `style.css`.
2. **REST API Endpoints:** Handles HTTP requests from both the ESP32-S3 and the web browser. The primary endpoint is `/api/scan` which accepts POST requests containing the card UID in JSON format.
3. **Live Broadcasting:** Maintains a connection stream to distribute real-time event updates to the web interface.

The Flask application runs in a multi-threaded configuration, allowing it to handle incoming scans from the ESP32 concurrently with dashboard page loads and SSE streams from multiple user browsers.

---

## 13. Server-Sent Events (SSE) for Real-Time UI Broadcasting

To show attendance scans instantly on the web page, we need a mechanism to push data from the server to the browser as soon as a card is scanned.

Instead of using resource-heavy WebSockets or outdated AJAX long-polling (which sends repeated requests and wastes network bandwidth), we use **Server-Sent Events (SSE)**. SSE is a standard web technology that enables a client to establish a persistent, one-way HTTP connection to the server. The server can then push text data using the `text/event-stream` MIME type.

How it works in our app:
1. The web browser creates an `EventSource` object: `const source = new EventSource('/api/live-stream');`.
2. In `attendance_server.py`, the `/api/live-stream` handler registers the client and keeps the HTTP connection open in a generator loop.
3. When `/api/scan` receives a post from the ESP32, it processes the scan and publishes the record to a queue.
4. The generator loop detects the new queue item and yields it to the browser as a formatted stream event: `data: {"name":"Manoj", "uid":"...", ...}\n\n`.
5. The browser's `onmessage` listener catches the event, parses the JSON payload, and appends the new log row to the top of the HTML table with a smooth fade-in animation.

---

## 14. Database Design & File-System Serialization

For data storage, the application utilizes a lightweight, file-based database schema serialized as JSON inside [attendance_db.json](file:///c:/Users/manoj/RFID_TEAM_IQ/data/attendance_db.json).

**Database Structure:** The JSON file contains two root objects: `users` and `logs`.
* **users** (Key-Value Dictionary): Maps the 4-byte hexadecimal UIDs scanned by the PN532 directly to student/employee names. For example: `"BA CD 61 16": "SHASHI"` and `"0D C2 18 06": "Manoj"`.
* **logs** (Array of Objects): Stores the check-in and check-out history. Each log entry is structured as follows: `{"uid": "0D C2 18 06", "name": "Manoj", "timestamp": "2026-06-30 01:25:38 PM", "type": "Check-In"}`.

**State Tracking (Check-In vs Check-Out):** The server determines the transaction type dynamically by searching the log history. When a UID is scanned, `determine_scan_type(uid)` looks up the last recorded scan for that UID. If the last entry was a 'Check-In', it marks the new transaction as a 'Check-Out'; otherwise, it logs a 'Check-In'. The updated database state is immediately saved to disk.

---

## 15. Web Dashboard Frontend Interface Details

The user-facing dashboard is designed as a premium, single-page application. It uses a modern dark-mode aesthetic with custom typography (the 'Inter' Google font) and glassmorphism styling card dividers.

**Dynamic User Mapping:** The dashboard features two main sections:
1. **Live Attendance Table:** Shows the check-in history. The type column is color-coded using CSS classes: `Check-In` displays in vibrant emerald green, while `Check-Out` displays in amber orange.
2. **Registered Profiles Card:** Displays a list of all authorized UIDs and their assigned names, allowing administrators to verify hardware enrollments.

**User Registration Interface:** Includes an interactive registration form. If a new card is swiped on the ESP32 that is not yet in the system, it prints as 'Unknown Profile' on the dashboard. The administrator can input a name and the scanned UID into the registration form, which makes a POST request to `/api/register`, updating the database mapping instantly.

---

## 16. Network Integration, Hotspots, and DHCP Settings

Setting up network routing on a mobile hotspot (like the `Z6` network) requires understanding how DHCP (Dynamic Host Configuration Protocol) allocates local IP addresses.

When you turn on the mobile hotspot on your phone, the phone acts as a router, a DHCP server, and a gateway. It assigns a specific subnet range (usually `172.20.10.x`, `172.23.12.x`, or `192.168.43.x`) to all connected clients.

In this project:
* **Host PC IP:** Configured by DHCP to **`172.23.12.62`**.
* **ESP32-S3 IP:** Configured by DHCP to **`172.23.12.236`**.
* **Subnet Mask:** `255.255.255.0` (meaning they share the local network segment `172.23.12.*`).

For the ESP32 to send HTTP posts successfully, the target URL in the C code must match the PC's current IP address exactly: `http://172.23.12.62:5000/api/scan`. If the hotspot is turned off and on again, the phone's DHCP server might assign a different IP address to the PC, requiring an update to the `.url` field in `team_IQ.c`.

---

## 17. Windows Defender Firewall Debugging & Security Configuration

A major hurdle in local network IoT development is Windows Defender Firewall. By default, Windows blocks all unsolicited incoming network packets to protect the operating system from remote exploits.

When a computer connects to a new Wi-Fi network (like a mobile hotspot), Windows prompts the user to select a network location: **Public** or **Private**.
* **Public Profile:** Strictly blocks all incoming requests. The Flask server running on port 5000 will be completely invisible to other devices, causing the ESP32's connection handshake to time out.
* **Private Profile:** Allows local network sharing. However, Windows Defender Firewall can still block un-registered ports or programs.

**Resolution Workflow:** We switched the `Z6` Wi-Fi connection properties in Windows to **Private**. To ensure the incoming HTTP POST request from the ESP32 at `172.23.12.236` reaches python on port `5000`, we disabled Windows Defender Firewall for the Private Network profile in the Control Panel.

---

## 18. Permission Errors & Database Write ACL Resolution

Even with network routing and firewall settings resolved, the Flask server returned an HTTP **500 Internal Server Error** during card scans. Inspection of the server logs revealed a filesystem security error: `PermissionError: [Errno 13] Permission denied` on `attendance_db.json`.

In Windows NT filesystems (NTFS), files and folders carry Access Control Lists (ACLs) that define which user accounts have permission to Read, Write, or Execute them.

Because the database file was created or copied from a different user context, the local python process (running under a different user or group context) did not have **Write** permissions. The default `Users` group was restricted to Read-Only access.

**Resolution Workflow:** We executed a file system permission grant using the Windows `icacls` utility:
```cmd
icacls C:\Users\manoj\RFID_TEAM_IQ\data\attendance_db.json /grant Everyone:F
```
This modified the file's Security Descriptor, granting **Full Control (F)** to the `Everyone` group. The Python script could then write updates back to disk, resolving the 500 error instantly.

---

## 19. Future Security Enhancements & HTTPS/TLS Support

As the attendance system is migrated from a local prototype to a production environment, several security and infrastructure upgrades should be implemented:
1. **HTTPS and TLS Encryption:** Currently, the ESP32-S3 communicates with the Flask server using unencrypted HTTP. A malicious actor on the same Wi-Fi network could intercept the attendance data or spoof scan requests. Transitioning to `HTTPS` by generating a TLS certificate (using Let's Encrypt or a self-signed root certificate authority loaded on the ESP32's certificate trust bundle) will encrypt all network payloads.
2. **Database Upgrades:** The file-based JSON database is suitable for small projects, but lacks transactional safety (ACID compliance) and will lock up if multiple users access it concurrently. Migrating to an SQL database like `SQLite` or a dedicated system like `PostgreSQL` is recommended.
3. **API Authentication:** The `/api/scan` endpoint should be protected with an API authorization key header. The ESP32 would include this secret token in its POST header, preventing random network clients from posting fake scan entries.

---

## 20. Project Summary, Verification, and Next Steps

The Team IQ RFID Attendance System is now fully functional, featuring real-time data visualization, localized audio-visual feedback, and automatic network error recovery. The hardware, backend, and frontend elements are synchronized and communicate seamlessly.

**Verification Summary:**
* **Wi-Fi Connection:** Verified. Connected to `Z6` hotspot on 2.4 GHz, obtaining local IP `172.23.12.236`.
* **Buzzer Notification:** Verified. Sounds a clean 2700 Hz beep on **GPIO 12** on card scans.
* **HTTP Post Integration:** Verified. Sends post requests to `172.23.12.62:5000/api/scan`, returning `Status = 200`.
* **Web Dashboard SSE Updates:** Verified. Automatically updates user check-in rows in real-time.

**Next Steps for the Team:**
1. Mount the ESP32-S3, LCD1602, and PN532 inside a custom 3D-printed enclosure.
2. Deploy the server onto a local server or cloud provider with a static IP address to avoid updating credentials in the C code.
3. Add more registered users via the dashboard registration form to complete the team profile enrollment.

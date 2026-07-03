import os
import json
import threading
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone
from flask import Flask, render_template, request, jsonify, Response
from flask_cors import CORS

# ── Initialize Flask App ─────────────────────────────────────────────────────
# Templates live in: <project_root>/web/templates/
# Static files live in: <project_root>/web/static/
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project root
app = Flask(
    __name__,
    template_folder=os.path.join(_BASE_DIR, 'web', 'templates'),
    static_folder=os.path.join(_BASE_DIR, 'web', 'static'),
)
CORS(app) # Enable CORS for all routes and origins

# ── Constants ────────────────────────────────────────────────────────────────
# Database lives in: <project_root>/data/attendance_db.json
# On Vercel, use /tmp/attendance_db.json since the application folder is read-only
if os.environ.get('VERCEL'):
    DB_FILE = '/tmp/attendance_db.json'
else:
    DB_FILE = os.path.join(_BASE_DIR, 'data', 'attendance_db.json')

# Persistent Remote URLs (KVDB.io)
KVDB_URL = "https://kvdb.io/team_iq_rfid_db_secret_1298471/db"
HEARTBEAT_URL = "https://kvdb.io/team_iq_rfid_db_secret_1298471/last_heartbeat"

# Thread-safe lists for SSE clients and database locks
sse_clients = []
db_lock = threading.Lock()

# Timezone Helper
def get_ist_time():
    return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)

# Load/Initialize Database
def load_db():
    with db_lock:
        # Try remote database first
        try:
            req = urllib.request.Request(KVDB_URL, method='GET')
            with urllib.request.urlopen(req, timeout=3) as response:
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                # Seed default data
                default_data = {
                    "users": {
                        "0D C2 18 06": "Manoj"
                    },
                    "logs": []
                }
                save_db_internal(default_data)
                return default_data
        except Exception as e:
            print(f"[KVDB] Read failed: {e}. Falling back to local file.")

        # Local File Fallback
        if not os.path.exists(DB_FILE):
            default_data = {
                "users": {
                    "0D C2 18 06": "Manoj"
                },
                "logs": []
            }
            try:
                os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)
                with open(DB_FILE, 'w') as f:
                    json.dump(default_data, f, indent=4)
            except Exception:
                pass
            return default_data
        try:
            with open(DB_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {"users": {}, "logs": []}

def save_db_internal(data):
    # Remote Save
    try:
        payload = json.dumps(data).encode('utf-8')
        req = urllib.request.Request(
            KVDB_URL,
            data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=3) as response:
            pass
    except Exception as e:
        print(f"[KVDB] Save failed: {e}")

    # Local Save (always write locally as backup)
    try:
        os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)
        with open(DB_FILE, 'w') as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass

def save_db(data):
    with db_lock:
        save_db_internal(data)

def get_last_heartbeat():
    try:
        req = urllib.request.Request(HEARTBEAT_URL, method='GET')
        with urllib.request.urlopen(req, timeout=3) as response:
            time_str = response.read().decode('utf-8')
            return datetime.fromisoformat(time_str)
    except Exception as e:
        print(f"[KVDB] Get heartbeat failed: {e}")
        return None

def set_last_heartbeat():
    try:
        payload = datetime.now(timezone.utc).isoformat().encode('utf-8')
        req = urllib.request.Request(
            HEARTBEAT_URL,
            data=payload,
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=3) as response:
            pass
    except Exception as e:
        print(f"[KVDB] Set heartbeat failed: {e}")

# Determine scan type (Check-In vs Check-Out)
def determine_scan_type(uid):
    db = load_db()
    logs = db.get("logs", [])
    today_str = get_ist_time().strftime("%Y-%m-%d")
    
    # Filter logs for this UID scanned today
    today_logs = [log for log in logs if log.get("uid") == uid and log.get("timestamp", "").startswith(today_str)]
    
    # Alternate Check-In and Check-Out
    if len(today_logs) % 2 == 0:
        return "Check-In"
    else:
        return "Check-Out"

# Process card scan from Wi-Fi HTTP client
def register_scan(uid):
    db = load_db()
    users = db.get("users", {})
    name = users.get(uid, "Unknown Profile")
    scan_type = determine_scan_type(uid)
    timestamp = get_ist_time().strftime("%Y-%m-%d %I:%M:%S %p")
    
    new_log = {
        "uid": uid,
        "name": name,
        "timestamp": timestamp,
        "type": scan_type
    }
    
    db["logs"].insert(0, new_log) # Add to start of list
    save_db(db)
    
    # Broadcast to all connected web clients via SSE
    payload = json.dumps(new_log)
    for client in sse_clients:
        client.put(payload)
        
    print(f"[SCAN LOGGED OVER WI-FI] UID: {uid} | Name: {name} | Type: {scan_type} | Time: {timestamp}")

# Flask APIs
@app.route('/api/logs', methods=['GET'])
def get_logs():
    db = load_db()
    return jsonify(db.get("logs", []))

@app.route('/api/users', methods=['GET'])
def get_users():
    db = load_db()
    return jsonify(db.get("users", {}))

# Wi-Fi HTTP POST Endpoint for ESP32
@app.route('/api/scan', methods=['POST'])
def api_scan():
    print(f"[API SCAN] Received request data: {request.data}")
    try:
        req = request.get_json()
        if not req:
            print("[API SCAN] Failed to parse JSON request data.")
            return jsonify({"success": False, "error": "Invalid JSON"}), 400
        uid = req.get("uid")
        if not uid:
            print("[API SCAN] Missing UID in request.")
            return jsonify({"success": False, "error": "Missing UID"}), 400
        
        set_last_heartbeat() # Scans act as heartbeats too
        register_scan(uid)
        print(f"[API SCAN] Successfully registered scan for UID: {uid}")
        return jsonify({"success": True})
    except Exception as e:
        import traceback
        print(f"[API SCAN] Error processing scan request: {e}")
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500

# Heartbeat Endpoint from ESP32 Card Reader
@app.route('/api/heartbeat', methods=['POST'])
def api_heartbeat():
    set_last_heartbeat()
    return jsonify({"success": True})

# Client Endpoint to get Reader Connectivity Status
@app.route('/api/status', methods=['GET'])
def api_status():
    last_hb = get_last_heartbeat()
    if last_hb is None:
        return jsonify({"status": "offline", "last_seen": "Never"})
    
    diff = (datetime.now(timezone.utc) - last_hb).total_seconds()
    if diff < 25: # Heartbeat is sent every 10s, so 25s threshold is safe
        return jsonify({"status": "online", "last_seen": f"{int(diff)}s ago"})
    else:
        return jsonify({"status": "offline", "last_seen": f"{int(diff)}s ago"})

@app.route('/api/register', methods=['POST'])
def register_user():
    req = request.get_json()
    uid = req.get("uid")
    name = req.get("name")
    if not uid or not name:
        return jsonify({"success": False, "error": "Missing UID or Name"}), 400
        
    db = load_db()
    db["users"][uid] = name
    
    # Retroactively update names in past logs for this UID
    for log in db.get("logs", []):
        if log.get("uid") == uid:
            log["name"] = name
            
    save_db(db)
    return jsonify({"success": True})

# Edit existing student name (reassign card)
@app.route('/api/edit_student', methods=['POST'])
def edit_student():
    req = request.get_json()
    uid = req.get('uid')
    new_name = req.get('new_name')
    if not uid or not new_name:
        return jsonify({'success': False, 'error': 'Missing uid or new_name'}), 400
    db = load_db()
    if uid not in db.get('users', {}):
        return jsonify({'success': False, 'error': 'UID not found'}), 404
    db['users'][uid] = new_name
    # Update past logs
    for log in db.get('logs', []):
        if log.get('uid') == uid:
            log['name'] = new_name
    save_db(db)
    return jsonify({'success': True})

# SSE Endpoint for Live Updates
import queue
@app.route('/api/live-stream')
def sse_stream():
    def event_generator():
        q = queue.Queue()
        sse_clients.append(q)
        try:
            # Send initial ping
            yield "data: {\"type\": \"ping\"}\n\n"
            while True:
                data = q.get()
                yield f"data: {data}\n\n"
        except GeneratorExit:
            sse_clients.remove(q)
            
    return Response(event_generator(), mimetype="text/event-stream")

# ── Frontend Web Dashboard Route ────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('dashboard.html')



# ── Main Application Entry ───────────────────────────────────────────────────
if __name__ == '__main__':
    print("Launching Local Web Server on http://localhost:5000...")
    app.run(host='0.0.0.0', port=5000, debug=False)

import json
import os
import queue
import threading
from datetime import datetime

from flask import Flask, Response, jsonify, render_template, request


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_FILE = os.environ.get(
    "ATTENDANCE_DB_FILE",
    os.path.join(BASE_DIR, "data", "attendance_db.json"),
)

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "web", "templates"),
    static_folder=os.path.join(BASE_DIR, "web", "static"),
)

db_lock = threading.Lock()
sse_clients = []
sse_lock = threading.Lock()


def load_db():
    with db_lock:
        if not os.path.exists(DB_FILE):
            return {"users": {}, "logs": []}

        try:
            with open(DB_FILE, "r", encoding="utf-8") as db_file:
                data = json.load(db_file)
        except (json.JSONDecodeError, OSError):
            return {"users": {}, "logs": []}

        if not isinstance(data.get("users"), dict):
            data["users"] = {}
        if not isinstance(data.get("logs"), list):
            data["logs"] = []
        return data


def save_db(data):
    db_dir = os.path.dirname(DB_FILE)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    with db_lock:
        with open(DB_FILE, "w", encoding="utf-8") as db_file:
            json.dump(data, db_file, indent=2)


def normalize_uid(uid):
    return " ".join(uid.upper().replace("-", " ").split())


def determine_scan_type(uid):
    db = load_db()
    today = datetime.now().strftime("%Y-%m-%d")
    today_logs = [
        log
        for log in db["logs"]
        if log.get("uid") == uid
        and str(log.get("timestamp", "")).startswith(today)
    ]
    return "Check-In" if len(today_logs) % 2 == 0 else "Check-Out"


def broadcast(payload):
    with sse_lock:
        clients = list(sse_clients)
    for client in clients:
        client.put(json.dumps(payload))


@app.get("/api/logs")
def get_logs():
    return jsonify(load_db()["logs"])


@app.get("/api/users")
def get_users():
    return jsonify(load_db()["users"])


@app.post("/api/scan")
def api_scan():
    body = request.get_json(silent=True)
    if not body or not str(body.get("uid", "")).strip():
        return jsonify({"success": False, "error": "Missing UID"}), 400

    uid = normalize_uid(str(body["uid"]).strip())
    db = load_db()
    name = db["users"].get(uid, "Unknown Profile")
    scan_type = determine_scan_type(uid)
    entry = {
        "uid": uid,
        "name": name,
        "timestamp": datetime.now().strftime("%Y-%m-%d %I:%M:%S %p"),
        "type": scan_type,
    }

    db["logs"].insert(0, entry)
    save_db(db)
    broadcast(entry)
    return jsonify({"success": True, "entry": entry})


@app.post("/api/register")
def register_user():
    body = request.get_json(silent=True)
    uid = normalize_uid(str(body.get("uid", "")).strip()) if body else ""
    name = str(body.get("name", "")).strip() if body else ""

    if not uid or not name:
        return jsonify({"success": False, "error": "Missing UID or name"}), 400

    db = load_db()
    db["users"][uid] = name
    for log in db["logs"]:
        if normalize_uid(str(log.get("uid", ""))) == uid:
            log["name"] = name

    save_db(db)
    return jsonify({"success": True})


@app.get("/api/live-stream")
def live_stream():
    def event_generator():
        client_queue = queue.Queue()
        with sse_lock:
            sse_clients.append(client_queue)
        try:
            yield 'data: {"type":"ping"}\n\n'
            while True:
                yield f"data: {client_queue.get()}\n\n"
        except GeneratorExit:
            with sse_lock:
                if client_queue in sse_clients:
                    sse_clients.remove(client_queue)

    return Response(
        event_generator(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/")
def index():
    return render_template("dashboard.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)

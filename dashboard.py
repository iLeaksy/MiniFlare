import time
import threading

from flask import Flask, render_template, jsonify
from flask_socketio import SocketIO

import state
import reputation
import demo

app = Flask(__name__)
app.config["SECRET_KEY"] = "miniflare-dev"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

startTime = time.time()


def pushLoop():
    while True:
        time.sleep(1)
        try:
            with state._lock:
                alerts = list(state.alertFeed[-20:])
                traffic = list(state.trafficLog[-100:])
                q = dict(state.quarantineList)
                sensor = list(state.sensorHistory)
                reps = dict(state.repRecords)

            lb = sorted(reps.values(), key=lambda r: r["score"], reverse=True)[:10]

            socketio.emit("state_update", {
                "alerts": alerts,
                "traffic": traffic,
                "quarantine": [{"ip": ip, **v} for ip, v in q.items()],
                "sensor": sensor,
                "leaderboard": lb,
                "stats": {
                    "totalRequests": len(traffic),
                    "activeQuarantines": len(q),
                    "alertCount": len(alerts),
                    "uptime": int(time.time() - startTime)
                }
            })
        except Exception as e:
            print(f"pushLoop error: {e}")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/quarantine/release/<ip>", methods=["POST"])
def releaseIp(ip):
    # TODO: Authentication?
    state.releaseFromQuarantine(ip)
    with state._lock:
        if ip in state.repRecords:
            state.repRecords[ip]["score"] = 20
    state.addAlert("INFO", f"Released from quarantine: {ip}")
    return jsonify({"ok": True})


@app.route("/quarantine/ban/<ip>", methods=["POST"])
def banIp(ip):
    with state._lock:
        if ip in state.quarantineList:
            state.quarantineList[ip]["permanent"] = True
    state.addAlert("CRITICAL", f"Permanently banned: {ip}")
    return jsonify({"ok": True})


@app.route("/alerts/clear", methods=["POST"])
def clearAlerts():
    state.clearAlerts()
    return jsonify({"ok": True})


@app.route("/demo/<attack>", methods=["POST"])
def runDemo(attack):
    valid = {"burst", "sqli", "xss", "crawl", "headers", "useragent", "slowloris", "nuke", "siege"}
    if attack not in valid:
        return jsonify({"ok": False, "error": "unknown attack"}), 400
    fn = getattr(demo, attack)
    t = threading.Thread(target=fn, daemon=True)
    t.start()
    return jsonify({"ok": True})


@app.route("/api/reputation")
def getReputation():
    with state._lock:
        reps = list(state.repRecords.values())
    reps.sort(key=lambda r: r["score"], reverse=True)
    return jsonify(reps)


def run():
    t = threading.Thread(target=pushLoop, daemon=True)
    t.start()
    socketio.run(app, host="0.0.0.0", port=5000, debug=False, use_reloader=False)

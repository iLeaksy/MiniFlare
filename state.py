import threading
import time

_lock = threading.Lock()

repRecords = {}
quarantineList = {}
rateBuckets = {}
alertFeed = []
trafficLog = []
sensorHistory = []

baseline = {"bytesRecv": 0, "bytesSent": 0, "ready": False}


def withLock(fn):
    with _lock:
        return fn()


def addAlert(level, msg):
    with _lock:
        alertFeed.append({"ts": time.time(), "level": level, "msg": msg})
        if len(alertFeed) > 200:
            alertFeed.pop(0)


def logRequest(entry):
    with _lock:
        trafficLog.append(entry)
        if len(trafficLog) > 100:
            trafficLog.pop(0)


def addSensorReading(r):
    with _lock:
        sensorHistory.append(r)
        if len(sensorHistory) > 60:
            sensorHistory.pop(0)


def getRecentRequests(ip, window=10):
    now = time.time()
    with _lock:
        return sum(1 for e in trafficLog if e["ip"] == ip and now - e["ts"] < window)


def isQuarantined(ip):
    with _lock:
        return ip in quarantineList


def addToQuarantine(ip, score, reasons, permanent=False):
    with _lock:
        quarantineList[ip] = {
            "since": time.time(),
            "reasons": reasons,
            "score": score,
            "permanent": permanent
        }


def releaseFromQuarantine(ip):
    with _lock:
        quarantineList.pop(ip, None)


def addToRateLimit(ip):
    with _lock:
        rateBuckets[ip] = {"since": time.time()}


def clearAlerts():
    with _lock:
        alertFeed.clear()

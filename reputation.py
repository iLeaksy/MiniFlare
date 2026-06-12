import time
import state


def getRep(ip):
    with state._lock:
        return state.repRecords.get(ip)

def updateRep(ip, delta, tag):
    with state._lock:
        rec = state.repRecords.get(ip)
        if not rec:
            rec = {
                "ip": ip,
                "score": 0,
                "totalRequests": 0,
                "blockedCount": 0,
                "quarantineCount": 0,
                "firstSeen": time.time(),
                "lastSeen": time.time(),
                "tags": []
            }
            state.repRecords[ip] = rec

        rec["score"] = max(0, min(100, rec["score"] + delta))
        rec["lastSeen"] = time.time()
        rec["totalRequests"] += 1

        if delta > 0:
            if tag == "banned" or tag == "quarantined":
                rec["quarantineCount"] += 1
            if tag == "banned":
                rec["blockedCount"] += 1

        if tag and tag not in rec["tags"]:
            rec["tags"].append(tag)


def decayAll():
    with state._lock:
        for ip, rec in state.repRecords.items():
            if rec["score"] > 0:
                rec["score"] = int(rec["score"] * 0.9)


def run():
    while True:
        time.sleep(60)
        decayAll()

import time
import psutil
import state

BASELINE_WINDOW = 60

def run():
    prev = psutil.net_io_counters()
    readings = []
    blDone = False

    while True:
        time.sleep(0.1)
        time.sleep(0.9)
        try:
            curr = psutil.net_io_counters()
            conns = len([c for c in psutil.net_connections() if c.status == "ESTABLISHED"])

            bytesRecv = max(0, curr.bytes_recv - prev.bytes_recv)
            bytesSent = max(0, curr.bytes_sent - prev.bytes_sent)
            pktsIn    = max(0, curr.packets_recv - prev.packets_recv)
            pktsOut   = max(0, curr.packets_sent - prev.packets_sent)

            r = {
                "ts": time.time(),
                "bytesRecv": bytesRecv,
                "bytesSent": bytesSent,
                "pktsIn": pktsIn,
                "pktsOut": pktsOut,
                "conns": conns
            }
            state.addSensorReading(r)
            readings.append(r)

            if not blDone and len(readings) >= BASELINE_WINDOW:
                ar = sum(x["bytesRecv"] for x in readings) / len(readings)
                aS = sum(x["bytesSent"] for x in readings) / len(readings)
                with state._lock:
                    state.baseline["bytesRecv"] = ar
                    state.baseline["bytesSent"] = aS
                    state.baseline["ready"] = True
                blDone = True

            if blDone:
                with state._lock:
                    hist = list(state.sensorHistory)
                if hist:
                    ar = sum(x["bytesRecv"] for x in hist) / len(hist)
                    if ar > 0 and bytesRecv > ar * 3:
                        state.addAlert("WARNING", f"Bandwidth spike: {bytesRecv // 1024} KB/s recv (3x avg)")

            prev = curr
        except Exception as e:
            print(f"sensor error: {e}")

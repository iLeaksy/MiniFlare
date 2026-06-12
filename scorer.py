import state

def calcScore(findings, ip):
    score = 0
    reasons = []
    tc = 0

    for f in findings:
        t = f["type"]

        if t == "sqli":
            score += 40
            reasons.append("SQL injection pattern")
        elif t == "xss":
            score += 35
            reasons.append("XSS pattern")
        elif t == "traversal":
            tc += 1
            reasons.append(f"path traversal ({f['detail']})")
        elif t == "header_anomaly":
            score += 15
            reasons.append(f"header anomaly: {f['detail']}")
        elif t == "rate_moderate":
            score += 20
            reasons.append(f"rate limit: {f['detail']}")
        elif t == "rate_severe":
            base = 45
            if state.baseline["ready"]:
                hist = state.withLock(lambda: list(state.sensorHistory))
                if hist:
                    recent = hist[-1].get("bytesRecv", 0)
                    if recent > state.baseline["bytesRecv"] * 2:
                        base = 65
            score += base
            reasons.append(f"severe rate violation: {f['detail']}")
        elif t == "reputation":
            penalty = int(f["weight"] / 100 * 20)
            score += penalty
            reasons.append(f"reputation penalty ({f['weight']})")

    if tc > 0:
        ts = min(tc * 25, 50)
        score += ts

    score = min(score, 100)
    return score, reasons
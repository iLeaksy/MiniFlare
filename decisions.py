import state
import reputation


def decide(ip, score, reasons):
    if score >= 80:
        state.addToQuarantine(ip, score, reasons, permanent=True)
        state.addAlert("CRITICAL", f"Hard ban: {ip} score={score} — " + ", ".join(reasons))
        reputation.updateRep(ip, +40, "banned")
        return "block"

    if score >= 60:
        state.addToQuarantine(ip, score, reasons, permanent=False)
        state.addAlert("CRITICAL", f"Quarantined: {ip} score={score} — " + ", ".join(reasons))
        reputation.updateRep(ip, +25, "quarantined")
        return "block"

    if score >= 30:
        state.addToRateLimit(ip)
        state.addAlert("WARNING", f"Rate-limited: {ip} score={score} — " + ", ".join(reasons))
        reputation.updateRep(ip, +10, "flagged")
        return "ratelimit"

    reputation.updateRep(ip, -2, None)
    return "allow"

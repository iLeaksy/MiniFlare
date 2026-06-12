import state
import reputation

SQLI_SIGS = ["' or", "union select", "drop table", "--", "xp_"]
XSS_SIGS = ["<script", "javascript:", "onerror="]
TRAVERSAL_SIGS = ["../", "..\\", "/.env", "/.git", "/wp-login", "/admin", "/etc/passwd"]


def checkRate(ip):
    count = state.getRecentRequests(ip, window=10)
    if count > 50:
        return {"type": "rate_severe", "detail": f"{count} req/10s", "weight": 45}
    if count > 15:
        return {"type": "rate_moderate", "detail": f"{count} req/10s", "weight": 20}
    return None


def checkPayload(req):
    findings = []
    target = (req.get("url", "") + " " + req.get("body", "")).lower()

    for sig in SQLI_SIGS:
        if sig in target:
            findings.append({"type": "sqli", "detail": f"signature: {sig}", "weight": 40})
            break

    for sig in XSS_SIGS:
        if sig in target:
            findings.append({"type": "xss", "detail": f"signature: {sig}", "weight": 35})
            break

    seen = set()
    for sig in TRAVERSAL_SIGS:
        if sig in target and sig not in seen:
            seen.add(sig)
            findings.append({"type": "traversal", "detail": f"pattern: {sig}", "weight": 25})

    return findings


def checkHeaders(req):
    findings = []
    hdrs = req.get("headers", {})
    rawHdrs = req.get("rawHeaders", [])

    if not hdrs.get("Host"):
        findings.append({"type": "header_anomaly", "detail": "missing Host header", "weight": 15})

    ua = hdrs.get("User-Agent", "")
    if len(ua) > 300:
        findings.append({"type": "header_anomaly", "detail": "oversized User-Agent", "weight": 15})

    if len(rawHdrs) > 20:
        findings.append({"type": "header_anomaly", "detail": f"{len(rawHdrs)} headers (>20)", "weight": 15})

    xff = hdrs.get("X-Forwarded-For", "")
    if xff.count(",") > 2:
        findings.append({"type": "header_anomaly", "detail": "XFF spoofing pattern", "weight": 15})

    return findings


def checkReputation(ip):
    rec = reputation.getRep(ip)
    if not rec:
        return None
    existing = rec.get("score", 0)
    if existing > 0:
        return {"type": "reputation", "detail": f"existing score {existing}", "weight": existing}
    return None


def inspect(req):
    ip = req.get("ip", "")
    findings = []

    r = checkRate(ip)
    if r:
        findings.append(r)

    findings.extend(checkPayload(req))
    findings.extend(checkHeaders(req))

    r = checkReputation(ip)
    if r:
        findings.append(r)

    return findings

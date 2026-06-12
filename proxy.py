import socket
import threading
import time

import state
import inspector
import scorer
import decisions

PROXY_HOST = "0.0.0.0"
PROXY_PORT = 8080
BUFSIZE = 4096

BLOCK_PAGE = """\
HTTP/1.1 403 Forbidden\r
Content-Type: text/html\r
Connection: close\r
\r
<html><body style="background:#111;color:#eee;font-family:monospace;padding:40px">
<h2 style="color:#f55">&#9888; Blocked by MiniFlare</h2>
<p>Your IP has been flagged.</p>
<p><b>Threat Score:</b> {score}</p>
<p><b>Reasons:</b> {reasons}</p>
<p style="color:#888;font-size:12px">MiniFlare WAF</p>
</body></html>"""


def parseRequest(raw):
    try:
        text = raw.decode("utf-8", errors="replace")
        headers_end = text.find("\r\n\r\n")
        header_block = text[:headers_end] if headers_end != -1 else text
        body = text[headers_end + 4:] if headers_end != -1 else ""

        lines = header_block.split("\r\n")
        request_line = lines[0]
        parts = request_line.split(" ")
        if len(parts) < 2:
            return None

        method = parts[0]
        url = parts[1]
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, _, v = line.partition(":")
                headers[k.strip()] = v.strip()

        host = headers.get("Host", "")
        port = 80
        if method == "CONNECT":
            if ":" in url:
                host, p = url.rsplit(":", 1)
                try:
                    port = int(p)
                except:
                    port = 443
            else:
                host = url
                port = 443
        elif url.startswith("http://"):
            stripped = url[7:]
            slash = stripped.find("/")
            hostpart = stripped[:slash] if slash != -1 else stripped
            if ":" in hostpart:
                host, p = hostpart.rsplit(":", 1)
                try:
                    port = int(p)
                except:
                    port = 80
            else:
                host = hostpart

        return {
            "method": method,
            "url": url,
            "host": host,
            "port": port,
            "headers": headers,
            "body": body,
            "rawHeaders": lines[1:]
        }
    except Exception as e:
        print(f"parseRequest error: {e}")
        return None


def drainTo(src, dst):
    try:
        while True:
            buf = src.recv(BUFSIZE)
            if not buf:
                break
            dst.sendall(buf)
    except:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except:
            pass


def pipeSockets(a, b):
    t1 = threading.Thread(target=drainTo, args=(a, b), daemon=True)
    t2 = threading.Thread(target=drainTo, args=(b, a), daemon=True)
    t1.start()
    t2.start()
    t1.join()
    t2.join()


def rewriteRequest(raw, host):
    try:
        header_end = raw.find(b"\r\n")
        if header_end == -1:
            return raw
        first_line = raw[:header_end].decode("utf-8", errors="replace")
        parts = first_line.split(" ", 2)
        if len(parts) < 3:
            return raw
        method, url, version = parts
        if url.startswith("http://") or url.startswith("https://"):
            after_scheme = url.split("://", 1)[1]
            slash = after_scheme.find("/")
            path = after_scheme[slash:] if slash != -1 else "/"
            new_line = f"{method} {path} {version}".encode()
            return new_line + raw[header_end:]
        return raw
    except Exception as e:
        print(f"rewriteRequest error: {e}")
        return raw


def forwardAndPipe(clientSock, host, port, raw, flagged=False):
    try:
        remote = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        remote.settimeout(15)
        remote.connect((host, port))

        raw = rewriteRequest(raw, host)

        if flagged:
            raw = raw.replace(b"\r\n\r\n", b"\r\nX-MiniFlare-Flagged: true\r\n\r\n", 1)

        remote.sendall(raw)
        pipeSockets(clientSock, remote)
        remote.close()
    except Exception as e:
        print(f"forward error {host}:{port} — {e}")


def handleConnect(clientSock, host, port):
    try:
        remote = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        remote.settimeout(15)
        remote.connect((host, port))
        clientSock.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        pipeSockets(clientSock, remote)
        remote.close()
    except Exception as e:
        print(f"CONNECT error {host}:{port} — {e}")


def sendBlock(clientSock, score, reasons):
    reasonStr = ", ".join(reasons) if reasons else "policy violation"
    page = BLOCK_PAGE.format(score=score, reasons=reasonStr)
    try:
        clientSock.sendall(page.encode())
    except:
        pass


def handleClient(clientSock, addr):
    ip = addr[0]
    try:
        clientSock.settimeout(10)
        try:
            raw = clientSock.recv(BUFSIZE)
        except Exception as e:
            print(f"recv error from {ip}: {e}")
            return

        if not raw:
            return

        req = parseRequest(raw)
        if not req:
            return

        hdrs = req.get("headers", {})
        xff = hdrs.get("X-Forwarded-For", "").split(",")[0].strip()
        xri = hdrs.get("X-Real-IP", "").strip()
        effectiveIp = xff or xri or ip
        req["ip"] = effectiveIp

        if req["method"] == "CONNECT":
            state.logRequest({
                "ts": time.time(), "ip": effectiveIp,
                "method": "CONNECT", "url": req["url"],
                "score": 0, "decision": "tunnel"
            })
            handleConnect(clientSock, req["host"], req["port"])
            return

        if state.isQuarantined(effectiveIp):
            with state._lock:
                entry = state.quarantineList.get(effectiveIp, {})
            sendBlock(clientSock, entry.get("score", 100), entry.get("reasons", []))
            return

        findings = inspector.inspect(req)
        score, reasons = scorer.calcScore(findings, effectiveIp)
        decision = decisions.decide(effectiveIp, score, reasons)

        state.logRequest({
            "ts": time.time(), "ip": effectiveIp,
            "method": req["method"], "url": req["url"],
            "score": score, "decision": decision
        })

        if decision == "block":
            sendBlock(clientSock, score, reasons)
            return

        flagged = decision == "ratelimit"
        forwardAndPipe(clientSock, req["host"], req["port"], raw, flagged)

    except Exception as e:
        print(f"handleClient error {ip}: {e}")
    finally:
        try:
            clientSock.close()
        except:
            pass


def run():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((PROXY_HOST, PROXY_PORT))
    srv.listen(128)
    print(f"[proxy] listening on {PROXY_HOST}:{PROXY_PORT}")

    while True:
        try:
            conn, addr = srv.accept()
            t = threading.Thread(target=handleClient, args=(conn, addr), daemon=True)
            t.start()
        except:
            print("accept failed, skipping")
            continue

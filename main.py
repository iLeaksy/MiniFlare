# author: Kristijan Stojmanovski <kris.stojmanovski@gmail.com>
# description: MiniFlare WAF - A simple web application firewall.
import threading
import proxy
import sensor
import reputation
import dashboard

if __name__ == "__main__":
    print("MiniFlare WAF starting...")
    print("Proxy -> http://localhost:8080")
    print("Dashboard -> http://localhost:5000")
    threading.Thread(target=proxy.run,      daemon=True).start()
    threading.Thread(target=sensor.run,     daemon=True).start()
    threading.Thread(target=reputation.run, daemon=True).start()
    dashboard.run()

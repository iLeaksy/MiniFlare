const socket = io();

const MAX_PTS  = 60;
const recvData = new Array(MAX_PTS).fill(0);
const sentData = new Array(MAX_PTS).fill(0);

const chart = new Chart(document.getElementById("trafficChart"), {
  type: "line",
  data: {
    labels: new Array(MAX_PTS).fill(""),
    datasets: [
      {
        label: "Recv KB/s",
        data: recvData,
        borderColor: "#60a5fa",
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.3,
        fill: true,
        backgroundColor: "rgba(96,165,250,0.08)"
      },
      {
        label: "Sent KB/s",
        data: sentData,
        borderColor: "#4ade80",
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.3,
        fill: true,
        backgroundColor: "rgba(74,222,128,0.05)"
      }
    ]
  },
  options: {
    animation: false,
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: {
          color: "#8b8fa8",
          font: { size: 11, family: "'Inter', sans-serif" },
          boxWidth: 12,
          padding: 16
        }
      },
      tooltip: {
        backgroundColor: "#12132a",
        borderColor: "#2e3050",
        borderWidth: 1,
        titleColor: "#e2e4f0",
        bodyColor: "#8b8fa8",
        titleFont: { family: "'Inter', sans-serif", size: 11 },
        bodyFont:  { family: "'Inter', sans-serif", size: 11 }
      }
    },
    scales: {
      x: { display: false },
      y: {
        min: 0,
        grid:  { color: "rgba(255,255,255,0.04)" },
        ticks: {
          color: "#4a4d6a",
          font: { size: 10, family: "'Inter', sans-serif" },
          callback: v => v + " KB/s"
        }
      }
    }
  }
});

function fmtTime(ts) {
  return new Date(ts * 1000).toLocaleTimeString();
}

function fmtUptime(s) {
  if (s < 60)   return s + "s";
  if (s < 3600) return Math.floor(s / 60) + "m " + (s % 60) + "s";
  return Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m";
}

function esc(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function scoreClass(n) {
  if (n >= 60) return "c-red";
  if (n >= 30) return "c-amber";
  return "c-green";
}

function decisionBadge(d) {
  if (d === "block")     return '<span class="badge badge-red">block</span>';
  if (d === "ratelimit") return '<span class="badge badge-amber">rate</span>';
  if (d === "tunnel")    return '<span class="badge badge-blue">tunnel</span>';
  return '<span class="badge badge-green">allow</span>';
}

function alertBadge(lvl) {
  if (lvl === "CRITICAL") return '<span class="badge badge-red">CRIT</span>';
  if (lvl === "WARNING")  return '<span class="badge badge-amber">WARN</span>';
  return '<span class="badge badge-blue">INFO</span>';
}

socket.on("state_update", function(d) {
  const stats = d.stats || {};

  document.getElementById("s-req").textContent    = stats.totalRequests   || 0;
  document.getElementById("s-alerts").textContent = stats.alertCount      || 0;
  document.getElementById("uptime").textContent   = fmtUptime(stats.uptime || 0);

  const quarCount = stats.activeQuarantines || 0;
  const quarEl    = document.getElementById("s-quar");
  quarEl.textContent = quarCount;
  quarEl.className   = "stat-num" + (quarCount > 0 ? " danger" : "");

  const traffic = d.traffic || [];
  document.getElementById("req-count").textContent = traffic.length + " entries";

  if (traffic.length > 0) {
    const avg  = Math.round(traffic.reduce((a, t) => a + (t.score || 0), 0) / traffic.length);
    const el   = document.getElementById("s-avgscore");
    el.textContent = avg;
    el.className   = "stat-num" + (avg >= 60 ? " danger" : avg >= 30 ? " warn" : "");
  }

  const sensor = d.sensor || [];
  const n      = Math.min(sensor.length, MAX_PTS);
  const slice  = sensor.slice(-n);
  for (let i = 0; i < MAX_PTS; i++) {
    const idx = i - (MAX_PTS - n);
    if (idx >= 0 && idx < slice.length) {
      recvData[i] = (slice[idx].bytesRecv / 1024).toFixed(1);
      sentData[i] = (slice[idx].bytesSent / 1024).toFixed(1);
    } else {
      recvData[i] = 0;
      sentData[i] = 0;
    }
  }
  chart.update("none");

  const tbody = document.getElementById("traffic-body");
  if (!traffic.length) {
    tbody.innerHTML = '<tr class="empty-row"><td colspan="6">No traffic yet</td></tr>';
  } else {
    tbody.innerHTML = [...traffic].reverse().slice(0, 50).map(t => `<tr>
      <td>${fmtTime(t.ts)}</td>
      <td>${esc(t.ip)}</td>
      <td>${esc(t.method)}</td>
      <td title="${esc(t.url)}">${esc(t.url)}</td>
      <td class="${scoreClass(t.score)}">${t.score}</td>
      <td>${decisionBadge(t.decision)}</td>
    </tr>`).join("");
  }

  const alerts = d.alerts || [];
  const abody  = document.getElementById("alerts-body");
  if (!alerts.length) {
    abody.innerHTML = '<tr class="empty-row"><td colspan="3">No alerts yet</td></tr>';
  } else {
    abody.innerHTML = [...alerts].reverse().slice(0, 30).map(a => `<tr>
      <td>${alertBadge(a.level)}</td>
      <td style="white-space:nowrap;">${fmtTime(a.ts)}</td>
      <td>${esc(a.msg)}</td>
    </tr>`).join("");
  }

  const qlist = d.quarantine || [];
  const qbody = document.getElementById("quarantine-body");
  document.getElementById("quar-count").textContent = qlist.length ? qlist.length + " active" : "";

  if (!qlist.length) {
    qbody.innerHTML = '<tr class="empty-row"><td colspan="5">No quarantined IPs</td></tr>';
  } else {
    qbody.innerHTML = qlist.map(q => {
      const statusBadge = q.permanent
        ? '<span class="badge badge-red">Banned</span>'
        : '<span class="badge badge-amber">Quarantined</span>';
      return `<tr>
        <td>${esc(q.ip)}</td>
        <td class="c-red">${q.score}</td>
        <td>${fmtTime(q.since)}</td>
        <td>${statusBadge}</td>
        <td style="white-space:nowrap;">
          <button class="link-btn" onclick="releaseIp('${esc(q.ip)}')">Release</button>
          &nbsp;
          <button class="link-btn" style="color:#f87171;border-color:rgba(248,113,113,0.3)" onclick="banIp('${esc(q.ip)}')">Ban</button>
        </td>
      </tr>`;
    }).join("");
  }

  const lb    = d.leaderboard || [];
  const lbody = document.getElementById("leaderboard-body");
  if (!lb.length) {
    lbody.innerHTML = '<tr class="empty-row"><td colspan="5">No data yet</td></tr>';
  } else {
    lbody.innerHTML = lb.map((r, i) => `<tr>
      <td style="color:#4a4d6a;">${i + 1}</td>
      <td>${esc(r.ip)}</td>
      <td class="${scoreClass(r.score)}">${r.score}</td>
      <td>${r.totalRequests}</td>
      <td style="color:#8b8fa8;">${(r.tags || []).join(", ")}</td>
    </tr>`).join("");
  }
});

async function runDemo(attack, btn, durationSec) {
  const orig = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>' + orig;
  try {
    await fetch("/demo/" + attack, { method: "POST" });
  } catch(e) {}
  setTimeout(() => {
    btn.disabled = false;
    btn.innerHTML = orig;
  }, (durationSec || 3) * 1000);
}

async function releaseIp(ip) {
  await fetch("/quarantine/release/" + ip, { method: "POST" });
}

async function banIp(ip) {
  await fetch("/quarantine/ban/" + ip, { method: "POST" });
}

async function clearAlerts() {
  await fetch("/alerts/clear", { method: "POST" });
}

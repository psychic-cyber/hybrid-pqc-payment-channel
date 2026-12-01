const tipEl = document.getElementById("tipEl");

function showTip(evt, html) {
    if (!tipEl) return;
    tipEl.innerHTML = html;
    tipEl.style.display = "block";
    tipEl.style.left = `${evt.clientX + 14}px`;
    tipEl.style.top = `${evt.clientY + 14}px`;
}

function hideTip() {
    if (!tipEl) return;
    tipEl.style.display = "none";
}

function renderChannelSummary(ch, lastUpdate) {
    if (!ch) return;
    const chId = ch.channel_id ?? "—";
    document.getElementById("mChannel").textContent = chId;
    document.getElementById("mSeqMode").textContent = `#${ch.sequence_no ?? "—"} · ${ch.mode ?? "—"}`;
    document.getElementById("mBalA").textContent = ch.balance_a ?? "—";
    document.getElementById("mBalB").textContent = ch.balance_b ?? "—";

    const hashText = ch.state_hash ? `0x${String(ch.state_hash).replace(/^0x/i, "")}` : "—";
    const sigText = lastUpdate
        ? ` · sigs A/B: ${lastUpdate.sig_a_bytes}B / ${lastUpdate.sig_b_bytes}B (ECDSA + ML-DSA-44)`
        : " · monotonic seq check active";
    document.getElementById("hashBar").innerHTML =
        `<span>state_hash [${chId}]:</span>${hashText}${sigText}`;
}

function renderHistoryTable(items) {
    const host = document.getElementById("ledgerHost");
    if (!host) return;
    if (!items || !items.length) {
        host.innerHTML = `<div class="sub-meta">No signed updates in current session.</div>`;
        return;
    }

    let body = "";
    for (const it of items) {
        body += `<tr>
      <td>#${it.sequence_no}</td>
      <td>${it.sender} &rarr; ${it.amount}</td>
      <td>${it.mode}</td>
      <td>${it.balance_a}/${it.balance_b}</td>
      <td>${it.sig_a_bytes}B/${it.sig_b_bytes}B</td>
    </tr>`;
    }

    host.innerHTML = `
    <div class="table-scroll">
      <table>
        <thead>
          <tr><th>Seq</th><th>Flow</th><th>Mode</th><th>Bal A/B</th><th>Sigs</th></tr>
        </thead>
        <tbody>${body}</tbody>
      </table>
    </div>
  `;
}

function renderLatencyChart(rows) {
    const host = document.getElementById("latencyChartHost");
    if (!host) return;
    if (!rows || !rows.length) {
        host.innerHTML = `<div class="sub-meta">No benchmark data available.</div>`;
        return;
    }

    const w = 660;
    const rowH = 34;
    const gap = 14;
    const padLeft = 225;
    const padRight = 135;
    const padTop = 24;
    const h = padTop + rows.length * (rowH + gap) + 10;
    const maxMs = Math.max(
        ...rows.map(r => Math.max(Number(r.sign_ms?.mean_ms || 0), Number(r.verify_ms?.mean_ms || 0))),
        0.001
    );
    const plotW = w - padLeft - padRight;

    const classicalRow = rows.find(r => String(r.label).toLowerCase().includes("classical"));
    const mldsa44Row = rows.find(r => String(r.label).toLowerCase() === "ml-dsa-44 (ml_dsa)");

    let lines = "";
    rows.forEach((r, i) => {
        const y = padTop + i * (rowH + gap);
        const signMs = Number(r.sign_ms?.mean_ms || 0);
        const verMs = Number(r.verify_ms?.mean_ms || 0);
        const sigB = r.signature_bytes ?? "—";
        const sw = Math.max(3, (signMs / maxMs) * plotW);
        const vw = Math.max(3, (verMs / maxMs) * plotW);

        let bundleNote = "";
        if (String(r.label).toLowerCase().includes("hybrid") && classicalRow && mldsa44Row) {
            bundleNote = `<br/>Bundle: ~${classicalRow.signature_bytes}B ECDSA + ${mldsa44Row.signature_bytes}B ML-DSA-44`;
        }
        const tipHtml = `<strong>${r.label}</strong><br/>Signature: ${sigB} B${bundleNote}<br/>Sign Mean: ${signMs} ms<br/>Verify Mean: ${verMs} ms`;

        lines += `
      <text x="${padLeft - 10}" y="${y + 15}" text-anchor="end" fill="#e6edf3" font-family="JetBrains Mono, monospace" font-size="11">${r.label}</text>
      <rect x="${padLeft}" y="${y + 2}" width="${plotW}" height="10" rx="3" fill="#121822" />
      <rect x="${padLeft}" y="${y + 2}" width="${sw}" height="10" rx="3" fill="#38bdf8" style="cursor:pointer;"
        onmousemove="showTip(event, \`${tipHtml}\`)" onmouseleave="hideTip()" />
      <text x="${padLeft + sw + 6}" y="${y + 10}" fill="#a8b2be" font-family="JetBrains Mono, monospace" font-size="10">${signMs}ms · ${sigB}B</text>

      <rect x="${padLeft}" y="${y + 16}" width="${plotW}" height="10" rx="3" fill="#121822" />
      <rect x="${padLeft}" y="${y + 16}" width="${vw}" height="10" rx="3" fill="#64748b" style="cursor:pointer;"
        onmousemove="showTip(event, \`${tipHtml}\`)" onmouseleave="hideTip()" />
      <text x="${padLeft + vw + 6}" y="${y + 24}" fill="#7d8590" font-family="JetBrains Mono, monospace" font-size="10">${verMs}ms</text>
    `;
    });

    host.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Sign vs Verify Latency">
      <text x="${padLeft}" y="13" fill="#38bdf8" font-family="JetBrains Mono, monospace" font-size="10">SIGN MEAN + SIG BYTES</text>
      <text x="${padLeft + 175}" y="13" fill="#7d8590" font-family="JetBrains Mono, monospace" font-size="10">VERIFY MEAN (ms)</text>
      ${lines}
    </svg>
  `;
}

function renderGasChart(gasObj) {
  const host = document.getElementById("gasChartHost");
  if (!host) return;
  const g = gasObj?.gas_used;
  if (!g) {
    host.innerHTML = `<div class="sub-meta">No gas data available.</div>`;
    return;
  }

  const deployVal = Number(g.deploy || 0);
  const openVal = Number(g.open_channel || 0);
  const settleVal = Number(g.settle_channel_ecdsa || 0);

  const items = [
    { label: "Deploy Contract", val: deployVal, color: "#475569" },
    { label: "Open Channel", val: openVal, color: "#0284c7" },
    { label: "Settle (ECDSA)", val: settleVal, color: "#38bdf8" }
  ];
  const maxVal = Math.max(...items.map(x => x.val), 1);

  const w = 660;
  const barH = 28;
  const gap = 18;
  const padLeft = 155;
  const padRight = 125;
  const padTop = 22;
  const h = padTop + items.length * (barH + gap) + 8;
  const plotW = w - padLeft - padRight;

  let bars = "";
  items.forEach((it, i) => {
    const y = padTop + i * (barH + gap);
    const bw = Math.max(5, (it.val / maxVal) * plotW);
    const tipHtml = `<strong>${it.label}</strong><br/>Gas Used: ${it.val.toLocaleString()}`;

    bars += `
      <text x="${padLeft - 10}" y="${y + 18}" text-anchor="end" fill="#e6edf3" font-family="JetBrains Mono, monospace" font-size="11">${it.label}</text>
      <rect x="${padLeft}" y="${y}" width="${plotW}" height="${barH}" rx="4" fill="#121822" />
      <rect x="${padLeft}" y="${y}" width="${bw}" height="${barH}" rx="4" fill="${it.color}" style="cursor:pointer;"
        onmousemove="showTip(event, \`${tipHtml}\`)" onmouseleave="hideTip()" />
      <text x="${padLeft + bw + 8}" y="${y + 18}" fill="#a8b2be" font-family="JetBrains Mono, monospace" font-size="10.5">${it.val.toLocaleString()}</text>
    `;
  });

  const settleVsOpen = openVal > 0 ? `${((settleVal / openVal) * 100).toFixed(1)}%` : "—";
  const settleVsDeploy = deployVal > 0 ? `${((settleVal / deployVal) * 100).toFixed(2)}%` : "—";
  const openPlusSettle = (openVal + settleVal).toLocaleString();

  host.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="On-Chain Gas">
      <text x="${padLeft}" y="12" fill="#7d8590" font-family="JetBrains Mono, monospace" font-size="10">GAS UNITS</text>
      ${bars}
    </svg>
    <div class="gas-metrics-row">
      <div class="gas-stat">
        <div class="g-lbl">settle / open</div>
        <div class="g-val">${settleVsOpen}</div>
      </div>
      <div class="gas-stat">
        <div class="g-lbl">settle / deploy</div>
        <div class="g-val">${settleVsDeploy}</div>
      </div>
      <div class="gas-stat">
        <div class="g-lbl">open + settle</div>
        <div class="g-val">${openPlusSettle}</div>
      </div>
    </div>
  `;
}

async function refreshState() {
    const res = await fetch("/api/state");
    const data = await res.json();

    renderChannelSummary(data.channel, data.last_update);
    renderHistoryTable(data.history);

    const rpcEl = document.getElementById("rpcPill");
    if (data.ganache_connected) {
        rpcEl.innerHTML = `<span class="dot up"></span><span>Ganache · connected</span>`;
    } else {
        rpcEl.innerHTML = `<span class="dot down"></span><span>Ganache · offline</span>`;
    }

    const gasObj = data.gas_benchmarks || {};
    document.getElementById("contractLine").textContent =
        `contract: ${gasObj.contract_address ?? "—"}`;
    renderGasChart(gasObj);

    const gas = gasObj.gas_used;
    const gasTableHost = document.getElementById("gasTableHost");
    if (gas) {
        gasTableHost.innerHTML = `
      <div class="table-scroll">
        <table>
          <thead><tr><th>Operation</th><th>Gas Used</th></tr></thead>
          <tbody>
            <tr><td>Deploy Contract</td><td>${Number(gas.deploy).toLocaleString()}</td></tr>
            <tr><td>Open Channel</td><td>${Number(gas.open_channel).toLocaleString()}</td></tr>
            <tr><td>Settle Channel (ECDSA)</td><td>${Number(gas.settle_channel_ecdsa).toLocaleString()}</td></tr>
          </tbody>
        </table>
      </div>
    `;
    } else {
        gasTableHost.textContent = "No gas benchmark data.";
    }

    const rows = data.crypto_benchmarks || [];
    renderLatencyChart(rows);

    const cryptoTableHost = document.getElementById("cryptoTableHost");
    if (rows.length) {
        let html = `<div class="table-scroll"><table><thead><tr><th>Scheme</th><th>Sig</th><th>Sign</th><th>Verify</th></tr></thead><tbody>`;
        for (const r of rows) {
            html += `<tr>
        <td>${r.label}</td>
        <td>${r.signature_bytes} B</td>
        <td>${r.sign_ms?.mean_ms ?? "—"} ms</td>
        <td>${r.verify_ms?.mean_ms ?? "—"} ms</td>
      </tr>`;
        }
        html += `</tbody></table></div>`;
        cryptoTableHost.innerHTML = html;
    } else {
        cryptoTableHost.textContent = "No crypto benchmark data.";
    }
}

async function sendPayment() {
    const sender = document.getElementById("sender").value;
    const amount = Number(document.getElementById("amount").value);
    const mode = document.getElementById("mode").value;
    const note = document.getElementById("txNote");

    const res = await fetch("/api/channel/update", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sender, amount, mode })
    });
    const out = await res.json();
    if (!out.ok) {
        note.innerHTML = `<span style="color:var(--err);">Error: ${out.error}</span>`;
        return;
    }

    const u = out.update;
    renderChannelSummary(out.channel, u);
    renderHistoryTable(out.history);
    note.innerHTML = `seq #${u.sequence_no} · mode: ${u.mode} · A/B: ${u.balance_a}/${u.balance_b} · sigs: ${u.sig_a_bytes}B/${u.sig_b_bytes}B`;
}

async function resetChannel() {
    const res = await fetch("/api/channel/reset", { method: "POST" });
    const out = await res.json();
    renderChannelSummary(out.channel, null);
    renderHistoryTable(out.history);
    document.getElementById("txNote").textContent = "Channel reset.";
}

async function runAttackDemo() {
    const log = document.getElementById("demoOutput");
    log.textContent = "Running nonce-reuse exploit and verification checks...";
    const res = await fetch("/api/attack/nonce-reuse", { method: "POST" });
    const out = await res.json();
    log.textContent = out.logs || JSON.stringify(out.return_value, null, 2);
}

refreshState();
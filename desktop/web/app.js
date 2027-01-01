/**
 * Meleven Driver v1.0 — Clean, Crash-Free Pure Hardware & 3D PC Controller
 * Two focused tabs:
 * 1) Ana PC (Interactive 360° 3D Monster Abra A5 V20.4 — click ANY part to control it!)
 * 2) Bağlı Aygıtlar (Blic T60 RGB, Mouse, Audio/Mic, Camera, Manual Drivers)
 */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const setStatus = (msg) => { if ($("statusText")) $("statusText").textContent = `● ${msg}`; };

  async function apiGet(url) {
    const r = await fetch(url, { cache: "no-store" });
    return r.json();
  }
  async function apiPost(url, body = {}) {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return r.json();
  }

  const state = {
    tab: "pc",
    selectedPart: "fans",
    tray: {},
    monster: {},
    hwProfile: null,
    mirror: {},
    ports: null,
    lastChangeSeq: -1,
    lastDeviceVersion: -1,
    lastPortsSig: "",
    toastTimer: 0,
    devices: [],
    customDrivers: [],
    devFilter: "all",
    selectedDevKey: null,
    camStream: null,
    viewer: null,
  };

  let _devPollTimer = 0;
  let _devKeyListener = null;
  let _devGamepadRaf = 0;
  let _audioCtx = null;

  function stopDeviceTimers() {
    if (_devPollTimer) { clearInterval(_devPollTimer); _devPollTimer = 0; }
    if (_devGamepadRaf) { cancelAnimationFrame(_devGamepadRaf); _devGamepadRaf = 0; }
    if (_devKeyListener) { window.removeEventListener("keydown", _devKeyListener); _devKeyListener = null; }
  }

  function playTestTone(pan = 0) {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!_audioCtx) _audioCtx = new AC();
      if (_audioCtx.state === "suspended") _audioCtx.resume();
      const osc = _audioCtx.createOscillator();
      const gain = _audioCtx.createGain();
      const panner = _audioCtx.createStereoPanner ? _audioCtx.createStereoPanner() : null;
      osc.type = "sine";
      osc.frequency.setValueAtTime(pan < 0 ? 440 : (pan > 0 ? 554 : 494), _audioCtx.currentTime);
      gain.gain.setValueAtTime(0.001, _audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.18, _audioCtx.currentTime + 0.04);
      gain.gain.exponentialRampToValueAtTime(0.001, _audioCtx.currentTime + 0.48);
      if (panner) {
        panner.pan.value = pan;
        osc.connect(gain); gain.connect(panner); panner.connect(_audioCtx.destination);
      } else {
        osc.connect(gain); gain.connect(_audioCtx.destination);
      }
      osc.start();
      osc.stop(_audioCtx.currentTime + 0.5);
    } catch {}
  }

  async function loadPorts(force = false) {
    try {
      const p = await apiGet(`/api/system/ports${force ? "?force=1" : ""}`);
      if (p && p.ok) {
        state.ports = p;
        state.lastPortsSig = p.signature || "";
        state.viewer?.applyPortsData(p);
        if (state.selectedPart === "ports") renderPartControls("ports");
        if (state.tab === "devices" && state.devFilter === "ports") renderPortsInDevicesTab();
        if (activePopoverPart === "ports" && !$("abra3dPopover")?.classList.contains("hidden")) {
          const popBody = $("abra3dPopover")?.querySelector(".abra-pop-body");
          if (popBody) {
            popBody.innerHTML = `${buildPortsHtml(true)}<div class="grid2" style="margin-top:4px;"><button id="popRefreshPorts" class="btn btn-primary btn-sm">↻ Portları Tara</button><button id="popPortsGuide" class="btn btn-sm">📖 Port Haritası</button></div>`;
            $("popRefreshPorts")?.addEventListener("click", () => loadPorts(true));
            $("popPortsGuide")?.addEventListener("click", () => { close3DPopover(); openPcGuide("ports"); });
          }
        }
      }
    } catch {}
  }

  function buildPortsHtml(compact = false) {
    const p = state.ports;
    if (!p) {
      return `<div style="font-size:11.5px;color:var(--sec);padding:6px 0;">🔍 Fiziksel portlar taranıyor...</div>`;
    }
    const usbs = Array.isArray(p.usbDevices) ? p.usbDevices : [];
    const phys = Array.isArray(p.physicalPorts) ? p.physicalPorts : [];
    const wired = phys.filter((x) => x.side !== "wireless");
    const wireless = phys.filter((x) => x.side === "wireless");

    if (compact) {
      const activeWired = wired.filter((x) => x.occupied);
      const usbRows = usbs.slice(0, 4).map((u) => `
        <div class="port-row occupied">
          <div class="port-main">
            <div class="port-name">${u.icon || "🔌"} ${esc(u.name)}</div>
            <div class="port-sub">${esc(u.portLabel)} · ${esc(u.vidPid || u.manufacturer)}</div>
          </div>
          <span class="port-badge on">● TAKILI</span>
        </div>
      `).join("");
      const wiredRows = activeWired.slice(0, 3).map((w) => `
        <div class="port-row occupied">
          <div class="port-main">
            <div class="port-name">${w.icon} ${esc(w.label)}</div>
            <div class="port-sub">${esc(w.device)}</div>
          </div>
          <span class="port-badge on">● TAKILI</span>
        </div>
      `).join("");
      const freeNames = wired.filter((x) => !x.occupied).map((x) => x.label.split(" ")[0]).join(", ");
      return `
        <div style="font-size:11px;color:var(--green-2);font-weight:800;">🔌 ${p.occupiedPhysical ?? (usbs.length + activeWired.length)} Fiziksel Port Dolu · ${usbs.length} USB Cihaz</div>
        ${usbRows || `<div style="font-size:11px;color:var(--muted);">Harici USB cihaz takılı değil.</div>`}
        ${wiredRows}
        ${freeNames ? `<div style="font-size:10px;color:var(--muted);">Boş portlar: ${esc(freeNames)}</div>` : ""}
      `;
    }

    const usbHtml = usbs.length
      ? usbs.map((u) => `
          <div class="port-row occupied clickable" data-jump-usb="${esc(u.category || "all")}">
            <div class="port-main">
              <div class="port-name">${u.icon || "🔌"} ${esc(u.name)}</div>
              <div class="port-sub">${esc(u.portLabel)} · ${esc(u.speedHint || "USB")} · ${esc(u.vidPid || "")}</div>
            </div>
            <span class="port-badge on">● TAKILI</span>
          </div>
        `).join("")
      : `<div class="port-row"><div class="port-main"><div class="port-name">Harici USB Portları</div><div class="port-sub">Takılı harici USB cihazı yok</div></div><span class="port-badge off">○ Boş</span></div>`;

    const wiredHtml = wired.map((w) => `
      <div class="port-row ${w.occupied ? "occupied" : ""}">
        <div class="port-main">
          <div class="port-name">${w.icon} ${esc(w.label)} <span style="font-weight:600;color:var(--muted);font-size:10px;">· ${esc(w.sideLabel)}</span></div>
          <div class="port-sub">${esc(w.device)}</div>
        </div>
        <span class="port-badge ${w.occupied ? "on" : "off"}">${w.occupied ? "● TAKILI" : "○ Boş"}</span>
      </div>
    `).join("");

    const wirelessHtml = wireless.map((w) => `
      <div class="port-row ${w.occupied ? "occupied" : ""}">
        <div class="port-main">
          <div class="port-name">${w.icon} ${esc(w.label)}</div>
          <div class="port-sub">${esc(w.device)}</div>
        </div>
        <span class="port-badge ${w.occupied ? "on" : "off"}">${w.occupied ? "● BAĞLI" : "○ Kapalı"}</span>
      </div>
    `).join("");

    return `
      <div class="port-section-lbl"><span>🔌 TAKILI USB PORTLARI (${usbs.length})</span><span style="color:var(--muted);font-weight:700;">${esc(p.scannedAt || "")}</span></div>
      ${usbHtml}
      <div class="port-section-lbl"><span>🖥️ ARKA &amp; YAN FİZİKSEL PORTLAR</span><span>${p.occupiedPhysical ?? 0} Dolu</span></div>
      ${wiredHtml}
      <div class="port-section-lbl"><span>📡 KABLOSUZ AĞ &amp; BLUETOOTH</span></div>
      ${wirelessHtml}
    `;
  }

  function showLiveChangeToast(ev) {
    const toast = $("liveChangeToast");
    if (!toast || !ev) return;
    toast.innerHTML = `<span>${ev.icon || "⚡"}</span><strong>${esc(ev.title)}</strong><span>· ${esc(ev.detail)}</span>`;
    toast.dataset.part = ev.part || "chassis";
    toast.classList.remove("hidden");
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => toast.classList.add("hidden"), 4500);
  }

  function renderLiveChangeFeed(changes, newestSeq) {
    const box = $("liveChangeFeed");
    const pill = $("liveChangeCountPill");
    if (!box) return;
    if (!Array.isArray(changes) || !changes.length) return;
    if (pill) pill.textContent = `${changes.length} Algılandı`;
    box.innerHTML = changes.slice(0, 8).map((c, idx) => `
      <div class="change-feed-row ${idx === 0 && c.seq === newestSeq ? "fresh" : ""}" data-cf-part="${esc(c.part || "chassis")}">
        <span style="font-size:14px;flex-shrink:0;">${c.icon || "⚡"}</span>
        <div class="cf-body">
          <div class="cf-title">${esc(c.title)}</div>
          <div class="cf-det">${esc(c.detail)}</div>
        </div>
        <span class="cf-time">${esc(c.time || "")}</span>
      </div>
    `).join("");
    box.querySelectorAll(".change-feed-row").forEach((row) => {
      row.addEventListener("click", () => {
        const pk = row.dataset.cfPart || "chassis";
        const camMap = { fans: "fans", keyboard: "kb", touchpad: "kb", ports: "rear", power: "rear", display: "front", speakers: "left", webcam: "front", chassis: "lid" };
        if (camMap[pk]) state.viewer?.setCameraPreset(camMap[pk]);
        select3DPart(pk);
      });
    });
  }

  function stopCamera() {
    if (state.camStream) {
      try { state.camStream.getTracks().forEach((t) => t.stop()); } catch {}
      state.camStream = null;
    }
  }

  // ===== TAB SWITCHING =====
  function switchTab(tab) {
    state.tab = tab;
    stopCamera();
    stopDeviceTimers();
    $("tabBtnPc")?.classList.toggle("active", tab === "pc");
    $("tabBtnDevices")?.classList.toggle("active", tab === "devices");
    $("viewPc")?.classList.toggle("hidden", tab !== "pc");
    $("viewDevices")?.classList.toggle("hidden", tab !== "devices");
    if (state.viewer) {
      state.viewer.setPaused(tab !== "pc");
      if (tab === "pc") setTimeout(() => state.viewer.resize(), 40);
    }
    if (tab === "devices") {
      loadDevices();
    }
  }

  // ===== 3D PART INTERACTIVE CONTEXT INSPECTOR + FLOATING ON-MODEL POPOVER =====
  let activePopoverPart = null;

  function close3DPopover() {
    activePopoverPart = null;
    $("abra3dPopover")?.classList.add("hidden");
  }

  function open3DPopover(partKey, meta, anchor) {
    const pop = $("abra3dPopover");
    const stage = $("abra3dStage");
    if (!pop || !stage) return;
    activePopoverPart = partKey;
    const t = state.tray || {};
    const m = state.monster || {};
    const hp = state.hwProfile || {};

    let bodyHtml = "";
    if (partKey === "fans") {
      const curMode = String(state.mirror.fanMode || (m.fan && m.fan.mode) || "gaming").toLowerCase();
      const tNow = state.mirror.temps || {};
      const tempStrip = (tNow.cpuC != null || tNow.gpuC != null)
        ? `<div id="popTempStrip" style="display:flex;gap:8px;padding:6px 9px;border-radius:10px;background:rgba(var(--accent-rgb),0.08);border:1px solid rgba(var(--accent-rgb),0.26);font-size:11px;font-weight:800;">
             <span>🌡️ CPU <strong style="color:${(tNow.cpuStatus && tNow.cpuStatus.color) || 'var(--green-2)'};">${tNow.cpuC != null ? `${Math.round(tNow.cpuC)}°C` : "--"}</strong></span>
             <span style="opacity:0.35;">|</span>
             <span>GPU <strong style="color:${(tNow.gpuStatus && tNow.gpuStatus.color) || '#38bdf8'};">${tNow.gpuC != null ? `${Math.round(tNow.gpuC)}°C` : "--"}</strong></span>
           </div>`
        : "";
      const rpmLine = state.mirror.isAdmin
        ? `<div id="popRpmTxt" style="font-size:10.5px;color:var(--green-2);font-weight:800;">🛡️ EC Aktif${state.mirror.cpuFanRpm != null ? ` · CPU ${state.mirror.cpuFanRpm} / GPU ${state.mirror.gpuFanRpm ?? 0} RPM` : ""}</div>`
        : `<button id="popBtnElev" class="btn btn-sm" style="border-color:rgba(245,158,11,0.55);color:#fbbf24;">⚠️ Fiziksel Fan/LED için Yetki Aç</button>`;
      bodyHtml = `
        ${tempStrip}
        ${rpmLine}
        <div class="grid3">
          <button class="btn btn-sm ${curMode === "office" ? "btn-primary" : ""}" data-pfan="office">🍃 Ofis</button>
          <button class="btn btn-sm ${curMode === "gaming" || curMode === "auto" ? "btn-primary" : ""}" data-pfan="gaming">🎮 Oyun</button>
          <button class="btn btn-sm ${curMode === "turbo" ? "btn-primary" : ""}" data-pfan="turbo">🔥 Turbo</button>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--sec);"><span>CPU Güç Limiti</span><strong id="popCpuLim">%${(m.fan && m.fan.cpuMaxPct) ?? 100}</strong></div>
        <input id="popRngCpu" type="range" min="40" max="100" value="${(m.fan && m.fan.cpuMaxPct) ?? 100}" />
      `;
    } else if (partKey === "keyboard") {
      const lk = state.mirror.laptopKbd || m.laptopKbd || {};
      const col = lk.color || "#00e664";
      const br = typeof lk.brightness === "number" ? lk.brightness : 4;
      const pwr = lk.power !== false && br > 0;
      bodyHtml = `
        ${state.mirror.isAdmin ? "" : `<button id="popBtnElev" class="btn btn-sm" style="border-color:rgba(245,158,11,0.55);color:#fbbf24;">⚠️ Fiziksel Klavye Işığı için Yetki Aç</button>`}
        <div class="row" style="margin:0;"><span>💡 Klavye Işığı</span><input id="popKbPwr" type="checkbox" ${pwr ? "checked" : ""} /></div>
        <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--sec);"><span>Parlaklık (0–4)</span><strong id="popKbBrLbl">${br}/4</strong></div>
        <input id="popKbBr" type="range" min="0" max="4" value="${br}" />
        <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
          <div style="display:flex;gap:5px;flex-wrap:wrap;">
            ${["#00e664","#38bdf8","#a855f7","#ff4d6d","#f59e0b","#ffffff"].map(c => `<span class="swatch" data-pcol="${c}" style="background:${c};width:20px;height:20px;"></span>`).join("")}
          </div>
          <input id="popKbCol" type="color" value="${esc(col)}" style="width:30px;height:24px;" />
        </div>
        <button id="popWinLock" class="btn btn-sm">🔒 Win Tuşu Kilitle / Aç</button>
      `;
    } else if (partKey === "display") {
      const br = typeof state.mirror.brightness === "number" ? state.mirror.brightness : (typeof t.brightness === "number" ? t.brightness : 80);
      const hz = Number(state.mirror.refreshHz || (m.display && m.display.refreshHz) || 144);
      bodyHtml = `
        <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--sec);"><span>☀️ Ekran Parlaklığı</span><strong id="popDispBrLbl">%${br}</strong></div>
        <input id="popDispBr" type="range" min="5" max="100" value="${br}" />
        <div class="grid2">
          <button id="popHz144" class="btn btn-sm ${hz >= 120 ? "btn-primary" : ""}">⚡ 144 Hz</button>
          <button id="popHz60" class="btn btn-sm ${hz < 120 ? "btn-primary" : ""}">🔋 60 Hz</button>
        </div>
        <div class="grid2">
          <button id="popNight" class="btn btn-sm">🌙 Gece Işığı</button>
          <button id="popScrOff" class="btn btn-sm btn-danger">🌑 Ekranı Kapat</button>
        </div>
      `;
    } else if (partKey === "speakers") {
      const vol = typeof state.mirror.volume === "number" ? state.mirror.volume : (typeof t.volume === "number" ? t.volume : 50);
      bodyHtml = `
        <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--sec);"><span>🔊 Ana Ses</span><strong id="popVolLbl">${state.mirror.muted ? "🔇 Sessiz" : `%${vol}`}</strong></div>
        <input id="popVol" type="range" min="0" max="100" value="${vol}" />
        <div class="grid2">
          <button id="popMuteSpk" class="btn btn-sm">🔇 Sesi Sustur</button>
          <button id="popMuteMic" class="btn btn-sm">🎙️ Mic Sustur</button>
        </div>
      `;
    } else if (partKey === "touchpad") {
      bodyHtml = `
        <div style="font-size:11px;color:var(--sec);">Touchpad Durumu: <strong class="t-green">${state.mirror.touchpadEnabled === false ? "Kapalı (Fn+F5)" : "Açık"}</strong></div>
        <div class="grid2">
          <button id="popWinTp" class="btn btn-primary btn-sm">⚙️ Touchpad Ayarları</button>
          <button id="popTpGuide" class="btn btn-sm">📖 Fn Kısayolu</button>
        </div>
      `;
    } else if (partKey === "webcam") {
      bodyHtml = `
        <div style="font-size:11px;color:var(--sec);">Durum: <strong class="t-green">${state.mirror.webcamActive ? "🔴 Kamera Kullanımda" : "Beklemede"}</strong></div>
        <div class="grid2">
          <button id="popCamTest" class="btn btn-primary btn-sm">📷 Canlı Test Et</button>
          <button id="popCamStop" class="btn btn-sm btn-danger">⏹ Durdur</button>
        </div>
      `;
    } else if (partKey === "power") {
      bodyHtml = `
        <div style="font-size:11px;color:var(--sec);">Batarya: <strong class="t-green">%${Math.round(state.mirror.batteryPercent ?? 100)}</strong> · ${state.mirror.batteryPlugged ? "⚡ Prizde" : "🔋 Pilde"}</div>
        <div class="grid3">
          <button class="btn btn-sm" data-ppwr="lock">🔒 Kilitle</button>
          <button class="btn btn-sm" data-ppwr="sleep">🌙 Uyku</button>
          <button class="btn btn-sm btn-danger" data-ppwr="shutdown">⏻ Kapat</button>
        </div>
      `;
    } else if (partKey === "ports") {
      bodyHtml = `
        ${buildPortsHtml(true)}
        <div class="grid2" style="margin-top:4px;">
          <button id="popRefreshPorts" class="btn btn-primary btn-sm">↻ Portları Tara</button>
          <button id="popPortsGuide" class="btn btn-sm">📖 Port Haritası</button>
        </div>
      `;
    } else {
      bodyHtml = `
        <div style="font-size:11px;color:var(--sec);line-height:1.45;">
          <strong style="color:var(--text);">${esc(hp.displayName || "Monster Abra A5 V20.4")}</strong><br/>
          ${esc((hp.cpuName || "").slice(0, 36))}<br/>
          <span style="color:var(--green-2);">${esc((hp.gpuName || "").slice(0, 36))}</span>
        </div>
        <div class="grid3">
          <button class="btn btn-sm" data-pfan="office">🍃 Ofis</button>
          <button class="btn btn-sm" data-pfan="gaming">🎮 Oyun</button>
          <button class="btn btn-sm" data-pfan="turbo">🔥 Turbo</button>
        </div>
        <button id="popOpenGuide" class="btn btn-primary btn-sm" style="width:100%;">📖 PC Kullanım Kılavuzu</button>
      `;
    }

    pop.innerHTML = `
      <div class="abra-pop-head">
        <div class="abra-pop-title"><span>${meta.icon || "⚡"}</span><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(meta.badge || meta.title)}</span></div>
        <button id="btnClosePop" class="abra-pop-close" type="button">✕</button>
      </div>
      <div class="abra-pop-body">${bodyHtml}</div>
    `;
    pop.classList.remove("hidden");

    // Position cleanly beside/above the clicked 3D dot, clamped inside stage bounds
    const sw = stage.clientWidth || 720;
    const sh = stage.clientHeight || 520;
    const pw = pop.offsetWidth || 286;
    const ph = pop.offsetHeight || 190;
    const ax = anchor && typeof anchor.x === "number" ? anchor.x : sw * 0.5;
    const ay = anchor && typeof anchor.y === "number" ? anchor.y : sh * 0.45;
    let left = ax + 18;
    if (left + pw > sw - 14) left = ax - pw - 18;
    left = Math.max(12, Math.min(sw - pw - 12, left));
    let top = ay - ph * 0.45;
    top = Math.max(54, Math.min(sh - ph - 62, top));
    pop.style.left = `${Math.round(left)}px`;
    pop.style.top = `${Math.round(top)}px`;

    // Wire popover actions (mirrors to real PC + right panel!)
    $("btnClosePop")?.addEventListener("click", close3DPopover);
    $("popBtnElev")?.addEventListener("click", triggerElevateNow);
    pop.querySelectorAll("[data-pfan]").forEach((b) => {
      b.addEventListener("click", async () => {
        const mode = b.dataset.pfan;
        state.viewer?.setFanModeVisual(mode);
        const r = await apiPost("/api/monster/fan-mode", { mode });
        if (r && r.fanMode) state.mirror.fanMode = r.fanMode;
        setStatus(r?.message || `Fan modu: ${mode.toUpperCase()}`);
        renderPartControls(state.selectedPart);
        open3DPopover(partKey, meta, anchor);
      });
    });
    $("popRngCpu")?.addEventListener("input", (e) => { if ($("popCpuLim")) $("popCpuLim").textContent = `%${e.target.value}`; });
    $("popRngCpu")?.addEventListener("change", (e) => apiPost("/api/monster/cpu-max", { percent: Number(e.target.value) }).then(() => setStatus(`✓ CPU güç limiti %${e.target.value}`)));

    let popKbDeb = 0;
    const sendPopKb = (hex, br, pwr, imm = false) => {
      state.viewer?.setKeyboardRgbVisual(hex, br, pwr);
      if ($("popKbBrLbl")) $("popKbBrLbl").textContent = `${br}/4`;
      if ($("popKbBr")) $("popKbBr").value = br;
      if ($("popKbCol")) $("popKbCol").value = hex;
      if ($("popKbPwr")) $("popKbPwr").checked = pwr && br > 0;
      clearTimeout(popKbDeb);
      const go = async () => {
        const r = await apiPost("/api/monster/laptop-kbd", { color: hex, brightness: br, power: pwr, mode: pwr && br > 0 ? "static" : "off" });
        if (r && r.laptopKbd) state.mirror.laptopKbd = r.laptopKbd;
        setStatus(r?.message || "⌨️ Klavye güncellendi");
        if (state.selectedPart === "keyboard") renderPartControls("keyboard");
      };
      if (imm) go(); else popKbDeb = setTimeout(go, 85);
    };
    $("popKbPwr")?.addEventListener("change", (e) => sendPopKb($("popKbCol")?.value || "#00e664", e.target.checked ? Math.max(1, Number($("popKbBr")?.value || 4)) : 0, e.target.checked, true));
    $("popKbBr")?.addEventListener("input", (e) => sendPopKb($("popKbCol")?.value || "#00e664", Number(e.target.value), Number(e.target.value) > 0, false));
    $("popKbBr")?.addEventListener("change", (e) => sendPopKb($("popKbCol")?.value || "#00e664", Number(e.target.value), Number(e.target.value) > 0, true));
    $("popKbCol")?.addEventListener("input", (e) => sendPopKb(e.target.value, Math.max(1, Number($("popKbBr")?.value || 4)), true, false));
    pop.querySelectorAll("[data-pcol]").forEach((s) => s.addEventListener("click", () => sendPopKb(s.dataset.pcol, Math.max(1, Number($("popKbBr")?.value || 4)), true, true)));
    $("popWinLock")?.addEventListener("click", () => apiPost("/api/keyboard/gaming-lock", { toggle: true }).then((r) => setStatus(r.enabled ? "🔒 Win tuşu kilitlendi" : "🔓 Win tuşu açıldı")));

    let popBrDeb = 0;
    $("popDispBr")?.addEventListener("input", (e) => {
      const v = Number(e.target.value);
      if ($("popDispBrLbl")) $("popDispBrLbl").textContent = `%${v}`;
      state.viewer?.updateLiveState({ brightness: v });
      clearTimeout(popBrDeb);
      popBrDeb = setTimeout(() => apiPost("/api/system/brightness", { brightness: v }), 90);
    });
    $("popDispBr")?.addEventListener("change", (e) => apiPost("/api/system/brightness", { brightness: Number(e.target.value) }).then((r) => setStatus(r?.message || `☀️ Parlaklık %${e.target.value}`)));
    $("popHz144")?.addEventListener("click", async () => { await apiPost("/api/monster/display/hz", { hz: 144 }); state.mirror.refreshHz = 144; setStatus("⚡ 144Hz aktif!"); open3DPopover(partKey, meta, anchor); });
    $("popHz60")?.addEventListener("click", async () => { await apiPost("/api/monster/display/hz", { hz: 60 }); state.mirror.refreshHz = 60; setStatus("🔋 60Hz aktif!"); open3DPopover(partKey, meta, anchor); });
    $("popNight")?.addEventListener("click", () => apiPost("/api/system/action", { action: "nightlight", mode: "settings" }));
    $("popScrOff")?.addEventListener("click", () => { close3DPopover(); apiPost("/api/monster/display/off", {}); });

    let popVolDeb = 0;
    $("popVol")?.addEventListener("input", (e) => {
      const v = Number(e.target.value);
      if ($("popVolLbl")) $("popVolLbl").textContent = `%${v}`;
      clearTimeout(popVolDeb);
      popVolDeb = setTimeout(() => apiPost("/api/audio/state", { id: "default", volume: v }), 70);
    });
    $("popMuteSpk")?.addEventListener("click", () => apiPost("/api/audio/state", { id: "default", toggleMute: true }).then(() => setStatus("🔊 Ses susturma değiştirildi")));
    $("popMuteMic")?.addEventListener("click", () => apiPost("/api/audio/mic-toggle", {}).then((r) => setStatus(r.muted ? "🔇 Mikrofon kapatıldı" : "🎙️ Mikrofon açık")));

    $("popWinTp")?.addEventListener("click", () => apiPost("/api/touchpad/open-windows", {}));
    $("popTpGuide")?.addEventListener("click", () => { close3DPopover(); openPcGuide("keys"); });
    $("popCamTest")?.addEventListener("click", () => { close3DPopover(); $("btnStartCam")?.click(); });
    $("popCamStop")?.addEventListener("click", () => { stopCamera(); setStatus("Kamera kapatıldı"); });
    pop.querySelectorAll("[data-ppwr]").forEach((b) => b.addEventListener("click", () => {
      const act = b.dataset.ppwr;
      if (act === "shutdown" && !confirm("Bilgisayarı kapatmak istediğine emin misin?")) return;
      apiPost("/api/system/power-action", { action: act, delaySec: 2 });
    }));
    pop.querySelectorAll("[data-pact]").forEach((b) => b.addEventListener("click", () => apiPost("/api/system/action", { action: b.dataset.pact, mode: "settings" })));
    $("popRefreshPorts")?.addEventListener("click", async () => { await loadPorts(true); open3DPopover("ports", meta, anchor); setStatus("🔌 Fiziksel portlar yeniden tarandı"); });
    $("popPortsGuide")?.addEventListener("click", () => { close3DPopover(); openPcGuide("ports"); });
    $("popOpenGuide")?.addEventListener("click", () => { close3DPopover(); openPcGuide("keys"); });
  }

  // ===== PC KULLANIM KILAVUZU (INTERACTIVE USER GUIDE MODAL) =====
  function renderGuideTab(tabKey) {
    document.querySelectorAll("#guideTabBar .part-chip").forEach((b) => b.classList.toggle("active", b.dataset.gtab === tabKey));
    const body = $("guideTabBody");
    if (!body) return;
    const hp = state.hwProfile || {};
    if ($("guidePcModelSub")) $("guidePcModelSub").textContent = `${hp.displayName || "Monster Abra A5 V20.4"} · Hızlı Başvuru & Donanım Rehberi`;

    if (tabKey === "keys") {
      body.innerHTML = `
        <div class="guide-tip"><strong>Güç Tuşu Yanı Mod Tuşu Işıkları:</strong> Sönük = <strong>Ofis (Sessiz)</strong> · 1 Işık = <strong>Oyun (Dengeli)</strong> · 2 Işık = <strong>Turbo (Maks. Fan)</strong>. Bu tuşa fiziksel basınca 360° uygulama anında algılar.</div>
        <div class="guide-row"><span>Klavye Işığı Parlaklık Kıs / Artır</span><span class="guide-kbd">Fn + F6 / F7</span></div>
        <div class="guide-row"><span>Ekran Parlaklığını Azalt / Artır</span><span class="guide-kbd">Fn + F11 / F12</span></div>
        <div class="guide-row"><span>Ses Sustur / Kıs / Aç</span><span class="guide-kbd">Fn + F1 / F2 / F3</span></div>
        <div class="guide-row"><span>Touchpad Aç / Kapat (Oyun için)</span><span class="guide-kbd">Fn + F5</span></div>
        <div class="guide-row"><span>Windows Tuşunu Kilitle / Aç</span><span class="guide-kbd">Fn + Win</span></div>
        <div class="guide-row"><span>Ekranı Kapat / İkinci Ekran Seçimi</span><span class="guide-kbd">Win + P</span></div>
      `;
    } else if (tabKey === "ports") {
      body.innerHTML = `
        <div class="guide-row"><span><strong>Arka Panel:</strong> Mini-DP, USB-C, HDMI, RJ-45 Ethernet, DC-IN Şarj</span><button class="btn btn-sm" id="gJumpRear">3D'de Gör</button></div>
        <div class="guide-row"><span><strong>Sol Yan:</strong> Kensington Kilit, Egzoz Izgarası, USB-A, 3.5mm Kulaklık &amp; Mic</span><button class="btn btn-sm" id="gJumpLeft">3D'de Gör</button></div>
        <div class="guide-row"><span><strong>Sağ Yan:</strong> SD Kart Okuyucu, 2× Hızlı USB 3.2 (Mavi), Egzoz</span><button class="btn btn-sm" id="gJumpRight">3D'de Gör</button></div>
        <div class="guide-row"><span><strong>Alt Kapak:</strong> Çift Soğutma Fanı Hava Girişleri (Hava akışı için düz zemin!)</span><button class="btn btn-sm" id="gJumpFans">3D'de Gör</button></div>
        <div class="guide-tip">💡 Harici 144Hz monitör bağlarken en yüksek performans için <strong>Arka HDMI</strong> veya <strong>Mini-DisplayPort</strong> çıkışını kullan.</div>
      `;
      $("gJumpRear")?.addEventListener("click", () => { $("pcGuideModal")?.classList.add("hidden"); state.viewer?.setCameraPreset("rear"); });
      $("gJumpLeft")?.addEventListener("click", () => { $("pcGuideModal")?.classList.add("hidden"); state.viewer?.setCameraPreset("left"); });
      $("gJumpRight")?.addEventListener("click", () => { $("pcGuideModal")?.classList.add("hidden"); state.viewer?.setCameraPreset("right"); });
      $("gJumpFans")?.addEventListener("click", () => { $("pcGuideModal")?.classList.add("hidden"); state.viewer?.setCameraPreset("fans"); });
    } else if (tabKey === "care") {
      body.innerHTML = `
        <div class="guide-row"><span><strong>🍃 Ofis Modu:</strong> Ders, tarayıcı ve film için en sessiz fan &amp; düşük güç</span><span class="guide-kbd">0–45 dB</span></div>
        <div class="guide-row"><span><strong>🎮 Oyun Modu:</strong> Günlük oyunlarda dengeli fan + tam CPU gücü</span><span class="guide-kbd">Dengeli</span></div>
        <div class="guide-row"><span><strong>🔥 Turbo Modu:</strong> Ağır oyun / render sırasında maksimum soğutma</span><span class="guide-kbd">Max RPM</span></div>
        <div class="guide-tip">🔋 <strong>Pil Ömrü İpucu:</strong> Pilde kullanırken 360° ekrandan <strong>60 Hz</strong> + <strong>Ofis Modu</strong> seçmek pil süresini %40'a kadar uzatır.</div>
        <div class="guide-tip">🧹 <strong>Bakım Önerisi:</strong> Alt hava girişlerini yatak/yastık üzerinde kapatma; 6 ayda bir fan tozu temizliği sıcaklıkları 10–15°C düşürür.</div>
      `;
    } else {
      body.innerHTML = `
        <div class="guide-row"><span>Laptopu her yöne serbest 360° çevir</span><span class="guide-kbd">Sol Tık + Sürükle</span></div>
        <div class="guide-row"><span>Parça kontrollerini direkt nokta üzerinde aç</span><span class="guide-kbd">Noktaya / Parçaya Tıkla</span></div>
        <div class="guide-row"><span>Yakınlaştır / Uzaklaştır</span><span class="guide-kbd">Fare Tekerleği</span></div>
        <div class="guide-row"><span>Kamerayı ön görünüme sıfırla</span><span class="guide-kbd">Çift Tık</span></div>
        <div class="guide-tip">🛡️ <strong>Tam Fiziksel Kontrol (EC):</strong> Sağ paneldeki <strong>🔒 Kalıcı İzinsiz Kur</strong> butonuna 1 kez onay verince Fan, Güç Yanı Mod Işığı ve Klavye RGB her açılışta izin sormadan PC donanımına anında işler.</div>
      `;
    }
  }

  function openPcGuide(defaultTab = "keys") {
    renderGuideTab(defaultTab);
    $("pcGuideModal")?.classList.remove("hidden");
  }

  function select3DPart(partKey, metaOverride, anchor = null) {
    stopCamera();
    state.selectedPart = partKey;
    const meta = metaOverride || (window.ABRA_PART_META && window.ABRA_PART_META[partKey]) || {
      title: "Monster Abra A5 V20.4",
      question: "Bu parçada ne yapmak istersin?",
      badge: "DONANIM",
      icon: "⚡",
    };

    document.querySelectorAll("#quickPartChips .part-chip").forEach((c) => {
      c.classList.toggle("active", c.dataset.part === partKey);
    });

    if ($("partBadge")) $("partBadge").textContent = `${meta.icon} ${meta.badge}`;
    if ($("partTitle")) $("partTitle").textContent = meta.title;
    if ($("partQuestion")) $("partQuestion").textContent = meta.question;

    renderPartControls(partKey);
    if (anchor && anchor.from3D) {
      open3DPopover(partKey, meta, anchor);
    }
    setStatus(`${meta.icon} ${meta.title} seçildi`);
  }

  function adminBannerHtml() {
    if (state.mirror.isAdmin) {
      const rpmTxt = (state.mirror.cpuFanRpm != null || state.mirror.gpuFanRpm != null)
        ? ` · CPU ${state.mirror.cpuFanRpm ?? 0} RPM · GPU ${state.mirror.gpuFanRpm ?? 0} RPM${state.mirror.cpuTempC ? ` · ${state.mirror.cpuTempC}°C` : ""}`
        : "";
      return `<div id="ecLiveBanner" style="padding:7px 10px;border-radius:11px;margin-bottom:9px;background:rgba(var(--accent-rgb),0.10);border:1px solid rgba(var(--accent-rgb),0.36);font-size:11px;font-weight:800;color:var(--green-2);">🛡️ Tam Fiziksel Donanım Kontrolü Aktif (EC)${rpmTxt}</div>`;
    }
    return `
      <div id="ecNeedsAdminBox" style="padding:9px 10px;border-radius:12px;margin-bottom:10px;background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.48);font-size:11.5px;line-height:1.4;">
        <div style="font-weight:900;color:#fbbf24;margin-bottom:6px;">🛡️ Tek Seferlik Kalıcı Donanım İzni (Bir Daha Sormaz!)</div>
        <button id="btnInlineAutoAdmin" class="btn btn-primary btn-sm" type="button" style="width:100%;">🔒 Tek Seferlik Kalıcı Yetki Ver (Fan + LED + RGB)</button>
      </div>`;
  }

  function wireAdminButtons(root) {
    root?.querySelector("#btnInlineElevate")?.addEventListener("click", triggerSetupAutoAdmin);
    root?.querySelector("#btnInlineAutoAdmin")?.addEventListener("click", triggerSetupAutoAdmin);
  }

  async function triggerElevateNow() {
    return triggerSetupAutoAdmin();
  }

  async function triggerSetupAutoAdmin() {
    setStatus("🔒 Kalıcı izinsiz yönetici görevi kuruluyor (1 kere Evet'e bas)...");
    try {
      const r = await apiPost("/api/monster/setup-auto-admin", {});
      setStatus(r.message || "Kalıcı yönetici kısayolu kuruldu!");
      if (r.ok && r.restarting) {
        let tries = 0;
        const waitRe = setInterval(async () => {
          tries++;
          try {
            const m = await apiGet("/api/system/live-mirror");
            if (m && m.ok && m.isAdmin) {
              clearInterval(waitRe);
              state.mirror = m;
              updateAdminBadge();
              renderPartControls(state.selectedPart);
              setStatus("✅ Kalıcı Donanım Kontrolü (EC) aktif! Fan, Güç LED ve Klavye RGB anında çalışır.");
            }
          } catch {}
          if (tries > 28) clearInterval(waitRe);
        }, 700);
      }
    } catch {
      setStatus("⚠️ Kalıcı görev kurulamadı.");
    }
  }

  function updateAdminBadge() {
    const btn = $("btnAdminStatus");
    if (!btn) return;
    if (state.mirror.isAdmin) {
      btn.textContent = "🛡️ EC Aktif";
      btn.style.borderColor = "rgba(var(--accent-rgb), 0.55)";
      btn.style.color = "var(--green-2)";
      btn.title = "Tam fiziksel donanım kontrolü (Fan + Güç LED + Klavye RGB) aktif!";
    } else {
      btn.textContent = "🛡️ Yetki Aç";
      btn.style.borderColor = "rgba(245, 158, 11, 0.55)";
      btn.style.color = "#fbbf24";
      btn.title = "Fiziksel Fan, Güç LED ve Klavye RGB için tıkla ve yetki ver";
    }
  }

  function renderPartControls(partKey) {
    const body = $("partControlsBody");
    if (!body) return;
    const t = state.tray || {};
    const m = state.monster || {};

    if (partKey === "fans") {
      const curMode = String(state.mirror.fanMode || (m.fan && m.fan.mode) || "gaming").toLowerCase();
      const cpuLim = (m.fan && m.fan.cpuMaxPct) ?? 100;
      const tNow = state.mirror.temps || {};
      const fanTempRow = `
        <div id="fanPanelTemps" class="tog-row" style="margin-bottom:9px;">
          <span>🌡️ Anlık Sıcaklık</span>
          <strong style="font-size:11.5px;">CPU <span style="color:${(tNow.cpuStatus && tNow.cpuStatus.color) || 'var(--green-2)'};">${tNow.cpuC != null ? `${Math.round(tNow.cpuC)}°C` : "--"}</span> · GPU <span style="color:${(tNow.gpuStatus && tNow.gpuStatus.color) || '#38bdf8'};">${tNow.gpuC != null ? `${Math.round(tNow.gpuC)}°C` : "--"}</span></strong>
        </div>`;
      body.innerHTML = `
        ${adminBannerHtml()}
        ${fanTempRow}
        <div class="grid3" style="margin-bottom:10px;">
          <button class="btn ${curMode === "office" ? "btn-primary" : ""}" data-fan="office">🍃 Ofis (Sessiz)</button>
          <button class="btn ${curMode === "gaming" || curMode === "auto" ? "btn-primary" : ""}" data-fan="gaming">🎮 Oyun</button>
          <button class="btn ${curMode === "turbo" ? "btn-primary" : ""}" data-fan="turbo">🔥 Turbo (Max)</button>
        </div>
        <div class="row" style="margin-bottom:4px;font-size:12px;">
          <span>İşlemci Maksimum Güç Limiti</span>
          <strong id="lblCpuLim">%${cpuLim}</strong>
        </div>
        <input id="rngCpuLim" type="range" min="40" max="100" value="${cpuLim}" style="margin-bottom:10px;" />
        <button id="btnOpenMonsterCc" class="btn btn-sm" style="width:100%;">⚡ Monster Control Center'ı Aç</button>
      `;
      wireAdminButtons(body);
      body.querySelectorAll("[data-fan]").forEach((b) => {
        b.addEventListener("click", async () => {
          const mode = b.dataset.fan;
          setStatus(`🌀 Fan & Güç LED modu değiştiriliyor: ${mode.toUpperCase()}...`);
          state.viewer?.setFanModeVisual(mode);
          const r = await apiPost("/api/monster/fan-mode", { mode });
          if (r && r.fanMode) state.mirror.fanMode = r.fanMode;
          setStatus(r?.message || `Fan modu: ${mode.toUpperCase()}`);
          renderPartControls("fans");
        });
      });
      $("rngCpuLim")?.addEventListener("input", (e) => { if ($("lblCpuLim")) $("lblCpuLim").textContent = `%${e.target.value}`; });
      $("rngCpuLim")?.addEventListener("change", async (e) => {
        await apiPost("/api/monster/cpu-max", { percent: Number(e.target.value) });
        setStatus(`✓ İşlemci güç limiti %${e.target.value} yapıldı`);
      });
      $("btnOpenMonsterCc")?.addEventListener("click", () => apiPost("/api/monster/open-cc", {}));
      return;
    }

    if (partKey === "display") {
      const br = typeof state.mirror.brightness === "number" ? state.mirror.brightness : (typeof t.brightness === "number" ? t.brightness : 80);
      const hz = Number(state.mirror.refreshHz || (m.display && m.display.refreshHz) || 144);
      body.innerHTML = `
        <div class="row" style="margin-bottom:4px;font-size:12px;">
          <span>☀️ Ekran Parlaklığı</span>
          <strong id="lblDispBr">%${br}</strong>
        </div>
        <input id="rngDispBr" type="range" min="5" max="100" value="${br}" style="margin-bottom:12px;" />
        <div class="grid2" style="margin-bottom:8px;">
          <button class="btn ${hz >= 120 ? "btn-primary" : ""}" id="btnHz144">⚡ 144 Hz (Akıcı)</button>
          <button class="btn ${hz < 120 ? "btn-primary" : ""}" id="btnHz60">🔋 60 Hz (Tasarruf)</button>
        </div>
        <div class="grid2">
          <button class="btn btn-sm" id="btnNightLight">🌙 Gece Işığı Ayarları</button>
          <button class="btn btn-sm btn-danger" id="btnScreenOff">🌑 Ekranı Kapat</button>
        </div>
      `;
      let brDeb = 0;
      $("rngDispBr")?.addEventListener("input", (e) => {
        const v = Number(e.target.value);
        if ($("lblDispBr")) $("lblDispBr").textContent = `%${v}`;
        state.viewer?.updateLiveState({ brightness: v });
        clearTimeout(brDeb);
        brDeb = setTimeout(() => apiPost("/api/system/brightness", { brightness: v }), 90);
      });
      $("rngDispBr")?.addEventListener("change", async (e) => {
        clearTimeout(brDeb);
        const r = await apiPost("/api/system/brightness", { brightness: Number(e.target.value) });
        setStatus(r?.message || `☀️ Ekran parlaklığı %${e.target.value}`);
      });
      $("btnHz144")?.addEventListener("click", async () => {
        await apiPost("/api/monster/display/hz", { hz: 144 });
        state.viewer?.updateLiveState({ hz: 144 });
        setStatus("⚡ Ekran 144Hz moduna alındı!");
        refreshTelemetry();
      });
      $("btnHz60")?.addEventListener("click", async () => {
        await apiPost("/api/monster/display/hz", { hz: 60 });
        state.viewer?.updateLiveState({ hz: 60 });
        setStatus("🔋 Ekran 60Hz pil tasarrufu moduna alındı!");
        refreshTelemetry();
      });
      $("btnNightLight")?.addEventListener("click", () => apiPost("/api/system/action", { action: "nightlight", mode: "settings" }));
      $("btnScreenOff")?.addEventListener("click", () => apiPost("/api/monster/display/off", {}));
      return;
    }

    if (partKey === "keyboard") {
      const liveK = state.mirror.laptopKbd || m.laptopKbd || {};
      const curCol = liveK.color || "#00e664";
      const curBrLvl = typeof liveK.brightness === "number" ? liveK.brightness : 4;
      const curPwr = liveK.power !== false && curBrLvl > 0;
      body.innerHTML = `
        ${adminBannerHtml()}
        <div class="tog-row">
          <span>💡 Klavye Aydınlatması</span>
          <input id="chkLapKbdPwr" type="checkbox" ${curPwr ? "checked" : ""} />
        </div>
        <div class="row" style="font-size:12px;">
          <span>🎨 Laptop Klavye RGB Rengi</span>
          <input id="inpLapRgb" type="color" value="${esc(curCol)}" />
        </div>
        <div class="color-swatches">
          ${["#00e664","#06d6a0","#38bdf8","#6366f1","#a855f7","#ec4899","#ff4d6d","#f59e0b","#ffffff"].map(c =>
            `<span class="swatch" data-col="${c}" style="background:${c};"></span>`
          ).join("")}
        </div>
        <div class="row" style="margin-top:8px;margin-bottom:4px;font-size:12px;">
          <span>💡 Klavye Işık Seviyesi (0–4)</span>
          <strong id="lblKbBr">${curBrLvl}/4</strong>
        </div>
        <input id="rngKbBr" type="range" min="0" max="4" value="${curBrLvl}" style="margin-bottom:10px;" />
        <div class="grid2">
          <button class="btn btn-sm" id="btnWinKeyLock">🔒 Win Tuşunu Kilitle/Aç</button>
          <button class="btn btn-sm" id="btnGoExtKbd">⌨️ Harici Klavye (Blic T60)</button>
        </div>
      `;
      wireAdminButtons(body);
      let kbdDebounce = 0;
      const pushLapKbd = (hex, brLvl, pwr, immediate = false) => {
        state.viewer?.setKeyboardRgbVisual(hex, brLvl, pwr);
        if ($("inpLapRgb")) $("inpLapRgb").value = hex;
        if ($("rngKbBr")) $("rngKbBr").value = brLvl;
        if ($("lblKbBr")) $("lblKbBr").textContent = `${brLvl}/4`;
        if ($("chkLapKbdPwr")) $("chkLapKbdPwr").checked = pwr && brLvl > 0;
        clearTimeout(kbdDebounce);
        const send = async () => {
          const r = await apiPost("/api/monster/laptop-kbd", { color: hex, brightness: brLvl, power: pwr, mode: pwr && brLvl > 0 ? "static" : "off" });
          if (r && r.laptopKbd) state.mirror.laptopKbd = r.laptopKbd;
          setStatus(r?.message || `⌨️ Laptop klavye RGB: ${pwr && brLvl > 0 ? hex.toUpperCase() : "KAPALI"}`);
        };
        if (immediate) send();
        else kbdDebounce = setTimeout(send, 85);
      };
      $("chkLapKbdPwr")?.addEventListener("change", (e) => {
        const on = e.target.checked;
        const br = on ? Math.max(1, Number($("rngKbBr")?.value || 4)) : 0;
        pushLapKbd($("inpLapRgb")?.value || "#00e664", br, on, true);
      });
      $("inpLapRgb")?.addEventListener("input", (e) => pushLapKbd(e.target.value, Math.max(1, Number($("rngKbBr")?.value || 4)), true, false));
      body.querySelectorAll(".swatch").forEach((s) => s.addEventListener("click", () => pushLapKbd(s.dataset.col, Math.max(1, Number($("rngKbBr")?.value || 4)), true, true)));
      $("rngKbBr")?.addEventListener("input", (e) => {
        const v = Number(e.target.value);
        pushLapKbd($("inpLapRgb")?.value || "#00e664", v, v > 0, false);
      });
      $("rngKbBr")?.addEventListener("change", (e) => {
        const v = Number(e.target.value);
        pushLapKbd($("inpLapRgb")?.value || "#00e664", v, v > 0, true);
      });
      $("btnWinKeyLock")?.addEventListener("click", async () => {
        const r = await apiPost("/api/keyboard/gaming-lock", { toggle: true });
        setStatus(r.enabled ? "🔒 Windows tuşu kilitlendi" : "🔓 Windows tuşu açıldı");
      });
      $("btnGoExtKbd")?.addEventListener("click", () => { state.devFilter = "keyboard"; switchTab("devices"); });
      return;
    }

    if (partKey === "touchpad") {
      body.innerHTML = `<div style="font-size:12px;color:var(--sec);">Touchpad ayarları yükleniyor...</div>`;
      apiGet("/api/touchpad/settings").then((tp) => {
        body.innerHTML = `
          <div class="tog-row"><span>Dokunarak Tıklama (Tap to Click)</span><input id="tpTap" type="checkbox" ${tp.tapToClick ? "checked" : ""} /></div>
          <div class="tog-row"><span>İki Parmak Sağ Tık</span><input id="tpTwo" type="checkbox" ${tp.twoFingerRightClick ? "checked" : ""} /></div>
          <div class="tog-row"><span>Doğal Kaydırma</span><input id="tpNat" type="checkbox" ${tp.naturalScroll ? "checked" : ""} /></div>
          <div class="tog-row"><span>İki Parmak Yakınlaştırma</span><input id="tpZoom" type="checkbox" ${tp.pinchZoom ? "checked" : ""} /></div>
          <button id="btnWinTp" class="btn btn-sm" style="width:100%;margin-top:4px;">⚙️ Windows Touchpad Ayarları</button>
        `;
        const saveTp = () => apiPost("/api/touchpad/settings", {
          tapToClick: $("tpTap").checked, twoFingerRightClick: $("tpTwo").checked,
          naturalScroll: $("tpNat").checked, pinchZoom: $("tpZoom").checked,
        }).then(() => setStatus("✓ Touchpad ayarları kaydedildi!"));
        ["tpTap", "tpTwo", "tpNat", "tpZoom"].forEach((id) => $(id)?.addEventListener("change", saveTp));
        $("btnWinTp")?.addEventListener("click", () => apiPost("/api/touchpad/open-windows", {}));
      }).catch(() => {});
      return;
    }

    if (partKey === "speakers") {
      const vol = typeof state.mirror.volume === "number" ? state.mirror.volume : (typeof t.volume === "number" ? t.volume : 50);
      const outDev = state.mirror.audioOutput || "Varsayılan Hoparlör / Kulaklık";
      body.innerHTML = `
        <div class="tog-row" style="margin-bottom:8px;"><span>🎧 Aktif Çıkış</span><strong id="lblActiveAudioOut" class="t-green" style="font-size:11px;text-align:right;">${esc(outDev)}</strong></div>
        <div class="row" style="margin-bottom:4px;font-size:12px;">
          <span>🔊 Ana Hoparlör Sesi</span>
          <strong id="lblMainVol">${state.mirror.muted ? "🔇 Sessiz" : `%${vol}`}</strong>
        </div>
        <input id="rngMainVol" type="range" min="0" max="100" value="${vol}" style="margin-bottom:10px;" />
        <div class="grid2" style="margin-bottom:8px;">
          <button id="btnMuteSpk" class="btn btn-sm">🔇 Sesi Kapat / Aç</button>
          <button id="btnMuteMic" class="btn btn-sm">${state.mirror.micMuted ? "🔇 Mic Kapalı" : "🎙️ Mikrofonu Sustur"}</button>
        </div>
        <button id="btnGoAudioDevs" class="btn btn-primary btn-sm" style="width:100%;">🎧 Tüm Ses &amp; Kulaklık Aygıtları</button>
      `;
      let volDeb = 0;
      $("rngMainVol")?.addEventListener("input", (e) => {
        const v = Number(e.target.value);
        if ($("lblMainVol")) $("lblMainVol").textContent = `%${v}`;
        clearTimeout(volDeb);
        volDeb = setTimeout(() => apiPost("/api/audio/state", { id: "default", volume: v }), 70);
      });
      $("rngMainVol")?.addEventListener("change", async (e) => {
        clearTimeout(volDeb);
        await apiPost("/api/audio/state", { id: "default", volume: Number(e.target.value) });
        setStatus(`🔊 Ana ses %${e.target.value}`);
      });
      $("btnMuteSpk")?.addEventListener("click", () => apiPost("/api/audio/state", { id: "default", toggleMute: true }).then(() => setStatus("🔊 Ses susturma değiştirildi")));
      $("btnMuteMic")?.addEventListener("click", () => apiPost("/api/audio/mic-toggle", {}).then((r) => setStatus(r.muted ? "🔇 Mikrofon kapatıldı" : "🎙️ Mikrofon açık")));
      $("btnGoAudioDevs")?.addEventListener("click", () => { state.devFilter = "audio"; switchTab("devices"); });
      return;
    }

    if (partKey === "webcam") {
      body.innerHTML = `
        <video id="pcCamPrev" autoplay playsinline muted style="width:100%;height:175px;object-fit:cover;border-radius:14px;background:#040806;border:1px solid var(--border);margin-bottom:8px;"></video>
        <div class="grid2">
          <button id="btnStartCam" class="btn btn-primary btn-sm">📷 Kamerayı Test Et</button>
          <button id="btnStopCam" class="btn btn-sm btn-danger">⏹ Durdur</button>
        </div>
      `;
      $("btnStartCam")?.addEventListener("click", async () => {
        try {
          stopCamera();
          state.camStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
          if ($("pcCamPrev")) $("pcCamPrev").srcObject = state.camStream;
          setStatus("📷 HD Webcam canlı önizleme açık");
        } catch { setStatus("Kameraya erişilemedi (başka uygulama kullanıyor olabilir)."); }
      });
      $("btnStopCam")?.addEventListener("click", () => { stopCamera(); if ($("pcCamPrev")) $("pcCamPrev").srcObject = null; setStatus("Kamera kapatıldı"); });
      return;
    }

    if (partKey === "power") {
      const plans = Array.isArray(t.powerPlans) ? t.powerPlans : [];
      const curGuid = (state.mirror.powerPlanGuid || "").toLowerCase();
      body.innerHTML = `
        <div class="tog-row" style="margin-bottom:8px;"><span>⚡ Aktif Plan</span><strong id="lblActivePwrPlan" class="t-green">${esc(state.mirror.powerPlanName || "Dengeli")}</strong></div>
        <div class="kicker" style="margin-bottom:6px;">⚡ WINDOWS GÜÇ PLANI</div>
        <div style="display:flex;flex-direction:column;gap:6px;margin-bottom:10px;">
          ${plans.map((p) => {
            const isAct = curGuid ? String(p.guid || "").toLowerCase() === curGuid : !!p.active;
            return `<button class="btn btn-sm ${isAct ? "btn-primary" : ""}" data-plan="${esc(p.guid)}">${isAct ? "✓ " : ""}${esc(p.name)}</button>`;
          }).join("") || `<div style="font-size:12px;color:var(--muted);">Güç planları yükleniyor...</div>`}
        </div>
        <div class="grid3">
          <button class="btn btn-sm" data-pwr="lock">🔒 Kilitle</button>
          <button class="btn btn-sm" data-pwr="sleep">🌙 Uyku</button>
          <button class="btn btn-sm btn-danger" data-pwr="shutdown">⏻ Kapat</button>
        </div>
      `;
      body.querySelectorAll("[data-plan]").forEach((b) => {
        b.addEventListener("click", async () => {
          await apiPost("/api/system/power-plan", { guid: b.dataset.plan });
          await refreshTelemetry();
          renderPartControls("power");
          setStatus("⚡ Güç planı değiştirildi!");
        });
      });
      body.querySelectorAll("[data-pwr]").forEach((b) => {
        b.addEventListener("click", () => {
          const act = b.dataset.pwr;
          if (act === "shutdown" && !confirm("Bilgisayarı kapatmak istediğine emin misin?")) return;
          apiPost("/api/system/power-action", { action: act, delaySec: 2 });
        });
      });
      return;
    }

    if (partKey === "ports") {
      if (!state.ports) loadPorts(true);
      body.innerHTML = `
        <div style="max-height:330px;overflow-y:auto;padding-right:2px;margin-bottom:8px;">
          ${buildPortsHtml(false)}
        </div>
        <div class="grid2" style="margin-bottom:7px;">
          <button id="btnRescanPorts" class="btn btn-primary btn-sm">↻ Portları Tara</button>
          <button id="btnPortsGoDevs" class="btn btn-sm">🔌 Bağlı Aygıtlar</button>
        </div>
        <div class="grid2">
          <button class="btn btn-sm" data-act="wifi">📶 Wi-Fi Ayarları</button>
          <button class="btn btn-sm" data-act="bluetooth">🔵 Bluetooth</button>
          <button class="btn btn-sm" data-act="display">🖥️ HDMI / Ekran</button>
          <button class="btn btn-sm" data-act="update">🔄 Windows Update</button>
        </div>
      `;
      body.querySelectorAll("[data-act]").forEach((b) => {
        b.addEventListener("click", () => apiPost("/api/system/action", { action: b.dataset.act, mode: "settings" }));
      });
      body.querySelectorAll("[data-jump-usb]").forEach((el) => {
        el.addEventListener("click", () => {
          const cat = el.dataset.jumpUsb;
          state.devFilter = ["keyboard", "mouse", "audio", "camera"].includes(cat) ? cat : "all";
          switchTab("devices");
        });
      });
      $("btnRescanPorts")?.addEventListener("click", async () => {
        setStatus("🔍 PC portları yeniden taranıyor...");
        await loadPorts(true);
        setStatus(`✓ Portlar güncellendi (${state.ports?.occupiedPhysical ?? 0} fiziksel port dolu)`);
      });
      $("btnPortsGoDevs")?.addEventListener("click", () => switchTab("devices"));
      return;
    }

    // Default: chassis / system overview (dynamically adapts to ANY detected PC!)
    const hp = state.hwProfile || {};
    body.innerHTML = `
      <div class="tog-row"><span>Model</span><strong class="t-green">${esc(hp.displayName || "Monster Abra A5 V20.4")}</strong></div>
      <div class="tog-row"><span>İşlemci</span><strong style="font-size:11px;text-align:right;">${esc(hp.cpuName || "Intel Core")}</strong></div>
      <div class="tog-row"><span>Ekran Kartı</span><strong class="t-green" style="font-size:11px;text-align:right;">${esc(hp.gpuName || "GPU")}</strong></div>
      <div class="tog-row"><span>Ekran</span><strong>${esc(hp.screenText || "1920x1080")}</strong></div>
      <div class="grid3" style="margin-top:8px;margin-bottom:8px;">
        <button class="btn btn-sm" data-qfan="office">🍃 Ofis</button>
        <button class="btn btn-sm btn-primary" data-qfan="gaming">🎮 Oyun</button>
        <button class="btn btn-sm" data-qfan="turbo">🔥 Turbo</button>
      </div>
      <button id="btnChassisGuide" class="btn btn-primary btn-sm" style="width:100%;">📖 PC Kullanım Kılavuzu &amp; Kısayollar</button>
    `;
    $("btnChassisGuide")?.addEventListener("click", () => openPcGuide("keys"));
    body.querySelectorAll("[data-qfan]").forEach((b) => {
      b.addEventListener("click", async () => {
        const mode = b.dataset.qfan;
        state.viewer?.setFanModeVisual(mode);
        const r = await apiPost("/api/monster/fan-mode", { mode });
        setStatus(r?.message || `⚡ Performans profili: ${mode.toUpperCase()}`);
      });
    });
  }

  // ===== TAB 2: BAĞLI AYGITLAR =====
  async function loadDevices() {
    try {
      const [devs, custom] = await Promise.all([
        apiGet("/api/devices").catch(() => ({ devices: [] })),
        apiGet("/api/custom-drivers").catch(() => ({ drivers: [] })),
      ]);
      state.devices = Array.isArray(devs) ? devs : (devs.devices || []);
      state.customDrivers = Array.isArray(custom) ? custom : (custom.drivers || []);
      if ($("topDevCount")) $("topDevCount").textContent = `(${state.devices.length + state.customDrivers.length})`;
      renderDeviceList();
    } catch {}
  }

  function devIcon(cat) {
    if (cat === "keyboard") return "⌨️";
    if (cat === "mouse") return "🖱️";
    if (cat === "audio") return "🎧";
    if (cat === "touchpad") return "👆";
    if (cat === "camera") return "📷";
    if (cat === "gamepad") return "🎮";
    if (cat === "display") return "🖥️";
    return "🔌";
  }

  function renderPortsInDevicesTab() {
    const col = $("devDetailCol");
    if (!col) return;
    col.innerHTML = `
      <div class="card highlight">
        <div class="row" style="margin-bottom:8px;">
          <div>
            <div class="kicker" style="margin:0;">🔌 CANLI PC PORT HARİTASI</div>
            <h2 style="font-size:17px;font-weight:900;margin-top:2px;">Tüm Fiziksel &amp; Kablosuz Portlar</h2>
          </div>
          <button id="btnTabRescanPorts" class="btn btn-primary btn-sm" type="button">↻ Şimdi Tara</button>
        </div>
        ${buildPortsHtml(false)}
      </div>
    `;
    $("btnTabRescanPorts")?.addEventListener("click", async () => {
      await loadPorts(true);
      renderPortsInDevicesTab();
      setStatus("✓ Tüm PC portları güncellendi!");
    });
    col.querySelectorAll("[data-jump-usb]").forEach((el) => {
      el.addEventListener("click", () => {
        const cat = el.dataset.jumpUsb;
        state.devFilter = ["keyboard", "mouse", "audio", "camera"].includes(cat) ? cat : "all";
        document.querySelectorAll("#devFilterRow .part-chip").forEach((x) => x.classList.toggle("active", x.dataset.cat === state.devFilter));
        renderDeviceList();
      });
    });
  }

  function renderDeviceList() {
    const box = $("devListScroll");
    if (!box) return;
    if (state.devFilter === "ports") {
      const usbs = (state.ports && state.ports.usbDevices) || [];
      const phys = (state.ports && state.ports.physicalPorts) || [];
      box.innerHTML = [
        ...usbs.map((u) => `
          <div class="dev-item active">
            <div class="dev-ico">${u.icon || "🔌"}</div>
            <div style="min-width:0;flex:1;">
              <div style="font-size:12.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(u.name)}</div>
              <div style="font-size:10.5px;color:var(--green-2);">${esc(u.portLabel)} · TAKILI</div>
            </div>
          </div>
        `),
        ...phys.map((w) => `
          <div class="dev-item ${w.occupied ? "active" : ""}">
            <div class="dev-ico">${w.icon}</div>
            <div style="min-width:0;flex:1;">
              <div style="font-size:12.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(w.label)}</div>
              <div style="font-size:10.5px;color:${w.occupied ? "var(--green-2)" : "var(--muted)"};">${esc(w.device)}</div>
            </div>
          </div>
        `),
      ].join("") || `<div style="font-size:12px;color:var(--muted);padding:14px;text-align:center;">Portlar yükleniyor...</div>`;
      if (!state.ports) loadPorts(true);
      renderPortsInDevicesTab();
      return;
    }
    const q = ($("inpDevSearch")?.value || "").trim().toLowerCase();
    const all = [
      ...state.devices.map((d, i) => {
        const portHint = d.locationInfo && /Port_#/i.test(d.locationInfo) ? ` · ${d.locationInfo.replace(/Port_#0*(\d+)\.Hub_#0*(\d+)/i, "Port #$1")}` : "";
        return {
          key: d.instanceId || d.id || `dev_${i}`,
          name: d.name || d.friendlyName || "Donanım",
          cat: String(d.category || "other").toLowerCase(),
          sub: `${d.manufacturer || d.status || "Bağlı"}${portHint}`,
          raw: d,
          isCustom: false,
        };
      }),
      ...state.customDrivers.map((c) => ({
        key: `custom_${c.id}`,
        name: c.name || "Özel Driver",
        cat: String(c.category || "other").toLowerCase(),
        sub: `${c.brand || "Özel Driver"}${c.matchedDeviceName ? ` · ${c.matchedDeviceName}` : ""}`,
        raw: c,
        isCustom: true,
      })),
    ];

    const filtered = all.filter((d) => {
      if (state.devFilter !== "all" && d.cat !== state.devFilter) return false;
      if (q && !d.name.toLowerCase().includes(q) && !d.sub.toLowerCase().includes(q)) return false;
      return true;
    });

    if (!filtered.length) {
      box.innerHTML = `<div style="font-size:12px;color:var(--muted);padding:14px;text-align:center;">Eşleşen bağlı aygıt bulunamadı.</div>`;
      return;
    }

    if (!state.selectedDevKey || !filtered.some((x) => x.key === state.selectedDevKey)) {
      state.selectedDevKey = filtered[0].key;
    }

    box.innerHTML = filtered.map((d) => `
      <div class="dev-item ${d.key === state.selectedDevKey ? "active" : ""}" data-key="${esc(d.key)}">
        <div class="dev-ico">${devIcon(d.cat)}</div>
        <div style="min-width:0;flex:1;">
          <div style="font-size:12.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${esc(d.name)}</div>
          <div style="font-size:10.5px;color:var(--muted);">${esc(d.sub)}</div>
        </div>
      </div>
    `).join("");

    box.querySelectorAll(".dev-item").forEach((el) => {
      el.addEventListener("click", () => {
        state.selectedDevKey = el.dataset.key;
        renderDeviceList();
        const picked = filtered.find((x) => x.key === state.selectedDevKey);
        if (picked) renderDeviceDetail(picked);
      });
    });

    const cur = filtered.find((x) => x.key === state.selectedDevKey);
    if (cur) renderDeviceDetail(cur);
  }

  async function renderDeviceDetail(dev) {
    stopCamera();
    stopDeviceTimers();
    const col = $("devDetailCol");
    if (!col) return;

    const raw = dev.raw || {};
    const cat = String(dev.cat || "other").toLowerCase();
    // If this is a manually added driver, also resolve its matched real hardware device (if connected!)
    let linkedHw = !dev.isCustom ? raw : null;
    if (dev.isCustom) {
      if (raw.matchedDeviceId) {
        linkedHw = state.devices.find((d) => d.instanceId === raw.matchedDeviceId) || null;
      }
      if (!linkedHw) {
        linkedHw = state.devices.find((d) => String(d.category || "").toLowerCase() === cat && !d.isInternal)
          || state.devices.find((d) => String(d.category || "").toLowerCase() === cat)
          || null;
      }
    }

    const hw = linkedHw || raw;
    const portInfo = hw.locationInfo && /Port_#/i.test(hw.locationInfo)
      ? hw.locationInfo.replace(/Port_#0*(\d+)\.Hub_#0*(\d+)/i, "USB Port #$1 (Hub #$2)")
      : (hw.locationInfo || "");
    const batBadge = typeof hw.batteryPercent === "number" ? `<span class="drv-meta-pill accent">🔋 %${hw.batteryPercent}</span>` : "";
    const portBadge = portInfo ? `<span class="drv-meta-pill accent">🔌 ${esc(portInfo)}</span>` : "";
    const vidBadge = hw.vidPidDisplay ? `<span class="drv-meta-pill">${esc(hw.vidPidDisplay)}</span>` : "";
    const verBadge = hw.driverVersion ? `<span class="drv-meta-pill">v${esc(hw.driverVersion)}</span>` : "";
    const studioTag = dev.isCustom ? "🧩 EKLENEN DRİVER + MELEVEN CANLI KONTROL" : "⚡ MELEVEN ÖZEL SÜRÜCÜ STÜDYOSU";

    const customActionBar = dev.isCustom ? `
      <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px;padding:10px;border-radius:13px;background:rgba(var(--accent-rgb),0.08);border:1px solid rgba(var(--accent-rgb),0.28);">
        <div style="flex:1;min-width:160px;font-size:11px;color:var(--sec);">
          <strong style="color:var(--green-2);">✓ ${esc(raw.categoryLabel || cat.toUpperCase())}</strong> olarak bağlandı${linkedHw ? ` · Donanım: <strong style="color:var(--text);">${esc(linkedHw.name)}</strong>` : ""}<br/>
          <span style="opacity:0.8;">${esc(raw.driverPath || raw.exePath || "Meleven dahili sürücü motoruyla kontrol ediliyor")}</span>
        </div>
        ${(raw.driverPath || raw.exePath) ? `<button id="btnLaunchMd" class="btn btn-primary btn-sm" type="button">🚀 Orijinal Yazılımı Aç</button>` : ""}
        <button id="btnDelMd" class="btn btn-danger btn-sm" type="button">🗑 Kaldır</button>
      </div>` : "";

    const headerHtml = `
      <div class="drv-studio-head">
        <div style="min-width:0;flex:1;">
          <div class="kicker" style="margin-bottom:3px;">${studioTag}</div>
          <h2 style="font-size:18px;font-weight:900;line-height:1.2;">${devIcon(cat)} ${esc(dev.name)}</h2>
          <div class="drv-meta-pills">
            <span class="drv-meta-pill accent">Meleven Native Engine</span>
            ${batBadge}${portBadge}${vidBadge}${verBadge}
          </div>
        </div>
      </div>
      ${customActionBar}
    `;

    const wireCustomHeader = () => {
      if (!dev.isCustom) return;
      $("btnLaunchMd")?.addEventListener("click", () => apiPost("/api/custom-drivers/launch", { id: raw.id }).then((r) => setStatus(r?.message || `🚀 ${raw.name} başlatıldı`)));
      $("btnDelMd")?.addEventListener("click", async () => {
        await apiPost("/api/custom-drivers/delete", { id: raw.id });
        state.selectedDevKey = null;
        loadDevices();
        setStatus(`🗑 ${raw.name} kaldırıldı`);
      });
    };

    // ==================== 1) MELEVEN KEYBOARD DRIVER STUDIO ====================
    if (cat === "keyboard") {
      const [blic, ks, leds] = await Promise.all([
        apiGet("/api/keyboard/blic-rgb").catch(() => ({})),
        apiGet("/api/keyboard/settings").catch(() => ({})),
        apiGet("/api/keyboard/leds").catch(() => ({})),
      ]);
      const isBlic = hw.modelTag === "BLIC_T60" || /blic|t60/i.test(dev.name + " " + (hw.name || ""));
      const isInternalKbd = !!hw.isInternal && !isBlic;
      const lk = state.mirror.laptopKbd || {};
      col.innerHTML = `
        <div class="card highlight">
          ${headerHtml}
          ${isInternalKbd ? `
            <div class="kicker" style="margin-bottom:6px;">🌈 LAPTOP DAHİLİ KLAVYE RGB</div>
            <div class="color-swatches">
              ${["#00e664","#38bdf8","#a855f7","#ec4899","#ff4d6d","#f59e0b","#ffffff"].map(c => `<span class="swatch" data-lkcol="${c}" style="background:${c};"></span>`).join("")}
              <input id="inpDevLkCol" type="color" value="${esc(lk.color || "#00e664")}" />
            </div>
            <div class="row" style="font-size:12px;"><span>Parlaklık (0–4)</span><strong id="lblDevLkBr">${lk.brightness ?? 4}/4</strong></div>
            <input id="rngDevLkBr" type="range" min="0" max="4" value="${lk.brightness ?? 4}" style="margin-bottom:12px;" />
          ` : `
            <div class="kicker" style="margin-bottom:6px;">🌈 ${isBlic ? "BLİC T60 NATIVE USB RGB STÜDYOSU" : "HARİCİ KLAVYE RGB & AYDINLATMA"}</div>
            <div class="grid2" style="margin-bottom:8px;">
              <select id="selBlicMode">
                ${["static","breathe","wave","neon","ripple","rain","snake","off"].map(m => `<option value="${m}" ${blic.mode === m ? "selected" : ""}>Efekt: ${m.toUpperCase()}</option>`).join("")}
              </select>
              <div style="display:flex;gap:8px;align-items:center;">
                <input id="inpBlicCol" type="color" value="${esc(blic.color || "#00e664")}" />
                <button id="btnApplyBlic" class="btn btn-primary btn-sm" style="flex:1;">Uygula</button>
              </div>
            </div>
            <div class="color-swatches">
              ${["#00e664","#06d6a0","#38bdf8","#6366f1","#a855f7","#ec4899","#ff4d6d","#f59e0b","#ffffff"].map(c => `<span class="swatch" data-bcol="${c}" style="background:${c};"></span>`).join("")}
            </div>
            <div class="grid2" style="margin-bottom:10px;">
              <div>
                <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>Parlaklık</span><strong id="lblBlicBr">${blic.brightness ?? 4}/4</strong></div>
                <input id="rngBlicBr" type="range" min="0" max="4" value="${blic.brightness ?? 4}" />
              </div>
              <div>
                <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>Efekt Hızı</span><strong id="lblBlicSpd">${blic.speed ?? 3}/5</strong></div>
                <input id="rngBlicSpd" type="range" min="1" max="5" value="${blic.speed ?? 3}" />
              </div>
            </div>
          `}

          <div class="kicker" style="margin-top:4px;margin-bottom:6px;">⚡ TUŞ TEPKİ &amp; OYUN PERFORMANSI (TÜM KLAVYELER)</div>
          <div class="grid2" style="margin-bottom:8px;">
            <div>
              <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>Tekrar Hızı (0–31)</span><strong id="lblKbdSpd">${ks.repeatSpeed ?? 31}</strong></div>
              <input id="rngKbdSpd" type="range" min="0" max="31" value="${ks.repeatSpeed ?? 31}" />
            </div>
            <div>
              <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>Tekrar Gecikmesi (0=En Hızlı)</span><strong id="lblKbdDel">${ks.repeatDelay ?? 1}</strong></div>
              <input id="rngKbdDel" type="range" min="0" max="3" value="${ks.repeatDelay ?? 1}" />
            </div>
          </div>
          <div class="tog-row"><span>🔒 Oyun Modu (Windows Tuşu Kilidi)</span><button id="btnKbdWinLock" class="btn btn-sm" type="button">Kilitle / Aç</button></div>
          <div class="tog-row"><span>🛡️ Yapışkan Tuş Kısayolu (5× Shift Engeli)</span><input id="chkKbdSticky" type="checkbox" ${ks.stickyKeysHotkey ? "checked" : ""} /></div>
          <div class="tog-row">
            <span>💡 Gösterge LED Efekti (Num/Caps/Scroll)</span>
            <select id="selLedFx" style="width:140px;">
              ${[["off","Kapalı"],["wave","Dalga"],["pulse","Nefes"],["alternate","Sıralı"]].map(([v, l]) => `<option value="${v}" ${leds.mode === v ? "selected" : ""}>${l}</option>`).join("")}
            </select>
          </div>
          <div class="key-test-box" style="margin-top:8px;">
            <span>🎹 Canlı Tuş Testi — herhangi bir tuşa bas</span>
            <span id="kbdLiveKeyPill" class="key-test-pill">Bekleniyor</span>
          </div>
          <div class="grid2" style="margin-top:10px;">
            <button id="btnDynLight" class="btn btn-sm" type="button">✨ Windows Dinamik Aydınlatma</button>
            <button id="btnKbdReset" class="btn btn-sm" type="button">↺ Varsayılana Sıfırla</button>
          </div>
        </div>`;
      wireCustomHeader();
      if (isInternalKbd) {
        const pushLk = (hex, br) => apiPost("/api/monster/laptop-kbd", { color: hex, brightness: br, power: br > 0, mode: br > 0 ? "static" : "off" }).then((r) => setStatus(r?.message || "⌨️ Klavye RGB güncellendi"));
        col.querySelectorAll("[data-lkcol]").forEach((s) => s.addEventListener("click", () => { $("inpDevLkCol").value = s.dataset.lkcol; pushLk(s.dataset.lkcol, Math.max(1, Number($("rngDevLkBr").value))); }));
        $("inpDevLkCol")?.addEventListener("change", (e) => pushLk(e.target.value, Math.max(1, Number($("rngDevLkBr").value))));
        $("rngDevLkBr")?.addEventListener("input", (e) => { if ($("lblDevLkBr")) $("lblDevLkBr").textContent = `${e.target.value}/4`; });
        $("rngDevLkBr")?.addEventListener("change", (e) => pushLk($("inpDevLkCol").value, Number(e.target.value)));
      } else {
        const pushBlic = () => apiPost("/api/keyboard/blic-rgb", {
          mode: $("selBlicMode").value, color: $("inpBlicCol").value,
          brightness: Number($("rngBlicBr").value), speed: Number($("rngBlicSpd").value),
        }).then((r) => setStatus(r?.message || "🌈 Klavye RGB güncellendi!"));
        $("btnApplyBlic")?.addEventListener("click", pushBlic);
        col.querySelectorAll("[data-bcol]").forEach((s) => s.addEventListener("click", () => { $("inpBlicCol").value = s.dataset.bcol; pushBlic(); }));
        $("rngBlicBr")?.addEventListener("input", (e) => { if ($("lblBlicBr")) $("lblBlicBr").textContent = `${e.target.value}/4`; });
        $("rngBlicSpd")?.addEventListener("input", (e) => { if ($("lblBlicSpd")) $("lblBlicSpd").textContent = `${e.target.value}/5`; });
        $("rngBlicBr")?.addEventListener("change", pushBlic);
        $("rngBlicSpd")?.addEventListener("change", pushBlic);
        $("selBlicMode")?.addEventListener("change", pushBlic);
      }
      $("rngKbdSpd")?.addEventListener("input", (e) => { if ($("lblKbdSpd")) $("lblKbdSpd").textContent = e.target.value; });
      $("rngKbdDel")?.addEventListener("input", (e) => { if ($("lblKbdDel")) $("lblKbdDel").textContent = e.target.value; });
      $("rngKbdSpd")?.addEventListener("change", (e) => apiPost("/api/keyboard/settings", { repeatSpeed: Number(e.target.value) }).then(() => setStatus("⌨️ Tuş tekrar hızı uygulandı")));
      $("rngKbdDel")?.addEventListener("change", (e) => apiPost("/api/keyboard/settings", { repeatDelay: Number(e.target.value) }).then(() => setStatus("⌨️ Tuş tekrar gecikmesi uygulandı")));
      $("chkKbdSticky")?.addEventListener("change", (e) => apiPost("/api/keyboard/settings", { stickyKeysHotkey: e.target.checked }).then(() => setStatus("🛡️ Yapışkan tuş ayarı güncellendi")));
      $("btnKbdWinLock")?.addEventListener("click", () => apiPost("/api/keyboard/gaming-lock", { toggle: true }).then((r) => setStatus(r.enabled ? "🔒 Windows tuşu kilitlendi" : "🔓 Windows tuşu açıldı")));
      $("selLedFx")?.addEventListener("change", (e) => apiPost("/api/keyboard/leds/effect", { mode: e.target.value }).then(() => setStatus(`💡 LED efekti: ${e.target.value}`)));
      $("btnDynLight")?.addEventListener("click", () => apiPost("/api/keyboard/dynamic-lighting", {}));
      $("btnKbdReset")?.addEventListener("click", async () => { await apiPost("/api/keyboard/reset", {}); renderDeviceDetail(dev); setStatus("⌨️ Klavye ayarları sıfırlandı"); });
      _devKeyListener = (ev) => {
        const pill = $("kbdLiveKeyPill");
        if (pill) pill.textContent = `${ev.code} (${ev.key === " " ? "Space" : ev.key})`;
      };
      window.addEventListener("keydown", _devKeyListener);
      return;
    }

    // ==================== 2) MELEVEN MOUSE DRIVER STUDIO ====================
    if (cat === "mouse") {
      const [ms, poll] = await Promise.all([
        apiGet("/api/mouse/settings").catch(() => ({})),
        apiGet("/api/mouse/polling").catch(() => ({})),
      ]);
      col.innerHTML = `
        <div class="card highlight">
          ${headerHtml}
          <div class="kicker" style="margin-bottom:6px;">🎯 TEK TIKLA HASSASİYET &amp; DPI PROFİLLERİ</div>
          <div class="grid2" style="margin-bottom:12px;">
            <button class="btn btn-sm" data-mprof="fps">🎯 FPS / Rekabetçi (6/11 · İvmesiz)</button>
            <button class="btn btn-sm" data-mprof="fast">⚡ Hızlı Oyun / MOBA (13/20)</button>
            <button class="btn btn-sm" data-mprof="office">🖥️ Günlük / Ofis (11/20)</button>
            <button class="btn btn-sm" data-mprof="design">🎨 Hassas Tasarım (7/20)</button>
          </div>

          <div class="kicker" style="margin-bottom:6px;">📊 CANLI POLLING RATE (Hz) ÖLÇER</div>
          <div class="tog-row" style="margin-bottom:10px;">
            <div>
              <div style="font-size:11px;color:var(--sec);">Fareyi oynat — gerçek Raw Input Hz</div>
              <div style="font-size:16px;font-weight:900;color:var(--green-2);"><span id="lblPollHz">${poll.currentHz ?? 0} Hz</span> <span style="font-size:11px;color:var(--sec);font-weight:700;">· Tepe: <strong id="lblPollPeak">${poll.peakHz ?? 0} Hz</strong></span></div>
            </div>
            <div style="display:flex;gap:5px;">
              <button id="btnPollTog" class="btn btn-primary btn-sm" type="button">${poll.enabled ? "⏹ Durdur" : "▶ Ölç"}</button>
              <button id="btnPollRst" class="btn btn-sm" type="button">↺</button>
            </div>
          </div>

          <div class="kicker" style="margin-bottom:6px;">⚙️ DONANIM HASSASİYET &amp; TEKERLEK AYARLARI</div>
          <div class="row" style="font-size:12px;"><span>İmleç Hızı (Windows Sens 1–20)</span><strong id="lblMsSpd">${ms.pointerSpeed ?? 10}</strong></div>
          <input id="rngMsSpd" type="range" min="1" max="20" value="${ms.pointerSpeed ?? 10}" style="margin-bottom:9px;" />
          <div class="row" style="font-size:12px;"><span>Tekerlek Kaydırma Satırı</span><strong id="lblMsScr">${ms.scrollLines ?? 3}</strong></div>
          <input id="rngMsScr" type="range" min="1" max="20" value="${ms.scrollLines ?? 3}" style="margin-bottom:9px;" />
          <div class="row" style="font-size:12px;"><span>Çift Tıklama Hızı (ms)</span><strong id="lblMsDbl">${ms.doubleClickTimeMs ?? 500} ms</strong></div>
          <input id="rngMsDbl" type="range" min="200" max="900" step="25" value="${ms.doubleClickTimeMs ?? 500}" style="margin-bottom:10px;" />
          <div class="tog-row"><span>İşaretçi Hassasiyetini Artır (İvme / Accel)</span><input id="chkMsAcc" type="checkbox" ${ms.enhancePointerPrecision ? "checked" : ""} /></div>
          <div class="tog-row"><span>Sol / Sağ Ana Tuşları Değiştir</span><input id="chkMsSwap" type="checkbox" ${ms.swapPrimaryButtons ? "checked" : ""} /></div>
          <button id="btnMsReset" class="btn btn-sm" style="margin-top:6px;">↺ Varsayılana Sıfırla</button>
        </div>`;
      wireCustomHeader();
      const saveMs = () => apiPost("/api/mouse/settings", {
        pointerSpeed: Number($("rngMsSpd").value),
        scrollLines: Number($("rngMsScr").value),
        doubleClickTimeMs: Number($("rngMsDbl").value),
        enhancePointerPrecision: $("chkMsAcc").checked,
        swapPrimaryButtons: $("chkMsSwap").checked,
      }).then(() => setStatus("🖱️ Fare sürücü ayarları uygulandı!"));
      col.querySelectorAll("[data-mprof]").forEach((b) => {
        b.addEventListener("click", async () => {
          const map = {
            fps: { pointerSpeed: 10, enhancePointerPrecision: false, scrollLines: 3, doubleClickTimeMs: 450 },
            fast: { pointerSpeed: 13, enhancePointerPrecision: false, scrollLines: 4, doubleClickTimeMs: 425 },
            office: { pointerSpeed: 11, enhancePointerPrecision: true, scrollLines: 5, doubleClickTimeMs: 500 },
            design: { pointerSpeed: 7, enhancePointerPrecision: false, scrollLines: 2, doubleClickTimeMs: 550 },
          };
          const cfg = map[b.dataset.mprof];
          if (!cfg) return;
          await apiPost("/api/mouse/settings", cfg);
          renderDeviceDetail(dev);
          setStatus(`🎯 Fare profili uygulandı: ${b.textContent.trim()}`);
        });
      });
      $("rngMsSpd")?.addEventListener("input", (e) => { if ($("lblMsSpd")) $("lblMsSpd").textContent = e.target.value; });
      $("rngMsScr")?.addEventListener("input", (e) => { if ($("lblMsScr")) $("lblMsScr").textContent = e.target.value; });
      $("rngMsDbl")?.addEventListener("input", (e) => { if ($("lblMsDbl")) $("lblMsDbl").textContent = `${e.target.value} ms`; });
      ["rngMsSpd", "rngMsScr", "rngMsDbl", "chkMsAcc", "chkMsSwap"].forEach((id) => $(id)?.addEventListener("change", saveMs));
      $("btnMsReset")?.addEventListener("click", async () => { await apiPost("/api/mouse/reset", {}); renderDeviceDetail(dev); setStatus("🖱️ Fare varsayılana sıfırlandı"); });
      let pollActive = !!poll.enabled;
      $("btnPollTog")?.addEventListener("click", async () => {
        pollActive = !pollActive;
        await apiPost("/api/mouse/polling/toggle", { enabled: pollActive });
        if ($("btnPollTog")) $("btnPollTog").textContent = pollActive ? "⏹ Durdur" : "▶ Ölç";
      });
      $("btnPollRst")?.addEventListener("click", () => apiPost("/api/mouse/polling/reset", {}));
      _devPollTimer = setInterval(async () => {
        if (!pollActive || document.hidden) return;
        const p = await apiGet("/api/mouse/polling").catch(() => null);
        if (!p) return;
        if ($("lblPollHz")) $("lblPollHz").textContent = `${p.currentHz ?? 0} Hz`;
        if ($("lblPollPeak")) $("lblPollPeak").textContent = `${p.peakHz ?? 0} Hz`;
      }, 450);
      return;
    }

    // ==================== 3) MELEVEN AUDIO / HEADSET / MIC STUDIO ====================
    if (cat === "audio") {
      const outId = hw.outputEndpointId || hw.instanceId || "default";
      const inId = hw.inputEndpointId || "";
      const pair = await apiGet(`/api/audio/pair?out=${encodeURIComponent(outId)}&in=${encodeURIComponent(inId)}`).catch(() => ({}));
      const st = pair.output || await apiGet(`/api/audio/state?id=${encodeURIComponent(outId)}`).catch(() => ({}));
      const micSt = pair.input || null;
      col.innerHTML = `
        <div class="card highlight">
          ${headerHtml}
          <div class="kicker" style="margin-bottom:6px;">🔊 HOPARLÖR / KULAKLIK ÇIKIŞ KONTROLÜ</div>
          <div class="row" style="font-size:12px;"><span>Ana Ses Seviyesi</span><strong id="lblAudVol">${st.muted ? "🔇 Sessiz" : `%${st.volume ?? 50}`}</strong></div>
          <input id="rngAudVol" type="range" min="0" max="100" value="${st.volume ?? 50}" style="margin-bottom:6px;" />
          <div style="font-size:10.5px;color:var(--muted);display:flex;justify-content:space-between;"><span>Canlı Ses Seviyesi (VU)</span><span id="lblAudVu">0%</span></div>
          <div class="vu-track"><div id="barAudVu" class="vu-fill"></div></div>

          <div class="kicker" style="margin-bottom:6px;">⚖️ BAĞIMSIZ SOL / SAĞ KANAL DENGESİ (BLUETOOTH &amp; KABLOLU)</div>
          <div class="grid2" style="margin-bottom:8px;">
            <div>
              <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>◀ Sol Kanal (L)</span><strong id="lblAudL">%${st.left ?? st.volume ?? 50}</strong></div>
              <input id="rngAudL" type="range" min="0" max="100" value="${st.left ?? st.volume ?? 50}" />
            </div>
            <div>
              <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>Sağ Kanal (R) ▶</span><strong id="lblAudR">%${st.right ?? st.volume ?? 50}</strong></div>
              <input id="rngAudR" type="range" min="0" max="100" value="${st.right ?? st.volume ?? 50}" />
            </div>
          </div>

          <div class="grid3" style="margin-bottom:10px;">
            <button id="btnToneL" class="btn btn-sm" type="button">🔊 Sol Test</button>
            <button id="btnAudBalCenter" class="btn btn-sm" type="button">⚖️ Ortala</button>
            <button id="btnToneR" class="btn btn-sm" type="button">🔊 Sağ Test</button>
          </div>
          <div class="grid3" style="margin-bottom:10px;">
            <button class="btn btn-sm" data-avol="100">🎮 Oyun %100</button>
            <button class="btn btn-sm" data-avol="65">🎵 Müzik %65</button>
            <button class="btn btn-sm" data-avol="28">🌙 Gece %28</button>
          </div>
          <div class="grid2" style="margin-bottom:12px;">
            <button id="btnAudMute" class="btn btn-sm">🔇 Sustur / Aç</button>
            <button id="btnAudDef" class="btn btn-primary btn-sm">✓ Varsayılan Aygıt Yap</button>
          </div>

          ${micSt ? `
            <div class="kicker" style="margin-bottom:6px;">🎙️ BİRLEŞİK MİKROFON KONTROLÜ</div>
            <div class="row" style="font-size:12px;"><span>Mikrofon Kazancı</span><strong id="lblMicVol">${micSt.muted ? "🔇 Kapalı" : `%${micSt.volume ?? 80}`}</strong></div>
            <input id="rngMicVol" type="range" min="0" max="100" value="${micSt.volume ?? 80}" style="margin-bottom:8px;" />
            <div class="grid2">
              <button id="btnDevMicMute" class="btn btn-sm" type="button">🎙️ Mikrofonu Sustur/Aç</button>
              <button id="btnDevMicF7" class="btn btn-sm" type="button">⌨️ F7 Hızlı Mic Sustur</button>
            </div>
          ` : `
            <button id="btnDevMicGlobal" class="btn btn-sm" style="width:100%;" type="button">🎙️ Sistem Mikrofonunu Sustur / Aç</button>
          `}
        </div>`;
      wireCustomHeader();
      let audDeb = 0;
      $("rngAudVol")?.addEventListener("input", (e) => {
        const v = Number(e.target.value);
        if ($("lblAudVol")) $("lblAudVol").textContent = `%${v}`;
        clearTimeout(audDeb);
        audDeb = setTimeout(() => apiPost("/api/audio/state", { id: outId, volume: v }), 65);
      });
      $("rngAudVol")?.addEventListener("change", (e) => apiPost("/api/audio/state", { id: outId, volume: Number(e.target.value) }).then(() => setStatus(`🎧 Ses: %${e.target.value}`)));
      const pushLR = () => {
        const lv = Number($("rngAudL").value), rv = Number($("rngAudR").value);
        apiPost("/api/audio/state", { id: outId, left: lv, right: rv }).then(() => setStatus(`⚖️ Sol %${lv} · Sağ %${rv}`));
      };
      $("rngAudL")?.addEventListener("input", (e) => { if ($("lblAudL")) $("lblAudL").textContent = `%${e.target.value}`; });
      $("rngAudR")?.addEventListener("input", (e) => { if ($("lblAudR")) $("lblAudR").textContent = `%${e.target.value}`; });
      $("rngAudL")?.addEventListener("change", pushLR);
      $("rngAudR")?.addEventListener("change", pushLR);
      $("btnAudBalCenter")?.addEventListener("click", () => {
        const v = Number($("rngAudVol")?.value || 50);
        if ($("rngAudL")) $("rngAudL").value = v;
        if ($("rngAudR")) $("rngAudR").value = v;
        if ($("lblAudL")) $("lblAudL").textContent = `%${v}`;
        if ($("lblAudR")) $("lblAudR").textContent = `%${v}`;
        apiPost("/api/audio/state", { id: outId, left: v, right: v }).then(() => setStatus("⚖️ L/R denge ortalandı"));
      });
      $("btnToneL")?.addEventListener("click", () => { playTestTone(-1); setStatus("🔊 Sol kanal test sesi çalındı"); });
      $("btnToneR")?.addEventListener("click", () => { playTestTone(1); setStatus("🔊 Sağ kanal test sesi çalındı"); });
      col.querySelectorAll("[data-avol]").forEach((b) => b.addEventListener("click", () => {
        const v = Number(b.dataset.avol);
        if ($("rngAudVol")) $("rngAudVol").value = v;
        if ($("lblAudVol")) $("lblAudVol").textContent = `%${v}`;
        apiPost("/api/audio/state", { id: outId, volume: v, muted: false }).then(() => setStatus(`🎧 Profil uygulandı: %${v}`));
      }));
      $("btnAudMute")?.addEventListener("click", () => apiPost("/api/audio/state", { id: outId, toggleMute: true }).then((r) => {
        if ($("lblAudVol")) $("lblAudVol").textContent = r?.muted ? "🔇 Sessiz" : `%${r?.volume ?? 50}`;
        setStatus(r?.muted ? "🔇 Ses susturuldu" : "🔊 Ses açıldı");
      }));
      $("btnAudDef")?.addEventListener("click", () => apiPost("/api/audio/set-default", { id: outId }).then(() => setStatus("✓ Varsayılan ses aygıtı yapıldı!")));
      $("rngMicVol")?.addEventListener("input", (e) => { if ($("lblMicVol")) $("lblMicVol").textContent = `%${e.target.value}`; });
      $("rngMicVol")?.addEventListener("change", (e) => apiPost("/api/audio/state", { id: inId, volume: Number(e.target.value) }).then(() => setStatus(`🎙️ Mikrofon: %${e.target.value}`)));
      $("btnDevMicMute")?.addEventListener("click", () => apiPost("/api/audio/state", { id: inId, toggleMute: true }).then((r) => setStatus(r?.muted ? "🔇 Mikrofon kapatıldı" : "🎙️ Mikrofon açık")));
      $("btnDevMicF7")?.addEventListener("click", () => apiPost("/api/audio/mic-hotkey", { enabled: true }).then(() => setStatus("⌨️ F7 ile anlık mikrofon susturma aktif")));
      $("btnDevMicGlobal")?.addEventListener("click", () => apiPost("/api/audio/mic-toggle", {}).then((r) => setStatus(r?.muted ? "🔇 Mikrofon kapatıldı" : "🎙️ Mikrofon açık")));
      _devPollTimer = setInterval(async () => {
        if (document.hidden) return;
        const s = await apiGet(`/api/audio/state?id=${encodeURIComponent(outId)}`).catch(() => null);
        if (!s) return;
        const pk = Math.max(0, Math.min(100, Number(s.peak ?? 0)));
        if ($("barAudVu")) $("barAudVu").style.width = `${pk}%`;
        if ($("lblAudVu")) $("lblAudVu").textContent = `${pk}%`;
      }, 280);
      return;
    }

    // ==================== 4) MELEVEN TOUCHPAD DRIVER STUDIO ====================
    if (cat === "touchpad") {
      const tp = await apiGet("/api/touchpad/settings").catch(() => ({}));
      col.innerHTML = `
        <div class="card highlight">
          ${headerHtml}
          <div class="tog-row"><span>Dokunarak Tıklama (Tap to Click)</span><input id="dtpTap" type="checkbox" ${tp.tapToClick ? "checked" : ""} /></div>
          <div class="tog-row"><span>İki Parmak Sağ Tık</span><input id="dtpTwo" type="checkbox" ${tp.twoFingerRightClick ? "checked" : ""} /></div>
          <div class="tog-row"><span>Doğal Kaydırma (Ters Yön)</span><input id="dtpNat" type="checkbox" ${tp.naturalScroll ? "checked" : ""} /></div>
          <div class="tog-row"><span>İki Parmak Yakınlaştırma (Pinch Zoom)</span><input id="dtpZoom" type="checkbox" ${tp.pinchZoom ? "checked" : ""} /></div>
          <button id="btnDevWinTp" class="btn btn-primary btn-sm" style="width:100%;margin-top:6px;">⚙️ Windows Hassas Touchpad Ayarları</button>
        </div>`;
      wireCustomHeader();
      const saveTp = () => apiPost("/api/touchpad/settings", {
        tapToClick: $("dtpTap").checked, twoFingerRightClick: $("dtpTwo").checked,
        naturalScroll: $("dtpNat").checked, pinchZoom: $("dtpZoom").checked,
      }).then(() => setStatus("👆 Touchpad ayarları uygulandı!"));
      ["dtpTap", "dtpTwo", "dtpNat", "dtpZoom"].forEach((id) => $(id)?.addEventListener("change", saveTp));
      $("btnDevWinTp")?.addEventListener("click", () => apiPost("/api/touchpad/open-windows", {}));
      return;
    }

    // ==================== 5) MELEVEN CAMERA STUDIO ====================
    if (cat === "camera") {
      col.innerHTML = `
        <div class="card highlight">
          ${headerHtml}
          <div style="overflow:hidden;border-radius:16px;background:#040806;border:1px solid var(--border);margin-bottom:10px;">
            <video id="devCamVid" autoplay playsinline muted style="width:100%;max-height:290px;object-fit:cover;display:block;transition:transform 0.15s ease;"></video>
          </div>
          <div class="grid3" style="margin-bottom:10px;">
            <button id="btnDevCamOn" class="btn btn-primary btn-sm">📷 Başlat</button>
            <button id="btnDevCamSnap" class="btn btn-sm">📸 Fotoğraf Çek</button>
            <button id="btnDevCamOff" class="btn btn-danger btn-sm">⏹ Durdur</button>
          </div>
          <div class="tog-row"><span>🪞 Ayna Modu (Yatay Çevir)</span><input id="chkCamMirror" type="checkbox" checked /></div>
          <div class="grid2">
            <div>
              <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>🔍 Dijital Yakınlaştırma</span><strong id="lblCamZoom">1.0×</strong></div>
              <input id="rngCamZoom" type="range" min="1" max="2.5" step="0.1" value="1" />
            </div>
            <div>
              <div class="row" style="font-size:11.5px;margin-bottom:2px;"><span>☀️ Parlaklık</span><strong id="lblCamBr">100%</strong></div>
              <input id="rngCamBr" type="range" min="50" max="160" value="100" />
            </div>
          </div>
        </div>`;
      wireCustomHeader();
      const applyCamFx = () => {
        const v = $("devCamVid");
        if (!v) return;
        const mir = $("chkCamMirror")?.checked ? -1 : 1;
        const zm = Number($("rngCamZoom")?.value || 1);
        const br = Number($("rngCamBr")?.value || 100);
        v.style.transform = `scaleX(${mir}) scale(${zm})`;
        v.style.filter = `brightness(${br}%)`;
      };
      $("chkCamMirror")?.addEventListener("change", applyCamFx);
      $("rngCamZoom")?.addEventListener("input", (e) => { if ($("lblCamZoom")) $("lblCamZoom").textContent = `${Number(e.target.value).toFixed(1)}×`; applyCamFx(); });
      $("rngCamBr")?.addEventListener("input", (e) => { if ($("lblCamBr")) $("lblCamBr").textContent = `${e.target.value}%`; applyCamFx(); });
      $("btnDevCamOn")?.addEventListener("click", async () => {
        try {
          stopCamera();
          state.camStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
          if ($("devCamVid")) { $("devCamVid").srcObject = state.camStream; applyCamFx(); }
          setStatus("📷 Kamera canlı önizleme açık");
        } catch { setStatus("Kameraya erişilemedi."); }
      });
      $("btnDevCamOff")?.addEventListener("click", () => { stopCamera(); if ($("devCamVid")) $("devCamVid").srcObject = null; });
      $("btnDevCamSnap")?.addEventListener("click", () => {
        const v = $("devCamVid");
        if (!v || !v.videoWidth) { setStatus("Önce kamerayı başlat."); return; }
        const c = document.createElement("canvas");
        c.width = v.videoWidth; c.height = v.videoHeight;
        const ctx = c.getContext("2d");
        if ($("chkCamMirror")?.checked) { ctx.translate(c.width, 0); ctx.scale(-1, 1); }
        ctx.drawImage(v, 0, 0);
        const a = document.createElement("a");
        a.href = c.toDataURL("image/png");
        a.download = `meleven-cam-${Date.now()}.png`;
        a.click();
        setStatus("📸 Fotoğraf indirildi!");
      });
      return;
    }

    // ==================== 6) MELEVEN GAMEPAD / CONTROLLER STUDIO ====================
    if (cat === "gamepad") {
      col.innerHTML = `
        <div class="card highlight">
          ${headerHtml}
          <div class="kicker" style="margin-bottom:6px;">🎮 CANLI OYUN KOLU TESTİ &amp; TİTREŞİM</div>
          <div id="gpStatusBox" class="tog-row"><span>Durum</span><strong class="t-green">Bir tuşa basarak kolu uyandır...</strong></div>
          <div class="grid2" style="margin-bottom:10px;">
            <div class="kpi-box"><div class="kpi-k">SOL ANALOG</div><div id="gpStickL" class="kpi-v" style="font-size:15px;">0.00 , 0.00</div></div>
            <div class="kpi-box"><div class="kpi-k">SAĞ ANALOG</div><div id="gpStickR" class="kpi-v" style="font-size:15px;">0.00 , 0.00</div></div>
          </div>
          <div class="key-test-box" style="margin-bottom:10px;">
            <span>Basılı Tuşlar</span>
            <span id="gpBtnsPill" class="key-test-pill">—</span>
          </div>
          <button id="btnGpRumble" class="btn btn-primary btn-sm" style="width:100%;">📳 Titreşim (Rumble) Testi Yap</button>
        </div>`;
      wireCustomHeader();
      $("btnGpRumble")?.addEventListener("click", () => {
        const gp = (navigator.getGamepads ? Array.from(navigator.getGamepads()).find(Boolean) : null);
        if (gp && gp.vibrationActuator && gp.vibrationActuator.playEffect) {
          gp.vibrationActuator.playEffect("dual-rumble", { duration: 400, strongMagnitude: 0.85, weakMagnitude: 0.6 });
          setStatus("📳 Oyun kolu titreşim testi gönderildi!");
        } else {
          setStatus("Titreşim destekleyen bağlı bir oyun kolu algılanmadı (önce bir tuşa bas).");
        }
      });
      const pollGp = () => {
        const gp = (navigator.getGamepads ? Array.from(navigator.getGamepads()).find(Boolean) : null);
        if (gp) {
          if ($("gpStatusBox")) $("gpStatusBox").innerHTML = `<span>Bağlı Kol</span><strong class="t-green">${esc(gp.id.slice(0, 36))}</strong>`;
          if ($("gpStickL")) $("gpStickL").textContent = `${(gp.axes[0] || 0).toFixed(2)} , ${(gp.axes[1] || 0).toFixed(2)}`;
          if ($("gpStickR")) $("gpStickR").textContent = `${(gp.axes[2] || 0).toFixed(2)} , ${(gp.axes[3] || 0).toFixed(2)}`;
          const pressed = gp.buttons.map((b, i) => b.pressed ? `B${i}` : "").filter(Boolean);
          if ($("gpBtnsPill")) $("gpBtnsPill").textContent = pressed.length ? pressed.join(" + ") : "Serbest";
        }
        _devGamepadRaf = requestAnimationFrame(pollGp);
      };
      _devGamepadRaf = requestAnimationFrame(pollGp);
      return;
    }

    // ==================== 7) MELEVEN DISPLAY & GPU STUDIO ====================
    if (cat === "display") {
      const br = typeof state.mirror.brightness === "number" ? state.mirror.brightness : 85;
      const hz = Number(state.mirror.refreshHz || 144);
      col.innerHTML = `
        <div class="card highlight">
          ${headerHtml}
          <div class="row" style="font-size:12px;"><span>☀️ Ekran Parlaklığı</span><strong id="lblDevDispBr">%${br}</strong></div>
          <input id="rngDevDispBr" type="range" min="5" max="100" value="${br}" style="margin-bottom:10px;" />
          <div class="grid2" style="margin-bottom:10px;">
            <button id="btnDevHz144" class="btn ${hz >= 120 ? "btn-primary" : ""}" type="button">⚡ 144 Hz</button>
            <button id="btnDevHz60" class="btn ${hz < 120 ? "btn-primary" : ""}" type="button">🔋 60 Hz</button>
          </div>
          <div class="kicker" style="margin-bottom:6px;">🎨 RENK &amp; GAMA PROFİLLERİ</div>
          <div class="grid3">
            ${[["standard","Standart"],["vibrant","Canlı"],["cinema","Sinema"],["photo","Fotoğraf"],["lowblue","Düşük Mavi"],["fps","FPS Parlak"]].map(([k, l]) => `<button class="btn btn-sm" data-dprof="${k}" type="button">${l}</button>`).join("")}
          </div>
        </div>`;
      wireCustomHeader();
      $("rngDevDispBr")?.addEventListener("input", (e) => { if ($("lblDevDispBr")) $("lblDevDispBr").textContent = `%${e.target.value}`; });
      $("rngDevDispBr")?.addEventListener("change", (e) => apiPost("/api/system/brightness", { brightness: Number(e.target.value) }).then((r) => setStatus(r?.message || "☀️ Parlaklık güncellendi")));
      $("btnDevHz144")?.addEventListener("click", () => apiPost("/api/monster/display/hz", { hz: 144 }).then((r) => setStatus(r?.message || "⚡ 144 Hz aktif")));
      $("btnDevHz60")?.addEventListener("click", () => apiPost("/api/monster/display/hz", { hz: 60 }).then((r) => setStatus(r?.message || "🔋 60 Hz aktif")));
      col.querySelectorAll("[data-dprof]").forEach((b) => b.addEventListener("click", () => apiPost("/api/monster/display/profile", { profile: b.dataset.dprof }).then((r) => setStatus(r?.message || "🎨 Renk profili uygulandı"))));
      return;
    }

    // ==================== 8) UNIVERSAL USB / OTHER HARDWARE STUDIO ====================
    col.innerHTML = `
      <div class="card highlight">
        ${headerHtml}
        <div class="tog-row"><span>Kategori</span><strong>${esc(hw.categoryLabel || cat)}</strong></div>
        <div class="tog-row"><span>Üretici / Sağlayıcı</span><strong>${esc(hw.driverProvider || hw.manufacturer || dev.sub)}</strong></div>
        <div class="tog-row"><span>Bağlantı &amp; Port</span><strong class="t-green">${esc(portInfo || hw.connectionType || "Sistem")}</strong></div>
        <div class="tog-row"><span>Sürücü Sürümü &amp; Tarihi</span><strong>${esc(hw.driverVersion || "-")} · ${esc(hw.driverDate || "-")}</strong></div>
        <div class="tog-row"><span>Servis / INF</span><strong style="font-size:11px;color:var(--sec);">${esc(hw.serviceName || "-")} / ${esc(hw.driverInf || "-")}</strong></div>
        <div class="tog-row"><span>Donanım Kimliği</span><strong style="font-size:10.5px;color:var(--sec);word-break:break-all;text-align:right;">${esc(hw.hardwareId || hw.instanceId || "-")}</strong></div>
      </div>`;
    wireCustomHeader();
  }

  // ===== LIVE HARDWARE TEMPERATURE RENDERER =====
  function paintTemperatures(t) {
    if (!t || !t.ok) return;
    const cpuC = t.cpuC != null ? Math.round(t.cpuC) : null;
    const gpuC = t.gpuC != null ? Math.round(t.gpuC) : null;
    const cCol = (t.cpuStatus && t.cpuStatus.color) || "#00e664";
    const gCol = (t.gpuStatus && t.gpuStatus.color) || "#38bdf8";

    // Topbar live pill
    const topEl = $("topTemp");
    if (topEl) {
      if (cpuC != null && gpuC != null) topEl.textContent = `${cpuC}° / ${gpuC}°C`;
      else if (cpuC != null) topEl.textContent = `${cpuC}°C`;
      else if (gpuC != null) topEl.textContent = `${gpuC}°C`;
      const mx = Math.max(cpuC ?? 0, gpuC ?? 0);
      topEl.style.color = mx >= 85 ? "#ff4d6d" : (mx >= 72 ? "#f59e0b" : (mx > 0 && mx < 50 ? "#38bdf8" : "var(--green-2)"));
    }

    // Overall thermal status pill
    const pill = $("tempOverallPill");
    if (pill) {
      const mx = Math.max(cpuC ?? 0, gpuC ?? 0);
      if (mx <= 0) { pill.textContent = "Ölçülüyor..."; }
      else if (mx >= 85) { pill.textContent = "🔥 Yüksek Isı"; pill.style.color = "#ff4d6d"; pill.style.borderColor = "rgba(255,77,109,0.55)"; }
      else if (mx >= 72) { pill.textContent = "🟠 Sıcak"; pill.style.color = "#f59e0b"; pill.style.borderColor = "rgba(245,158,11,0.55)"; }
      else if (mx < 50) { pill.textContent = "❄️ Serin"; pill.style.color = "#38bdf8"; pill.style.borderColor = "rgba(56,189,248,0.55)"; }
      else { pill.textContent = "✅ Normal"; pill.style.color = "var(--green-2)"; pill.style.borderColor = "rgba(var(--accent-rgb),0.45)"; }
    }

    // Tile 1: CPU
    if ($("tmpCpuVal")) {
      $("tmpCpuVal").textContent = cpuC != null ? `${cpuC}°C` : "--°C";
      $("tmpCpuVal").style.color = cCol;
    }
    if ($("tmpCpuBar")) {
      $("tmpCpuBar").style.width = cpuC != null ? `${Math.max(5, Math.min(100, cpuC))}%` : "0%";
      $("tmpCpuBar").style.background = cCol;
    }
    if ($("tmpCpuSub")) {
      $("tmpCpuSub").textContent = t.cpuMaxC != null ? `Max ${Math.round(t.cpuMaxC)}°C · ${(t.cpuStatus && t.cpuStatus.label) || ""}` : (t.cpuSource || "Sensör bekleniyor");
    }

    // Tile 2: GPU
    if ($("tmpGpuVal")) {
      $("tmpGpuVal").textContent = gpuC != null ? `${gpuC}°C` : "--°C";
      $("tmpGpuVal").style.color = gCol;
    }
    if ($("tmpGpuBar")) {
      $("tmpGpuBar").style.width = gpuC != null ? `${Math.max(5, Math.min(100, gpuC))}%` : "0%";
      $("tmpGpuBar").style.background = gCol;
    }
    if ($("tmpGpuSub")) {
      const uTxt = typeof t.gpuUtilPct === "number" ? `%${t.gpuUtilPct} Yük` : "";
      $("tmpGpuSub").textContent = t.gpuMaxC != null ? `Max ${Math.round(t.gpuMaxC)}°C${uTxt ? ` · ${uTxt}` : ""}` : (t.gpuName || "GPU");
    }

    // Tile 3: NVMe SSD (if available) or ACPI / Anakart thermal zone
    const useSsd = t.ssdC != null;
    const thirdC = useSsd ? Math.round(t.ssdC) : (t.boardC != null ? Math.round(t.boardC) : null);
    const thirdSt = useSsd ? t.ssdStatus : t.boardStatus;
    const t3Col = (thirdSt && thirdSt.color) || "#00e664";
    if ($("tmpThirdLbl")) $("tmpThirdLbl").textContent = useSsd ? "NVMe SSD" : "ANAKART / EC";
    if ($("tmpThirdVal")) {
      $("tmpThirdVal").textContent = thirdC != null ? `${thirdC}°C` : "--°C";
      $("tmpThirdVal").style.color = t3Col;
    }
    if ($("tmpThirdBar")) {
      $("tmpThirdBar").style.width = thirdC != null ? `${Math.max(5, Math.min(100, thirdC))}%` : "0%";
      $("tmpThirdBar").style.background = t3Col;
    }
    if ($("tmpThirdSub")) {
      $("tmpThirdSub").textContent = (thirdSt && thirdSt.label) || (useSsd ? "Depolama" : "Termal Bölge");
    }

    // Fan RPM mini readout under chart
    if ($("tmpFanRpmMini")) {
      if (t.fanCpuRpm != null || t.fanGpuRpm != null) {
        $("tmpFanRpmMini").textContent = `🌀 ${t.fanCpuRpm ?? 0} / ${t.fanGpuRpm ?? 0} RPM`;
      } else {
        $("tmpFanRpmMini").textContent = t.cpuSource || "";
      }
    }

    // Sync Alt Fanlar panel temp row if open
    const fRow = $("fanPanelTemps");
    if (fRow) {
      fRow.innerHTML = `<span>🌡️ Anlık Sıcaklık</span><strong style="font-size:11.5px;">CPU <span style="color:${cCol};">${cpuC != null ? `${cpuC}°C` : "--"}</span> · GPU <span style="color:${gCol};">${gpuC != null ? `${gpuC}°C` : "--"}</span></strong>`;
    }

    // Dual-line live SVG sparkline chart (CPU + GPU)
    const svg = $("tempSparkSvg");
    const hist = Array.isArray(t.history) ? t.history : [];
    if (svg && hist.length >= 2) {
      const W = 280, H = 44;
      const toY = (v) => {
        const clamped = Math.max(25, Math.min(100, Number(v)));
        return (H - 4) - ((clamped - 25) / 75) * (H - 8);
      };
      const buildLine = (key) => {
        const pts = [];
        hist.forEach((pt, i) => {
          if (pt[key] == null) return;
          const x = (i / Math.max(1, hist.length - 1)) * W;
          pts.push(`${x.toFixed(1)},${toY(pt[key]).toFixed(1)}`);
        });
        return pts.join(" ");
      };
      const cpuPts = buildLine("cpu");
      const gpuPts = buildLine("gpu");
      svg.innerHTML = `
        <line x1="0" y1="${toY(80).toFixed(1)}" x2="${W}" y2="${toY(80).toFixed(1)}" stroke="rgba(255,77,109,0.22)" stroke-dasharray="3,3" stroke-width="1"/>
        <line x1="0" y1="${toY(50).toFixed(1)}" x2="${W}" y2="${toY(50).toFixed(1)}" stroke="rgba(255,255,255,0.08)" stroke-width="1"/>
        ${gpuPts ? `<polyline fill="none" stroke="#38bdf8" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" points="${gpuPts}"/>` : ""}
        ${cpuPts ? `<polyline fill="none" stroke="${cCol}" stroke-width="2.1" stroke-linejoin="round" stroke-linecap="round" points="${cpuPts}"/>` : ""}
      `;
    }
  }

  // ===== LIVE TELEMETRY & ULTRA-FAST PHYSICAL HARDWARE MIRROR =====
  function paintMetrics(cpu, ram, usedGb, totalGb, bat, plugged, batText, fanMode, wifiName, wifiSig, ip, uptime) {
    const fanTr = fanMode === "office" ? "Ofis" : (fanMode === "turbo" ? "Turbo" : "Oyun");
    if ($("topCpu")) $("topCpu").textContent = `${cpu}%`;
    if ($("topRam")) $("topRam").textContent = `${ram}%`;
    if ($("topBat")) $("topBat").textContent = `${bat}%`;
    if ($("topFan")) $("topFan").textContent = fanTr;

    if ($("kpiCpu")) $("kpiCpu").textContent = `${cpu}%`;
    if (uptime && $("kpiCpuSub")) $("kpiCpuSub").textContent = `Çalışma: ${uptime}`;
    if ($("kpiRam")) $("kpiRam").textContent = `${ram}%`;
    if (totalGb && $("kpiRamSub")) $("kpiRamSub").textContent = `${usedGb} / ${totalGb} GB`;
    if ($("kpiBat")) $("kpiBat").textContent = `${bat}%`;
    if ($("kpiBatSub")) $("kpiBatSub").textContent = batText || (plugged ? "⚡ Prizde" : "🔋 Pilde");
    if (wifiName && $("kpiWifi")) $("kpiWifi").textContent = wifiSig ? `${wifiName} (%${wifiSig})` : wifiName;
    if (ip && $("kpiWifiSub")) $("kpiWifiSub").textContent = `IP: ${ip}`;
  }

  async function loadHardwareProfile(autoFetchIfNeeded = true) {
    try {
      const hp = await apiGet("/api/system/hardware-profile");
      state.hwProfile = hp;
      if ($("brandPcSub")) $("brandPcSub").textContent = `${hp.displayName} · Gerçek Fotoğraflı 360° 3D Donanım Merkezi`;
      if ($("tabPcLabel")) $("tabPcLabel").textContent = "Ana PC (360°)";
      if ($("stagePcTitle")) $("stagePcTitle").textContent = `${hp.displayName} · Serbest 360° 3D`;
      if ($("footerHwText")) $("footerHwText").textContent = `${hp.displayName} · ${hp.cpuName} · ${hp.gpuName}`;
      if ($("kpiCpuName")) $("kpiCpuName").textContent = (hp.cpuName || "İŞLEMCİ").replace(/\(R\)|\(TM\)|12th Gen |13th Gen |14th Gen /gi, "").slice(0, 24);
      if ($("mdlDetectInfo")) $("mdlDetectInfo").textContent = `Algılanan PC: ${hp.displayName} (${hp.formFactor === "laptop" ? "Laptop" : "Masaüstü"} · ${hp.cachedFaces}/7 açı hazır)`;
      if ($("mdlFetchStatus") && hp.fetchStatus) $("mdlFetchStatus").textContent = hp.fetchStatus;

      state.viewer?.applyHardwareProfile(hp);

      // On ANY other user's PC (not Monster Abra A5 V20.4), automatically discover & download their PC's multi-angle photos!
      if (autoFetchIfNeeded && !hp.isBuiltInAbra && hp.cachedFaces < 2 && !hp.fetching) {
        apiPost("/api/system/fetch-3d-assets", {}).then(() => {
          setTimeout(() => loadHardwareProfile(false), 6000);
        }).catch(() => {});
      }
    } catch {}
  }

  async function pollLiveMirror() {
    if (document.hidden) return;
    try {
      const prevAdmin = state.mirror.isAdmin;
      const m = await apiGet("/api/system/live-mirror");
      if (!m || !m.ok) return;
      state.mirror = m;
      state.viewer?.applyLiveMirror(m);
      updateAdminBadge();
      if (m.temps) paintTemperatures(m.temps);

      if (prevAdmin !== m.isAdmin && (state.selectedPart === "fans" || state.selectedPart === "keyboard")) {
        renderPartControls(state.selectedPart);
      }

      // LIVE HOT-PLUG & PORT CHANGE AUTO-REFRESH (USB / HDMI / Ethernet / Audio Jack / Bluetooth)!
      const devVerChanged = typeof m.deviceVersion === "number" && state.lastDeviceVersion !== -1 && m.deviceVersion !== state.lastDeviceVersion;
      const portSigChanged = m.portsSignature && state.lastPortsSig && m.portsSignature !== state.lastPortsSig;
      if (typeof m.deviceVersion === "number") state.lastDeviceVersion = m.deviceVersion;
      if (devVerChanged || portSigChanged || !state.ports) {
        loadPorts(devVerChanged);
        if (devVerChanged || portSigChanged) {
          loadDevices();
        }
      }

      // LIVE PC CHANGE DETECTION FEED & FLOATING TOAST!
      if (typeof m.changeSeq === "number") {
        if (state.lastChangeSeq === -1) {
          state.lastChangeSeq = m.changeSeq;
          if (Array.isArray(m.recentChanges) && m.recentChanges.length) {
            renderLiveChangeFeed(m.recentChanges, m.changeSeq);
          }
        } else if (m.changeSeq > state.lastChangeSeq) {
          state.lastChangeSeq = m.changeSeq;
          if (Array.isArray(m.recentChanges) && m.recentChanges.length) {
            const latest = m.recentChanges[0];
            showLiveChangeToast(latest);
            renderLiveChangeFeed(m.recentChanges, m.changeSeq);
            setStatus(`${latest.icon || "⚡"} PC Değişikliği: ${latest.title} (${latest.detail})`);
          }
        }
      }

      const wf = (state.tray && state.tray.wifi) || {};
      paintMetrics(
        Math.round(m.cpuPercent ?? 0),
        Math.round(m.ramPercent ?? 0),
        m.ramUsedGb ?? 0,
        m.ramTotalGb ?? 0,
        Math.round(m.batteryPercent ?? 100),
        !!m.batteryPlugged,
        m.batteryText || "",
        String(m.fanMode || "gaming").toLowerCase(),
        wf.ssid || state.tray.wifiName || "",
        wf.signal || state.tray.wifiSignal || 0,
        wf.ip || state.tray.ip || "",
        state.tray.uptime || ""
      );

      // TRUE TWO-WAY LIVE SYNC: Physical hardware & Windows changes immediately update open UI controls!
      if (state.selectedPart === "keyboard" && m.laptopKbd && document.activeElement !== $("inpLapRgb") && document.activeElement !== $("rngKbBr")) {
        if ($("inpLapRgb") && m.laptopKbd.color) $("inpLapRgb").value = m.laptopKbd.color;
        if ($("rngKbBr") && typeof m.laptopKbd.brightness === "number") {
          $("rngKbBr").value = m.laptopKbd.brightness;
          if ($("lblKbBr")) $("lblKbBr").textContent = `${m.laptopKbd.brightness}/4`;
        }
        if ($("chkLapKbdPwr")) $("chkLapKbdPwr").checked = m.laptopKbd.power !== false && (m.laptopKbd.brightness ?? 4) > 0;
      }
      if (state.selectedPart === "display") {
        if (typeof m.brightness === "number" && document.activeElement !== $("rngDispBr")) {
          if ($("rngDispBr")) $("rngDispBr").value = m.brightness;
          if ($("lblDispBr")) $("lblDispBr").textContent = `%${m.brightness}`;
        }
        if (typeof m.refreshHz === "number") {
          $("btnHz144")?.classList.toggle("btn-primary", m.refreshHz >= 120);
          $("btnHz60")?.classList.toggle("btn-primary", m.refreshHz < 120);
        }
      }
      if (state.selectedPart === "fans") {
        if (m.fanMode) {
          const fm = String(m.fanMode).toLowerCase();
          document.querySelectorAll("#partControlsBody [data-fan]").forEach((b) => {
            b.classList.toggle("btn-primary", b.dataset.fan === fm);
          });
        }
        if ($("ecLiveBanner") && m.isAdmin && (m.cpuFanRpm != null || m.gpuFanRpm != null)) {
          $("ecLiveBanner").textContent = `🛡️ Tam Fiziksel Donanım Kontrolü Aktif (EC) · CPU ${m.cpuFanRpm ?? 0} RPM · GPU ${m.gpuFanRpm ?? 0} RPM${m.cpuTempC ? ` · ${m.cpuTempC}°C` : ""}`;
        }
      }
      if (state.selectedPart === "speakers") {
        if (typeof m.volume === "number" && document.activeElement !== $("rngMainVol")) {
          if ($("rngMainVol")) $("rngMainVol").value = m.volume;
          if ($("lblMainVol")) $("lblMainVol").textContent = m.muted ? "🔇 Sessiz" : `%${m.volume}`;
        }
        if ($("lblActiveAudioOut") && m.audioOutput) $("lblActiveAudioOut").textContent = m.audioOutput;
        if ($("btnMuteMic")) $("btnMuteMic").textContent = m.micMuted ? "🔇 Mic Kapalı" : "🎙️ Mikrofonu Sustur";
      }
      if (state.selectedPart === "power") {
        if ($("lblActivePwrPlan") && m.powerPlanName) $("lblActivePwrPlan").textContent = m.powerPlanName;
        if (m.powerPlanGuid) {
          const cg = m.powerPlanGuid.toLowerCase();
          document.querySelectorAll("#partControlsBody [data-plan]").forEach((b) => {
            const match = String(b.dataset.plan || "").toLowerCase() === cg;
            b.classList.toggle("btn-primary", match);
          });
        }
      }
      // Sync Mouse speed live if Tab 2 Mouse panel is open!
      if (state.tab === "devices" && typeof m.mouseSpeed === "number" && $("rngMsSpd") && document.activeElement !== $("rngMsSpd")) {
        $("rngMsSpd").value = m.mouseSpeed;
        if ($("lblMsSpd")) $("lblMsSpd").textContent = String(m.mouseSpeed);
      }
      // Also live-sync open floating 3D popover if visible!
      if (activePopoverPart && !$("abra3dPopover")?.classList.contains("hidden")) {
        if (activePopoverPart === "keyboard" && m.laptopKbd && document.activeElement !== $("popKbCol") && document.activeElement !== $("popKbBr")) {
          if ($("popKbBr") && typeof m.laptopKbd.brightness === "number") { $("popKbBr").value = m.laptopKbd.brightness; if ($("popKbBrLbl")) $("popKbBrLbl").textContent = `${m.laptopKbd.brightness}/4`; }
          if ($("popKbCol") && m.laptopKbd.color) $("popKbCol").value = m.laptopKbd.color;
          if ($("popKbPwr")) $("popKbPwr").checked = m.laptopKbd.power !== false && (m.laptopKbd.brightness ?? 4) > 0;
        }
        if (activePopoverPart === "display" && typeof m.brightness === "number" && document.activeElement !== $("popDispBr")) {
          if ($("popDispBr")) $("popDispBr").value = m.brightness;
          if ($("popDispBrLbl")) $("popDispBrLbl").textContent = `%${m.brightness}`;
        }
        if (activePopoverPart === "speakers" && typeof m.volume === "number" && document.activeElement !== $("popVol")) {
          if ($("popVol")) $("popVol").value = m.volume;
          if ($("popVolLbl")) $("popVolLbl").textContent = m.muted ? "🔇 Sessiz" : `%${m.volume}`;
        }
        if (activePopoverPart === "fans" && m.fanMode) {
          const fm = String(m.fanMode).toLowerCase();
          document.querySelectorAll("#abra3dPopover [data-pfan]").forEach((b) => b.classList.toggle("btn-primary", b.dataset.pfan === fm));
        }
      }
    } catch {}
  }

  async function refreshTelemetry(includeMonster = false) {
    if (document.hidden) return;
    try {
      const tray = await apiGet("/api/system/tray").catch(() => ({}));
      const mon = includeMonster ? await apiGet("/api/monster/status").catch(() => ({})) : (state.monster || {});
      state.tray = tray || {};
      if (includeMonster) state.monster = mon || {};

      const mem = tray.memory || {};
      const batObj = tray.battery || {};
      const wf = tray.wifi || {};
      const cpu = Math.round(tray.cpuPercent ?? tray.cpu ?? 0);
      const ram = Math.round(tray.ramPercent ?? mem.percent ?? 0);
      const bat = Math.round(tray.batteryPercent ?? batObj.percent ?? 100);
      const plugged = tray.batteryPlugged ?? batObj.pluggedIn ?? true;
      const fanMode = String(state.mirror.fanMode || (mon.fan && mon.fan.mode) || "gaming").toLowerCase();

      paintMetrics(
        cpu, ram,
        tray.ramUsedGb ?? mem.usedGb ?? 0,
        tray.ramTotalGb ?? mem.totalGb ?? 0,
        bat, plugged,
        tray.batteryText || batObj.remainingText || "",
        fanMode,
        tray.wifiName || wf.ssid || "Bağlı",
        tray.wifiSignal ?? wf.signal ?? 0,
        tray.ip || wf.ip || "--",
        tray.uptime || ""
      );
    } catch {}
  }

  // ===== SETTINGS & THEME ENGINE =====
  const DRV_THEME_KEY = "meleven_driver_theme_v1";
  function hexToRgbStr(hex) {
    const m = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex || "#00e664");
    return m ? `${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${parseInt(m[3], 16)}` : "0, 230, 100";
  }
  function applyDriverTheme(accent, bg, bg2, persist = true) {
    const r = document.documentElement.style;
    const hex = accent || "#00e664";
    r.setProperty("--green", hex);
    r.setProperty("--green-2", hex);
    r.setProperty("--accent-rgb", hexToRgbStr(hex));
    if (bg) r.setProperty("--bg", bg);
    if (bg2) r.setProperty("--bg-2", bg2);
    if ($("inpAccentColor")) $("inpAccentColor").value = hex;
    if (persist) {
      const cur = JSON.parse(localStorage.getItem(DRV_THEME_KEY) || "{}");
      const next = { accent: hex, bg: bg || cur.bg || "#05080a", bg2: bg2 || cur.bg2 || "#070e0c" };
      try { localStorage.setItem(DRV_THEME_KEY, JSON.stringify(next)); } catch {}
      apiPost("/api/settings", { accent: hex }).catch(() => {});
    }
  }
  function applyAccent(hex) { applyDriverTheme(hex, null, null, true); }

  async function checkUpdater() {
    try {
      const d = await apiGet("/api/app/update-check");
      const btn = $("btnTopAppUpdate");
      if (btn && d && d.updateAvailable) {
        btn.textContent = `⬆ Güncelle (v${d.latestVersion || ""})`;
        btn.classList.remove("hidden");
      }
    } catch {}
  }

  // ===== BOOT =====
  function boot() {
    $("tabBtnPc")?.addEventListener("click", () => switchTab("pc"));
    $("tabBtnDevices")?.addEventListener("click", () => switchTab("devices"));

    // Init Real-Photo 360° Monster Abra A5 V20.4 Viewer
    if (window.AbraA5V204Viewer && $("abra3dStage")) {
      state.viewer = new window.AbraA5V204Viewer($("abra3dStage"), $("abra3dTooltip"), (partKey, meta, anchor) => {
        select3DPart(partKey, meta, anchor);
      });
      $("abra3dStage").addEventListener("abra-drag-start", close3DPopover);
      $("abra3dStage").addEventListener("abra-view-change", (ev) => {
        const camKey = ev.detail && ev.detail.camKey;
        if (!camKey || (state.viewer && state.viewer.autoSpin)) return;
        document.querySelectorAll(".cam-btn").forEach((x) => {
          x.classList.toggle("active", x.dataset.cam === camKey);
        });
      });
    }

    // Live Change Toast click -> jump straight to affected hardware part!
    $("liveChangeToast")?.addEventListener("click", () => {
      const pk = $("liveChangeToast")?.dataset.part || "chassis";
      $("liveChangeToast")?.classList.add("hidden");
      const camMap = { fans: "fans", keyboard: "kb", touchpad: "kb", ports: "rear", power: "rear", display: "front", speakers: "left", webcam: "front", chassis: "lid" };
      if (camMap[pk]) state.viewer?.setCameraPreset(camMap[pk]);
      select3DPart(pk);
    });

    // PC Kullanım Kılavuzu Corner Button & Modal
    $("btnOpenGuideCorner")?.addEventListener("click", () => openPcGuide("keys"));
    $("btnCloseGuide")?.addEventListener("click", () => $("pcGuideModal")?.classList.add("hidden"));
    $("pcGuideModal")?.addEventListener("click", (e) => { if (e.target === $("pcGuideModal")) $("pcGuideModal").classList.add("hidden"); });
    document.querySelectorAll("#guideTabBar .part-chip").forEach((b) => {
      b.addEventListener("click", () => renderGuideTab(b.dataset.gtab));
    });

    // Camera Presets + 360° 3D Port Overlay Mode Switch
    document.querySelectorAll(".cam-btn[data-cam]").forEach((b) => {
      b.addEventListener("click", () => {
        close3DPopover();
        document.querySelectorAll(".cam-btn[data-cam]").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        state.viewer?.setCameraPreset(b.dataset.cam);
      });
    });
    const portModes = [
      { id: "occupied", label: "🟢 Dolu Portlar", msg: "🔌 360° modelde dolu port fişleri ve etiketleri gösteriliyor" },
      { id: "all",      label: "🔌 Tüm Portlar",  msg: "🔌 360° modelde dolu + boş TÜM portlar gösteriliyor" },
      { id: "off",      label: "○ Port Etiketi Yok", msg: "🔌 3D port fişleri açık, metin etiketleri gizlendi" },
    ];
    let portModeIdx = 0;
    $("btnToggle3dPorts")?.addEventListener("click", () => {
      portModeIdx = (portModeIdx + 1) % portModes.length;
      const pm = portModes[portModeIdx];
      $("btnToggle3dPorts").textContent = pm.label;
      $("btnToggle3dPorts").classList.toggle("active", pm.id !== "off");
      state.viewer?.setPortOverlayMode(pm.id);
      setStatus(pm.msg);
    });

    // Quick Part Chips
    document.querySelectorAll("#quickPartChips .part-chip").forEach((b) => {
      b.addEventListener("click", () => {
        if (b.dataset.cam) state.viewer?.setCameraPreset(b.dataset.cam);
        select3DPart(b.dataset.part);
      });
    });

    // Devices Filter & Search
    $("btnRefreshDevices")?.addEventListener("click", loadDevices);
    $("inpDevSearch")?.addEventListener("input", renderDeviceList);
    document.querySelectorAll("#devFilterRow .part-chip").forEach((b) => {
      b.addEventListener("click", () => {
        document.querySelectorAll("#devFilterRow .part-chip").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        state.devFilter = b.dataset.cat;
        renderDeviceList();
      });
    });

    // Topbar 1-Click Permanent Hardware Admin Setup (NEVER asks again!)
    $("btnAdminStatus")?.addEventListener("click", () => {
      if (state.mirror.isAdmin) setStatus("✅ Tam fiziksel donanım kontrolü (EC) zaten aktif!");
      else triggerSetupAutoAdmin();
    });

    // Settings Modal & Theme Studio
    $("btnOpenSettings")?.addEventListener("click", () => $("settingsModal")?.classList.remove("hidden"));
    $("btnCloseSettings")?.addEventListener("click", () => $("settingsModal")?.classList.add("hidden"));
    $("inpAccentColor")?.addEventListener("input", (e) => applyDriverTheme(e.target.value, null, null, true));
    $("btnResetAccent")?.addEventListener("click", () => applyDriverTheme("#00e664", "#05080a", "#070e0c", true));
    document.querySelectorAll(".drv-theme-btn").forEach((b) => {
      b.addEventListener("click", () => {
        applyDriverTheme(b.dataset.accent, b.dataset.bg, b.dataset.bg2, true);
        setStatus(`🎨 Tema değiştirildi: ${b.textContent.trim()}`);
      });
    });
    document.querySelectorAll(".drv-bg-btn").forEach((b) => {
      b.addEventListener("click", () => {
        const cur = JSON.parse(localStorage.getItem(DRV_THEME_KEY) || "{}");
        applyDriverTheme(cur.accent || "#00e664", b.dataset.bg, b.dataset.bg2, true);
        setStatus(`🎨 Arka plan tonu: ${b.textContent.trim()}`);
      });
    });
    try {
      const savedTheme = JSON.parse(localStorage.getItem(DRV_THEME_KEY) || "null");
      if (savedTheme && savedTheme.accent) applyDriverTheme(savedTheme.accent, savedTheme.bg, savedTheme.bg2, false);
    } catch {}
    $("chkAutoStart")?.addEventListener("change", (e) => apiPost("/api/settings", { autoStart: e.target.checked }));
    $("btnSetupAdmin")?.addEventListener("click", triggerSetupAutoAdmin);
    $("btnFetch3dModel")?.addEventListener("click", async () => {
      const custom = ($("inpCustomModel")?.value || "").trim();
      if ($("mdlFetchStatus")) $("mdlFetchStatus").textContent = "🔍 İnternetten çok açılı PC görselleri aranıyor...";
      const res = await apiPost("/api/system/fetch-3d-assets", { model: custom || "__AUTO__", force: true });
      if ($("mdlFetchStatus")) $("mdlFetchStatus").textContent = res.message || "Tarama başlatıldı...";
      const watch = setInterval(async () => {
        const hp = await apiGet("/api/system/hardware-profile").catch(() => null);
        if (!hp) return;
        if ($("mdlFetchStatus")) $("mdlFetchStatus").textContent = `${hp.fetchStatus || ""} (${hp.fetchProgress || 0}%)`;
        if (!hp.fetching) {
          clearInterval(watch);
          loadHardwareProfile(false);
        }
      }, 1500);
    });

    // Smart Auto-Detect Manual Driver Modal (Browse + Live Classify + 1-Click PC Discovery + Auto-Tab Jump!)
    let mdDetectDeb = 0;
    const paintMdDetect = (res) => {
      const ban = $("mdAutoDetectBanner");
      if (!ban) return;
      if (!res || !res.ok || (!($("inpMdName")?.value || "").trim() && !($("inpMdExe")?.value || "").trim())) {
        ban.classList.add("hidden");
        return;
      }
      const mStr = res.matchedDevice && res.matchedDevice.name ? ` · Bağlı cihazla eşleşti: ${res.matchedDevice.name}` : "";
      ban.textContent = `🎯 Otomatik Algılandı: ${res.categoryLabel} (${res.brand})${mStr}`;
      ban.classList.remove("hidden");
    };
    const triggerMdDetect = () => {
      clearTimeout(mdDetectDeb);
      mdDetectDeb = setTimeout(async () => {
        const name = ($("inpMdName")?.value || "").trim();
        const exe = ($("inpMdExe")?.value || "").trim();
        if (!name && !exe) { $("mdAutoDetectBanner")?.classList.add("hidden"); return; }
        const r = await apiPost("/api/custom-drivers/detect", { name, driverPath: exe, category: $("selMdCat")?.value || "auto" }).catch(() => null);
        paintMdDetect(r);
      }, 220);
    };
    const loadDiscoveredDrivers = async () => {
      const box = $("mdDiscoverList");
      if (!box) return;
      box.innerHTML = `<span style="font-size:11px;color:var(--sec);">🔍 PC'deki sürücü yazılımları taranıyor...</span>`;
      const res = await apiGet("/api/custom-drivers/discover").catch(() => ({ discovered: [] }));
      const list = Array.isArray(res.discovered) ? res.discovered : [];
      if (!list.length) {
        box.innerHTML = `<span style="font-size:11px;color:var(--muted);">Bilinen ek sürücü bulunamadı — yukarıdan 'Gözat' ile istediğin .exe dosyasını seçebilirsin.</span>`;
        return;
      }
      box.innerHTML = list.map((d, i) => `<button class="part-chip" type="button" data-disc-i="${i}">${esc(d.categoryLabel.split(" ")[0])} ${esc(d.name)}</button>`).join("");
      box.querySelectorAll("[data-disc-i]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = list[Number(btn.dataset.discI)];
          if (!item) return;
          if ($("inpMdName")) $("inpMdName").value = item.name;
          if ($("inpMdExe")) $("inpMdExe").value = item.driverPath;
          if ($("selMdCat")) $("selMdCat").value = "auto";
          triggerMdDetect();
        });
      });
    };

    $("btnAddManualDriver")?.addEventListener("click", () => {
      $("manualDriverModal")?.classList.remove("hidden");
      loadDiscoveredDrivers();
    });
    $("btnCloseManualDrv")?.addEventListener("click", () => $("manualDriverModal")?.classList.add("hidden"));
    $("btnDiscoverDrivers")?.addEventListener("click", loadDiscoveredDrivers);
    $("inpMdName")?.addEventListener("input", triggerMdDetect);
    $("inpMdExe")?.addEventListener("input", triggerMdDetect);
    $("btnBrowseMdExe")?.addEventListener("click", async () => {
      setStatus("📂 Dosya seçme penceresi açıldı...");
      const r = await apiPost("/api/custom-drivers/browse", {}).catch(() => null);
      if (r && r.ok && r.path) {
        if ($("inpMdExe")) $("inpMdExe").value = r.path;
        if ($("inpMdName") && !($("inpMdName").value || "").trim()) $("inpMdName").value = r.suggestedName || "";
        if ($("selMdCat")) $("selMdCat").value = "auto";
        paintMdDetect(r);
        setStatus(`🎯 Dosya algılandı: ${r.suggestedName} → ${r.categoryLabel}`);
      }
    });
    $("btnSaveManualDrv")?.addEventListener("click", async () => {
      const name = ($("inpMdName")?.value || "").trim();
      const exe = ($("inpMdExe")?.value || "").trim();
      if (!name && !exe) return;
      const res = await apiPost("/api/custom-drivers/add", {
        name,
        category: $("selMdCat")?.value || "auto",
        driverPath: exe,
      });
      $("inpMdName").value = "";
      $("inpMdExe").value = "";
      if ($("selMdCat")) $("selMdCat").value = "auto";
      $("mdAutoDetectBanner")?.classList.add("hidden");
      $("manualDriverModal")?.classList.add("hidden");

      // Automatically jump to the auto-detected category tab AND select the newly added driver!
      if (res && res.ok && res.added) {
        const targetCat = String(res.added.category || "all").toLowerCase();
        const validCats = ["keyboard", "mouse", "audio", "touchpad", "camera", "gamepad", "display"];
        state.devFilter = validCats.includes(targetCat) ? targetCat : "all";
        state.selectedDevKey = `custom_${res.added.id}`;
        document.querySelectorAll("#devFilterRow .part-chip").forEach((x) => {
          x.classList.toggle("active", x.dataset.cat === state.devFilter);
        });
        await loadDevices();
        setStatus(res.message || `✓ ${res.added.name} otomatik algılandı ve sekmesine eklendi!`);
      } else {
        await loadDevices();
      }
    });

    // Self-updater
    $("btnTopAppUpdate")?.addEventListener("click", async () => {
      setStatus("⬇️ Güncelleme indiriliyor...");
      await apiPost("/api/app/self-update", {});
    });

    // Pause 3D WebGL & polling automatically whenever tab/window is hidden!
    document.addEventListener("visibilitychange", () => {
      const isPcTab = !$("viewPc")?.classList.contains("hidden");
      state.viewer?.setPaused(document.hidden || !isPcTab);
      if (!document.hidden) pollLiveMirror();
    });

    select3DPart("fans");
    loadHardwareProfile(true);
    loadPorts(true);
    refreshTelemetry(true);
    pollLiveMirror();
    loadDevices();
    checkUpdater();
    setInterval(pollLiveMirror, 1200);
    setInterval(() => refreshTelemetry(false), 6000);
  }

  boot();
})();

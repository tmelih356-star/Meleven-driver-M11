const state = {
  devices: [],
  deviceVersion: 0,
  selectedInstanceId: null,
  activeView: "device", // "device" | "system" | "monster" | "usage" | "series" | "settings"
  filter: "All",
  deviceSearch: "",
  accentColor: "#00e664",
  armedQuickTile: null,
  appSettings: null,
  timerMode: "lock", // "lock" | "sw" | "cd"
  swRunning: false,
  swElapsedMs: 0,
  swStartTs: 0,
  swLaps: [],
  swInterval: null,
  cdRunning: false,
  cdTotalSec: 300,
  cdRemSec: 300,
  cdInterval: null,
  phoneMobileUrl: "",
  usagePeriod: "day", // "day" | "week" | "month"
  phoneTabsOrder: ["system", "devices", "monster", "apps", "series", "mail"],
  phoneTabsEnabled: { system: true, devices: true, monster: true, apps: true, series: true, mail: true },
  spCorner: "br", // "tl" | "tr" | "bl" | "br"
  spSizeMode: "md", // "sm" | "md" | "lg"
  spLocked: false,
  allLaunchableApps: [],
  blicConnected: false,
  mailMessages: [],
  selectedMailUid: null,
  ytData: null,
  ytSelectedChannelId: "ALL",
  ytFilterText: "",
  ytExpanded: false,
  profiles: [],
  selectedProfileId: null,
  mouseSettings: { pointerSpeed: 10, enhancePointerPrecision: false, scrollLines: 3, doubleClickTimeMs: 500, swapPrimaryButtons: false },
  rapidFire: { enabled: false, leftEnabled: true, rightEnabled: true, intervalMs: 55, holdDelayMs: 130, hotkeyEnabled: true },
  touchpadSettings: { tapToClick: true, twoFingerRightClick: true, naturalScroll: true, pinchZoom: true, leaveOnWithMouse: true, palmRejection: 2, touchpadSpeed: 10 },
  kbdSettings: { repeatDelay: 1, repeatSpeed: 31, caretBlinkMs: 530, stickyKeysHotkey: false, filterKeysHotkey: false },
  kbdMacros: [],
  ledStatus: { mode: "off", speedMs: 240, leds: { numLock: false, capsLock: false, scrollLock: false } },
  audioPair: { output: null, input: null },
  systemTray: null,
  pollingActive: false,
  pollingHistory: [],
  netDownHistory: [],
  netUpHistory: [],
  rgbSelectedColor: "#00e664",
  rgbPerKeyColors: {},
  lastDoubleClickMs: 0,
  rfLeftClicks: 0,
  rfRightClicks: 0,
  pressedKeys: new Set(),
  maxNkro: 0,
  camStream: null,
  pendingQuickAction: null,
  lockTimerActive: false,
  spVolTimer: null,
  blicRgbVersion: 0,
  blicRgbDir: "right",
  lapRgbColor: "#00e664",
  lang: localStorage.getItem("meleven_lang") || "tr",
  phoneUnlockPoll: null,
  seenNotifIds: new Set(),
  notifBootstrapped: false,
  spotify: null,
};

const I18N = {
  tr: {
    sysNavTitle: "Sistem & Hızlı Ayarlar",
    sysNavSub: "Kilit · Şarjlar · Parlaklık · Hızlı Araçlar",
    monNav: "Monster",
    usageNav: "Süreler",
    seriesNav: "Sosyal Medya",
    refresh: "Yenile",
    lockNow: "Şimdi Kilitle",
    sysHero: "Sistem & Hızlı Ayarlar Merkezi",
    usageHero: "Uygulama Kullanım Süreleri",
    seriesHero: "Sosyal Medya Merkezi",
    monPerfTitle: "Performans & Fan",
    monGenTitle: "Genel Ayarlar",
    monLightTitle: "Aydınlatma Ayarları",
    monBatTitle: "Pil",
    monDispTitle: "Görüntü Ayarları",
    monInfoTitle: "Cihaz Bilgileri",
    devicesKicker: "BAĞLI DONANIMLAR",
    brandSub: "Donanım · Spotify · Süre Takibi · Dizi & Bildirim Merkezi",
  },
  en: {
    sysNavTitle: "System & Quick Settings",
    sysNavSub: "Lock · Batteries · Brightness · Tools",
    monNav: "Monster",
    usageNav: "Screen Time",
    seriesNav: "Social Media",
    refresh: "Refresh",
    lockNow: "Lock Now",
    sysHero: "System & Quick Settings Center",
    usageHero: "Application Screen Time",
    seriesHero: "Social Media Hub",
    monPerfTitle: "Performance & Fan",
    monGenTitle: "General Settings",
    monLightTitle: "Lighting Settings",
    monBatTitle: "Battery",
    monDispTitle: "Display Settings",
    monInfoTitle: "Device Information",
    devicesKicker: "CONNECTED HARDWARE",
    brandSub: "Hardware · Spotify · Screen Time · Shows & Alerts",
  },
};

function applyLanguage(lang) {
  state.lang = lang === "en" ? "en" : "tr";
  localStorage.setItem("meleven_lang", state.lang);
  const t = I18N[state.lang];
  if ($("btnLangTR")) $("btnLangTR").className = `btn ${state.lang === "tr" ? "btn-primary" : "btn-ghost"} btn-xs`;
  if ($("btnLangEN")) $("btnLangEN").className = `btn ${state.lang === "en" ? "btn-primary" : "btn-ghost"} btn-xs`;
  const setTxt = (sel, val) => { const el = document.querySelector(sel); if (el) el.textContent = val; };
  setTxt("#btnSidebarDevices span", state.lang === "en" ? "Devices" : "Donanım");
  setTxt("#btnSidebarSystem span", state.lang === "en" ? "System" : "Sistem");
  setTxt("#btnSidebarMonster span", t.monNav);
  setTxt("#btnSidebarUsage span", state.lang === "en" ? "Apps" : "Uygulama");
  setTxt("#btnSidebarSeries span", t.seriesNav);
  setTxt(".section-kicker", t.devicesKicker);
  if ($("btnRefresh")) $("btnRefresh").textContent = t.refresh;
  setTxt("#systemWorkspace .device-title", t.sysHero);
  setTxt("#usageWorkspace .device-title", state.lang === "en" ? "Open Apps & Screen Time" : "Açık Uygulamalar & Kullanım Süresi");
  setTxt("#seriesWorkspace .device-title", t.seriesHero);
  setTxt("#settingsWorkspace .device-title", state.lang === "en" ? "Settings — Meleven driver (M11)" : "Ayarlar — Meleven driver (M11)");
  setTxt("#phoneWorkspace .device-title", state.lang === "en" ? "Phone Control Center" : "Telefon Kontrol Merkezi");
  const monMap = [
    ["monTabPerf", t.monPerfTitle], ["monTabGeneral", t.monGenTitle], ["monTabLight", t.monLightTitle],
    ["monTabBattery", t.monBatTitle], ["monTabDisplay", t.monDispTitle], ["monTabInfo", t.monInfoTitle],
  ];
  monMap.forEach(([tab, title]) => setTxt(`.mon-hub-card[data-mon-tab="${tab}"] .mon-hub-title`, title));
  updateBrandSubtitle();
}

function updateBrandSubtitle() {
  const el = $("brandSubtitle");
  if (!el) return;
  const en = state.lang === "en";
  if (state.activeView === "system") {
    el.textContent = en
      ? "System Center · Weather, Timer & Stopwatch, Brightness & Quick Tools"
      : "Sistem Merkezi · Hava Durumu, Zamanlayıcı, Kronometre, Parlaklık & Hızlı Araçlar";
  } else if (state.activeView === "monster") {
    el.textContent = en
      ? "Monster Abra A5 V20.4 · Fan Modes, RTX 4050 GPU, Battery & Laptop RGB"
      : "Monster Abra A5 V20.4 · Fan Modları, RTX 4050, Pil & Dahili Klavye Işığı";
  } else if (state.activeView === "usage") {
    el.textContent = en
      ? "App Manager · Close Running Windows & Daily Screen Time"
      : "Uygulama Yönetimi · Açık Pencereleri Kapat & Günlük Kullanım Süreleri";
  } else if (state.activeView === "deals") {
    el.textContent = en
      ? "Game Deals · Live Steam & Epic Games Discounts (★ Favorites & 🔥 80%+ Alerts)"
      : "Oyun İndirimleri · Canlı Steam & Epic Games Fırsatları (★ Favoriler & 🔥 %80+ Bildirimli)";
  } else if (state.activeView === "study") {
    el.textContent = en
      ? "PDF Summary & Study Guide · Key Concepts & Step-by-Step Approach"
      : "PDF Özet & Ders Rehberi · Kısa Özet, Kavramlar & Sorularda İlerleme Stratejisi";
  } else if (state.activeView === "series") {
    el.textContent = en
      ? "Social Media Hub · Fresh TV Fragmans & Followed YouTube Channels"
      : "Sosyal Medya Merkezi · Güncel Dizi Fragmanları & Takip Edilen YouTube Kanalları";
  } else if (state.activeView === "mail") {
    el.textContent = en
      ? "Private Mail Inbox · Read Emails & Instant Unread Alerts"
      : "Maillerim Özel Kutusu · Gelen Kutusu, Okuyucu & Yeni Mail Bildirimleri";
  } else if (state.activeView === "phone") {
    el.textContent = en
      ? "Phone Remote Studio · Choose Mobile Modules, QR Pairing & Biometric Unlock"
      : "Telefon Kontrol Merkezi · Mobil Modül Seçimi, QR Eşleştirme & Biyometrik Kilit";
  } else if (state.activeView === "settings") {
    el.textContent = en
      ? "App Settings · Language, Accent Theme, Password Security & Desktop Shortcut"
      : "Uygulama Ayarları · Dil, Tema Rengi, Şifre Güvenliği, Başlangıç & Kısayollar";
  } else {
    const dev = getSelectedDevice();
    if (dev?.category === "Mouse") {
      el.textContent = en ? `Mouse Control · ${dev.name} — Sensitivity, Hz Meter & Rapid-Fire` : `Fare Kontrolü · ${dev.name} — Hassasiyet, Hz Ölçer & Seri Tıklama Makrosu`;
    } else if (dev?.category === "Keyboard") {
      const isBlic = dev.modelTag === "BLIC_T60";
      el.textContent = isBlic
        ? (en ? "Blic T60 %60 Keyboard · Real Hardware RGB, Effects & Macros" : "Blic T60 %60 Klavye · Gerçek Donanım RGB, Müzik Ritim & Makro Stüdyosu")
        : (en ? `Keyboard Control · ${dev.name} — Backlight, Gaming Lock & Tester` : `Klavye Kontrolü · ${dev.name} — Işık, Oyun Kilidi & Tuş Testi`);
    } else if (dev?.category === "Audio") {
      el.textContent = en ? `Audio & Headset · ${dev.name} — Independent L/R Balance & Mic` : `Ses & Kulaklık · ${dev.name} — Bağımsız Sol/Sağ Balans & Mikrofon`;
    } else if (dev?.category === "Camera") {
      el.textContent = en ? `Camera Studio · ${dev.name} — Live Preview, Filters & Snapshot` : `Kamera Stüdyosu · ${dev.name} — Canlı Önizleme, Filtreler & Fotoğraf`;
    } else if (dev?.category === "Touchpad") {
      el.textContent = en ? "Touchpad Settings · Precision Gestures, Speed & Palm Rejection" : "Dokunmatik Yüzey · Hareketler, İmleç Hızı & Avuç İçi Koruması";
    } else {
      el.textContent = en ? "Connected Hardware · Mouse, Keyboard, Audio & Camera Driver Hub" : "Bağlı Donanımlar · Fare, Klavye, Kulaklık & Kamera Sürücü Merkezi";
    }
  }
}

async function openInOpera(url) {
  if (!url) return;
  const res = await apiPost("/api/system/open-url", { url });
  setStatus(res.ok ? `${res.browser || "Opera"} içinde açıldı.` : (res.message || "Bağlantı açılamadı."));
}

const QUICK_TOOL_META = {
  wifi:        { title: "Wi-Fi",            settingsDesc: "Windows Wi-Fi ayarları penceresini açar",             directDesc: "Mevcut Wi-Fi bağlantısını şimdi kes / ağ listesini aç" },
  bluetooth:   { title: "Bluetooth",        settingsDesc: "Windows Bluetooth cihaz ayarlarını açar",             directDesc: "Bluetooth radyosunu şimdi doğrudan aç / kapat" },
  airplane:    { title: "Uçak Modu",        settingsDesc: "Windows Uçak Modu ayarlarını açar",                   directDesc: "Windows Hızlı Ayarlar panelini (Win+A) hemen aç" },
  nightlight:  { title: "Gece Işığı",       settingsDesc: "Gece Işığı renk ve zamanlama ayarlarını açar",        directDesc: "Ekran parlaklığını Gece Moduna (%25 ↔ %75) al" },
  focus:       { title: "Rahatsız Etme",    settingsDesc: "Odaklanma ve Rahatsız Etme ayarlarını açar",          directDesc: "Bildirim ve Odak panelini (Win+N) hemen aç" },
  display:     { title: "Ekran Yansıt",     settingsDesc: "Ekran çözünürlüğü ve monitör ayarlarını açar",        directDesc: "Yansıtma / ikinci ekran menüsünü hemen aç" },
  volumeMixer: { title: "Ses Karıştırıcı",  settingsDesc: "Uygulama bazlı Windows Ses Karıştırıcısını açar",     directDesc: "Sistem ana sesini şimdi hemen sustur / aç" },
  snip:        { title: "Ekran Alıntısı",   settingsDesc: "Ekran görüntüsü ve klavye ayarlarını açar",           directDesc: "Hemen şimdi ekran alıntısı çekmeye başla" },
  taskmgr:     { title: "Görev Yöneticisi", settingsDesc: "Başlangıç uygulamaları ayarlarını açar",              directDesc: "Görev Yöneticisini doğrudan aç" },
  power:       { title: "Güç & Uyku",       settingsDesc: "Güç, pil ve uyku süresi ayarlarını açar",             directDesc: "Bilgisayar ekranını şimdi hemen kilitle" },
  storage:     { title: "Depolama",         settingsDesc: "Windows Depolama ayarlarını açar",                    directDesc: "Disk Temizleyiciyi (cleanmgr) doğrudan başlat" },
  updates:     { title: "Güncellemeler",    settingsDesc: "Windows Update ayarları sayfasını açar",              directDesc: "Windows güncellemelerini şimdi hemen denetle" },
};

let webAudioCtx = null;
let activeOsc = null;

const ICONS = {
  Mouse: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="6" y="3" width="12" height="18" rx="6"/><line x1="12" y1="7" x2="12" y2="11"/></svg>`,
  Touchpad: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2.5"/><line x1="3" y1="15" x2="21" y2="15"/><line x1="12" y1="15" x2="12" y2="20"/></svg>`,
  Keyboard: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M6 13h.01M18 13h.01M9 15h6"/></svg>`,
  Audio: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 13a8 8 0 0 1 16 0"/><rect x="3" y="13" width="4" height="7" rx="2"/><rect x="17" y="13" width="4" height="7" rx="2"/></svg>`,
  Camera: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>`,
  Gamepad: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="7" width="20" height="11" rx="5"/><path d="M6 12h4M8 10v4M15 11h.01M17 13h.01"/></svg>`,
  OtherUsb: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v16M9 5l3-3 3 3M7 11l5 3 5-3"/><circle cx="12" cy="20" r="2"/></svg>`,
};

const TRIGGER_LABELS = { XButton1: "Yan Tuş 1 (Geri)", XButton2: "Yan Tuş 2 (İleri)", MiddleButton: "Orta Tuş" };
const PALM_LABELS = ["0 — En Hassas", "1 — Yüksek Hassasiyet", "2 — Orta Koruma", "3 — Maks. Koruma"];
const DELAY_LABELS = ["0 — En Hızlı (~250 ms)", "1 — Hızlı (~500 ms)", "2 — Orta (~750 ms)", "3 — Uzun (~1000 ms)"];
const PAYLOAD_HINTS = {
  KeyboardShortcut: "Örn: Esc, Ctrl+C, Ctrl+V, Alt+Tab, Win+D, Space",
  TypeText: "Yazılacak metin (Türkçe karakter destekli)",
  MediaControl: "PlayPause, Next, Prev, VolUp, VolDown, Mute",
  LaunchApplication: "Örn: notepad.exe, calc.exe, https://google.com",
  RapidFireLeftClick: "Seri sol tıklama tekrar sayısı ve gecikme (ms)",
};
const PAYLOAD_DEFAULTS = { KeyboardShortcut: "Ctrl+C", TypeText: "Merhaba M11.driver!", MediaControl: "PlayPause", LaunchApplication: "calc.exe", RapidFireLeftClick: "" };

const T60_ROWS = [
  [["ESC"], ["1"], ["2"], ["3"], ["4"], ["5"], ["6"], ["7"], ["8"], ["9"], ["0"], ["*"], ["-"], ["BKSP", "w18"]],
  [["TAB", "w15"], ["Q"], ["W"], ["E"], ["R"], ["T"], ["Y"], ["U"], ["I"], ["O"], ["P"], ["Ğ"], ["Ü"], [",", "w15"]],
  [["CAPS", "w18"], ["A"], ["S"], ["D"], ["F"], ["G"], ["H"], ["J"], ["K"], ["L"], ["Ş"], ["İ"], ["ENTER", "w22"]],
  [["SHIFT", "w22"], ["Z"], ["X"], ["C"], ["V"], ["B"], ["N"], ["M"], ["Ö"], ["Ç"], ["."], ["SHIFT", "w22"]],
  [["CTRL", "w15"], ["WIN"], ["ALT"], ["SPACE", "space"], ["ALTGR"], ["FN"], ["MENU"], ["CTRL", "w15"]],
];

const KEYBOARD_LAYOUT = [
  [["Escape", "ESC"], ["Digit1", "1"], ["Digit2", "2"], ["Digit3", "3"], ["Digit4", "4"], ["Digit5", "5"], ["Digit6", "6"], ["Digit7", "7"], ["Digit8", "8"], ["Digit9", "9"], ["Digit0", "0"], ["Minus", "-"], ["Equal", "="], ["Backspace", "BKSP", "wide"]],
  [["Tab", "TAB", "wide"], ["KeyQ", "Q"], ["KeyW", "W"], ["KeyE", "E"], ["KeyR", "R"], ["KeyT", "T"], ["KeyY", "Y"], ["KeyU", "U"], ["KeyI", "I"], ["KeyO", "O"], ["KeyP", "P"], ["BracketLeft", "Ğ"], ["BracketRight", "Ü"], ["Backslash", "\\"]],
  [["CapsLock", "CAPS", "wide"], ["KeyA", "A"], ["KeyS", "S"], ["KeyD", "D"], ["KeyF", "F"], ["KeyG", "G"], ["KeyH", "H"], ["KeyJ", "J"], ["KeyK", "K"], ["KeyL", "L"], ["Semicolon", "Ş"], ["Quote", "İ"], ["Enter", "ENTER", "wider"]],
  [["ShiftLeft", "SHIFT", "wider"], ["KeyZ", "Z"], ["KeyX", "X"], ["KeyC", "C"], ["KeyV", "V"], ["KeyB", "B"], ["KeyN", "N"], ["KeyM", "M"], ["Comma", "Ö"], ["Period", "Ç"], ["Slash", "."], ["ShiftRight", "SHIFT", "wider"]],
  [["ControlLeft", "CTRL", "wide"], ["MetaLeft", "WIN"], ["AltLeft", "ALT"], ["Space", "SPACE", "space"], ["AltRight", "ALTGR"], ["ControlRight", "CTRL", "wide"]],
];

const $ = (id) => document.getElementById(id);
const apiGet = async (url) => (await fetch(url)).json();
const apiPost = async (url, body = {}) =>
  (await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();

function setStatus(msg) { $("statusText").textContent = msg; }
function escapeHtml(str) {
  return String(str ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function getSelectedDevice() { return state.devices.find((d) => d.instanceId === state.selectedInstanceId) || null; }

function batTier(pct) { return pct <= 20 ? "low" : pct <= 45 ? "mid" : "ok"; }

function paintSlider(el) {
  if (!el) return;
  const min = Number(el.min || 0), max = Number(el.max || 100), val = Number(el.value || 0);
  const pct = max > min ? ((val - min) / (max - min)) * 100 : 0;
  const acc = state.accentColor || "#00e664";
  el.style.background = `linear-gradient(90deg, ${acc} 0%, ${acc} ${pct}%, #1b2721 ${pct}%, #1b2721 100%)`;
}
function paintAllSliders() { document.querySelectorAll(".accent-slider").forEach(paintSlider); }

// --- BLIC T60 REAL HARDWARE RGB STUDIO (HYRAX HCK61 DIRECT USB HID) ---
let blicRgbSyncTimer = null;

function pushBlicRgbToHardware(immediate = false, extraPatch = {}) {
  const payload = {
    mode: $("selRgbMode").value,
    color: state.rgbSelectedColor,
    brightness: Number($("sliderRgbBright").value),
    speed: Number($("sliderRgbSpeed")?.value || 5),
    direction: state.blicRgbDir || "right",
    perKeyColors: state.rgbPerKeyColors,
    active: $("selRgbMode").value !== "hardware",
    ...extraPatch,
  };
  const sendNow = async () => {
    try {
      const res = await apiPost("/api/keyboard/blic-rgb", payload);
      if (res.version) state.blicRgbVersion = res.version;
      renderBlicRgbStatus(res);
    } catch {}
  };
  if (blicRgbSyncTimer) clearTimeout(blicRgbSyncTimer);
  if (immediate) sendNow();
  else blicRgbSyncTimer = setTimeout(sendNow, 55);
}

function renderBlicRgbStatus(st) {
  if (!st) return;
  state.blicConnected = !!st.connected;
  if ($("monBlicCard")) $("monBlicCard").classList.toggle("hidden", !state.blicConnected);
  const pill = $("blicHwStatusPill");
  if (!pill) return;
  if (!st.connected) {
    pill.textContent = "Klavye RGB Bekleniyor";
    pill.className = "badge-cat";
  } else if (st.active && st.mode !== "hardware") {
    pill.textContent = "Gerçek Donanım RGB Aktif";
    pill.className = "badge-ready";
  } else {
    pill.textContent = "Klavye Dahili Modu (Fn)";
    pill.className = "badge-cat";
  }
}

async function loadBlicRgbState(onlyIfChanged = false) {
  try {
    const st = await apiGet("/api/keyboard/blic-rgb");
    if (onlyIfChanged && st.version && st.version === state.blicRgbVersion) return;
    if (st.version) state.blicRgbVersion = st.version;
    if (st.color) {
      state.rgbSelectedColor = st.color;
      $("inpRgbColor").value = st.color;
      $("labelRgbHex").textContent = st.color.toUpperCase();
      document.querySelectorAll(".color-swatch").forEach((s) => s.classList.toggle("active", s.dataset.color.toLowerCase() === st.color.toLowerCase()));
    }
    if (st.mode && $("selRgbMode")) $("selRgbMode").value = st.mode;
    if (st.brightness && $("sliderRgbBright")) { $("sliderRgbBright").value = st.brightness; paintSlider($("sliderRgbBright")); }
    if (st.speed && $("sliderRgbSpeed")) { $("sliderRgbSpeed").value = st.speed; $("labelRgbSpeed").textContent = `${st.speed} / 10`; paintSlider($("sliderRgbSpeed")); }
    if (st.direction) {
      state.blicRgbDir = st.direction;
      if ($("btnRgbDirLeft")) $("btnRgbDirLeft").className = `btn ${st.direction === "left" ? "btn-primary" : "btn-ghost"} btn-xs`;
      if ($("btnRgbDirRight")) $("btnRgbDirRight").className = `btn ${st.direction !== "left" ? "btn-primary" : "btn-ghost"} btn-xs`;
    }
    if (st.perKeyColors) state.rgbPerKeyColors = st.perKeyColors;
    applyT60RgbPreview();
    renderBlicRgbStatus(st);
  } catch {}
}

function buildT60RgbDeck() {
  let idx = 0;
  $("t60RgbDeck").innerHTML = T60_ROWS.map((row) =>
    `<div class="t60-row">${row.map(([label, cls]) => `<div class="t60-key ${cls || ""}" data-kidx="${idx}" style="--kidx:${idx++}">${label}</div>`).join("")}</div>`
  ).join("");

  $("t60RgbDeck").querySelectorAll(".t60-key").forEach((kEl) => {
    kEl.addEventListener("click", () => {
      const kidx = kEl.dataset.kidx;
      $("selRgbMode").value = "custom";
      state.rgbPerKeyColors[kidx] = state.rgbSelectedColor;
      applyT60RgbPreview();
      pushBlicRgbToHardware(true);
      setStatus(`Fiziksel tuş boyandı: ${kEl.textContent} (${state.rgbSelectedColor.toUpperCase()})`);
    });
  });
  applyT60RgbPreview();
}

function setRgbColor(hex, switchToStatic = true, immediateHw = true) {
  state.rgbSelectedColor = hex;
  $("inpRgbColor").value = hex;
  $("labelRgbHex").textContent = hex.toUpperCase();
  document.querySelectorAll(".color-swatch").forEach((s) => s.classList.toggle("active", s.dataset.color.toLowerCase() === hex.toLowerCase()));
  if (switchToStatic && !["breathe", "custom"].includes($("selRgbMode").value)) {
    $("selRgbMode").value = "static";
  }
  applyT60RgbPreview();
  pushBlicRgbToHardware(immediateHw);
}

function applyT60RgbPreview() {
  const deck = $("t60RgbDeck");
  const mode = $("selRgbMode").value;
  const hex = state.rgbSelectedColor || "#00e664";
  const bright = Number($("sliderRgbBright").value) / 100;
  $("labelRgbHex").textContent = hex.toUpperCase();
  $("labelRgbBright").textContent = `${Math.round(bright * 100)}%`;
  if ($("labelRgbSpeed") && $("sliderRgbSpeed")) $("labelRgbSpeed").textContent = `${$("sliderRgbSpeed").value} / 10`;

  const cssMode = mode === "emerald_wave" ? "breathe" : mode === "hardware" ? "static" : mode;
  deck.className = `t60-rgb-deck mode-${cssMode}`;
  deck.querySelectorAll(".t60-key").forEach((k) => {
    const kidx = k.dataset.kidx;
    if (mode === "rainbow" || mode === "off") {
      k.style.borderColor = "";
      k.style.boxShadow = "";
      k.style.color = "";
      k.style.opacity = mode === "off" ? "0.45" : String(bright);
    } else if (mode === "emerald_wave") {
      k.style.borderColor = "#00e664";
      k.style.color = "#f4f7f5";
      k.style.boxShadow = `0 0 ${Math.round(13 * bright)}px #00e66466, inset 0 -2px 0 #00ffd5aa`;
      k.style.opacity = String(bright);
    } else if (mode === "strobe") {
      const c = (Number(kidx) % 14) < 7 ? "#ff2e55" : "#007bff";
      k.style.borderColor = c;
      k.style.color = "#f4f7f5";
      k.style.boxShadow = `0 0 ${Math.round(13 * bright)}px ${c}77`;
      k.style.opacity = String(bright);
    } else if (mode === "custom") {
      const c = state.rgbPerKeyColors[kidx] || hex;
      k.style.borderColor = c;
      k.style.color = "#f4f7f5";
      k.style.boxShadow = `0 0 ${Math.round(12 * bright)}px ${c}66, inset 0 -2px 0 ${c}aa`;
      k.style.opacity = String(bright);
    } else {
      k.style.borderColor = hex;
      k.style.color = "#f4f7f5";
      k.style.boxShadow = `0 0 ${Math.round(13 * bright)}px ${hex}66, inset 0 -2px 0 ${hex}aa`;
      k.style.opacity = String(bright);
    }
  });
}

// --- RICH HARDWARE INSPECTOR ---
function renderRichHardwareInspector(containerId, d, extraMeta = []) {
  const el = $(containerId);
  if (!el || !d) return;
  const techRows = [
    ["Instance ID", d.instanceId],
    ["Hardware ID", d.hardwareId || "-"],
    ["Fiziksel Aygıt Nesnesi (PDO)", d.pdoName || "-"],
  ];
  if (d.interfaces && d.interfaces.length > 1) techRows.push([`Birleştirilen Arayüzler (${d.interfaces.length})`, d.interfaces.join("  |  ")]);
  extraMeta.forEach(([k, v]) => techRows.push([k, v]));

  el.innerHTML = `
    <div class="hw-stack">
      <div class="hw-summary-grid">
        <div class="hw-stat"><div class="hw-stat-k">DURUM</div><div class="hw-stat-v ok">${escapeHtml(d.statusLabel || "Aktif")}</div></div>
        <div class="hw-stat"><div class="hw-stat-k">BAĞLANTI</div><div class="hw-stat-v">${escapeHtml(d.connectionType)}</div></div>
        <div class="hw-stat"><div class="hw-stat-k">SÜRÜCÜ SÜRÜMÜ</div><div class="hw-stat-v">${escapeHtml(d.driverVersion || "Yerleşik")}</div></div>
        <div class="hw-stat"><div class="hw-stat-k">SÜRÜCÜ TARİHİ</div><div class="hw-stat-v">${escapeHtml(d.driverDate || "-")}</div></div>
      </div>
      <div class="card">
        <div class="card-kicker">DONANIM VE SÜRÜCÜ KİMLİĞİ</div>
        <div class="info-table">
          <div class="info-key">Aygıt Adı:</div><div class="info-val"><strong>${escapeHtml(d.name)}</strong></div>
          <div class="info-key">Firmware Ürün Adı:</div><div class="info-val">${escapeHtml(d.firmwareName || d.description)}</div>
          <div class="info-key">Üretici:</div><div class="info-val">${escapeHtml(d.manufacturer)}</div>
          <div class="info-key">VID / PID:</div><div class="info-val text-green">${escapeHtml(d.vidPidDisplay)}</div>
          <div class="info-key">Port / Konum:</div><div class="info-val">${escapeHtml(d.locationInfo || "-")}</div>
          <div class="info-key">Sürücü Sağlayıcısı:</div><div class="info-val">${escapeHtml(d.driverProvider || "-")}</div>
          <div class="info-key">Çekirdek Hizmeti:</div><div class="info-val mono">${escapeHtml(d.serviceName || "-")}</div>
          <div class="info-key">INF Dosyası:</div><div class="info-val mono">${escapeHtml(d.driverInf || "-")}</div>
        </div>
      </div>
      <div class="card">
        <div class="card-kicker">TEKNİK KAYIT YOLLARI</div>
        ${techRows.map(([label, val]) => `
          <div class="hw-tech-row">
            <div class="hw-tech-text"><div class="hw-tech-label">${escapeHtml(label)}</div><div class="hw-tech-val">${escapeHtml(val)}</div></div>
            <button class="btn btn-ghost btn-xs hw-copy-btn" data-copy="${escapeHtml(val)}">Kopyala</button>
          </div>`).join("")}
      </div>
    </div>`;

  el.querySelectorAll(".hw-copy-btn").forEach((btn) => btn.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(btn.dataset.copy || ""); const o = btn.textContent; btn.textContent = "Kopyalandı"; setTimeout(() => (btn.textContent = o), 1000); } catch {}
  }));
}

// --- VIEW NAVIGATION & SYSTEM / USAGE / SERIES / SETTINGS / PHONE WORKSPACES ---
const ALL_WORKSPACES = [
  "systemWorkspace", "monsterWorkspace", "usageWorkspace", "seriesWorkspace", "studyWorkspace", "dealsWorkspace", "notesWorkspace", "toolsWorkspace", "creatorWorkspace", "sportsWorkspace", "mobileCtrlWorkspace", "settingsWorkspace", "phoneWorkspace", "mailWorkspace",
  "mouseWorkspace", "touchpadWorkspace", "keyboardWorkspace",
  "audioWorkspace", "cameraWorkspace", "otherWorkspace", "customDriverWorkspace",
];

function syncDevicesDockVisibility() {
  const grid = $("workspaceGrid");
  if (grid) grid.classList.toggle("no-devices-dock", state.activeView !== "device");
}

function clearSidebarNavSelection() {
  if ($("btnSidebarDevices")) $("btnSidebarDevices").classList.remove("selected");
  $("btnSidebarSystem").classList.remove("selected");
  $("btnSidebarMonster").classList.remove("selected");
  $("btnSidebarUsage").classList.remove("selected");
  $("btnSidebarSeries").classList.remove("selected");
  if ($("btnSidebarStudy")) $("btnSidebarStudy").classList.remove("selected");
  if ($("btnSidebarDeals")) $("btnSidebarDeals").classList.remove("selected");
  if ($("btnSidebarNotes")) $("btnSidebarNotes").classList.remove("selected");
  if ($("btnSidebarTools")) $("btnSidebarTools").classList.remove("selected");
  if ($("btnSidebarCreator")) $("btnSidebarCreator").classList.remove("selected");
  if ($("btnSidebarSports")) $("btnSidebarSports").classList.remove("selected");
  if ($("btnSidebarMobileCtrl")) $("btnSidebarMobileCtrl").classList.remove("selected");
  $("btnOpenSystemTray").classList.remove("active");
  if ($("btnOpenSettings")) $("btnOpenSettings").classList.remove("active");
  if ($("btnOpenPhoneModal")) $("btnOpenPhoneModal").classList.remove("active");
  if ($("btnOpenMail")) $("btnOpenMail").classList.remove("active");
  document.querySelectorAll(".device-card").forEach((c) => c.classList.remove("selected"));
}

function openMailWorkspace() {
  stopCameraStream();
  state.activeView = "mail";
  clearSidebarNavSelection();
  if ($("btnOpenMail")) $("btnOpenMail").classList.add("active");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("mailWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadMailSnapshot();
}

function openNotesWorkspace() {
  stopCameraStream();
  state.activeView = "notes";
  clearSidebarNavSelection();
  if ($("btnSidebarNotes")) $("btnSidebarNotes").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("notesWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadPcNotesFromServer();
}

function openToolsWorkspace() {
  stopCameraStream();
  state.activeView = "tools";
  clearSidebarNavSelection();
  if ($("btnSidebarTools")) $("btnSidebarTools").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("toolsWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadMediaStatus();
  loadGoodbyeDpiStatus();
  loadPcPlanner();
  loadSubscriptionsUI();
  loadPcTransitCards();
}

function openCreatorWorkspace() {
  stopCameraStream();
  state.activeView = "creator";
  clearSidebarNavSelection();
  if ($("btnSidebarCreator")) $("btnSidebarCreator").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("creatorWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadCreatorStudio();
}

function openSportsWorkspace() {
  stopCameraStream();
  state.activeView = "sports";
  clearSidebarNavSelection();
  if ($("btnSidebarSports")) $("btnSidebarSports").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("sportsWorkspace")?.classList.remove("hidden");
  updateBrandSubtitle();
  loadPcSports(false);
}

function openMobileCtrlWorkspace() {
  stopCameraStream();
  state.activeView = "mobilectrl";
  clearSidebarNavSelection();
  if ($("btnSidebarMobileCtrl")) $("btnSidebarMobileCtrl").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("mobileCtrlWorkspace")?.classList.remove("hidden");
  updateBrandSubtitle();
  loadMobileControlState();
}

function openDevicesWorkspace() {
  stopCameraStream();
  state.activeView = "device";
  clearSidebarNavSelection();
  if ($("btnSidebarDevices")) $("btnSidebarDevices").classList.add("selected");
  syncDevicesDockVisibility();
  renderDeviceList(state.selectedInstanceId);
  updateBrandSubtitle();
}

function openSettingsWorkspace() {
  stopCameraStream();
  state.activeView = "settings";
  clearSidebarNavSelection();
  if ($("btnOpenSettings")) $("btnOpenSettings").classList.add("active");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("settingsWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadAppSettings();
}

function openPhoneWorkspace() {
  stopCameraStream();
  state.activeView = "phone";
  clearSidebarNavSelection();
  if ($("btnOpenPhoneModal")) $("btnOpenPhoneModal").classList.add("active");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("phoneWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadPhoneWorkspaceData();
  loadRemoteAccessStatus();
}

function openMonsterWorkspace() {
  stopCameraStream();
  state.activeView = "monster";
  clearSidebarNavSelection();
  $("btnSidebarMonster").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("monsterWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadMonsterSnapshot(true);
}

function switchMonsterTab(tabId) {
  document.querySelectorAll(".mon-hub-card").forEach((c) => c.classList.toggle("active", c.dataset.monTab === tabId));
  document.querySelectorAll(".mon-tab-pane").forEach((p) => p.classList.toggle("active", p.id === tabId));
  paintAllSliders();
  updateBrandSubtitle();
}

async function loadMonsterSnapshot(full = false) {
  try {
    const m = await apiGet(`/api/monster/status?full=${full ? "1" : "0"}`);
    const hw = m.hardware || {}, gpu = m.gpu || {}, cc = m.controlCenter || {}, mem = m.memory || {};
    const fan = m.fan || {}, disp = m.display || {}, bat = m.battery || {}, bext = m.batteryExt || {};

    $("monModelName").textContent = hw.fullName || "MONSTER ABRA A5 V20.4";
    $("monBiosVer").textContent = hw.biosVersion || "--";
    $("monOsName").textContent = hw.osDisplay || "Windows 11";
    $("monHeroGpuTemp").textContent = gpu.available ? `${gpu.tempC}°C` : "--";
    $("monCcBadge").textContent = m.isAdmin ? "Yönetici · Donanım EC Aktif" : (cc.installed ? "Control Center Kurulu" : "Abra A5 V20.4");

    // Performance & Fan KPIs
    $("monGpuTemp").textContent = gpu.available ? gpu.tempC : "--";
    $("monGpuClock").textContent = gpu.available ? `${gpu.clockMhz} MHz · ${gpu.name.replace("NVIDIA GeForce ", "")}` : "GPU Uyku Modunda";
    $("monGpuUtil").textContent = gpu.available ? gpu.utilPct : "0";
    $("monGpuVram").textContent = gpu.available ? `${gpu.memUsedMb} / ${gpu.memTotalMb} MB VRAM` : "--";
    $("monCpuPct").textContent = m.cpu ?? 0;
    $("monRamInfo").textContent = `${mem.usedGb ?? 0} / ${mem.totalGb ?? 0} GB RAM · ${hw.cpuCores || 0} İzlek`;
    $("monOpMode").textContent = cc.operatingModeLabel || "Oyun Modu";

    const fanLabels = { quiet: "Sessiz", auto: "Otomatik", gaming: "Oyun Fanı", turbo: "Turbo Fan ⚡" };
    const rpmTxt = fan.cpuFanRpm ? ` · CPU ${fan.cpuFanRpm} RPM` : "";
    $("monFanState").textContent = `Fan: ${fanLabels[fan.mode] || "Otomatik"}${rpmTxt}`;
    $("btnMonElevateAdmin").classList.toggle("hidden", !!m.isAdmin);
    if ($("btnMonLapElevate")) $("btnMonLapElevate").classList.toggle("hidden", !!m.isAdmin);
    if (m.laptopKbd) {
      state.lapRgbColor = m.laptopKbd.color || "#00e664";
      if ($("inpLapRgbColor") && document.activeElement !== $("inpLapRgbColor")) $("inpLapRgbColor").value = state.lapRgbColor;
      if ($("labelLapRgbHex")) $("labelLapRgbHex").textContent = state.lapRgbColor.toUpperCase();
      if ($("selLapRgbMode") && document.activeElement !== $("selLapRgbMode")) $("selLapRgbMode").value = m.laptopKbd.mode || "static";
      if ($("sliderLapBright") && document.activeElement !== $("sliderLapBright")) {
        $("sliderLapBright").value = m.laptopKbd.brightness ?? 4;
        $("labelLapBright").textContent = `${m.laptopKbd.brightness ?? 4} / 4`;
        paintSlider($("sliderLapBright"));
      }
    }
    $("monEcStatusDesc").textContent = m.isAdmin
      ? "Donanım EC fan kontrolü aktif — Turbo Fan (%100) doğrudan donanımı sürer."
      : "Windows aktif/edilgen fan ilkesi ve işlemci limitini anında uygular. (%100 donanım Turbo Fan için sağdaki EC Fan Yetkisi butonunu kullanabilirsin.)";
    document.querySelectorAll(".mon-fan-btn").forEach((b) => b.classList.toggle("active", b.dataset.fan === fan.mode));
    if (document.activeElement !== $("sliderMonCpuMax") && fan.cpuMaxPct) {
      $("sliderMonCpuMax").value = fan.cpuMaxPct;
      $("labelMonCpuMax").textContent = `${fan.cpuMaxPct}%`;
      paintSlider($("sliderMonCpuMax"));
    }

    // General Settings sync
    $("monDgpuStatusText").textContent = gpu.available
      ? `${gpu.name} · ${gpu.tempC}°C · %${gpu.utilPct} kullanım · ${gpu.memUsedMb} MB VRAM`
      : "dGPU şu an güç tasarrufu (uyku) modunda.";
    $("monDgpuBadge").textContent = gpu.available && gpu.utilPct > 0 ? "Yükte Aktif" : "Hazır / Optimus";
    $("chkMonWinLock").checked = $("chkLockWin").checked;
    $("chkMonTouchpad").checked = $("chkTpLeaveOn").checked;

    // Battery Tab
    $("monBatPct").textContent = bat.percent ?? "--";
    $("monBatRem").textContent = bat.remainingText || "--";
    $("monBatFullWh").textContent = bext.fullWh ?? "--";
    $("monBatRemWh").textContent = bext.remainingWh ? `Kalan: ${bext.remainingWh} Wh` : "Kapasite okundu";
    $("monBatVolt").textContent = bext.voltageV ?? "--";
    $("monBatRate").textContent = bext.rateW ?? "0";
    document.querySelectorAll(".mon-bat-btn").forEach((b) => b.classList.toggle("active", b.dataset.bmode === (bext.mode || "balanced")));

    // Display Tab (REAL 60Hz/144Hz + Color Gamma Profiles + Brightness)
    $("monDispResLabel").textContent = `${disp.width || 1920} × ${disp.height || 1080} · Şu an: ${disp.refreshHz || 144} Hz`;
    const hzBox = $("monHzButtons");
    const supported = disp.supportedHz || [60, 144];
    hzBox.innerHTML = supported.map((hz) => `
      <button class="btn ${hz === disp.refreshHz ? "btn-primary" : "btn-ghost"} btn-xs mon-hz-btn" data-hz="${hz}">${hz} Hz</button>
    `).join("");
    hzBox.querySelectorAll(".mon-hz-btn").forEach((b) => b.addEventListener("click", async () => {
      const res = await apiPost("/api/monster/display/hz", { hz: Number(b.dataset.hz) });
      setStatus(res.message || "Yenileme hızı güncellendi.");
      loadMonsterSnapshot(false);
    }));
    document.querySelectorAll(".mon-color-btn").forEach((b) => b.classList.toggle("active", b.dataset.cprof === (disp.colorProfile || "standard")));
    if (disp.brightness !== null && disp.brightness !== undefined && document.activeElement !== $("sliderMonBright")) {
      $("sliderMonBright").value = disp.brightness;
      $("labelMonBright").textContent = `${disp.brightness}%`;
      paintSlider($("sliderMonBright"));
    }

    // Device Info Tab
    $("monInfoModel").innerHTML = `<strong>${escapeHtml(hw.fullName || "--")}</strong>`;
    $("monInfoCpu").textContent = `${hw.cpuName || "--"} (${hw.cpuCores || 0} Mantıksal Çekirdek)`;
    $("monInfoGpu").textContent = gpu.name || "--";
    $("monInfoGpuDrv").textContent = gpu.driverVersion || "-";
    $("monInfoBios").textContent = `${hw.biosVersion || "-"} (${hw.biosDate || "-"})`;
    $("monInfoCcPath").textContent = cc.installPath || "Bulunamadı";

    if (m.disks && m.disks.length) {
      $("monDiskList").innerHTML = m.disks.map((dk) => {
        const tier = dk.usedPct >= 88 ? "low" : dk.usedPct >= 70 ? "mid" : "ok";
        return `
          <div class="bat-card">
            <div class="bat-head"><span class="bat-name">Yerel Disk (${escapeHtml(dk.drive)})</span><span class="bat-pct ${tier}">%${dk.usedPct} Dolu</span></div>
            <div class="bat-bar"><div class="bat-fill ${tier}" style="width:${dk.usedPct}%;"></div></div>
            <div class="bat-sub">${dk.usedGb} GB kullanılan · ${dk.freeGb} GB boş (Toplam ${dk.totalGb} GB)</div>
          </div>`;
      }).join("");
    }

    if (m.drivers && m.drivers.length) {
      $("monDriverList").innerHTML = m.drivers.map((d) => `
        <div class="mini-list-row">
          <div><strong>${escapeHtml(d.name)}</strong> <span class="badge-cat" style="margin-left:6px;">${escapeHtml(d.role)}</span></div>
          <span class="text-green" style="font-weight:700;font-size:11px;">${escapeHtml(d.status)}</span>
        </div>`).join("");
    }
  } catch {}
}

function openSystemWorkspace() {
  stopCameraStream();
  state.activeView = "system";
  clearSidebarNavSelection();
  $("btnSidebarSystem").classList.add("selected");
  $("btnOpenSystemTray").classList.add("active");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("systemWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  refreshSystemTray(true);
}

function openUsageWorkspace() {
  stopCameraStream();
  state.activeView = "usage";
  clearSidebarNavSelection();
  $("btnSidebarUsage").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("usageWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadLaunchableApps($("inpAppLaunchSearch")?.value || "");
  loadRunningApps();
  loadUsageSnapshot();
}

function openDealsWorkspace() {
  stopCameraStream();
  state.activeView = "deals";
  clearSidebarNavSelection();
  if ($("btnSidebarDeals")) $("btnSidebarDeals").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("dealsWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadDealsSnapshot();
}

function openStudyWorkspace() {
  stopCameraStream();
  state.activeView = "study";
  clearSidebarNavSelection();
  if ($("btnSidebarStudy")) $("btnSidebarStudy").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("studyWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadStudySnapshot();
}

function openSeriesWorkspace() {
  stopCameraStream();
  state.activeView = "series";
  clearSidebarNavSelection();
  $("btnSidebarSeries").classList.add("selected");
  syncDevicesDockVisibility();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  $("seriesWorkspace").classList.remove("hidden");
  updateBrandSubtitle();
  loadSeriesSnapshot();
  loadYtChannels();
}

// --- GOOGLE-STYLE INSTANT 0ms SEMANTIC + TYPO-TOLERANT APP SEARCH & LAUNCHER ---
function _normTr(s) {
  return String(s || "").toLowerCase()
    .replace(/ğ/g, "g").replace(/ü/g, "u").replace(/ş/g, "s")
    .replace(/ı/g, "i").replace(/İ/g, "i").replace(/ö/g, "o").replace(/ç/g, "c");
}

function _editDist(a, b) {
  if (Math.abs(a.length - b.length) > 3) return 4;
  const dp = Array.from({ length: a.length + 1 }, (_, i) => i);
  for (let j = 1; j <= b.length; j++) {
    let prev = dp[0]; dp[0] = j;
    for (let i = 1; i <= a.length; i++) {
      const tmp = dp[i];
      dp[i] = a[i - 1] === b[j - 1] ? prev : 1 + Math.min(prev, dp[i], dp[i - 1]);
      prev = tmp;
    }
  }
  return dp[a.length];
}

function _scoreSingleToken(nl, words, tags, tagWords, q) {
  if (!q) return 50;
  if (nl.startsWith(q)) return 1200 - nl.length;
  if (words.some((w) => w.startsWith(q))) return 900 - nl.length;
  const idx = nl.indexOf(q);
  if (idx >= 0) return 680 - idx * 3 - nl.length;
  if (tagWords.some((w) => w.startsWith(q))) return 560 - nl.length;
  if (tags.includes(q)) return 460 - nl.length;
  let qi = 0, gaps = 0;
  for (let i = 0; i < nl.length && qi < q.length; i++) {
    if (nl[i] === q[qi]) qi++;
    else if (qi > 0) gaps++;
  }
  if (qi === q.length) return Math.max(120, 340 - gaps * 4 - nl.length);
  if (q.length >= 3) {
    for (const w of [...words, ...tagWords]) {
      const d = _editDist(q, w.slice(0, Math.max(q.length, w.length)));
      if (d <= (q.length >= 5 ? 2 : 1)) return 300 - d * 50;
    }
  }
  return 0;
}

function _fuzzyScore(app, qRaw) {
  const q = _normTr(qRaw).trim();
  if (!q) return 50;
  const nl = _normTr(app.name || "");
  const tags = _normTr(app.tags || "");
  const words = nl.split(/[\s\-_.]+/).filter(Boolean);
  const tagWords = tags.split(/\s+/).filter(Boolean);
  const whole = _scoreSingleToken(nl, words, tags, tagWords, q);
  if (whole > 0) return whole;
  // Multi-word Google-style search (e.g. "riot games" -> matches "Riot Client", "VALORANT", "League of Legends"!)
  const qParts = q.split(/\s+/).filter(Boolean);
  if (qParts.length > 1) {
    let sum = 0, hits = 0;
    for (const part of qParts) {
      const s = _scoreSingleToken(nl, words, tags, tagWords, part);
      if (s > 0) { sum += s; hits++; }
    }
    if (hits > 0) return Math.round((sum / qParts.length) * (hits === qParts.length ? 1.15 : 0.72));
  }
  return 0;
}

function _highlightMatch(name, q) {
  if (!q) return escapeHtml(name);
  const nl = _normTr(name);
  const ql = _normTr(q);
  const idx = nl.indexOf(ql);
  if (idx >= 0) {
    return `${escapeHtml(name.slice(0, idx))}<mark>${escapeHtml(name.slice(idx, idx + ql.length))}</mark>${escapeHtml(name.slice(idx + ql.length))}`;
  }
  return escapeHtml(name);
}

function renderLaunchableAppsInstant(query = "") {
  const box = $("appLaunchResults");
  if (!box) return;
  const q = (query || "").trim();
  if (!q) {
    box.innerHTML = "";
    box.classList.add("hidden");
    return;
  }
  box.classList.remove("hidden");
  const list = state.allLaunchableApps || [];
  const ranked = list
    .map((a) => ({ a, score: _fuzzyScore(a, q) }))
    .filter((x) => x.score > 0)
    .sort((x, y) => y.score - x.score || x.a.name.localeCompare(y.a.name))
    .slice(0, 24)
    .map((x) => x.a);

  if (!ranked.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:12px;">"${escapeHtml(query)}" ile eşleşen uygulama bulunamadı.</div>`;
    return;
  }
  box.innerHTML = ranked.map((a, idx) => `
    <button type="button" class="app-launch-tile ${q && idx === 0 ? "top-hit" : ""}" data-target="${escapeHtml(a.target)}" data-name="${escapeHtml(a.name)}" title="${escapeHtml(a.name)} başlat">
      <span class="app-launch-name">${_highlightMatch(a.name, q)}</span>
      <span class="app-launch-go">${q && idx === 0 ? "Enter ▶" : "Aç ▶"}</span>
    </button>`).join("");
  box.querySelectorAll(".app-launch-tile").forEach((btn) => btn.addEventListener("click", async () => {
    const res = await apiPost("/api/apps/launch", { target: btn.dataset.target });
    setStatus(res.message || `${btn.dataset.name} açıldı.`);
    setTimeout(loadRunningApps, 900);
  }));
}

async function loadLaunchableApps(query = "") {
  if (!state.allLaunchableApps.length) {
    try {
      const data = await apiGet("/api/apps/installed?limit=400");
      state.allLaunchableApps = data.apps || [];
    } catch {}
  }
  renderLaunchableAppsInstant(query);
}

// --- GOOGLE ACCOUNT OAUTH (GMAIL + YOUTUBE SUBSCRIPTIONS) ---
function renderGoogleStatusUI(g) {
  if (!g) return;
  const conn = !!g.connected;
  if ($("googleStatusBadge")) {
    $("googleStatusBadge").textContent = conn ? "Google Bağlı ✓" : (g.configured ? "Girişe Hazır" : "Kurulum Bekliyor");
    $("googleStatusBadge").className = conn ? "badge-ready" : "badge-cat";
  }
  if ($("googleConnectedBox")) $("googleConnectedBox").classList.toggle("hidden", !conn);
  if ($("googleSetupBox")) $("googleSetupBox").classList.toggle("hidden", conn);
  if (conn) {
    if ($("googleProfileName")) $("googleProfileName").textContent = g.name || "Google Hesabı";
    if ($("googleProfileEmail")) $("googleProfileEmail").textContent = g.email || "";
  }
  if (g.clientId && $("inpGoogleClientId") && !$("inpGoogleClientId").value) $("inpGoogleClientId").value = g.clientId;
  if (g.redirectUri && $("googleRedirectUriText")) $("googleRedirectUriText").textContent = g.redirectUri;
}

async function loadGoogleStatus() {
  try { renderGoogleStatusUI(await apiGet("/api/google/status")); } catch {}
}

// --- FOLLOWED YOUTUBE CHANNELS (SEARCH-TO-MANAGE + FAVORITES PINNED ON TOP!) ---
function renderYtChannelsUI(data) {
  if (data) state.ytData = data;
  const d = state.ytData;
  if (!d) return;
  const chs = d.channels || [];
  const favChs = chs.filter((c) => !!c.favorite);
  if ($("ytChannelsCountPill")) $("ytChannelsCountPill").textContent = `${chs.length} Kanal`;
  if ($("ytFavCountPill")) $("ytFavCountPill").textContent = `★ ${favChs.length} Favori`;

  const rawQ = (state.ytFilterText || "").trim();
  const q = _normTr(rawQ);
  if ($("btnClearYtSearch")) $("btnClearYtSearch").classList.toggle("hidden", !rawQ);

  // 1) Focused Search Results Dropdown (ONLY shown when typing — Favorite / View / Delete here!)
  const srBox = $("ytSearchResults");
  if (srBox) {
    if (!q) {
      srBox.classList.add("hidden");
      srBox.innerHTML = "";
    } else {
      srBox.classList.remove("hidden");
      const matches = chs
        .filter((c) => _normTr(c.name || "").includes(q))
        .sort((a, b) => {
          const as = _normTr(a.name || "").startsWith(q) ? 0 : 1;
          const bs = _normTr(b.name || "").startsWith(q) ? 0 : 1;
          if (as !== bs) return as - bs;
          return (b.favorite ? 1 : 0) - (a.favorite ? 1 : 0);
        })
        .slice(0, 12);

      if (!matches.length) {
        srBox.innerHTML = `<div class="text-muted" style="font-size:11.5px;padding:6px 4px;">"${escapeHtml(rawQ)}" ile eşleşen takip ettiğin kanal bulunamadı.</div>`;
      } else {
        srBox.innerHTML = matches.map((c) => {
          const init = (c.name || "Y").trim().slice(0, 1).toUpperCase();
          const vCount = Math.min(2, (c.videos || []).length);
          return `
            <div class="yt-search-row">
              <div class="yt-search-left" data-view-cid="${escapeHtml(c.channelId)}" title="Sadece bu kanalın videolarını göster">
                <span class="yt-ch-ava" style="${c.favorite ? "background:rgba(250,204,21,0.2);color:#facc15;border-color:rgba(250,204,21,0.5);" : ""}">${c.favorite ? "★" : escapeHtml(init)}</span>
                <div style="min-width:0;">
                  <div class="yt-search-name">${escapeHtml(c.name)}</div>
                  <div class="yt-search-sub">${c.favorite ? "★ Favori Kanal · Videoları en üstte" : `${vCount} son video`}</div>
                </div>
              </div>
              <div class="yt-search-actions">
                <button type="button" class="yt-fav-btn ${c.favorite ? "is-fav" : ""}" data-fav-cid="${escapeHtml(c.channelId)}">${c.favorite ? "★ Favoride" : "☆ Favori Ekle"}</button>
                <button type="button" class="btn btn-ghost btn-xs" data-view-cid="${escapeHtml(c.channelId)}">▶ Videolar</button>
                <button type="button" class="yt-del-btn" data-del-cid="${escapeHtml(c.channelId)}" title="Kanalı Takipten Çıkar">🗑 Sil</button>
              </div>
            </div>`;
        }).join("");

        srBox.querySelectorAll("[data-view-cid]").forEach((el) => el.addEventListener("click", () => {
          state.ytSelectedChannelId = el.dataset.viewCid || "ALL";
          state.ytFilterText = "";
          if ($("inpYtChFilter")) $("inpYtChFilter").value = "";
          renderYtChannelsUI(null);
        }));
        srBox.querySelectorAll("[data-fav-cid]").forEach((b) => b.addEventListener("click", async (e) => {
          e.stopPropagation();
          const res = await apiPost("/api/youtube/channels/favorite", { channelId: b.dataset.favCid });
          renderYtChannelsUI(res);
          if (res.message) setStatus(res.message);
        }));
        srBox.querySelectorAll("[data-del-cid]").forEach((b) => b.addEventListener("click", async (e) => {
          e.stopPropagation();
          if (state.ytSelectedChannelId === b.dataset.delCid) state.ytSelectedChannelId = "ALL";
          const res = await apiPost("/api/youtube/channels/remove", { channelId: b.dataset.delCid });
          renderYtChannelsUI(res);
          setStatus("YouTube kanalı takipten çıkarıldı.");
        }));
      }
    }
  }

  // 2) Clean Favorites-Only Bar (ZERO delete buttons, ZERO 50-channel wall!)
  const listEl = $("ytFollowedList");
  if (listEl) {
    if (!chs.length) {
      listEl.innerHTML = `<span class="text-muted" style="font-size:11.5px;">Henüz takip edilen YouTube kanalı yok.</span>`;
    } else {
      const allChip = `
        <div class="yt-ch-chip ${state.ytSelectedChannelId === "ALL" ? "active" : ""}" data-sel-cid="ALL">
          <span class="yt-ch-ava">▶</span>
          <span class="yt-ch-name">Tümü (${chs.length})</span>
        </div>`;
      const favChips = favChs.map((c) => {
        const isSel = state.ytSelectedChannelId === c.channelId;
        return `
          <div class="yt-ch-chip fav-chip ${isSel ? "active" : ""}" data-sel-cid="${escapeHtml(c.channelId)}" title="${escapeHtml(c.name)} (Favori)">
            <span class="yt-ch-ava">★</span>
            <span class="yt-ch-name">${escapeHtml(c.name)}</span>
          </div>`;
      }).join("");
      let extraSelChip = "";
      if (state.ytSelectedChannelId !== "ALL" && !favChs.some((c) => c.channelId === state.ytSelectedChannelId)) {
        const cur = chs.find((c) => c.channelId === state.ytSelectedChannelId);
        if (cur) {
          extraSelChip = `
            <div class="yt-ch-chip active" data-sel-cid="${escapeHtml(cur.channelId)}">
              <span class="yt-ch-ava">${escapeHtml((cur.name || "Y").slice(0, 1).toUpperCase())}</span>
              <span class="yt-ch-name">${escapeHtml(cur.name)}</span>
            </div>`;
        }
      }
      const hintHtml = (!favChs.length && state.ytSelectedChannelId === "ALL")
        ? `<span class="text-muted" style="font-size:11px;margin-left:4px;">Yukarıdan kanal adı yaz → ★ Favori ekle (videoları üste çıkar) veya Sil</span>`
        : "";
      listEl.innerHTML = allChip + favChips + extraSelChip + hintHtml;
      listEl.querySelectorAll(".yt-ch-chip").forEach((chip) => chip.addEventListener("click", () => {
        state.ytSelectedChannelId = chip.dataset.selCid || "ALL";
        renderYtChannelsUI(null);
      }));
    }
  }

  // 3) Latest Videos Grid (Favorite channels' videos ALWAYS on top, max 2 latest per channel!)
  const vBox = $("ytLatestVideosGrid");
  if (!vBox) return;
  const _perChCap = new Map();
  let vids = (d.latestVideos || [])
    .slice()
    .sort((a, b) => ((b.favorite ? 1 : 0) - (a.favorite ? 1 : 0)) || ((a.ageHours ?? 999) - (b.ageHours ?? 999)))
    .filter((v) => {
      const k = v.channelId || v.channelName || "";
      const n = (_perChCap.get(k) || 0) + 1;
      _perChCap.set(k, n);
      return n <= 2;
    });
  let hdrTxt = favChs.length ? "SON YÜKLENEN VİDEOLAR (★ FAVORİLER ÜSTTE · KANAL BAŞI SON 2)" : "SON YÜKLENEN VİDEOLAR (KANAL BAŞI SON 2)";
  if (state.ytSelectedChannelId !== "ALL") {
    const ch = chs.find((c) => c.channelId === state.ytSelectedChannelId);
    if (ch) {
      vids = (ch.videos || []).slice(0, 2);
      hdrTxt = `${ch.favorite ? "★ " : ""}${ch.name.toUpperCase()} — SON VİDEOLAR`;
    }
  }
  if ($("ytVideosHeader")) $("ytVideosHeader").textContent = hdrTxt;
  if (!vids.length) {
    vBox.innerHTML = `<div class="text-muted" style="font-size:12px;">Bu kanal için henüz video bulunamadı — "Videoları Tara"ya basabilirsin.</div>`;
    return;
  }
  vBox.innerHTML = vids.map((v) => `
    <div class="yt-video-card opera-link-btn ${v.favorite ? "fav-video" : ""}" data-url="${escapeHtml(v.link)}">
      <div class="yt-thumb-wrap">
        ${v.thumbnail ? `<img class="yt-thumb" src="${escapeHtml(v.thumbnail)}" alt="YT" loading="lazy" />` : ""}
        ${v.favorite ? `<span class="yt-fav-badge">★ FAVORİ</span>` : ""}
        <span class="yt-badge">YT</span>
      </div>
      <div class="news-body">
        <div class="news-headline">${escapeHtml(v.title)}</div>
        <div class="news-source">${v.favorite ? "★ " : ""}${escapeHtml(v.channelName)} · ${escapeHtml(v.timeAgo || "")}</div>
        <span class="notif-link-hint">YouTube'da İzle (Opera) ▶</span>
      </div>
    </div>`).join("");
  vBox.querySelectorAll(".opera-link-btn").forEach((el) => el.addEventListener("click", () => openInOpera(el.dataset.url)));
}

// --- LIVE STEAM & EPIC GAMES DEALS (FAVORITES ON TOP + 80%+ MEGA ALERTS!) ---
state.dealsFilter = "all";
state.dealsQuery = "";
state.dealsData = null;

function renderDealsUI(data) {
  if (data) state.dealsData = data;
  const d = state.dealsData;
  if (!d) return;

  if ($("dealsLastUpd")) {
    const rateTxt = d.usdTryRate ? ` · 1$ = ${Number(d.usdTryRate).toFixed(2).replace(".", ",")} ₺` : "";
    $("dealsLastUpd").textContent = d.refreshing ? "Taranıyor..." : `${d.lastUpdated || "--"}${rateTxt}`;
  }
  if ($("dealsCountBadge")) {
    const hidTxt = d.hiddenOwnedCount ? ` · ✓ ${d.hiddenOwnedCount} sende var (gizli)` : "";
    $("dealsCountBadge").textContent = `${d.totalCount || 0} İndirim (Steam: ${d.steamCount || 0} · Epic: ${d.epicCount || 0} · 🔥 %80+: ${d.megaCount || 0}${hidTxt})`;
  }
  if ($("chkDealsHideOwned")) $("chkDealsHideOwned").checked = d.hideOwned !== false;
  if ($("btnToggleSteamLibBox")) {
    $("btnToggleSteamLibBox").textContent = d.steamConnected
      ? `✓ Steam Bağlı (${d.ownedLibraryCount || 0} Oyun)`
      : `🎮 Kütüphanem (${d.ownedLibraryCount || 0} Oyun · Steam Bağla)`;
  }
  if ($("dealsLibStatusText")) {
    const det = d.detectedSteamId ? ` · Algılanan SteamID: ${d.detectedSteamId}` : "";
    $("dealsLibStatusText").textContent = d.steamConnected
      ? `✓ Steam profilin bağlı (${d.steamProfile}) · Toplam ${d.ownedLibraryCount || 0} sahip olduğun oyun indirimlerden gizleniyor!`
      : `PC'nde otomatik ${d.ownedLibraryCount || 0} Steam/Epic oyunu algılandı${det}. Tüm kurulu olmayan Steam oyunların için profilini bağlayabilir veya kartlardaki ✓ butonuna basabilirsin.`;
  }
  if ($("inpSteamProfileLink") && !document.activeElement?.isSameNode($("inpSteamProfileLink"))) {
    if (d.steamProfile) $("inpSteamProfileLink").value = d.steamProfile;
    else if (d.detectedSteamId && !$("inpSteamProfileLink").value) $("inpSteamProfileLink").placeholder = `Boş bırak → Otomatik SteamID (${d.detectedSteamId}) bağlanır, veya profil linkini yaz...`;
  }
  if ($("btnDisconnectSteamLib")) $("btnDisconnectSteamLib").classList.toggle("hidden", !d.steamConnected);
  if ($("dealsManualOwnedRow")) {
    const mo = d.manualOwned || [];
    $("dealsManualOwnedRow").innerHTML = mo.length
      ? `<span class="text-muted" style="font-size:10.5px;">Elle Gizlenenler:</span>` + mo.map((m) => `
          <div class="yt-ch-chip">
            <span class="yt-ch-name">✓ ${escapeHtml(m.title)}</span>
            <button type="button" class="deal-unhide-btn" data-oid="${escapeHtml(m.id)}" data-otitle="${escapeHtml(m.title)}" style="background:none;border:none;color:#ff6b85;font-weight:900;cursor:pointer;padding:0 2px;" title="Tekrar Göster">✕</button>
          </div>`).join("")
      : "";
    $("dealsManualOwnedRow").querySelectorAll(".deal-unhide-btn").forEach((b) => b.addEventListener("click", async () => {
      renderDealsUI(await apiPost("/api/deals/owned/toggle", { id: b.dataset.oid, title: b.dataset.otitle }));
      setStatus("Oyun tekrar listede gösteriliyor.");
    }));
  }

  // Saved Favorites Strip
  const favStrip = $("dealsFavStrip");
  const favs = d.favorites || [];
  if (favStrip) {
    if (!favs.length) {
      favStrip.innerHTML = `<span class="text-muted" style="font-size:11px;">★ Favori oyun eklemek için oyun kartındaki yıldıza bas veya yukarıdan oyun adı aratıp "Steam'de Bul & Favla" de.</span>`;
    } else {
      favStrip.innerHTML = favs.map((f) => `
        <div class="yt-ch-chip fav-chip" title="${escapeHtml(f.title)} (${f.onSaleNow ? "Şu an indirimde!" : "İndirim bekleniyor"})">
          <span class="yt-ch-ava">★</span>
          <span class="yt-ch-name">${escapeHtml(f.title)}${f.onSaleNow ? " 🔥" : ""}</span>
          <button type="button" class="deal-rm-fav" data-fid="${escapeHtml(f.id)}" data-ftitle="${escapeHtml(f.title)}" style="background:none;border:none;color:#ff6b85;font-weight:900;cursor:pointer;padding:0 2px;font-size:11px;" title="Favoriden Çıkar">✕</button>
        </div>`).join("");
      favStrip.querySelectorAll(".deal-rm-fav").forEach((b) => b.addEventListener("click", async (e) => {
        e.stopPropagation();
        const res = await apiPost("/api/deals/favorite", { id: b.dataset.fid, title: b.dataset.ftitle });
        renderDealsUI(res);
        if (res.message) setStatus(res.message);
      }));
    }
  }

  // Filter pills active state
  document.querySelectorAll(".deals-flt").forEach((b) => {
    const on = b.dataset.flt === state.dealsFilter;
    b.classList.toggle("btn-primary", on);
    b.classList.toggle("btn-ghost", !on);
  });

  const grid = $("dealsCardsGrid");
  if (!grid) return;
  const q = _normTr(state.dealsQuery || "").trim();
  let list = (d.deals || []).slice();
  if (state.dealsFilter === "fav") list = list.filter((x) => x.favorite);
  else if (state.dealsFilter === "mega") list = list.filter((x) => x.discount >= 80);
  else if (state.dealsFilter === "free") list = list.filter((x) => x.isFree || x.discount >= 100);
  else if (state.dealsFilter === "steam") list = list.filter((x) => (x.stores || [x.store]).includes("steam"));
  else if (state.dealsFilter === "epic") list = list.filter((x) => (x.stores || [x.store]).includes("epic"));
  if (q) list = list.filter((x) => _normTr(x.title || "").includes(q));

  if (!list.length) {
    grid.innerHTML = `<div class="card text-muted" style="grid-column:1/-1;text-align:center;padding:24px;">Bu filtrede indirim bulunamadı — başka filtre dene veya yukarıdan <strong>Steam'de Bul &amp; Favla</strong> ile istediğin oyunu favoriye ekle!</div>`;
    return;
  }

  const buildDealCardHtml = (g, idx, prefix) => {
    const offers = (g.offers && g.offers.length) ? g.offers : [g];
    const isDual = offers.length > 1;
    const badgeCls = g.isFree ? "free" : (g.discount >= 80 ? "mega" : "");
    const badgeTxt = g.isFree ? "ÜCRETSİZ" : `-%${g.discount}`;
    const cardCls = g.favorite ? "fav-deal" : (g.discount >= 80 ? "mega-deal" : "");
    const storeTagCls = isDual ? "dual" : (g.store === "epic" ? "epic" : "steam");
    const storeTagTxt = isDual ? "🎮 Steam + ⚡ Epic" : (g.store === "epic" ? "⚡ Epic Games" : "🎮 Steam");
    const priceSection = isDual
      ? `<div class="deal-offers-stack">
          ${offers.map((o, oi) => `
            <div class="deal-offer-row ${oi === 0 ? "best-offer" : ""}" data-${prefix}-open="${idx}" data-offer-idx="${oi}" title="${escapeHtml(o.storeLabel)} uygulamasında aç">
              <span class="deal-offer-store">${o.store === "epic" ? "⚡ Epic" : "🎮 Steam"}${oi === 0 ? `<span style="font-size:9px;color:var(--green);"> · En Ucuz</span>` : ""}</span>
              <span class="deal-offer-prices">
                <span class="deal-offer-disc">${o.isFree ? "BEDAVA" : `-%${o.discount}`}</span>
                <span class="deal-new-price" style="font-size:12.5px;">${escapeHtml(o.salePriceText || "")}</span>
              </span>
            </div>`).join("")}
        </div>`
      : `<div class="deal-price-row">
          <span class="deal-old-price">${g.normalPrice > 0 ? escapeHtml(g.normalPriceText || "") : ""}</span>
          <span class="deal-new-price">${escapeHtml(g.salePriceText || "")}</span>
        </div>`;

    return `
      <div class="deal-card ${cardCls}" data-${prefix}-card="${idx}">
        <div class="deal-thumb-wrap" data-${prefix}-open="${idx}" data-offer-idx="0">
          ${g.thumbnail ? `<img class="deal-thumb" src="${escapeHtml(g.thumbnail)}" alt="${escapeHtml(g.title)}" loading="lazy" />` : ""}
          <span class="deal-store-tag ${storeTagCls}">${storeTagTxt}</span>
          <button type="button" class="deal-fav-star ${prefix}-fav-btn ${g.favorite ? "is-fav" : ""}" data-${prefix}-idx="${idx}" title="${g.favorite ? "Favoriden Çıkar" : "Favoriye Ekle (Üstte çıkar + bildirim verir)"}">${g.favorite ? "★" : "☆"}</button>
          <button type="button" class="deal-fav-star ${prefix}-own-btn" data-${prefix}-idx="${idx}" style="right:40px;font-size:12px;" title="Bende Var — Bu oyunu gizle">✓</button>
          <span class="deal-disc-badge ${badgeCls}">${badgeTxt}</span>
        </div>
        <div class="deal-body" ${isDual ? "" : `data-${prefix}-open="${idx}" data-offer-idx="0"`}>
          <div class="deal-title" data-${prefix}-open="${idx}" data-offer-idx="0">${g.favorite ? `<span style="color:#facc15;">★ </span>` : ""}${escapeHtml(g.title)}</div>
          ${priceSection}
        </div>
      </div>`;
  };

  const wireDealCards = (container, arr, prefix) => {
    container.querySelectorAll(`[data-${prefix}-open]`).forEach((el) => el.addEventListener("click", async (e) => {
      e.stopPropagation();
      const g = arr[Number(el.dataset[`${prefix}Open`])];
      if (!g) return;
      const offers = (g.offers && g.offers.length) ? g.offers : [g];
      const o = offers[Number(el.dataset.offerIdx || 0)] || offers[0];
      const res = await apiPost("/api/deals/open", {
        store: o.store,
        url: o.url,
        steamAppId: o.steamAppId || g.steamAppId || "",
        title: g.title,
      });
      if (res?.message) setStatus(res.message);
    }));
    container.querySelectorAll(`.${prefix}-fav-btn`).forEach((b) => b.addEventListener("click", async (e) => {
      e.stopPropagation();
      const g = arr[Number(b.dataset[`${prefix}Idx`])]; if (!g) return;
      const res = await apiPost("/api/deals/favorite", g);
      renderDealsUI(res);
      if (res.message) setStatus(res.message);
    }));
    container.querySelectorAll(`.${prefix}-own-btn`).forEach((b) => b.addEventListener("click", async (e) => {
      e.stopPropagation();
      const g = arr[Number(b.dataset[`${prefix}Idx`])]; if (!g) return;
      const res = await apiPost("/api/deals/owned/toggle", g);
      renderDealsUI(res);
      if (res.message) setStatus(res.message);
    }));
  };

  grid.innerHTML = list.slice(0, 220).map((g, idx) => buildDealCardHtml(g, idx, "dl")).join("");
  wireDealCards(grid, list, "dl");

  // Render Special & Seasonal Sales Sub-Tab (Yaz / Kış / Bahar / Sonbahar / Epic Mega!)
  const evPill = $("dealsActiveEvPill");
  if (evPill) {
    const ac = Number(d.activeEventCount || 0);
    evPill.textContent = ac > 0 ? `${ac} Canlı!` : "";
    evPill.classList.toggle("hidden", ac <= 0);
  }
  const evGrid = $("dealsSpecialEventsGrid");
  if (evGrid) {
    const evs = d.specialEvents || [];
    evGrid.innerHTML = evs.map((ev, i) => `
      <div class="special-ev-card ${ev.active ? "is-live" : ""}" data-sev-idx="${i}">
        <div class="special-ev-top">
          <span class="badge-cat">${escapeHtml(ev.storeLabel)} · ${escapeHtml(ev.dateRange || "")}</span>
          <span class="special-ev-status">${escapeHtml(ev.statusText)}</span>
        </div>
        <div class="special-ev-title">${escapeHtml(ev.title)}</div>
        <div class="special-ev-desc">${escapeHtml(ev.desc)}</div>
      </div>`).join("");
    evGrid.querySelectorAll(".special-ev-card").forEach((card) => card.addEventListener("click", async () => {
      const ev = evs[Number(card.dataset.sevIdx)];
      if (!ev) return;
      const res = await apiPost("/api/deals/open", { store: ev.store, url: ev.url, title: ev.title });
      if (res?.message) setStatus(res.message);
    }));
  }
  const spGrid = $("dealsSpecialCardsGrid");
  if (spGrid) {
    const spList = d.specialDeals || [];
    if (!spList.length) {
      spGrid.innerHTML = `<div class="text-muted" style="grid-column:1/-1;padding:12px;">Öne çıkan özel fırsat bulunamadı.</div>`;
    } else {
      spGrid.innerHTML = spList.slice(0, 90).map((g, idx) => buildDealCardHtml(g, idx, "sp")).join("");
      wireDealCards(spGrid, spList, "sp");
    }
  }
}

let _dealsRetryTimer = null;
async function loadDealsSnapshot() {
  try {
    const data = await apiGet("/api/deals");
    renderDealsUI(data);
    clearTimeout(_dealsRetryTimer);
    if (data && (data.refreshing || (!data.deals?.length && state.activeView === "deals"))) {
      _dealsRetryTimer = setTimeout(() => { if (state.activeView === "deals") loadDealsSnapshot(); }, 2500);
    }
  } catch {}
}

// --- PDF SUMMARY & STUDY GUIDE (UP TO 10 PDF VERTICAL REORDER QUEUE + SORT PROMPT!) ---
let _pendingStudyFiles = []; // [{ name, pdfBase64?, rawText? }]
let _dragStudyIdx = -1;

function _naturalClientSortKey(name) {
  const s = String(name || "").toLowerCase();
  const mCue = s.match(/(?:b[öo]l[üu]m|[üu]nite|hafta|ders|konu|k[ıi]s[ıi]m|chapter|unit|week|part)\s*[-_.:#]?\s*(\d{1,3})/);
  if (mCue) return [0, Number(mCue[1]), s];
  const mLead = s.match(/^\s*(\d{1,3})[\s._\-)]/);
  if (mLead) return [1, Number(mLead[1]), s];
  const mAny = s.match(/(\d{1,3})/);
  if (mAny) return [2, Number(mAny[1]), s];
  return [9, 9999, s];
}

function autoSortPendingStudyFiles() {
  _pendingStudyFiles.sort((a, b) => {
    const ka = _naturalClientSortKey(a.name);
    const kb = _naturalClientSortKey(b.name);
    return (ka[0] - kb[0]) || (ka[1] - kb[1]) || ka[2].localeCompare(kb[2], "tr");
  });
  renderStudyQueue();
}

function renderStudyQueue() {
  const box = $("studyQueuedFiles");
  const lbl = $("studySelectedFileLabel");
  const clr = $("btnClearStudyQueue");
  const autoBtn = $("btnAutoSortStudyQueue");
  const ttl = $("studyDropTitle");
  if (lbl) lbl.textContent = `${_pendingStudyFiles.length} / 20 dosya seçili`;
  if (clr) clr.classList.toggle("hidden", !_pendingStudyFiles.length);
  if (autoBtn) autoBtn.classList.toggle("hidden", _pendingStudyFiles.length < 2);
  if ($("studySortPrompt") && _pendingStudyFiles.length < 2) $("studySortPrompt").classList.add("hidden");
  if (ttl) {
    ttl.textContent = _pendingStudyFiles.length
      ? `✓ ${_pendingStudyFiles.length} dosya eklendi (en fazla 20 PDF — daha fazla eklemek için tıkla/sürükle)`
      : "1–20 adet PDF dosyasını buraya sürükle veya tıkla seç";
  }
  if (!box) return;
  if (!_pendingStudyFiles.length) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  box.classList.remove("hidden");
  box.innerHTML = _pendingStudyFiles.map((f, idx) => `
    <div class="study-q-row" draggable="true" data-qidx="${idx}">
      <div class="study-q-left" title="Sürükleyerek veya ▲/▼ ile sırasını değiştir">
        <span class="study-q-num">${idx + 1}</span>
        <span class="study-q-name">📄 ${escapeHtml(f.name)}</span>
      </div>
      <div class="study-q-acts">
        <button type="button" class="study-q-btn" data-up-sidx="${idx}" ${idx === 0 ? "disabled" : ""} title="Yukarı Taşı">▲</button>
        <button type="button" class="study-q-btn" data-dn-sidx="${idx}" ${idx === _pendingStudyFiles.length - 1 ? "disabled" : ""} title="Aşağı Taşı">▼</button>
        <button type="button" class="study-q-btn del" data-rm-sidx="${idx}" title="Listeden Sil">✕</button>
      </div>
    </div>`).join("");

  box.querySelectorAll("[data-up-sidx]").forEach((b) => b.addEventListener("click", (e) => {
    e.stopPropagation();
    const i = Number(b.dataset.upSidx);
    if (i > 0) {
      [_pendingStudyFiles[i - 1], _pendingStudyFiles[i]] = [_pendingStudyFiles[i], _pendingStudyFiles[i - 1]];
      renderStudyQueue();
    }
  }));
  box.querySelectorAll("[data-dn-sidx]").forEach((b) => b.addEventListener("click", (e) => {
    e.stopPropagation();
    const i = Number(b.dataset.dnSidx);
    if (i < _pendingStudyFiles.length - 1) {
      [_pendingStudyFiles[i], _pendingStudyFiles[i + 1]] = [_pendingStudyFiles[i + 1], _pendingStudyFiles[i]];
      renderStudyQueue();
    }
  }));
  box.querySelectorAll("[data-rm-sidx]").forEach((b) => b.addEventListener("click", (e) => {
    e.stopPropagation();
    _pendingStudyFiles.splice(Number(b.dataset.rmSidx), 1);
    renderStudyQueue();
  }));
  box.querySelectorAll(".study-q-row").forEach((row) => {
    row.addEventListener("dragstart", () => { _dragStudyIdx = Number(row.dataset.qidx); row.classList.add("dragging"); });
    row.addEventListener("dragend", () => { row.classList.remove("dragging"); box.querySelectorAll(".drag-target").forEach((x) => x.classList.remove("drag-target")); });
    row.addEventListener("dragover", (e) => { e.preventDefault(); row.classList.add("drag-target"); });
    row.addEventListener("dragleave", () => row.classList.remove("drag-target"));
    row.addEventListener("drop", (e) => {
      e.preventDefault(); row.classList.remove("drag-target");
      const toIdx = Number(row.dataset.qidx);
      if (_dragStudyIdx >= 0 && _dragStudyIdx !== toIdx) {
        const [moved] = _pendingStudyFiles.splice(_dragStudyIdx, 1);
        _pendingStudyFiles.splice(toIdx, 0, moved);
        renderStudyQueue();
      }
      _dragStudyIdx = -1;
    });
  });
}

function renderStudyEntry(entry) {
  const panel = $("studyResultPanel");
  if (!panel) return;
  if (!entry) {
    panel.innerHTML = `<div class="text-muted" style="font-size:12.5px;padding:18px 4px;text-align:center;">Sol taraftan <strong>1–20 adet PDF yükle</strong> veya ders metni yapıştır.<br/>Hepsini birleştirip <strong>kısa özet</strong>, <strong>anahtar kavramlar</strong>, <strong>🎯 sorularda nasıl ilerlemen gerektiği</strong> ve <strong>kendini test kartları</strong> çıkarır!</div>`;
    return;
  }
  const pts = (entry.summaryPoints || []).map((p) => `<div class="study-bullet">${escapeHtml(p)}</div>`).join("");
  const secCardsHtml = (entry.sectionSummaries && entry.sectionSummaries.length)
    ? entry.sectionSummaries.map((sec, i) => `
        <div class="study-sec-card">
          <div class="study-sec-head">
            <span class="study-sec-num">Bölüm ${sec.order || (i + 1)}</span>
            <span>${escapeHtml(sec.heading)}</span>
          </div>
          <div class="study-bullets">
            ${(sec.bullets || []).map((b) => `<div class="study-bullet">${escapeHtml(b)}</div>`).join("")}
          </div>
        </div>`).join("")
    : `<div class="study-bullets">${pts}</div>`;
  const terms = (entry.keyTerms || []).map((t) => `<span class="study-term-pill">${escapeHtml(t)}</span>`).join("");
  const srcList = (entry.sourceFiles && entry.sourceFiles.length > 1)
    ? `<div class="control-desc" style="margin-top:4px;">Bölüm Sırası (${entry.sourceFiles.length} PDF): ${entry.sourceFiles.map((n, i) => `${i + 1}. ${escapeHtml(n)}`).join(" → ")}</div>`
    : "";
  const mergedDlBtn = entry.hasMergedPdf
    ? `<a href="/api/study/download-merged?id=${encodeURIComponent(entry.id)}" download="Meleven-Birlestirilmis.pdf" class="btn btn-primary btn-xs" style="text-decoration:none;">⬇ Birleşik PDF İndir</a>`
    : "";
  const secs = (!entry.sectionSummaries?.length && (entry.sections || []).length)
    ? `<div class="study-block"><div class="card-kicker" style="margin:0;">📑 KONU BAŞLIKLARI</div><div class="study-terms">${entry.sections.map((s) => `<span class="badge-cat">${escapeHtml(s)}</span>`).join("")}</div></div>`
    : "";
  const roadmap = (entry.studyRoadmap || []).map((st) => `
    <div class="study-roadmap-step">
      <div class="study-roadmap-title">${escapeHtml(st.step)}</div>
      <div class="study-roadmap-desc">${escapeHtml(st.detail)}</div>
    </div>`).join("");
  const cards = (entry.reviewCards || []).length
    ? `<div class="study-block">
        <div class="card-kicker" style="margin:0;">🧠 KENDİNİ TEST ET (İPUCUNU GÖRMEK İÇİN KARTA TIKLA)</div>
        ${entry.reviewCards.map((c) => `
          <div class="study-card-q" onclick="this.querySelector('.study-card-hint').classList.toggle('hidden')">
            <div style="font-size:12px;font-weight:700;color:var(--text);">❓ ${escapeHtml(c.question)}</div>
            <div class="study-card-hint hidden">💡 ${escapeHtml(c.hint)}</div>
          </div>`).join("")}
      </div>`
    : "";

  const engineLabel = entry.engine === "gemini" ? "✨ Gemini AI" : (entry.engine === "groq" ? "⚡ Groq AI" : (entry.engine === "openai" ? "🤖 OpenAI" : "⚡ Yerel Motor"));
  const aiCustomBlock = entry.aiCustomResponse
    ? `<div class="study-block" style="margin-top:8px;padding:12px 14px;border-radius:12px;background:rgba(0,230,100,0.07);border:1px solid rgba(0,230,100,0.34);">
        <div class="card-kicker" style="margin:0 0 6px 0;color:var(--green);">🤖 AI ÖZEL YANITI${entry.aiPrompt ? ` — "${escapeHtml(entry.aiPrompt.slice(0, 70))}${entry.aiPrompt.length > 70 ? "…" : ""}"` : ""}</div>
        <div style="font-size:12.5px;line-height:1.62;color:var(--text);white-space:pre-wrap;">${escapeHtml(entry.aiCustomResponse)}</div>
      </div>`
    : "";
  const chatItems = Array.isArray(entry.aiChat) ? entry.aiChat : [];
  const chatHistoryHtml = chatItems.length
    ? `<div style="display:flex;flex-direction:column;gap:8px;margin-bottom:10px;">
        ${chatItems.map((m) => `
          <div style="padding:9px 11px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid rgba(0,230,100,0.18);">
            <div style="font-size:11.5px;font-weight:800;color:var(--green);margin-bottom:4px;">👤 Sen (${escapeHtml(m.at || "")}): ${escapeHtml(m.prompt || "")}</div>
            <div style="font-size:12.3px;line-height:1.58;color:var(--text);white-space:pre-wrap;">${escapeHtml(m.answer || "")}</div>
          </div>`).join("")}
      </div>`
    : "";
  const aiFollowupBlock = `
    <div class="study-block" style="margin-top:10px;padding:12px 14px;border-radius:12px;background:rgba(10,20,15,0.7);border:1px solid rgba(0,230,100,0.28);">
      <div class="card-kicker" style="margin:0 0 8px 0;color:var(--green);">💬 BU PDF HAKKINDA AI'YA YENİ TALİMAT VER / SORU SOR</div>
      ${chatHistoryHtml}
      <div style="display:flex;gap:6px;">
        <input id="inpStudyFollowup" class="dark-input" type="text" placeholder="Örn: '2. bölümü daha detaylı aç', '5 test sorusu daha yaz', 'Bunu tablo yap'..." style="flex:1;font-size:12px;" />
        <button id="btnStudyFollowupSend" class="btn btn-primary btn-xs" type="button">🤖 AI'ya Gönder</button>
      </div>
    </div>`;

  panel.innerHTML = `
    <div class="chart-head" style="margin-bottom:6px;align-items:flex-start;gap:8px;flex-wrap:wrap;">
      <div style="min-width:0;flex:1;">
        <div style="font-size:15px;font-weight:900;color:var(--text);">📄 ${escapeHtml(entry.title)}</div>
        <div class="control-desc" style="margin-top:2px;">${entry.pageCount || 1} sayfa · ${entry.wordCount || 0} kelime · ${escapeHtml(entry.createdAt || "")}</div>
        ${srcList}
      </div>
      <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
        ${mergedDlBtn}
        <span class="badge-ready">${engineLabel}</span>
      </div>
    </div>
    ${aiCustomBlock}
    ${aiFollowupBlock}
    <div class="study-block" style="margin-top:8px;">
      <div class="card-kicker" style="margin:0;">${entry.sectionSummaries?.length ? "📑 BÖLÜM SIRASINA GÖRE ÖZET" : "📌 KISA & NET ÖZET"}</div>
      ${secCardsHtml}
    </div>
    ${terms ? `<div class="study-block"><div class="card-kicker" style="margin:0;">🏷 ANAHTAR KAVRAMLAR</div><div class="study-terms">${terms}</div></div>` : ""}
    ${secs}
    <div class="study-block">
      <div class="card-kicker" style="margin:0;">🎯 SORULARDA NASIL İLERLEMELİSİN?</div>
      ${roadmap}
    </div>
    ${cards}`;

  const doFollowup = async () => {
    const inp = $("inpStudyFollowup");
    const btn = $("btnStudyFollowupSend");
    const q = (inp?.value || "").trim();
    if (!q) return;
    if (btn) { btn.disabled = true; btn.textContent = "⏳ AI düşünüyor..."; }
    try {
      const res = await apiPost("/api/study/ask", { id: entry.id, prompt: q });
      if (res && res.ok) {
        state.selectedStudyId = res.entry?.id || entry.id;
        renderStudySnapshot(res);
        setStatus("🤖 AI yanıtı eklendi!");
      } else {
        setStatus((res && res.error) || "AI yanıt veremedi.");
      }
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = "🤖 AI'ya Gönder"; }
    }
  };
  $("btnStudyFollowupSend")?.addEventListener("click", doFollowup);
  $("inpStudyFollowup")?.addEventListener("keydown", (e) => { if (e.key === "Enter") doFollowup(); });
}

function renderStudySnapshot(data) {
  if (!data) return;
  state.studyItems = data.items || [];
  if ($("studyEngineBadge")) {
    const prov = data.aiProvider || "none";
    $("studyEngineBadge").textContent = data.hasAiKey
      ? (prov === "groq" ? "⚡ Groq AI Aktif" : (prov === "openai" ? "🤖 OpenAI Aktif" : "✨ Gemini AI Aktif"))
      : "⚡ Çevrimdışı Motor (AI Anahtarı Eklenebilir)";
  }
  if ($("studyHistoryCount")) $("studyHistoryCount").textContent = `${state.studyItems.length} özet`;
  const box = $("studyHistoryList");
  if (!box) return;
  if (!state.studyItems.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;">Henüz özetlenmiş PDF yok.</div>`;
    renderStudyEntry(null);
    return;
  }
  if (!state.selectedStudyId || !state.studyItems.some((x) => x.id === state.selectedStudyId)) {
    state.selectedStudyId = state.studyItems[0].id;
  }
  box.innerHTML = state.studyItems.map((it) => `
    <div class="study-hist-row ${it.id === state.selectedStudyId ? "active" : ""}" data-sid="${escapeHtml(it.id)}">
      <div style="min-width:0;flex:1;">
        <div style="font-size:12px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">📄 ${escapeHtml(it.title)}</div>
        <div style="font-size:10.5px;color:var(--text-sec);">${it.pageCount || 1} syf · ${it.wordCount || 0} kelime · ${escapeHtml(it.createdAt || "")}</div>
      </div>
      <button type="button" class="btn btn-danger btn-xs study-del-btn" data-del-sid="${escapeHtml(it.id)}">Sil</button>
    </div>`).join("");
  box.querySelectorAll(".study-hist-row").forEach((row) => row.addEventListener("click", () => {
    state.selectedStudyId = row.dataset.sid;
    renderStudySnapshot({ hasAiKey: data.hasAiKey, items: state.studyItems });
  }));
  box.querySelectorAll(".study-del-btn").forEach((b) => b.addEventListener("click", async (e) => {
    e.stopPropagation();
    const res = await apiPost("/api/study/delete", { id: b.dataset.delSid });
    renderStudySnapshot(res);
    setStatus("Özet silindi.");
  }));
  renderStudyEntry(state.studyItems.find((x) => x.id === state.selectedStudyId) || state.studyItems[0]);
}

async function loadStudySnapshot() {
  try { renderStudySnapshot(await apiGet("/api/study")); } catch {}
}

async function loadLolAutoAccept() {
  try {
    const d = await apiGet("/api/lol/auto-accept");
    renderLolAutoAcceptUI(d);
  } catch {}
}

function renderLolAutoAcceptUI(d) {
  if (!d) return;
  state.gameAutoAccept = d;
  if ($("chkLolAutoAccept")) $("chkLolAutoAccept").checked = !!d.enabled;
  if ($("selLolDelay") && document.activeElement !== $("selLolDelay")) {
    $("selLolDelay").value = String(Math.round(Number(d.delaySec ?? 1)));
  }
  const bLol = $("btnToggleGameLol");
  if (bLol) {
    const on = d.lolEnabled !== false;
    bLol.textContent = on ? "✓ LoL" : "LoL";
    bLol.className = `btn btn-xs ${on ? "btn-primary" : "btn-ghost"}`;
  }
  const bCs2 = $("btnToggleGameCs2");
  if (bCs2) {
    const on = d.cs2Enabled !== false;
    bCs2.textContent = on ? "✓ CS2" : "CS2";
    bCs2.className = `btn btn-xs ${on ? "btn-primary" : "btn-ghost"}`;
  }
  const badge = $("lolPhaseBadge");
  if (badge) {
    badge.textContent = d.phaseLabel || (d.clientRunning ? "Oyun Açık" : "LoL & CS2 Beklemede");
    badge.className = d.clientRunning ? "badge-ready" : "badge-cat";
  }
  if ($("lolAcceptStats")) {
    const lastTxt = d.lastAcceptedGame ? `${d.lastAcceptedGame} ${d.lastAcceptedAt}` : (d.lastAcceptedAt || "--");
    $("lolAcceptStats").textContent = `Kabul: ${d.acceptedCount || 0} (LoL: ${d.lolAccepted || 0} · CS2: ${d.cs2Accepted || 0}) · Son: ${lastTxt}`;
  }
}

async function loadYtChannels() {
  try { renderYtChannelsUI(await apiGet("/api/youtube/channels")); } catch {}
}

// --- PRIVATE MAIL INBOX (MAİLLERİM ÖZEL KUTUSU) ---
function openMailReader(uid) {
  state.selectedMailUid = uid;
  const msg = (state.mailMessages || []).find((m) => m.uid === uid);
  document.querySelectorAll(".mail-row").forEach((r) => r.classList.toggle("selected", r.dataset.uid === uid));
  if (!msg) return;
  $("mailReaderSubject").textContent = msg.subject || "(Konu Yok)";
  $("mailReaderMeta").textContent = `Kimden: ${msg.fromFull || msg.from}  ·  ${msg.date || ""}`;
  $("mailReaderBody").textContent = msg.body || msg.snippet || "(İçerik yok)";
}

function renderMailUI(data) {
  if (!data) return;
  const connected = !!data.connected;
  const unread = Number(data.unreadCount || 0);
  if ($("mailUnreadBadge")) {
    $("mailUnreadBadge").textContent = unread > 99 ? "99+" : String(unread);
    $("mailUnreadBadge").classList.toggle("hidden", !connected || unread === 0);
  }
  if ($("mailAccountBadge")) {
    $("mailAccountBadge").textContent = connected ? data.email : "Hesap Bağlı Değil";
    $("mailAccountBadge").className = connected ? "badge-ready" : "badge-cat";
  }
  if ($("mailHeroUnread")) $("mailHeroUnread").textContent = String(unread);
  if ($("mailLastSync")) $("mailLastSync").textContent = data.syncing ? "Senkronize ediliyor..." : (data.lastSync || "--");
  if ($("btnMailSync")) $("btnMailSync").classList.toggle("hidden", !connected);
  if ($("btnMailDisconnect")) $("btnMailDisconnect").classList.toggle("hidden", !connected);
  if ($("mailConnectCard")) $("mailConnectCard").classList.toggle("hidden", connected);
  if ($("mailInboxPane")) $("mailInboxPane").classList.toggle("hidden", !connected);

  if (!connected) return;
  const msgs = data.messages || [];
  state.mailMessages = msgs;
  const listEl = $("mailMsgList");
  if (!listEl) return;
  if (!msgs.length) {
    listEl.innerHTML = `<div class="text-muted" style="font-size:12px;padding:8px;">${data.error ? escapeHtml(data.error) : "Gelen kutusu boş veya senkronize ediliyor..."}</div>`;
    return;
  }
  listEl.innerHTML = msgs.map((m) => `
    <button type="button" class="mail-row ${m.unread ? "unread" : ""} ${m.uid === state.selectedMailUid ? "selected" : ""}" data-uid="${escapeHtml(m.uid)}">
      <div class="mail-row-top">
        <span class="mail-row-from">${escapeHtml(m.from)}</span>
        <span class="mail-row-date">${escapeHtml(m.date)}</span>
      </div>
      <div class="mail-row-subj">${escapeHtml(m.subject)}</div>
      <div class="mail-row-snip">${escapeHtml(m.snippet)}</div>
    </button>`).join("");
  listEl.querySelectorAll(".mail-row").forEach((r) => r.addEventListener("click", () => openMailReader(r.dataset.uid)));
  if (!state.selectedMailUid && msgs.length) openMailReader(msgs[0].uid);
}

async function loadMailSnapshot() {
  try { renderMailUI(await apiGet("/api/mail")); } catch {}
}

async function loadRunningApps() {
  try {
    const data = await apiGet("/api/apps");
    const apps = data.apps || [];
    if ($("runningAppsCountHero")) $("runningAppsCountHero").textContent = String(apps.length);
    const box = $("runningAppsList");
    if (!box) return;
    if (!apps.length) {
      box.innerHTML = `<div class="text-muted" style="font-size:12px;">Şu an kapatılabilir açık pencere bulunmuyor.</div>`;
      return;
    }
    box.innerHTML = apps.map((a) => `
      <div class="running-app-row">
        <div class="running-app-meta">
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="usage-name">${escapeHtml(a.name)}</span>
            <span class="badge-cat">${a.ramMb} MB</span>
          </div>
          <div class="usage-title-clip" style="margin-top:3px;font-size:11px;color:var(--text-muted);" title="${escapeHtml(a.title)}">${escapeHtml(a.title)}</div>
        </div>
        <div class="running-app-actions">
          <button class="btn btn-ghost btn-xs btn-close-app" data-pid="${a.pid}" data-hwnd="${a.hwnd}" data-name="${escapeHtml(a.name)}" data-force="0">Kapat</button>
          <button class="btn btn-danger btn-xs btn-close-app" data-pid="${a.pid}" data-hwnd="${a.hwnd}" data-name="${escapeHtml(a.name)}" data-force="1" title="Yanıt vermeyen uygulamayı zorla sonlandır">Zorla</button>
        </div>
      </div>`).join("");
    box.querySelectorAll(".btn-close-app").forEach((btn) => btn.addEventListener("click", async () => {
      const res = await apiPost("/api/apps/close", {
        pid: Number(btn.dataset.pid),
        hwnd: Number(btn.dataset.hwnd),
        force: btn.dataset.force === "1",
      });
      setStatus(res.ok ? `${btn.dataset.name} kapatıldı.` : (res.error || "Uygulama kapatılamadı."));
      setTimeout(loadRunningApps, 380);
    }));
  } catch {}
}

// --- APP SETTINGS & LIVE THEME ENGINE ---
function applyThemeAccent(hex) {
  const c = /^#[0-9a-f]{6}$/i.test(hex || "") ? hex : "#00e664";
  state.accentColor = c;
  const r = parseInt(c.slice(1, 3), 16), g = parseInt(c.slice(3, 5), 16), b = parseInt(c.slice(5, 7), 16);
  const root = document.documentElement.style;
  root.setProperty("--green", c);
  root.setProperty("--green-bright", c);
  root.setProperty("--green-dim", `rgba(${r}, ${g}, ${b}, 0.16)`);
  root.setProperty("--green-glow", `rgba(${r}, ${g}, ${b}, 0.24)`);
  document.querySelectorAll(".theme-swatch").forEach((s) => s.classList.toggle("active", (s.dataset.accent || "").toLowerCase() === c.toLowerCase()));
  if ($("inpAccentColorPicker")) $("inpAccentColorPicker").value = c;
  if ($("accentHexLbl")) $("accentHexLbl").textContent = c.toUpperCase();
  paintAllSliders();
  updateBrandSubtitle();
}

function applyBackgroundSettings(bgImage, bgOpacity, bgBlur) {
  const layer = $("appBgLayer"), dim = $("appBgDim");
  if (!layer || !dim) return;
  const img = String(bgImage || "");
  const op = Math.max(20, Math.min(96, Number(bgOpacity ?? 78)));
  const bl = Math.max(0, Math.min(20, Number(bgBlur ?? 4)));
  if (img) {
    layer.style.backgroundImage = `url("${img}")`;
    layer.classList.remove("hidden");
    dim.style.background = `rgba(5, 8, 6, ${(op / 100).toFixed(2)})`;
    dim.style.backdropFilter = `blur(${bl}px)`;
    dim.style.webkitBackdropFilter = `blur(${bl}px)`;
  } else {
    layer.style.backgroundImage = "";
    layer.classList.add("hidden");
  }
  if ($("slBgOpacity")) $("slBgOpacity").value = String(op);
  if ($("bgOpLbl")) $("bgOpLbl").textContent = `%${op}`;
  if ($("slBgBlur")) $("slBgBlur").value = String(bl);
  if ($("bgBlurLbl")) $("bgBlurLbl").textContent = `${bl} px`;
}

async function loadAppSettings() {
  try {
    const s = await apiGet("/api/settings");
    state.appSettings = s;
    applyThemeAccent(s.accent || "#00e664");
    applyBackgroundSettings(s.bgImage || "", s.bgOpacity ?? 78, s.bgBlur ?? 4);
    if ($("chkPhoneAutoConnect")) $("chkPhoneAutoConnect").checked = s.phoneAutoConnect !== false;
    if (s.hostProfile) applyHostAutoAdapt(s.hostProfile);
    if (Array.isArray(s.pcNavOrder)) state.pcNavOrder = s.pcNavOrder;
    if (s.pcNavEnabled) state.pcNavEnabled = s.pcNavEnabled;
    applyPcNavLayout();
    const showSp = s.showSpotify !== false;
    setSpotifyWidgetVisible(showSp, false);
    if ($("chkSetAutostart")) $("chkSetAutostart").checked = !!s.autostart;
    if ($("selSetBrowser")) $("selSetBrowser").value = s.browser || "opera";
    if ($("btnLangTR")) $("btnLangTR").className = `btn ${state.lang === "tr" ? "btn-primary" : "btn-ghost"} btn-xs`;
    if ($("btnLangEN")) $("btnLangEN").className = `btn ${state.lang === "en" ? "btn-primary" : "btn-ghost"} btn-xs`;
    try {
      const m = await apiGet("/api/monster/status?full=0");
      if ($("setAdminStatus")) {
        $("setAdminStatus").textContent = m.isAdmin
          ? "✓ Yönetici Yetkili — Donanım EC Fan & Laptop RGB Aktif"
          : "Standart Kullanıcı (Fan & RGB için sağ üstten Yönetici Yetkisi aç)";
        $("setAdminStatus").className = `info-val ${m.isAdmin ? "text-green" : "text-muted"}`;
      }
      if ($("btnSetElevateAdmin")) {
        $("btnSetElevateAdmin").textContent = m.isAdmin ? "✓ Yönetici Yetkisi Aktif" : "Yönetici Yetkisi (Fan & RGB)";
        $("btnSetElevateAdmin").disabled = !!m.isAdmin;
      }
    } catch {}
  } catch {}
}

async function refreshSystemTray(full = false) {
  try {
    const snap = await apiGet(`/api/system/tray?full=${full ? "1" : "0"}`);
    state.systemTray = snap;
    renderSystemTrayUI(snap);
  } catch {}
}

const RING_CIRC = 427.26;

function switchTimerMode(mode) {
  state.timerMode = mode;
  $("btnTimerModeLock").classList.toggle("active", mode === "lock");
  $("btnTimerModeSw").classList.toggle("active", mode === "sw");
  $("btnTimerModeCd").classList.toggle("active", mode === "cd");
  $("timerPaneLock").classList.toggle("hidden", mode !== "lock");
  $("timerPaneSw").classList.toggle("hidden", mode !== "sw");
  $("timerPaneCd").classList.toggle("hidden", mode !== "cd");
}

function setPcLockTimerAction(act) {
  state.lockTimerAction = act === "shutdown" ? "shutdown" : "lock";
  const isShut = state.lockTimerAction === "shutdown";
  if ($("btnLockActLock")) $("btnLockActLock").classList.toggle("active", !isShut);
  if ($("btnLockActShutdown")) $("btnLockActShutdown").classList.toggle("active", isShut);
  if ($("lockTimerDesc")) {
    $("lockTimerDesc").textContent = isShut
      ? "Süre bitince bilgisayar doğrudan kapatılır (⏻ Shutdown) · Tek tıkla iptal edilebilir"
      : "Süre bitince ekran kilitlenir (🔒 Lock) · İptal şifre korumalıdır";
  }
  if ($("btnStartLockTimer")) {
    $("btnStartLockTimer").textContent = isShut ? "⏻ PC Kapat Başlat" : "▶ Kilit Başlat";
  }
  if (!state.lockTimerActive && $("lockRingSub")) {
    $("lockRingSub").textContent = isShut ? "PC KAPATMA" : "EKRAN KİLİDİ";
  }
}

function renderLockTimerUI(lt) {
  if (!lt) return;
  state.lockTimerActive = !!lt.active;
  const act = lt.action === "shutdown" ? "shutdown" : "lock";
  state.activeLockTimerAction = act;
  const isShut = act === "shutdown";
  $("lockTimerDisplay").textContent = lt.formatted || "00:00";
  $("lockTimerStateBadge").textContent = lt.active
    ? (isShut ? "⏻ PC Kapatma Aktif" : "🔒 Kilit Geri Sayımı Aktif")
    : "Hazır";
  $("lockTimerStateBadge").className = lt.active ? "badge-ready" : "badge-cat";
  $("lockTimerTopBadge").classList.toggle("hidden", !lt.active);
  $("lockTimerTopBadge").classList.toggle("danger", lt.active && isShut);
  $("lockTimerTopBadge").classList.toggle("green", !(lt.active && isShut));
  if ($("lockTimerTopLabel")) $("lockTimerTopLabel").textContent = isShut ? "⏻ Kapat" : "Kilit";
  $("lockTimerTopText").textContent = lt.formatted || "00:00";
  if ($("lockRingSub")) {
    $("lockRingSub").textContent = lt.active
      ? (isShut ? "PC KAPANIYOR" : "KİLİT AKTİF")
      : (state.lockTimerAction === "shutdown" ? "PC KAPATMA" : "EKRAN KİLİDİ");
  }
  if ($("lockRingProg")) {
    const frac = lt.active && lt.totalSeconds > 0 ? Math.max(0, Math.min(1, lt.remainingSeconds / lt.totalSeconds)) : 1;
    $("lockRingProg").style.strokeDashoffset = String(RING_CIRC * (1 - frac));
    $("lockRingProg").style.stroke = (lt.active && isShut) ? "#ff4d6d" : "";
  }
}

// --- STOPWATCH (SÜRE TUTMA + TUR KAYDI) ---
function formatStopwatch(ms) {
  const totalCs = Math.floor(ms / 10);
  const cs = totalCs % 100;
  const totalSec = Math.floor(totalCs / 100);
  const sec = totalSec % 60;
  const mins = Math.floor(totalSec / 60);
  return `${String(mins).padStart(2, "0")}:${String(sec).padStart(2, "0")}.${String(cs).padStart(2, "0")}`;
}

function renderStopwatchUI() {
  const nowElapsed = state.swRunning ? state.swElapsedMs + (performance.now() - state.swStartTs) : state.swElapsedMs;
  if ($("swDisplay")) $("swDisplay").textContent = formatStopwatch(nowElapsed);
  if ($("swRingSub")) $("swRingSub").textContent = state.swRunning ? `ÇALIŞIYOR · TUR ${state.swLaps.length}` : (nowElapsed > 0 ? "DURAKLATILDI" : "KRONOMETRE");
  if ($("swRingProg")) {
    const frac = ((nowElapsed / 1000) % 60) / 60;
    $("swRingProg").style.strokeDashoffset = String(RING_CIRC * (1 - frac));
  }
}

function toggleStopwatch() {
  if (state.swRunning) {
    state.swElapsedMs += performance.now() - state.swStartTs;
    state.swRunning = false;
    clearInterval(state.swInterval);
    $("btnSwStartPause").textContent = "▶ Devam Et";
  } else {
    state.swStartTs = performance.now();
    state.swRunning = true;
    state.swInterval = setInterval(renderStopwatchUI, 50);
    $("btnSwStartPause").textContent = "⏸ Duraklat";
  }
  renderStopwatchUI();
}

function recordStopwatchLap() {
  const nowElapsed = state.swRunning ? state.swElapsedMs + (performance.now() - state.swStartTs) : state.swElapsedMs;
  if (nowElapsed <= 0) return;
  const prev = state.swLaps.length ? state.swLaps[0].total : 0;
  state.swLaps.unshift({ idx: state.swLaps.length + 1, total: nowElapsed, split: nowElapsed - prev });
  $("swLapList").innerHTML = state.swLaps.map((l) => `
    <div class="sw-lap-item">
      <span>Tur #${l.idx}</span>
      <span>+${formatStopwatch(l.split)}</span>
      <strong>${formatStopwatch(l.total)}</strong>
    </div>`).join("");
  renderStopwatchUI();
}

function resetStopwatch() {
  state.swRunning = false;
  clearInterval(state.swInterval);
  state.swElapsedMs = 0;
  state.swLaps = [];
  $("btnSwStartPause").textContent = "▶ Başlat";
  $("swLapList").innerHTML = `<div class="text-muted" style="font-size:11px;">Tur kaydetmek için kronometre çalışırken "Tur"a bas.</div>`;
  renderStopwatchUI();
}

// --- GENERAL COUNTDOWN ALARM (DOES NOT LOCK PC!) ---
function formatMmSs(sec) {
  const s = Math.max(0, Math.round(sec));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return h > 0 ? `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

function playAlarmChime() {
  try {
    const ctx = ensureWebAudio();
    [587.33, 783.99, 1046.5].forEach((freq, i) => {
      const osc = ctx.createOscillator(), g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, ctx.currentTime + i * 0.18);
      g.gain.setValueAtTime(0.001, ctx.currentTime + i * 0.18);
      g.gain.exponentialRampToValueAtTime(0.2, ctx.currentTime + i * 0.18 + 0.04);
      g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.18 + 0.42);
      osc.connect(g).connect(ctx.destination);
      osc.start(ctx.currentTime + i * 0.18);
      osc.stop(ctx.currentTime + i * 0.18 + 0.45);
    });
  } catch {}
}

function renderCountdownUI() {
  if ($("cdDisplay")) $("cdDisplay").textContent = formatMmSs(state.cdRemSec);
  if ($("cdRingSub")) $("cdRingSub").textContent = state.cdRunning ? "SAYAÇ AKTİF" : (state.cdRemSec === 0 ? "SÜRE DOLDU!" : "GERİ SAYAÇ");
  if ($("cdRingProg")) {
    const frac = state.cdTotalSec > 0 ? Math.max(0, Math.min(1, state.cdRemSec / state.cdTotalSec)) : 0;
    $("cdRingProg").style.strokeDashoffset = String(RING_CIRC * (1 - frac));
  }
}

function toggleCountdown() {
  if (state.cdRunning) {
    state.cdRunning = false;
    clearInterval(state.cdInterval);
    $("btnCdStartPause").textContent = "▶ Devam Et";
    renderCountdownUI();
    return;
  }
  if (state.cdRemSec <= 0 || state.cdRemSec === state.cdTotalSec) {
    const hrs = Math.max(0, Math.min(10, Number($("inpCdHr")?.value) || 0));
    const mins = Math.max(0, Math.min(59, Number($("inpCdMin").value) || 0));
    const secs = Math.max(0, Math.min(59, Number($("inpCdSec").value) || 0));
    const tot = hrs * 3600 + mins * 60 + secs;
    if (tot < 1) { setStatus("Sayaç için en az 1 saniye girmelisin."); return; }
    state.cdTotalSec = tot;
    state.cdRemSec = tot;
  }
  state.cdRunning = true;
  $("btnCdStartPause").textContent = "⏸ Duraklat";
  renderCountdownUI();
  state.cdInterval = setInterval(() => {
    state.cdRemSec = Math.max(0, state.cdRemSec - 1);
    renderCountdownUI();
    if (state.cdRemSec <= 0) {
      state.cdRunning = false;
      clearInterval(state.cdInterval);
      $("btnCdStartPause").textContent = "▶ Başlat";
      playAlarmChime();
      showBottomRightToast({ title: "⏰ Geri Sayaç Tamamlandı!", message: "Belirlediğin süre doldu (ekran kilitlenmedi).", level: "info" });
      apiPost("/api/notifications/push", { title: "⏰ Geri Sayaç Tamamlandı", message: "Sayaç süresi doldu.", category: "system", level: "info", showPopup: false }).then(renderNotificationsUI).catch(() => {});
      setStatus("⏰ Geri sayaç süresi doldu!");
    }
  }, 1000);
}

function resetCountdown() {
  state.cdRunning = false;
  clearInterval(state.cdInterval);
  const hrs = Math.max(0, Math.min(10, Number($("inpCdHr")?.value) || 0));
  const mins = Math.max(0, Math.min(59, Number($("inpCdMin").value) || 0));
  const secs = Math.max(0, Math.min(59, Number($("inpCdSec").value) || 0));
  state.cdTotalSec = Math.max(1, hrs * 3600 + mins * 60 + secs);
  state.cdRemSec = state.cdTotalSec;
  $("btnCdStartPause").textContent = "▶ Başlat";
  renderCountdownUI();
}

function openLockCancelModal() {
  if (!state.lockTimerActive) {
    setStatus("Şu an çalışan bir zamanlayıcı yok.");
    return;
  }
  $("inpLockCancelPwd").value = "";
  $("lockCancelError").classList.add("hidden");
  $("lockCancelError").textContent = "";
  $("lockCancelModal").classList.remove("hidden");
  setTimeout(() => $("inpLockCancelPwd").focus(), 40);
}

function closeLockCancelModal() {
  $("lockCancelModal").classList.add("hidden");
  if ($("phoneUnlockWaitMsg")) $("phoneUnlockWaitMsg").classList.add("hidden");
  if (state.phoneUnlockPoll) { clearInterval(state.phoneUnlockPoll); state.phoneUnlockPoll = null; }
}

const PHONE_TAB_META = {
  system:  { icon: "📊", label: "Sistem, Hava Durumu, Ses & Zamanlayıcı" },
  phone:   { icon: "📱", label: "Cep (Notlar, Pomodoro, Su/Alışkanlık, Harcama & Araçlar)" },
  games:   { icon: "🎮", label: "Oyun (LoL & CS2 Oto Kabul, Şampiyon Seçimi & ARAM)" },
  devices: { icon: "🔌", label: "Donanım (Blic T60 RGB, Laptop RGB & Fare Makro)" },
  monster: { icon: "👁️", label: "Monster (Fan Modları, Güç Profili & 144Hz)" },
  apps:    { icon: "🪟", label: "Uygulama (Ara/Aç, Kapat & Kullanım Süreleri)" },
  series:  { icon: "🎬", label: "Sosyal Medya (Diziler & YouTube Kanalları)" },
  mail:    { icon: "📧", label: "Maillerim Özel Kutusu" },
  connect: { icon: "🔗", label: "PC Bağlantısı & Mobil Tema" },
};

function renderPhoneTabsEditor() {
  const box = $("phoneTabsConfigList");
  if (!box) return;
  const order = state.phoneTabsOrder || ["system", "phone", "games", "devices", "monster", "apps", "series", "mail"];
  const enabled = state.phoneTabsEnabled || {};
  box.innerHTML = order.map((key, idx) => {
    const meta = PHONE_TAB_META[key] || { icon: "•", label: key };
    const isOn = enabled[key] !== false;
    return `
      <div class="phone-tab-row">
        <div class="phone-tab-row-left">
          <span>${meta.icon}</span>
          <span>${escapeHtml(meta.label)}</span>
        </div>
        <div class="phone-tab-order-btns">
          <button type="button" class="tab-ord-btn phone-tab-up" data-idx="${idx}" ${idx === 0 ? "disabled" : ""} title="Yukarı taşı">▲</button>
          <button type="button" class="tab-ord-btn phone-tab-dn" data-idx="${idx}" ${idx === order.length - 1 ? "disabled" : ""} title="Aşağı taşı">▼</button>
          <label class="switch" style="margin-left:4px;"><input type="checkbox" class="chk-phone-tab" data-tab="${key}" ${isOn ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>
      </div>`;
  }).join("");

  box.querySelectorAll(".phone-tab-up").forEach((b) => b.addEventListener("click", () => {
    const i = Number(b.dataset.idx);
    if (i > 0) {
      const arr = [...state.phoneTabsOrder];
      [arr[i - 1], arr[i]] = [arr[i], arr[i - 1]];
      state.phoneTabsOrder = arr;
      renderPhoneTabsEditor();
      savePhoneLayoutFromUI();
    }
  }));
  box.querySelectorAll(".phone-tab-dn").forEach((b) => b.addEventListener("click", () => {
    const i = Number(b.dataset.idx);
    if (i < state.phoneTabsOrder.length - 1) {
      const arr = [...state.phoneTabsOrder];
      [arr[i + 1], arr[i]] = [arr[i], arr[i + 1]];
      state.phoneTabsOrder = arr;
      renderPhoneTabsEditor();
      savePhoneLayoutFromUI();
    }
  }));
  box.querySelectorAll(".chk-phone-tab").forEach((chk) => chk.addEventListener("change", () => {
    state.phoneTabsEnabled[chk.dataset.tab] = chk.checked;
    savePhoneLayoutFromUI();
  }));
}

function syncPhoneModulesUI(mods) {
  const m = mods || {};
  let active = 0, total = 0;
  document.querySelectorAll(".chk-phone-mod").forEach((chk) => {
    total++;
    const on = m[chk.dataset.mod] !== false;
    chk.checked = on;
    if (on) active++;
  });
  if ($("phoneActiveModsCount")) $("phoneActiveModsCount").textContent = `${active} / ${total}`;
}

async function loadPhoneWorkspaceData() {
  try {
    const info = await apiGet("/api/phone/info");
    state.phoneMobileUrl = info.mobileUrl || "";
    $("phoneUrlText").textContent = info.mobileUrl;
    $("phonePinCode").textContent = info.pairPin;
    $("phoneQrImg").src = `https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(info.mobileUrl)}`;
    $("phoneConnStatus").textContent = info.phoneOnline ? `Bağlı: ${info.phoneDevice || "Telefon"} ✓` : "Telefon Bekleniyor";
    $("phoneConnStatus").className = info.phoneOnline ? "badge-ready" : "badge-cat";
    if (info.modules) syncPhoneModulesUI(info.modules);
    if (Array.isArray(info.tabsOrder) && info.tabsOrder.length) state.phoneTabsOrder = info.tabsOrder;
    if (info.tabsEnabled) state.phoneTabsEnabled = { ...state.phoneTabsEnabled, ...info.tabsEnabled };
    renderPhoneTabsEditor();
  } catch {}
}

async function savePhoneLayoutFromUI() {
  const phoneModules = {};
  document.querySelectorAll(".chk-phone-mod").forEach((chk) => {
    phoneModules[chk.dataset.mod] = chk.checked;
  });
  const res = await apiPost("/api/settings", {
    phoneModules,
    phoneTabsOrder: state.phoneTabsOrder,
    phoneTabsEnabled: state.phoneTabsEnabled,
  });
  syncPhoneModulesUI(res.phoneModules || phoneModules);
  setStatus("✓ Telefon alt sekme sırası ve modülleri güncellendi — telefonuna anında yansıyacak!");
}

const savePhoneModulesFromUI = savePhoneLayoutFromUI;

async function requestPhoneBiometricUnlock() {
  await apiPost("/api/phone/request-unlock", { reason: "Ekran Kilidi Zamanlayıcısını İptal Et" });
  $("phoneUnlockWaitMsg").classList.remove("hidden");
  setStatus("Telefonuna parmak izi / yüz tanıma onayı gönderildi!");
  if (state.phoneUnlockPoll) clearInterval(state.phoneUnlockPoll);
  state.phoneUnlockPoll = setInterval(async () => {
    try {
      const lt = await apiGet("/api/system/lock-timer");
      renderLockTimerUI(lt);
      if (!lt.active) {
        closeLockCancelModal();
        setStatus("✓ Telefondan biyometrik onay alındı — zamanlayıcı iptal edildi!");
      }
    } catch {}
  }, 800);
}

async function submitLockCancelPassword() {
  const pwd = $("inpLockCancelPwd").value;
  const res = await apiPost("/api/system/lock-timer/cancel", { password: pwd });
  renderLockTimerUI(res);
  if (res.ok) {
    closeLockCancelModal();
    setStatus(res.message || "Zamanlayıcı iptal edildi.");
  } else {
    $("lockCancelError").textContent = res.error || "Hatalı şifre!";
    $("lockCancelError").classList.remove("hidden");
    $("inpLockCancelPwd").select();
  }
}

function setSpotifyWidgetVisible(show, saveToServer = true) {
  const vis = !!show;
  state.spotifyVisible = vis;
  if ($("spotifyCornerWidget")) $("spotifyCornerWidget").classList.toggle("hidden", !vis);
  if ($("chkSetShowSpotify")) $("chkSetShowSpotify").checked = vis;
  const sysBtn = $("btnSysSpotifyToggle");
  if (sysBtn) {
    sysBtn.textContent = vis ? "🎵 Kısayolu Gizle" : "🎵 Kısayolu Aç";
    sysBtn.classList.toggle("btn-primary", !vis);
    sysBtn.classList.toggle("btn-ghost", vis);
  }
  if (saveToServer) {
    apiPost("/api/settings", { showSpotify: vis }).catch(() => {});
  }
}

// --- FREELY DRAGGABLE & LOCKABLE IN-APP SPOTIFY CONTROLLER ---
function initDraggableSpotifyWidget() {
  const el = $("spotifyCornerWidget");
  const handle = $("spDragHandle");
  const resizer = $("spResizeHandle");
  const sizeBtn = $("btnSpSize");
  const lockBtn = $("btnSpLock");
  const hideBtn = $("btnSpHide");
  if (!el || !handle) return;

  const applySpLockUI = (locked) => {
    state.spLocked = !!locked;
    el.classList.toggle("sp-locked", state.spLocked);
    if (lockBtn) {
      lockBtn.textContent = state.spLocked ? "🔒" : "🔓";
      lockBtn.title = state.spLocked
        ? "Kilitli (Açmak ve serbestçe her yere taşımak için tıkla)"
        : "Serbest Mod (İstediğin yere sürükle, sabitlemek için kilitle)";
    }
    try { localStorage.setItem("meleven_spotify_locked", state.spLocked ? "1" : "0"); } catch {}
  };
  try { applySpLockUI(localStorage.getItem("meleven_spotify_locked") === "1"); } catch {}
  if (lockBtn) {
    lockBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      applySpLockUI(!state.spLocked);
      setStatus(state.spLocked
        ? "🔒 Spotify kutusu mevcut yerine sabitlendi."
        : "🔓 Spotify kilidi açıldı — artık ekranın istediğin her yerine taşıyabilirsin!");
    });
  }
  if (hideBtn) {
    hideBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      setSpotifyWidgetVisible(false, true);
      setStatus("Spotify kısayolu gizlendi — Sistem'deki '🎵 Kısayolu Aç' butonundan geri açabilirsin.");
    });
  }

  const pad = 8, topMin = 8, bottomMin = 8;
  const clampPos = (x, y) => {
    const maxL = Math.max(pad, window.innerWidth - (el.offsetWidth || 260) - pad);
    const maxT = Math.max(topMin, window.innerHeight - (el.offsetHeight || 110) - bottomMin);
    return {
      x: Math.max(pad, Math.min(maxL, Math.round(x))),
      y: Math.max(topMin, Math.min(maxT, Math.round(y))),
    };
  };

  const placeAt = (x, y, animate = false, save = false) => {
    const pos = clampPos(x, y);
    state.spPos = pos;
    el.classList.toggle("snapping", animate);
    el.style.left = `${pos.x}px`;
    el.style.top = `${pos.y}px`;
    el.style.right = "auto";
    el.style.bottom = "auto";
    if (save) {
      try { localStorage.setItem("meleven_spotify_pos", JSON.stringify(pos)); } catch {}
    }
    if (animate) setTimeout(() => el.classList.remove("snapping"), 250);
  };

  const placeDefaultCorner = (animate = false) => {
    const x = Math.max(12, window.innerWidth - (el.offsetWidth || 260) - 14);
    const y = Math.max(66, window.innerHeight - (el.offsetHeight || 110) - 42);
    placeAt(x, y, animate, true);
  };

  const applySpSize = (mode, customW = null) => {
    state.spSizeMode = mode;
    el.classList.remove("size-sm", "size-lg");
    if (customW) {
      el.style.width = `${Math.max(215, Math.min(410, Math.round(customW)))}px`;
      if (sizeBtn) sizeBtn.textContent = "↔";
    } else {
      el.style.width = "";
      if (mode === "sm") el.classList.add("size-sm");
      else if (mode === "lg") el.classList.add("size-lg");
      if (sizeBtn) sizeBtn.textContent = mode === "sm" ? "S" : mode === "lg" ? "L" : "M";
    }
    try { localStorage.setItem("meleven_spotify_size", JSON.stringify({ mode, customW })); } catch {}
    requestAnimationFrame(() => {
      if (state.spPos) placeAt(state.spPos.x, state.spPos.y, false, false);
      else placeDefaultCorner(false);
    });
  };

  // Restore saved size & free x/y position cleanly
  try {
    const savedPos = JSON.parse(localStorage.getItem("meleven_spotify_pos") || "null");
    if (savedPos && Number.isFinite(savedPos.x) && Number.isFinite(savedPos.y)) {
      state.spPos = savedPos;
    }
    const savedSz = JSON.parse(localStorage.getItem("meleven_spotify_size") || "null");
    if (savedSz) applySpSize(savedSz.mode || "md", savedSz.customW || null);
    else if (state.spPos) placeAt(state.spPos.x, state.spPos.y, false, false);
    else placeDefaultCorner(false);
  } catch {
    placeDefaultCorner(false);
  }

  if (sizeBtn) {
    sizeBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const next = state.spSizeMode === "sm" ? "md" : state.spSizeMode === "md" ? "lg" : "sm";
      applySpSize(next, null);
      const labels = { sm: "Küçük", md: "Orta", lg: "Büyük" };
      setStatus(`Spotify boyutu: ${labels[next]}`);
    });
  }

  let dragging = false, offX = 0, offY = 0;
  let resizing = false, resStartX = 0, resStartW = 280;

  handle.addEventListener("mousedown", (e) => {
    if (state.spLocked || e.target.closest("button")) return;
    e.preventDefault();
    const rect = el.getBoundingClientRect();
    dragging = true;
    offX = e.clientX - rect.left;
    offY = e.clientY - rect.top;
    el.classList.remove("snapping");
    el.classList.add("dragging");
  });

  if (resizer) {
    resizer.addEventListener("mousedown", (e) => {
      if (state.spLocked) return;
      e.preventDefault();
      e.stopPropagation();
      resizing = true;
      resStartX = e.clientX;
      resStartW = el.getBoundingClientRect().width;
      el.classList.remove("size-sm", "size-lg", "snapping");
    });
  }

  window.addEventListener("mousemove", (e) => {
    if (dragging) {
      placeAt(e.clientX - offX, e.clientY - offY, false, false);
    } else if (resizing) {
      const nw = Math.max(215, Math.min(410, resStartW + (e.clientX - resStartX)));
      el.style.width = `${Math.round(nw)}px`;
    }
  });

  window.addEventListener("mouseup", () => {
    if (dragging) {
      dragging = false;
      el.classList.remove("dragging");
      const r = el.getBoundingClientRect();
      placeAt(r.left, r.top, false, true);
    }
    if (resizing) {
      resizing = false;
      applySpSize("custom", el.getBoundingClientRect().width);
    }
  });

  window.addEventListener("resize", () => {
    if (state.spPos) placeAt(state.spPos.x, state.spPos.y, false, false);
    else placeDefaultCorner(false);
  });
  el._snapReset = () => { applySpSize("md", null); placeDefaultCorner(true); };
}

function renderSpotifyUI(sp) {
  if (!sp) return;
  state.spotify = sp;
  $("spLiveDot").classList.toggle("playing", !!sp.playing);
  $("spTrackTitle").textContent = sp.track || (sp.running ? "Duraklatıldı" : "Spotify Kapalı");
  $("spTrackTitle").title = sp.rawTitle || sp.track || "Spotify";
  $("spArtistName").textContent = sp.artist || (sp.running ? "Spotify Hazır" : "Açmak için 'Aç'a tıkla");
  $("spPlayIcon").innerHTML = sp.playing
    ? `<path d="M6 5h4v14H6zm8 0h4v14h-4z"/>`
    : `<path d="M8 5v14l11-7z"/>`;
  if (document.activeElement !== $("sliderSpVol")) {
    const v = sp.muted ? 0 : (sp.volume ?? 100);
    $("sliderSpVol").value = v;
    $("labelSpVol").textContent = `${v}%`;
    paintSlider($("sliderSpVol"));
  }
}

async function loadSpotifyState() {
  try { renderSpotifyUI(await apiGet("/api/spotify/state")); } catch {}
}

// --- APP USAGE / SCREEN TIME (DAILY / WEEKLY / MONTHLY!) ---
function setUsagePeriod(period) {
  state.usagePeriod = period;
  if ($("btnUsageDay")) $("btnUsageDay").classList.toggle("active", period === "day");
  if ($("btnUsageWeek")) $("btnUsageWeek").classList.toggle("active", period === "week");
  if ($("btnUsageMonth")) $("btnUsageMonth").classList.toggle("active", period === "month");
  const kpiTitles = { day: "GÜNLÜK TOPLAM SÜRE", week: "HAFTALIK TOPLAM (7 GÜN)", month: "AYLIK TOPLAM (30 GÜN)" };
  if ($("usagePeriodKpiLabel")) $("usagePeriodKpiLabel").textContent = kpiTitles[period] || "TOPLAM SÜRE";
  loadUsageSnapshot();
}

async function loadUsageSnapshot() {
  try {
    const data = await apiGet(`/api/usage?period=${encodeURIComponent(state.usagePeriod || "day")}`);
    $("usageTotalHero").textContent = data.totalFormatted || "0 sn";
    $("usageActiveHero").textContent = data.currentApp?.name || "--";
    $("usageKpiTotal").textContent = data.totalFormatted || "0 sn";
    $("usageKpiCount").textContent = String(data.appCount || 0);
    $("usageKpiTop").textContent = data.apps?.[0] ? `${data.apps[0].name} (${data.apps[0].formatted})` : "—";
    if ($("usageListTitle")) $("usageListTitle").textContent = `UYGULAMA BAZLI EKRAN SÜRESİ — ${(data.periodLabel || "GÜNLÜK").toUpperCase()}`;

    const box = $("usageAppList");
    if (!data.apps || !data.apps.length) {
      box.innerHTML = `<div class="text-muted" style="font-size:12px;">Henüz uygulama süresi kaydedilmedi.</div>`;
      return;
    }
    const maxSec = Math.max(1, data.apps[0].seconds);
    box.innerHTML = data.apps.map((a) => `
      <div class="usage-row ${a.isActive ? "active-app" : ""}">
        <div class="usage-row-top">
          <div class="usage-name-wrap">
            ${a.isActive ? `<span class="usage-active-dot" title="Şu an aktif"></span>` : ""}
            <span class="usage-name">${escapeHtml(a.name)}</span>
          </div>
          <span class="usage-time">${escapeHtml(a.formatted)}</span>
        </div>
        <div class="usage-bar"><div class="usage-bar-fill" style="width:${Math.max(2, Math.round((a.seconds / maxSec) * 100))}%;"></div></div>
        <div class="usage-row-sub">
          <span class="usage-title-clip" title="${escapeHtml(a.lastTitle || a.key)}">${escapeHtml(a.lastTitle || a.key)}</span>
          <span>%${a.percent} · Toplam: ${escapeHtml(a.totalFormatted)}</span>
        </div>
      </div>`).join("");
  } catch {}
}

// --- WATCHED TV SERIES TRACKER ---
// --- LIVE WEATHER (OPEN-METEO) ---
const WX_ICONS = { sun: "☀", partly: "⛅", cloud: "☁", fog: "🌫", rain: "🌧", snow: "❄", storm: "⛈" };

function renderWeatherUI(w) {
  if (!w) return;
  const ico = WX_ICONS[w.icon] || "⛅";
  if ($("trayWeatherMini")) $("trayWeatherMini").textContent = w.tempC !== null && w.tempC !== undefined ? `${ico} ${Math.round(w.tempC)}°C` : `${ico} --°C`;
  if (!$("wxTemp")) return;
  $("wxIconBox").textContent = ico;
  $("wxTemp").textContent = w.tempC !== null && w.tempC !== undefined ? `${w.tempC}°C` : "--°C";
  $("wxCityName").textContent = w.country ? `${w.city}, ${w.country}` : (w.city || "Şehir");
  $("wxCond").textContent = w.condition || "--";
  $("wxMeta").textContent = `Hissedilen ${w.feelsLikeC ?? "--"}°C · Nem %${w.humidity ?? 0} · Rüzgar ${w.windKmh ?? 0} km/s`;
  const row = $("wxForecastRow");
  row.innerHTML = (w.forecast || []).map((d) => `
    <div class="wx-day">
      <div class="wx-day-name">${escapeHtml(d.day)}</div>
      <div class="wx-day-ico">${WX_ICONS[d.icon] || "⛅"}</div>
      <div class="wx-day-temps">${d.maxC}°<span>${d.minC}°</span></div>
    </div>`).join("");
}

async function loadWeather(force = false) {
  try { renderWeatherUI(await apiGet(`/api/weather?force=${force ? "1" : "0"}`)); } catch {}
}

function renderLaptopKbdDeckPreview() {
  const deck = $("lapVisualDeck");
  if (!deck) return;
  const mode = $("selLapKbdMode")?.value || "static";
  const bright = Number($("sliderLapKbdBright")?.value ?? 4) / 4;
  const hex = state.lapRgbColor || "#00e664";
  if ($("labelLapKbdHex")) $("labelLapKbdHex").textContent = hex.toUpperCase();
  if ($("labelLapKbdBright")) $("labelLapKbdBright").textContent = `${$("sliderLapKbdBright")?.value ?? 4} / 4`;
  if (mode === "off" || bright <= 0) {
    deck.style.borderColor = "#1f2e26";
    deck.style.color = "#293830";
    deck.style.boxShadow = "none";
  } else {
    const c = mode === "rainbow" ? "#00ffd5" : hex;
    deck.style.borderColor = c;
    deck.style.color = c;
    deck.style.boxShadow = `0 0 ${Math.round(28 * bright)}px ${c}55, inset 0 0 ${Math.round(18 * bright)}px ${c}28`;
  }
}

async function loadSeriesSnapshot() {
  try {
    const data = await apiGet("/api/series");
    renderSeriesUI(data);
  } catch {}
}

function renderSeriesUI(data) {
  if (!data) return;
  $("seriesLastUpd").textContent = data.refreshing ? "Güncelleniyor..." : (data.lastUpdated || "--");
  const box = $("seriesCardsGrid");
  const list = data.series || [];
  if (!list.length) {
    box.innerHTML = `<div class="card text-muted">Takip edilen dizi yok. Aşağıdan ekleyebilirsin.</div>`;
    return;
  }
  box.innerHTML = list.map((s) => `
    <div class="card accent-card">
      <div class="series-card-head">
        <div>
          <div class="series-title">${escapeHtml(s.title)}</div>
          <div class="series-meta">
            <span class="badge-cat">${escapeHtml(s.channel)}</span>
            <span>${escapeHtml(s.scheduleLabel || "")}</span>
            ${s.countdownText ? `<span class="series-countdown ${s.isTonight ? "tonight" : ""}">${escapeHtml(s.countdownText)}</span>` : ""}
          </div>
          <div class="control-desc" style="margin-top:6px;">${escapeHtml(s.summary || "")}</div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          ${s.officialUrl ? `<button type="button" class="btn btn-ghost btn-xs opera-link-btn" data-url="${escapeHtml(s.officialUrl)}">Kanal (Opera) ↗</button>` : ""}
          <button type="button" class="btn btn-danger btn-xs series-del" data-id="${escapeHtml(s.id)}">Sil</button>
        </div>
      </div>
      <div class="yt-video-grid">
        ${(s.news && s.news.length)
          ? s.news.map((n) => `
              <div class="yt-video-card opera-link-btn" data-url="${escapeHtml(n.link)}">
                <div class="yt-thumb-wrap">
                  ${n.thumbnail ? `<img class="yt-thumb" src="${escapeHtml(n.thumbnail)}" alt="Fragman" loading="lazy" />` : ""}
                  <span class="yt-badge">YT</span>
                  ${n.duration ? `<span class="yt-dur">${escapeHtml(n.duration)}</span>` : ""}
                </div>
                <div class="news-body">
                  <div class="news-headline">${escapeHtml(n.title)}</div>
                  <div class="news-source">${escapeHtml(n.source)} · ${escapeHtml(n.timeAgo)}</div>
                  <span class="notif-link-hint">YouTube'da İzle (Opera) ▶</span>
                </div>
              </div>`).join("")
          : `<div class="text-muted" style="font-size:11.5px;padding:6px 2px;">YouTube fragmanları taranıyor... "Gelişmeleri Yenile"ye basabilirsin.</div>`
        }
      </div>
    </div>`).join("");

  box.querySelectorAll(".opera-link-btn").forEach((el) => el.addEventListener("click", () => openInOpera(el.dataset.url)));

  box.querySelectorAll(".ep-dec").forEach((b) => b.addEventListener("click", async () => {
    renderSeriesUI(await apiPost("/api/series/episode", { id: b.dataset.id, episode: Math.max(0, Number(b.dataset.ep) - 1) }));
  }));
  box.querySelectorAll(".ep-inc").forEach((b) => b.addEventListener("click", async () => {
    renderSeriesUI(await apiPost("/api/series/episode", { id: b.dataset.id, episode: Number(b.dataset.ep) + 1 }));
  }));
  box.querySelectorAll(".series-del").forEach((b) => b.addEventListener("click", async () => {
    renderSeriesUI(await apiPost("/api/series/remove", { id: b.dataset.id }));
    setStatus("Dizi takip listesinden kaldırıldı.");
  }));
}

// --- NOTIFICATION CENTER & BOTTOM-RIGHT LOW BATTERY TOASTS ---
function showBottomRightToast(item) {
  const stack = $("toastStack");
  if (!stack || !item) return;
  const el = document.createElement("div");
  el.className = `m11-toast lvl-${item.level || "info"}${item.link ? " clickable" : ""}`;
  const batBar = (item.batteryPercent !== null && item.batteryPercent !== undefined)
    ? `<div class="toast-bat-bar"><div class="toast-bat-fill" style="width:${Math.max(4, Math.min(100, item.batteryPercent))}%;"></div></div>`
    : "";
  const linkHint = item.link ? `<div class="notif-link-hint">Tıkla · Opera'da Aç ↗</div>` : "";
  el.innerHTML = `
    <div class="toast-head">
      <span class="toast-title">${escapeHtml(item.title)}</span>
      <button type="button" class="toast-close" title="Kapat">✕</button>
    </div>
    <div class="toast-msg">${escapeHtml(item.message)}</div>
    ${batBar}${linkHint}`;
  el.querySelector(".toast-close").addEventListener("click", (e) => { e.stopPropagation(); el.remove(); });
  if (item.link) el.addEventListener("click", () => { openInOpera(item.link); el.remove(); });
  stack.appendChild(el);
  while (stack.children.length > 4) stack.firstChild.remove();
  setTimeout(() => { if (el.parentNode) el.remove(); }, 7500);
}

function renderNotificationsUI(data) {
  if (!data) return;
  const unread = Number(data.unreadCount || 0);
  const badge = $("notifUnreadBadge");
  badge.textContent = unread > 99 ? "99+" : String(unread);
  badge.classList.toggle("hidden", unread === 0);

  if (data.threshold) {
    if ($("selBatAlertThresh")) $("selBatAlertThresh").value = String(data.threshold);
    if ($("selBatAlertThreshSettings")) $("selBatAlertThreshSettings").value = String(data.threshold);
  }

  const items = data.items || [];
  // Trigger bottom-right toast for newly arrived notifications!
  const nowSec = Date.now() / 1000;
  items.forEach((it) => {
    if (!state.seenNotifIds.has(it.id)) {
      state.seenNotifIds.add(it.id);
      const isFresh = (nowSec - (it.createdAt || 0)) < 25;
      if (it.showPopup && (state.notifBootstrapped || (!it.read && isFresh))) {
        showBottomRightToast(it);
      }
    }
  });
  state.notifBootstrapped = true;

  const listEl = $("notifList");
  if (!items.length) {
    listEl.innerHTML = `<div class="text-muted" style="font-size:12px;padding:12px 4px;">Bildirim kutusu boş.</div>`;
    return;
  }
  listEl.innerHTML = items.map((it) => `
    <div class="notif-item ${it.read ? "" : "unread"} lvl-${escapeHtml(it.level || "info")}${it.link ? " clickable" : ""}" data-link="${escapeHtml(it.link || "")}">
      <div class="notif-item-head">
        <span class="notif-title">${escapeHtml(it.title)}</span>
        <span class="notif-time">${escapeHtml(it.time || "")}</span>
      </div>
      <div class="notif-msg">${escapeHtml(it.message)}</div>
      ${it.link ? `<span class="notif-link-hint">Siteye Git (Opera) ↗</span>` : ""}
    </div>`).join("");
  listEl.querySelectorAll(".notif-item.clickable").forEach((el) => el.addEventListener("click", () => openInOpera(el.dataset.link)));
}

async function loadNotifications() {
  try { renderNotificationsUI(await apiGet("/api/notifications")); } catch {}
}

function disarmQuickTile(tile = state.armedQuickTile) {
  if (!tile) return;
  if (tile.dataset.origHtml) tile.innerHTML = tile.dataset.origHtml;
  tile.classList.remove("tile-armed");
  if (state.armedQuickTile === tile) state.armedQuickTile = null;
}

function armQuickTile(tile) {
  if (!tile) return;
  if (state.armedQuickTile && state.armedQuickTile !== tile) disarmQuickTile(state.armedQuickTile);
  if (tile.classList.contains("tile-armed")) {
    disarmQuickTile(tile);
    return;
  }
  const action = tile.dataset.action;
  const meta = QUICK_TOOL_META[action] || { settingsDesc: "Ayarlara git", directDesc: "Direkt uygula" };
  if (!tile.dataset.origHtml) tile.dataset.origHtml = tile.innerHTML;
  tile.classList.add("tile-armed");
  state.armedQuickTile = tile;
  tile.innerHTML = `
    <div class="q-tile-inline-choices">
      <span class="q-inline-opt" role="button" data-mode="settings" title="${escapeHtml(meta.settingsDesc)}">⚙ Ayarlar</span>
      <span class="q-inline-opt direct" role="button" data-mode="direct" title="${escapeHtml(meta.directDesc)}">⚡ Direkt Yap</span>
    </div>`;
  tile.querySelectorAll(".q-inline-opt").forEach((opt) => opt.addEventListener("click", async (e) => {
    e.stopPropagation();
    const mode = opt.dataset.mode;
    disarmQuickTile(tile);
    const res = await apiPost("/api/system/action", { action, mode });
    setStatus(res.message || (mode === "settings" ? "Ayarlar açıldı." : "İşlem uygulandı."));
    setTimeout(() => refreshSystemTray(true), 700);
  }));
}

function renderSystemTrayUI(s) {
  if (!s) return;
  const bat = s.battery || {}, wifi = s.wifi || {}, mem = s.memory || {}, audio = s.masterAudio || {};

  $("trayWifiMini").textContent = wifi.connected ? `Wi-Fi %${wifi.signal}` : "Ağ";
  $("trayVolMini").textContent = audio.muted ? "Sessiz" : `Ses %${audio.volume ?? "--"}`;
  $("trayBatMini").textContent = `${bat.pluggedIn ? "⚡" : "Pil"} %${bat.percent ?? "--"}`;
  $("trayClockMini").textContent = s.timeShort || "--:--";

  $("sysDateFull").textContent = s.date || "--";
  $("sysClockFull").textContent = s.time || "--";
  $("sysUptime").textContent = s.uptime || "--";
  $("sysBatPct").textContent = bat.percent ?? "--";
  $("sysBatSub").textContent = bat.remainingText || "--";
  $("sysCpuPct").textContent = s.cpu ?? 0;
  $("sysCpuBar").style.width = `${s.cpu ?? 0}%`;
  $("sysRamPct").textContent = mem.percent ?? 0;
  $("sysRamSub").textContent = `${mem.usedGb ?? 0} / ${mem.totalGb ?? 0} GB`;
  $("sysWifiSsid").textContent = wifi.ssid || "Bağlı Değil";
  $("sysWifiSub").textContent = wifi.connected ? `Sinyal %${wifi.signal} ${wifi.speedMbps ? "· " + wifi.speedMbps : ""} · IP: ${wifi.ip}` : `IP: ${wifi.ip || "-"}`;

  if (s.lockTimer) renderLockTimerUI(s.lockTimer);

  // Connected Device Batteries Panel — ONLY actively connected devices (plus Laptop battery)
  const batItems = [
    ...(bat.hasBattery ? [{ name: "Laptop Ana Pili", pct: bat.percent ?? 100, sub: bat.remainingText || "Sistem Pili" }] : []),
    ...(s.bluetoothDevices || [])
      .filter((b) => b.connected && b.batteryPercent !== null && b.batteryPercent !== undefined)
      .map((b) => ({ name: b.name, pct: b.batteryPercent, sub: b.batteryPercent <= 20 ? "Bağlı · Şarjı Azalıyor!" : "Bağlı · Bluetooth Pil" })),
  ];
  $("deviceBatteriesGrid").innerHTML = batItems.map((item) => {
    const tier = batTier(item.pct);
    return `
      <div class="bat-card">
        <div class="bat-head">
          <span class="bat-name" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</span>
          <span class="bat-pct ${tier}">%${item.pct}</span>
        </div>
        <div class="bat-bar"><div class="bat-fill ${tier}" style="width:${item.pct}%;"></div></div>
        <div class="bat-sub">${escapeHtml(item.sub)}</div>
      </div>`;
  }).join("");

  if (s.brightness !== null && s.brightness !== undefined) {
    $("sliderSysBrightness").value = s.brightness; $("labelSysBrightness").textContent = `${s.brightness}%`; paintSlider($("sliderSysBrightness"));
  } else {
    $("labelSysBrightness").textContent = "Harici Ekran";
  }

  if (audio && !audio.error) {
    $("sliderSysVolume").value = audio.volume;
    $("labelSysVolume").textContent = audio.muted ? `${audio.volume}% (Sessiz)` : `${audio.volume}%`;
    $("btnSysMuteMaster").textContent = audio.muted ? "Sesi Aç" : "Sustur";
    paintSlider($("sliderSysVolume"));
  }

  const nets = s.wifiNetworks || [];
  $("sysWifiList").innerHTML = nets.length
    ? nets.map((n) => `<div class="mini-list-row"><strong>${escapeHtml(n.ssid)}</strong><span class="text-green">%${n.signal}</span></div>`).join("")
    : `<div class="mini-list-row"><span>${escapeHtml(wifi.ssid)}</span><span class="text-muted">${wifi.ip || "-"}</span></div>`;

  const plansBox = $("sysPowerPlans");
  if (s.powerPlans && s.powerPlans.length) {
    plansBox.innerHTML = s.powerPlans.map((p) => `<button class="fx-btn ${p.active ? "active" : ""}" data-guid="${escapeHtml(p.guid)}">${escapeHtml(p.name)}</button>`).join("");
    plansBox.querySelectorAll(".fx-btn").forEach((btn) => btn.addEventListener("click", async () => {
      const res = await apiPost("/api/system/power-plan", { guid: btn.dataset.guid });
      if (state.systemTray) state.systemTray.powerPlans = res.powerPlans;
      renderSystemTrayUI(state.systemTray);
      setStatus(`Güç planı: ${btn.textContent}`);
    }));
  }

  const audioDevs = state.devices.filter((d) => d.category === "Audio" && d.outputEndpointId);
  const outBox = $("sysAudioOutputs");
  outBox.innerHTML = audioDevs.map((d) => {
    const isCur = audio.endpointId && d.outputEndpointId.toLowerCase().includes(audio.endpointId.toLowerCase());
    return `<button class="btn ${isCur ? "btn-primary" : "btn-ghost"} btn-xs sys-out-btn" data-id="${escapeHtml(d.outputEndpointId)}">${escapeHtml(d.name)}</button>`;
  }).join("");
  outBox.querySelectorAll(".sys-out-btn").forEach((btn) => btn.addEventListener("click", async () => {
    await apiPost("/api/audio/set-default", { id: btn.dataset.id });
    await refreshSystemTray(false);
    setStatus(`Varsayılan çıkış: ${btn.textContent}`);
  }));
}

// --- DEVICES ---
async function refreshDevices(isHotplug = false) {
  const prevIds = new Set(state.devices.map((d) => d.instanceId.toLowerCase()));
  const prevDevices = [...state.devices];

  const data = await apiGet("/api/devices");
  state.deviceVersion = data.version;
  state.devices = data.devices || [];

  let added = null, removed = null;
  if (isHotplug && prevIds.size > 0) {
    const curIds = new Set(state.devices.map((d) => d.instanceId.toLowerCase()));
    added = state.devices.find((d) => !prevIds.has(d.instanceId.toLowerCase()));
    removed = prevDevices.find((d) => !curIds.has(d.instanceId.toLowerCase()));
  }

  renderFilters();
  renderDeviceList(added ? added.instanceId : state.selectedInstanceId);
  if (added) {
    setStatus(`Yeni cihaz algılandı: ${added.name}`);
    apiPost("/api/notifications/push", { title: "Yeni Cihaz Bağlandı", message: `${added.name} algılandı ve kullanıma hazır.`, category: "device", level: "info", showPopup: true }).then(renderNotificationsUI).catch(() => {});
  } else if (removed) {
    setStatus(`Cihaz çıkarıldı: ${removed.name}`);
    apiPost("/api/notifications/push", { title: "Cihaz Çıkarıldı", message: `${removed.name} bağlantısı kesildi.`, category: "device", level: "warn", showPopup: true }).then(renderNotificationsUI).catch(() => {});
  } else {
    setStatus(`${state.devices.length} fiziksel donanım aktif.`);
  }
}

function renderFilters() {
  $("deviceTotalBadge").textContent = String(state.devices.length);
  const defs = [
    ["All", "Tümü", "Tümü"],
    ["Mouse", ICONS.Mouse, "Fare"],
    ["Keyboard", ICONS.Keyboard, "Klavye"],
    ["Audio", ICONS.Audio, "Kulaklık & Ses"],
    ["Camera", ICONS.Camera, "Kamera"],
    ["Touchpad", ICONS.Touchpad, "Touchpad"],
  ];
  const wrap = $("filterPills");
  wrap.innerHTML = defs.map(([k, ico, tip]) => `<button class="icon-filter-btn ${state.filter === k ? "active" : ""}" data-filter="${k}" title="${tip}">${ico}</button>`).join("");
  wrap.querySelectorAll(".icon-filter-btn").forEach((btn) => btn.addEventListener("click", () => { state.filter = btn.dataset.filter; renderFilters(); renderDeviceList(state.selectedInstanceId); }));
}

function renderDeviceCardHtml(d, isSel) {
  const hasBat = d.batteryPercent !== null && d.batteryPercent !== undefined;
  const tier = hasBat ? batTier(d.batteryPercent) : "ok";
  const batHtml = hasBat
    ? `<div class="hw-bat-mini"><div class="hw-bat-track"><div class="hw-bat-fill ${tier}" style="width:${d.batteryPercent}%;"></div></div><span class="hw-bat-num ${tier}">%${d.batteryPercent}</span></div>`
    : (d.hasActiveModule ? `<span class="badge-ready">Hazır</span>` : "");
  return `
    <div class="device-card ${isSel ? "selected" : ""}" data-id="${escapeHtml(d.instanceId)}">
      <div class="nav-icon">${ICONS[d.category] || ICONS.OtherUsb}<span class="hw-status-dot"></span></div>
      <div class="device-card-body">
        <div class="device-card-name" title="${escapeHtml(d.name)}">${escapeHtml(d.name)}</div>
        <div class="device-card-mfg">${escapeHtml(d.connectionType || d.manufacturer)}</div>
        <div class="device-badges">
          <span class="badge-cat">${escapeHtml(d.categoryLabel)}</span>
          ${batHtml}
        </div>
      </div>
    </div>`;
}

function renderDeviceList(preferredId) {
  let list = state.filter === "All" ? state.devices : state.devices.filter((d) => d.category === state.filter);
  const q = (state.deviceSearch || "").trim().toLowerCase();
  if (q) list = list.filter((d) => `${d.name} ${d.manufacturer} ${d.categoryLabel} ${d.connectionType}`.toLowerCase().includes(q));

  const container = $("deviceList");
  const selected = list.find((d) => d.instanceId === preferredId) || list.find((d) => d.category === "Mouse") || list[0] || null;
  state.selectedInstanceId = selected ? selected.instanceId : null;

  const external = list.filter((d) => !d.isInternal);
  const internal = list.filter((d) => d.isInternal);
  const customList = (state.customDrivers || []).filter((dr) => {
    if (!q) return true;
    return `${dr.name} ${dr.category} ${dr.driverPath || ""}`.toLowerCase().includes(q);
  });
  let html = "";
  if (external.length) {
    html += `<div class="hw-group-label">HARİCİ &amp; ÇEVRE BİRİMLERİ (${external.length})</div>`;
    html += external.map((d) => renderDeviceCardHtml(d, state.activeView === "device" && !state.selectedCustomDriverId && selected && d.instanceId === selected.instanceId)).join("");
  }
  if (customList.length) {
    const catIco = { Fare: "🖱️", Klavye: "⌨️", Kulaklık: "🎧", Kamera: "📷", Kontrolcü: "🎮", Diğer: "🔌" };
    html += `<div class="hw-group-label">MANUEL DRİVERLAR (${customList.length})</div>`;
    html += customList.map((dr) => {
      const isSel = state.activeView === "device" && state.selectedCustomDriverId === dr.id;
      const s = dr.settings || {};
      return `
        <div class="device-card ${isSel ? "selected" : ""}" data-custom-drv="${escapeHtml(dr.id)}">
          <div class="dev-ico" style="font-size:17px;">${catIco[dr.category] || "🔌"}</div>
          <div class="dev-meta">
            <div class="dev-name">${escapeHtml(dr.name)}</div>
            <div class="dev-sub">${escapeHtml(dr.category)} · ${s.dpi || 1600} DPI · ${s.profile || "Oyun"}</div>
          </div>
          <span class="badge-cat" style="font-size:9px;">Driver</span>
        </div>`;
    }).join("");
  }
  if (internal.length) {
    html += `<div class="hw-group-label">DAHİLİ LAPTOP DONANIMI (${internal.length})</div>`;
    html += internal.map((d) => renderDeviceCardHtml(d, state.activeView === "device" && !state.selectedCustomDriverId && selected && d.instanceId === selected.instanceId)).join("");
  }
  container.innerHTML = html || `<div class="text-muted" style="font-size:11.5px;padding:12px 6px;">Eşleşen donanım bulunamadı.</div>`;

  container.querySelectorAll(".device-card").forEach((card) => card.addEventListener("click", () => {
    state.activeView = "device";
    clearSidebarNavSelection();
    if ($("btnSidebarDevices")) $("btnSidebarDevices").classList.add("selected");
    syncDevicesDockVisibility();
    if (card.dataset.customDrv) {
      state.selectedCustomDriverId = card.dataset.customDrv;
      renderDeviceList(state.selectedInstanceId);
      openCustomDriverWorkspace(card.dataset.customDrv);
    } else {
      state.selectedCustomDriverId = null;
      state.selectedInstanceId = card.dataset.id;
      renderDeviceList(state.selectedInstanceId);
    }
  }));

  if (state.activeView === "device") {
    if (state.selectedCustomDriverId && customList.some((x) => x.id === state.selectedCustomDriverId)) {
      openCustomDriverWorkspace(state.selectedCustomDriverId);
    } else {
      state.selectedCustomDriverId = null;
      renderSelectedWorkspace(selected);
    }
  }
}

function switchTab(group, tabId) {
  document.querySelectorAll(`.tab-btn[data-group="${group}"]`).forEach((b) => b.classList.toggle("active", b.dataset.tab === tabId));
  document.querySelectorAll(`.tab-content[data-group="${group}"]`).forEach((c) => c.classList.toggle("active", c.id === tabId));
}

function renderSelectedWorkspace(device) {
  stopCameraStream();
  ALL_WORKSPACES.forEach((id) => $(id).classList.add("hidden"));
  if (!device) return;

  if (device.category === "Mouse") {
    $("mouseWorkspace").classList.remove("hidden");
    $("mouseBannerIcon").innerHTML = ICONS.Mouse;
    $("mouseDeviceName").textContent = device.name;
    $("mouseDeviceMfg").textContent = device.manufacturer;
    $("mouseDeviceVidPid").textContent = device.vidPidDisplay;
    $("mouseDeviceConn").textContent = device.connectionType;
    renderRichHardwareInspector("mouseHardwareInspector", device);
    drawPollingChart();
  } else if (device.category === "Keyboard") {
    $("keyboardWorkspace").classList.remove("hidden");
    $("kbdBannerIcon").innerHTML = ICONS.Keyboard;
    $("kbdDeviceName").textContent = device.name;
    $("kbdDeviceMfg").textContent = device.manufacturer;
    $("kbdDeviceVidPid").textContent = device.vidPidDisplay;
    $("kbdDeviceConn").textContent = device.connectionType;

    // Show Blic T60 RGB Studio ONLY for Blic T60, and Built-in Laptop Keyboard RGB ONLY for Laptop PS/2 keyboard!
    const isBlic = device.modelTag === "BLIC_T60";
    const isLaptop = !!device.isInternal && !isBlic;
    $("blicT60Badge").classList.toggle("hidden", !isBlic);
    $("btnTabBlicRgb").classList.toggle("hidden", !isBlic);
    $("btnTabLaptopRgb").classList.toggle("hidden", !isLaptop);
    if (isBlic) {
      $("tabLaptopLighting").classList.remove("active");
      switchTab("kbd", "tabKbdLighting");
    } else if (isLaptop) {
      $("tabKbdLighting").classList.remove("active");
      switchTab("kbd", "tabLaptopLighting");
      renderLaptopKbdDeckPreview();
    } else {
      $("tabKbdLighting").classList.remove("active");
      $("tabLaptopLighting").classList.remove("active");
      switchTab("kbd", "tabKbdPerf");
    }
    renderRichHardwareInspector("kbdHardwareInspector", device);
  } else if (device.category === "Audio") {
    $("audioWorkspace").classList.remove("hidden");
    $("audioBannerIcon").innerHTML = ICONS.Audio;
    $("audioDeviceName").textContent = device.name;
    $("audioDeviceFlow").textContent = device.connectionType;
    const bp = $("audioBatteryPill");
    if (device.batteryPercent !== null && device.batteryPercent !== undefined) {
      bp.classList.remove("hidden");
      bp.className = `battery-pill ${batTier(device.batteryPercent)}`;
      bp.textContent = `Şarj %${device.batteryPercent}`;
    } else {
      bp.classList.add("hidden");
    }
    loadAudioPair(device);
  } else if (device.category === "Camera") {
    $("cameraWorkspace").classList.remove("hidden");
    $("camBannerIcon").innerHTML = ICONS.Camera;
    $("camDeviceName").textContent = device.name;
    $("camDeviceMfg").textContent = device.manufacturer;
    $("camDeviceVidPid").textContent = device.vidPidDisplay;
    renderRichHardwareInspector("camHardwareInspector", device);
  } else if (device.category === "Touchpad") {
    $("touchpadWorkspace").classList.remove("hidden");
    $("tpBannerIcon").innerHTML = ICONS.Touchpad;
    $("tpDeviceName").textContent = device.name;
    $("tpDeviceMfg").textContent = device.manufacturer;
    renderRichHardwareInspector("tpHardwareInspector", device);
    loadTouchpadSettings();
  } else {
    $("otherWorkspace").classList.remove("hidden");
    $("otherBannerIcon").innerHTML = ICONS[device.category] || ICONS.OtherUsb;
    $("otherDeviceName").textContent = device.name;
    $("otherDeviceCat").textContent = device.categoryLabel;
    $("otherDeviceMfg").textContent = device.manufacturer;
    renderRichHardwareInspector("otherHardwareInspector", device);
  }
  paintAllSliders();
  updateBrandSubtitle();
}

// --- UNIFIED AUDIO PAIR ---
async function loadAudioPair(device) {
  if (!device || device.category !== "Audio") return;
  const q = `out=${encodeURIComponent(device.outputEndpointId || "")}&in=${encodeURIComponent(device.inputEndpointId || "")}`;
  const pair = await apiGet(`/api/audio/pair?${q}`);
  state.audioPair = pair;
  renderAudioPairUI(pair, device);
}

function renderAudioPairUI(pair, device) {
  const outSt = pair.output, inSt = pair.input;
  $("audioOutputSection").classList.toggle("hidden", !outSt || !!outSt.error);
  if (outSt && !outSt.error) {
    $("audioOutSubName").textContent = device?.outputName || "Ses Çıkışı";
    $("audioOutDefaultBadge").classList.toggle("hidden", !outSt.isDefault);
    $("btnAudioOutSetDefault").classList.toggle("hidden", !!outSt.isDefault);
    $("btnAudioOutMute").textContent = outSt.muted ? "Sesi Aç" : "Sustur";
    $("vuOutFill").style.width = `${outSt.peak || 0}%`;
    $("labelOutPeak").textContent = `${outSt.peak || 0}%`;
    $("sliderOutMaster").value = outSt.volume;
    $("labelOutMaster").textContent = outSt.muted ? `${outSt.volume}% (Susturuldu)` : `${outSt.volume}%`;
    paintSlider($("sliderOutMaster"));

    const hasStereo = outSt.channels >= 2;
    $("stereoBalanceBox").classList.toggle("hidden", !hasStereo);
    if (hasStereo) {
      $("sliderAudioLeft").value = outSt.leftVolume; $("labelAudioLeft").textContent = `${outSt.leftVolume}%`;
      $("sliderAudioRight").value = outSt.rightVolume; $("labelAudioRight").textContent = `${outSt.rightVolume}%`;
      paintSlider($("sliderAudioLeft")); paintSlider($("sliderAudioRight"));
      $("audioBalanceModeChip").textContent = outSt.softwareBalanceActive ? "Bluetooth Bağımsız L/R Kanal Aktif" : "Bağımsız Sol/Sağ Kanal Hazır";
    }
  }

  $("audioInputSection").classList.toggle("hidden", !inSt || !!inSt.error);
  if (inSt && !inSt.error) {
    $("audioInSubName").textContent = device?.inputName || "Mikrofon Girişi";
    $("audioInDefaultBadge").classList.toggle("hidden", !inSt.isDefault);
    $("btnAudioInSetDefault").classList.toggle("hidden", !!inSt.isDefault);
    $("btnAudioInMute").textContent = inSt.muted ? "Mikrofonu Aç" : "Sustur";
    $("vuInFill").style.width = `${inSt.peak || 0}%`;
    $("labelInPeak").textContent = `${inSt.peak || 0}%`;
    $("sliderInMaster").value = inSt.volume;
    $("labelInMaster").textContent = inSt.muted ? `${inSt.volume}% (Susturuldu)` : `${inSt.volume}%`;
    paintSlider($("sliderInMaster"));
  }

  if (device) {
    const extra = [];
    if (outSt && !outSt.error) extra.push(["Çıkış Endpoint ID", outSt.endpointId]);
    if (inSt && !inSt.error) extra.push(["Mikrofon Endpoint ID", inSt.endpointId]);
    renderRichHardwareInspector("audioHardwareInspector", device, extra);
  }
}

async function updateAudioOutput(patch, msg) {
  const dev = getSelectedDevice(); if (!dev || !dev.outputEndpointId) return;
  state.audioPair.output = await apiPost("/api/audio/state", { id: dev.outputEndpointId, ...patch });
  renderAudioPairUI(state.audioPair, dev); if (msg) setStatus(msg);
}
async function updateAudioInput(patch, msg) {
  const dev = getSelectedDevice(); if (!dev || !dev.inputEndpointId) return;
  state.audioPair.input = await apiPost("/api/audio/state", { id: dev.inputEndpointId, ...patch });
  renderAudioPairUI(state.audioPair, dev); if (msg) setStatus(msg);
}

// --- CAMERA STUDIO ---
function updateCameraFilter() {
  const v = $("camVideo"), b = $("sliderCamBright").value, c = $("sliderCamContrast").value, s = $("sliderCamSat").value, z = Number($("sliderCamZoom").value) / 10, m = $("chkCamMirror").checked ? -1 : 1;
  $("labelCamBright").textContent = `${b}%`; $("labelCamContrast").textContent = `${c}%`; $("labelCamSat").textContent = `${s}%`; $("labelCamZoom").textContent = `${z.toFixed(1)}x`;
  v.style.filter = `brightness(${b}%) contrast(${c}%) saturate(${s}%)`;
  v.style.transform = `scaleX(${m * z}) scaleY(${z})`;
}
async function startCameraStream() {
  stopCameraStream();
  const [w, h] = $("selCamRes").value.split("x").map(Number);
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: w }, height: { ideal: h } }, audio: false });
    state.camStream = stream; $("camVideo").srcObject = stream;
    $("camPlaceholder").classList.add("hidden"); $("btnCamToggle").textContent = "Kamerayı Durdur"; $("btnCamSnap").disabled = false;
    const st = stream.getVideoTracks()[0]?.getSettings() || {};
    $("camResLabel").textContent = `${st.width || w} × ${st.height || h} · Canlı`;
    updateCameraFilter(); setStatus("Kamera canlı önizleme başlatıldı.");
  } catch { setStatus("Kamera başlatılamadı — kamera iznini kontrol et."); }
}
function stopCameraStream() {
  if (state.camStream) { state.camStream.getTracks().forEach((t) => t.stop()); state.camStream = null; }
  if ($("camVideo")) $("camVideo").srcObject = null;
  if ($("camPlaceholder")) $("camPlaceholder").classList.remove("hidden");
  if ($("btnCamToggle")) $("btnCamToggle").textContent = "Kamerayı Başlat";
  if ($("btnCamSnap")) $("btnCamSnap").disabled = true;
  if ($("camResLabel")) $("camResLabel").textContent = "Hazır";
}
function captureCameraPhoto() {
  const v = $("camVideo"); if (!state.camStream || !v.videoWidth) return;
  const c = document.createElement("canvas"); c.width = v.videoWidth; c.height = v.videoHeight;
  const ctx = c.getContext("2d"); ctx.filter = v.style.filter || "none";
  if ($("chkCamMirror").checked) { ctx.translate(c.width, 0); ctx.scale(-1, 1); }
  ctx.drawImage(v, 0, 0, c.width, c.height);
  const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = `M11-camera-${Date.now()}.png`; a.click();
  setStatus("Fotoğraf PNG olarak indirildi.");
}

// --- WEB AUDIO STUDIO ---
function ensureWebAudio() { if (!webAudioCtx) webAudioCtx = new (window.AudioContext || window.webkitAudioContext)(); if (webAudioCtx.state === "suspended") webAudioCtx.resume(); return webAudioCtx; }
function stopTestTone() { if (activeOsc) { try { activeOsc.stop(); } catch {} activeOsc = null; } }
function playStereoTest(panMode) {
  stopTestTone();
  const ctx = ensureWebAudio(), osc = ctx.createOscillator(), gain = ctx.createGain(), panner = ctx.createStereoPanner();
  osc.type = "sine"; osc.frequency.setValueAtTime(panMode === "left" ? 523.25 : panMode === "right" ? 659.25 : 440, ctx.currentTime);
  gain.gain.setValueAtTime(0.001, ctx.currentTime); gain.gain.exponentialRampToValueAtTime(0.22, ctx.currentTime + 0.05);
  const dur = panMode === "pan" ? 2.4 : 1.0;
  if (panMode === "left") panner.pan.setValueAtTime(-1, ctx.currentTime);
  else if (panMode === "right") panner.pan.setValueAtTime(1, ctx.currentTime);
  else { panner.pan.setValueAtTime(-1, ctx.currentTime); panner.pan.linearRampToValueAtTime(1, ctx.currentTime + 1.2); panner.pan.linearRampToValueAtTime(-1, ctx.currentTime + 2.4); }
  gain.gain.setValueAtTime(0.22, ctx.currentTime + dur - 0.1); gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + dur);
  osc.connect(gain).connect(panner).connect(ctx.destination); osc.start(); osc.stop(ctx.currentTime + dur); activeOsc = osc;
}
function playFreqTest(hz) {
  stopTestTone();
  const ctx = ensureWebAudio(), osc = ctx.createOscillator(), gain = ctx.createGain();
  osc.type = "sine"; osc.frequency.setValueAtTime(hz, ctx.currentTime);
  gain.gain.setValueAtTime(0.001, ctx.currentTime); gain.gain.exponentialRampToValueAtTime(0.18, ctx.currentTime + 0.06);
  gain.gain.setValueAtTime(0.18, ctx.currentTime + 1.4); gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 1.6);
  osc.connect(gain).connect(ctx.destination); osc.start(); osc.stop(ctx.currentTime + 1.6); activeOsc = osc;
}

// --- SETTINGS RENDERERS ---
function renderTouchpadUI(tp) {
  state.touchpadSettings = { ...tp };
  $("sliderTpSpeed").value = tp.touchpadSpeed; $("labelTpSpeed").textContent = `${tp.touchpadSpeed} / 20`;
  $("sliderTpPalm").value = tp.palmRejection; $("labelTpPalm").textContent = PALM_LABELS[tp.palmRejection] || String(tp.palmRejection);
  $("chkTpLeaveOn").checked = !!tp.leaveOnWithMouse; $("chkTpTap").checked = !!tp.tapToClick;
  $("chkTpTwoFinger").checked = !!tp.twoFingerRightClick; $("chkTpNaturalScroll").checked = !!tp.naturalScroll; $("chkTpZoom").checked = !!tp.pinchZoom;
  paintSlider($("sliderTpSpeed")); paintSlider($("sliderTpPalm"));
}
async function loadTouchpadSettings() { renderTouchpadUI(await apiGet("/api/touchpad/settings")); }
async function updateTouchpadSetting(patch, msg) { renderTouchpadUI(await apiPost("/api/touchpad/settings", patch)); if (msg) setStatus(msg); }

function renderMouseSettingsUI(s) {
  state.mouseSettings = { ...s };
  $("sliderSpeed").value = s.pointerSpeed; $("labelSpeed").textContent = s.pointerSpeed === 10 ? "10 / 20 (1:1 Saf)" : `${s.pointerSpeed} / 20`;
  $("chkAccel").checked = !!s.enhancePointerPrecision; $("chkSwap").checked = !!s.swapPrimaryButtons;
  $("sliderScroll").value = s.scrollLines; $("labelScroll").textContent = `${s.scrollLines} satır`;
  $("sliderDoubleClick").value = s.doubleClickTimeMs; $("labelDoubleClick").textContent = `${s.doubleClickTimeMs} ms`;
  paintSlider($("sliderSpeed")); paintSlider($("sliderScroll")); paintSlider($("sliderDoubleClick"));
}
async function loadMouseSettings() { renderMouseSettingsUI(await apiGet("/api/mouse/settings")); }
async function updateMouseSetting(patch, msg) { renderMouseSettingsUI(await apiPost("/api/mouse/settings", patch)); if (msg) setStatus(msg); }

function renderRapidFireUI(rf) {
  state.rapidFire = { ...rf };
  $("chkRapidMaster").checked = !!rf.enabled; $("chkRapidLeft").checked = !!rf.leftEnabled; $("chkRapidRight").checked = !!rf.rightEnabled; $("chkRfHotkey").checked = !!rf.hotkeyEnabled;
  $("sliderRfInterval").value = rf.intervalMs; $("labelRfInterval").textContent = `${rf.intervalMs} ms (~${Math.round(1000 / Math.max(20, rf.intervalMs))} CPS)`;
  $("sliderRfHold").value = rf.holdDelayMs; $("labelRfHold").textContent = `${rf.holdDelayMs} ms`;
  $("rapidFireTopBadge").classList.toggle("hidden", !rf.enabled);
  paintSlider($("sliderRfInterval")); paintSlider($("sliderRfHold"));
}
async function loadRapidFire() { renderRapidFireUI(await apiGet("/api/mouse/rapidfire")); }
async function updateRapidFire(patch, msg) { renderRapidFireUI(await apiPost("/api/mouse/rapidfire", patch)); if (msg) setStatus(msg); }

function renderKeyboardSettingsUI(s) {
  state.kbdSettings = { ...s };
  $("sliderKbdDelay").value = s.repeatDelay; $("labelKbdDelay").textContent = DELAY_LABELS[s.repeatDelay] || String(s.repeatDelay);
  $("sliderKbdSpeed").value = s.repeatSpeed; $("labelKbdSpeed").textContent = s.repeatSpeed >= 31 ? "31 / 31 (En Hızlı)" : `${s.repeatSpeed} / 31`;
  $("sliderKbdBlink").value = s.caretBlinkMs; $("labelKbdBlink").textContent = `${s.caretBlinkMs} ms`;
  $("chkStickyKeys").checked = !!s.stickyKeysHotkey; $("chkFilterKeys").checked = !!s.filterKeysHotkey;
  paintSlider($("sliderKbdDelay")); paintSlider($("sliderKbdSpeed")); paintSlider($("sliderKbdBlink"));
}
async function loadKeyboardSettings() { renderKeyboardSettingsUI(await apiGet("/api/keyboard/settings")); }
async function updateKeyboardSetting(patch, msg) { renderKeyboardSettingsUI(await apiPost("/api/keyboard/settings", patch)); if (msg) setStatus(msg); }

function renderLedUI(st) {
  state.ledStatus = st;
  $("btnLedNum").classList.toggle("on", !!st.leds?.numLock);
  $("btnLedCaps").classList.toggle("on", !!st.leds?.capsLock);
  $("btnLedScroll").classList.toggle("on", !!st.leds?.scrollLock);
  $("sliderLedSpeed").value = st.speedMs || 240; $("labelLedSpeed").textContent = `${st.speedMs || 240} ms`;
  paintSlider($("sliderLedSpeed"));
  document.querySelectorAll(".fx-btn[data-fx]").forEach((b) => b.classList.toggle("active", b.dataset.fx === st.mode));
}
async function loadLedStatus() { renderLedUI(await apiGet("/api/keyboard/leds")); }

function renderGamingLockAndTurbo(status) {
  if (status.gamingLock) { $("chkLockWin").checked = !!status.gamingLock.blockWinKey; $("chkLockAltTab").checked = !!status.gamingLock.blockAltTab; $("chkLockAltF4").checked = !!status.gamingLock.blockAltF4; }
  if (status.turbo) {
    $("chkKbdTurbo").checked = !!status.turbo.enabled; $("selTurboKey").value = status.turbo.key || "Space";
    $("sliderTurboInterval").value = status.turbo.intervalMs || 45; $("labelTurboInterval").textContent = `${status.turbo.intervalMs || 45} ms`;
    $("sliderTurboHold").value = status.turbo.holdDelayMs || 120; $("labelTurboHold").textContent = `${status.turbo.holdDelayMs || 120} ms`;
    paintSlider($("sliderTurboInterval")); paintSlider($("sliderTurboHold"));
  }
}

// --- PROFILES & MACROS ---
const getActiveProfile = () => state.profiles.find((p) => p.id === state.selectedProfileId) || state.profiles[0] || null;
async function loadProfiles() {
  const data = await apiGet("/api/profiles");
  state.profiles = data.profiles || [];
  if (state.profiles.length > 0 && !state.selectedProfileId) state.selectedProfileId = state.profiles[0].id;
  $("profileSelect").innerHTML = state.profiles.map((p) => `<option value="${escapeHtml(p.id)}" ${p.id === state.selectedProfileId ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("");
  renderMacros();
}
function macroSummary(m) {
  switch (m.actionType) {
    case "KeyboardShortcut": return `Kısayol: ${m.payload}`;
    case "RapidFireLeftClick": return `Seri Tıklama: ${m.repeatCount}x (${m.delayMs} ms)`;
    case "TypeText": return `Metin: "${m.payload}"`;
    case "MediaControl": return `Medya: ${m.payload}`;
    case "LaunchApplication": return `Uygulama: ${m.payload}`;
    default: return m.payload || m.actionType;
  }
}
function renderMacros() {
  const p = getActiveProfile(), macros = p ? p.macros || [] : [], box = $("macroList");
  if (!macros.length) { box.innerHTML = `<div class="text-muted" style="font-size:12px;">Henüz yan tuş makrosu yok.</div>`; return; }
  box.innerHTML = macros.map((m) => `
    <div class="macro-item">
      <div class="macro-item-left"><label class="switch"><input type="checkbox" class="macro-toggle" data-id="${escapeHtml(m.id)}" ${m.isEnabled ? "checked" : ""} /><span class="switch-track"></span></label><div><div class="macro-title-row"><span class="macro-name">${escapeHtml(m.name)}</span><span class="macro-trigger-chip">${escapeHtml(TRIGGER_LABELS[m.triggerButton] || m.triggerButton)}</span></div><div class="macro-summary">${escapeHtml(macroSummary(m))}</div></div></div>
      <button class="btn btn-danger btn-xs macro-delete" data-id="${escapeHtml(m.id)}">Sil</button>
    </div>`).join("");
  box.querySelectorAll(".macro-toggle").forEach((chk) => chk.addEventListener("change", async () => { const m = macros.find((x) => x.id === chk.dataset.id); if (m) { m.isEnabled = chk.checked; await persistProfilesAndSync(); } }));
  box.querySelectorAll(".macro-delete").forEach((btn) => btn.addEventListener("click", async () => { const i = macros.findIndex((x) => x.id === btn.dataset.id); if (i >= 0) { macros.splice(i, 1); renderMacros(); await persistProfilesAndSync(); } }));
}
async function persistProfilesAndSync() { const p = getActiveProfile(); await apiPost("/api/profiles/save", { profiles: state.profiles, activeMacros: p ? p.macros : [] }); }

async function loadKeyboardMacros() {
  const data = await apiGet("/api/keyboard/macros");
  state.kbdMacros = data.macros || []; $("chkKbdMacroEngine").checked = !!data.active;
  renderGamingLockAndTurbo(data); renderKeyboardMacros();
}
function renderKeyboardMacros() {
  const box = $("kbdMacroList");
  if (!state.kbdMacros.length) { box.innerHTML = `<div class="text-muted" style="font-size:12px;">Henüz klavye makrosu yok.</div>`; return; }
  box.innerHTML = state.kbdMacros.map((m) => `
    <div class="macro-item">
      <div class="macro-item-left"><label class="switch"><input type="checkbox" class="kbd-macro-toggle" data-id="${escapeHtml(m.id)}" ${m.isEnabled ? "checked" : ""} /><span class="switch-track"></span></label><div><div class="macro-title-row"><span class="macro-name">${escapeHtml(m.name)}</span><span class="macro-trigger-chip">${escapeHtml(m.triggerKey)}</span></div><div class="macro-summary">${escapeHtml(macroSummary(m))}</div></div></div>
      <button class="btn btn-danger btn-xs kbd-macro-delete" data-id="${escapeHtml(m.id)}">Sil</button>
    </div>`).join("");
  box.querySelectorAll(".kbd-macro-toggle").forEach((chk) => chk.addEventListener("change", async () => { const m = state.kbdMacros.find((x) => x.id === chk.dataset.id); if (m) { m.isEnabled = chk.checked; await apiPost("/api/keyboard/macros", { macros: state.kbdMacros }); } }));
  box.querySelectorAll(".kbd-macro-delete").forEach((btn) => btn.addEventListener("click", async () => { const i = state.kbdMacros.findIndex((x) => x.id === btn.dataset.id); if (i >= 0) { state.kbdMacros.splice(i, 1); renderKeyboardMacros(); await apiPost("/api/keyboard/macros", { macros: state.kbdMacros }); } }));
}

function buildVisualKeyboard() {
  $("visualKeyboard").innerHTML = KEYBOARD_LAYOUT.map((row) =>
    `<div class="vk-row">${row.map(([code, label, cls]) => `<div class="vk-key ${cls || ""}" data-code="${code}">${label}</div>`).join("")}</div>`
  ).join("");
}
function handleKeyTesterEvent(e, isDown) {
  if ($("keyboardWorkspace").classList.contains("hidden") || !$("tabKbdTester").classList.contains("active")) return;
  e.preventDefault();
  const el = document.querySelector(`.vk-key[data-code="${CSS.escape(e.code)}"]`);
  if (isDown) { state.pressedKeys.add(e.code); if (state.pressedKeys.size > state.maxNkro) state.maxNkro = state.pressedKeys.size; $("kpiLastKey").textContent = `${e.key === " " ? "Space" : e.key} (${e.code})`; if (el) el.classList.add("active", "tested"); }
  else { state.pressedKeys.delete(e.code); if (el) el.classList.remove("active"); }
  $("kpiActiveKeys").textContent = state.pressedKeys.size; $("kpiMaxNkro").textContent = state.maxNkro;
}

function drawPollingChart() {
  const canvas = $("pollingCanvas"); if (!canvas) return;
  const rect = canvas.getBoundingClientRect(); if (rect.width < 10 || rect.height < 10) return;
  const dpr = window.devicePixelRatio || 1;
  if (canvas.width !== Math.floor(rect.width * dpr) || canvas.height !== Math.floor(rect.height * dpr)) { canvas.width = Math.floor(rect.width * dpr); canvas.height = Math.floor(rect.height * dpr); }
  const ctx = canvas.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = rect.width, h = rect.height;
  ctx.fillStyle = "#060907"; ctx.fillRect(0, 0, w, h);
  const samples = state.pollingHistory, maxRaw = samples.length ? Math.max(...samples) : 1000;
  const ceiling = maxRaw > 4000 ? 8000 : maxRaw > 2000 ? 4000 : maxRaw > 1000 ? 2000 : 1000;
  const padL = 46, padR = 14, padT = 14, padB = 16, plotW = w - padL - padR, plotH = h - padT - padB;
  ctx.strokeStyle = "rgba(154, 174, 162, 0.14)"; ctx.lineWidth = 1; ctx.fillStyle = "#7a8f82"; ctx.font = "10.5px Segoe UI, sans-serif";
  for (let i = 0; i <= 4; i++) { const frac = i / 4, y = padT + plotH * (1 - frac); ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke(); ctx.fillText(String(Math.round(ceiling * frac)), 8, y + 3.5); }
  if (samples.length < 2) return;
  const stepX = plotW / 89, startX = padL + (90 - samples.length) * stepX;
  const grad = ctx.createLinearGradient(0, padT, 0, padT + plotH); grad.addColorStop(0, "rgba(0, 230, 100, 0.38)"); grad.addColorStop(1, "rgba(0, 230, 100, 0.01)");
  ctx.beginPath(); samples.forEach((hz, i) => { const x = startX + i * stepX, y = padT + plotH * (1 - Math.min(1, hz / ceiling)); i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y); });
  ctx.lineTo(startX + (samples.length - 1) * stepX, padT + plotH); ctx.lineTo(startX, padT + plotH); ctx.closePath(); ctx.fillStyle = grad; ctx.fill();
  ctx.beginPath(); samples.forEach((hz, i) => { const x = startX + i * stepX, y = padT + plotH * (1 - Math.min(1, hz / ceiling)); i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y); });
  ctx.strokeStyle = "#00e664"; ctx.lineWidth = 2.2; ctx.lineJoin = "round"; ctx.stroke();
}

// --- LIVE LOOPS ---
async function fastMetricsLoop() {
  if (state.pollingActive) {
    try {
      const snap = await apiGet("/api/mouse/polling");
      $("kpiCurrentHz").textContent = snap.currentHz; $("kpiPeakHz").textContent = snap.peakHz;
      $("kpiAvgHz").textContent = snap.averageHz; $("kpiMinMs").textContent = Number(snap.minIntervalMs).toFixed(2);
      $("kpiReports").textContent = snap.totalReports;
      state.pollingHistory.push(snap.currentHz); if (state.pollingHistory.length > 90) state.pollingHistory.shift();
      drawPollingChart();
    } catch {}
  }

  const dev = getSelectedDevice();
  if (state.activeView === "device" && dev && dev.category === "Audio" && !$("audioWorkspace").classList.contains("hidden")) {
    try {
      const q = `out=${encodeURIComponent(dev.outputEndpointId || "")}&in=${encodeURIComponent(dev.inputEndpointId || "")}`;
      const pair = await apiGet(`/api/audio/pair?${q}`);
      if (pair.output && !pair.output.error) { $("vuOutFill").style.width = `${pair.output.peak || 0}%`; $("labelOutPeak").textContent = `${pair.output.peak || 0}%`; }
      if (pair.input && !pair.input.error) { $("vuInFill").style.width = `${pair.input.peak || 0}%`; $("labelInPeak").textContent = `${pair.input.peak || 0}%`; }
    } catch {}
  }
}

async function liveSecondLoop() {
  try {
    const lt = await apiGet("/api/system/lock-timer");
    renderLockTimerUI(lt);
    if (state.activeView === "usage") await loadUsageSnapshot();
  } catch {}
}

async function pollHotplugAndSystem() {
  try {
    const ver = await apiGet("/api/devices/version");
    if (state.deviceVersion && ver.version !== state.deviceVersion) await refreshDevices(true);

    const ms = await apiGet("/api/mouse/macros/status");
    $("chkMacroEngine").checked = !!ms.active;
    if (ms.rapidFire) renderRapidFireUI(ms.rapidFire);
    $("chkMicHotkey").checked = !!ms.micHotkeyEnabled;
    $("micMutedTopBadge").classList.toggle("hidden", !ms.micMuted);
    $("macroLogBox").innerHTML = ms.logs?.length ? ms.logs.map((l) => `<div>${escapeHtml(l)}</div>`).join("") : "Henüz tetiklenen makro yok.";

    const ks = await apiGet("/api/keyboard/macros/status");
    $("chkKbdMacroEngine").checked = !!ks.active;
    $("kbdLogBox").innerHTML = ks.logs?.length ? ks.logs.map((l) => `<div>${escapeHtml(l)}</div>`).join("") : "Henüz tetiklenen makro yok.";

    if (state.activeView === "device" && !$("keyboardWorkspace").classList.contains("hidden") && $("tabKbdLighting").classList.contains("active")) {
      await loadLedStatus();
    }
    if (state.activeView === "monster") await loadMonsterSnapshot(false);
    if (state.activeView === "usage") await loadRunningApps();
    await Promise.all([refreshSystemTray(false), loadSpotifyState(), loadNotifications(), loadBlicRgbState(true), loadMailSnapshot()]);
    try {
      const pi = await apiGet("/api/phone/info");
      if ($("phoneOnlineDot")) $("phoneOnlineDot").classList.toggle("hidden", !pi.phoneOnline);
    } catch {}
  } catch {}
}

// --- EVENTS ---
function bindEvents() {
  document.querySelectorAll(".accent-slider").forEach((s) => s.addEventListener("input", () => paintSlider(s)));

  $("btnRefresh").addEventListener("click", async () => {
    await Promise.all([refreshDevices(false), refreshSystemTray(true), loadWeather(true), loadNotifications(), loadRunningApps()]);
    setStatus("Tüm donanım ve sistem verileri yenilendi.");
  });
  if ($("inpDeviceSearch")) $("inpDeviceSearch").addEventListener("input", (e) => { state.deviceSearch = e.target.value; renderDeviceList(state.selectedInstanceId); });
  const doWxSearch = async () => {
    const city = $("inpWxCity").value.trim();
    if (!city) return;
    const res = await apiPost("/api/weather/city", { city });
    if (res.weather) renderWeatherUI(res.weather);
    setStatus(res.ok ? `Hava durumu güncellendi: ${res.weather?.city || city}` : (res.error || "Şehir bulunamadı."));
    if (res.ok) $("inpWxCity").value = "";
  };
  $("btnWxSearch").addEventListener("click", doWxSearch);
  $("inpWxCity").addEventListener("keydown", (e) => { if (e.key === "Enter") doWxSearch(); });
  $("btnOpenSystemTray").addEventListener("click", openSystemWorkspace);
  if ($("btnSidebarDevices")) $("btnSidebarDevices").addEventListener("click", openDevicesWorkspace);
  $("btnSidebarSystem").addEventListener("click", openSystemWorkspace);
  $("btnSidebarMonster").addEventListener("click", openMonsterWorkspace);
  $("btnSidebarUsage").addEventListener("click", openUsageWorkspace);
  $("btnSidebarSeries").addEventListener("click", openSeriesWorkspace);
  if ($("btnSidebarStudy")) $("btnSidebarStudy").addEventListener("click", openStudyWorkspace);
  if ($("btnSidebarDeals")) $("btnSidebarDeals").addEventListener("click", openDealsWorkspace);
  if ($("btnSidebarNotes")) $("btnSidebarNotes").addEventListener("click", openNotesWorkspace);
  if ($("btnSidebarTools")) $("btnSidebarTools").addEventListener("click", openToolsWorkspace);
  if ($("btnSidebarCreator")) $("btnSidebarCreator").addEventListener("click", openCreatorWorkspace);
  if ($("btnSidebarSports")) $("btnSidebarSports").addEventListener("click", openSportsWorkspace);
  if ($("btnSidebarMobileCtrl")) $("btnSidebarMobileCtrl").addEventListener("click", openMobileCtrlWorkspace);

  // Steam & Epic Games Deals Events
  document.querySelectorAll(".deals-flt").forEach((b) => b.addEventListener("click", () => {
    state.dealsFilter = b.dataset.flt || "all";
    renderDealsUI(null);
  }));
  if ($("inpDealsSearch")) $("inpDealsSearch").addEventListener("input", (e) => {
    state.dealsQuery = e.target.value;
    if (!state.dealsQuery.trim()) $("dealsStoreSearchRes")?.classList.add("hidden");
    renderDealsUI(null);
  });
  const doDealsStoreSearch = async () => {
    const q = ($("inpDealsSearch")?.value || "").trim();
    if (q.length < 2) { setStatus("En az 2 harf yazıp ara!"); return; }
    const box = $("dealsStoreSearchRes");
    if (!box) return;
    box.classList.remove("hidden");
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;padding:6px;">Steam mağazasında "${escapeHtml(q)}" aranıyor...</div>`;
    try {
      const r = await apiGet(`/api/deals/search?q=${encodeURIComponent(q)}`);
      const items = r.results || [];
      if (!items.length) {
        box.innerHTML = `<div class="text-muted" style="font-size:11.5px;padding:6px;">"${escapeHtml(q)}" bulunamadı.</div>`;
        return;
      }
      box.innerHTML = items.map((it, idx) => `
        <div class="yt-search-row">
          <div class="yt-search-left deal-sr-open" data-sr-idx="${idx}">
            ${it.thumbnail ? `<img src="${escapeHtml(it.thumbnail)}" style="width:52px;height:28px;border-radius:6px;object-fit:cover;flex-shrink:0;" />` : ""}
            <div style="min-width:0;">
              <div class="yt-search-name">${escapeHtml(it.title)}</div>
              <div class="yt-search-sub">Steam · ${it.discount > 0 ? `-%${it.discount} · ` : ""}${escapeHtml(it.salePriceText || "")}</div>
            </div>
          </div>
          <div class="yt-search-actions">
            <button type="button" class="yt-fav-btn deal-sr-fav" data-sr-idx="${idx}">★ Favoriye Ekle</button>
          </div>
        </div>`).join("");
      box.querySelectorAll(".deal-sr-open").forEach((el) => el.addEventListener("click", async () => {
        const it = items[Number(el.dataset.srIdx)];
        if (!it) return;
        const r2 = await apiPost("/api/deals/open", { store: "steam", url: it.url, steamAppId: it.steamAppId || "", title: it.title });
        if (r2?.message) setStatus(r2.message);
      }));
      box.querySelectorAll(".deal-sr-fav").forEach((b) => b.addEventListener("click", async (e) => {
        e.stopPropagation();
        const item = items[Number(b.dataset.srIdx)];
        if (!item) return;
        const res = await apiPost("/api/deals/favorite", item);
        renderDealsUI(res);
        if (res.message) setStatus(res.message);
      }));
    } catch {
      box.innerHTML = `<div class="text-muted" style="font-size:11.5px;padding:6px;">Arama başarısız — internet bağlantını kontrol et.</div>`;
    }
  };
  if ($("btnDealsStoreSearch")) $("btnDealsStoreSearch").addEventListener("click", doDealsStoreSearch);
  if ($("inpDealsSearch")) $("inpDealsSearch").addEventListener("keydown", (e) => { if (e.key === "Enter") doDealsStoreSearch(); });
  if ($("btnRefreshDeals")) $("btnRefreshDeals").addEventListener("click", async () => {
    setStatus("Steam & Epic Games indirimleri taranıyor...");
    renderDealsUI(await apiPost("/api/deals/refresh"));
    setStatus("Oyun indirimleri güncellendi!");
  });
  if ($("btnToggleSteamLibBox")) $("btnToggleSteamLibBox").addEventListener("click", () => $("dealsLibraryBox")?.classList.toggle("hidden"));
  if ($("chkDealsHideOwned")) $("chkDealsHideOwned").addEventListener("change", async (e) => {
    renderDealsUI(await apiPost("/api/deals/owned/hide", { hide: e.target.checked }));
    setStatus(e.target.checked ? "Sahip olduğun oyunlar indirimlerden gizlendi ✓" : "Tüm oyunlar (sende olanlar dahil) gösteriliyor.");
  });
  if ($("btnScanLocalLib")) $("btnScanLocalLib").addEventListener("click", async () => {
    const r = await apiPost("/api/deals/library/scan");
    renderDealsUI(r);
    setStatus(`PC kütüphanesi tarandı — ${r.ownedLibraryCount || 0} oyun tespit edildi!`);
  });
  if ($("btnConnectSteamLib")) $("btnConnectSteamLib").addEventListener("click", async () => {
    setStatus("Steam kütüphanesi çekiliyor...");
    const r = await apiPost("/api/deals/steam/connect", { profile: $("inpSteamProfileLink")?.value || "" });
    renderDealsUI(r);
    setStatus(r.ok ? (r.message || "Steam hesabı bağlandı!") : (r.error || "Bağlanamadı."));
  });
  if ($("btnDisconnectSteamLib")) $("btnDisconnectSteamLib").addEventListener("click", async () => {
    const r = await apiPost("/api/deals/steam/disconnect");
    renderDealsUI(r);
    setStatus(r.message || "Steam bağlantısı kesildi.");
  });

  // PDF Study & Summarizer Events (Supports up to 10 PDFs merged together!)
  const addStudyFiles = (fileList) => {
    const incoming = Array.from(fileList || []);
    if (!incoming.length) return;
    for (const file of incoming) {
      if (_pendingStudyFiles.length >= 20) {
        setStatus("En fazla 20 PDF aynı anda birleştirilebilir!");
        break;
      }
      if (file.size > 25 * 1024 * 1024) {
        setStatus(`${file.name} 25 MB'dan büyük olduğu için atlandı.`);
        continue;
      }
      const reader = new FileReader();
      const isText = /\.(txt|md)$/i.test(file.name);
      reader.onload = () => {
        if (_pendingStudyFiles.length >= 20) return;
        _pendingStudyFiles.push(
          isText
            ? { name: file.name, rawText: String(reader.result || "") }
            : { name: file.name, pdfBase64: String(reader.result || "") }
        );
        renderStudyQueue();
        setStatus(`${_pendingStudyFiles.length} dosya hazır — "Birleştir & Özetle"ye bas!`);
      };
      if (isText) reader.readAsText(file, "utf-8");
      else reader.readAsDataURL(file);
    }
  };
  if ($("btnAutoSortStudyQueue")) $("btnAutoSortStudyQueue").addEventListener("click", () => {
    autoSortPendingStudyFiles();
    setStatus("PDF listesi bölüm numarasına göre sıralandı!");
  });
  if ($("btnClearStudyQueue")) $("btnClearStudyQueue").addEventListener("click", () => {
    _pendingStudyFiles = [];
    if ($("inpStudyPdfFile")) $("inpStudyPdfFile").value = "";
    $("studySortPrompt")?.classList.add("hidden");
    renderStudyQueue();
  });
  if ($("studyDropZone") && $("inpStudyPdfFile")) {
    $("studyDropZone").addEventListener("click", () => $("inpStudyPdfFile").click());
    $("inpStudyPdfFile").addEventListener("change", (e) => { addStudyFiles(e.target.files); e.target.value = ""; });
    $("studyDropZone").addEventListener("dragover", (e) => { e.preventDefault(); $("studyDropZone").classList.add("dragover"); });
    $("studyDropZone").addEventListener("dragleave", () => $("studyDropZone").classList.remove("dragover"));
    $("studyDropZone").addEventListener("drop", (e) => {
      e.preventDefault(); $("studyDropZone").classList.remove("dragover");
      addStudyFiles(e.dataTransfer?.files);
    });
  }
  const executeStudySummarize = async (sortMode = "manual") => {
    $("studySortPrompt")?.classList.add("hidden");
    const pasted = ($("inpStudyText")?.value || "").trim();
    if (!_pendingStudyFiles.length && !pasted) { setStatus("Önce en az 1 PDF seç veya metin yapıştır!"); return; }
    const btn = $("btnRunStudySummarize");
    btn.disabled = true; btn.textContent = _pendingStudyFiles.length > 1 ? `⏳ ${_pendingStudyFiles.length} PDF birleştiriliyor...` : "⏳ Analiz ediliyor...";
    try {
      const aiPrompt = ($("inpStudyAiPrompt")?.value || "").trim();
      const payload = _pendingStudyFiles.length
        ? {
            files: _pendingStudyFiles.map((f) => ({ filename: f.name, pdfBase64: f.pdfBase64 || "", rawText: f.rawText || "" })),
            rawText: pasted,
            sortMode,
            aiPrompt,
          }
        : { filename: "Ders Notu", rawText: pasted, sortMode, aiPrompt };
      const res = await apiPost("/api/study/summarize", payload);
      if (res.ok) {
        state.selectedStudyId = res.entry?.id || null;
        _pendingStudyFiles = [];
        renderStudyQueue();
        renderStudySnapshot(res);
        setStatus(res.entry?.fileCount > 1 ? `${res.entry.fileCount} PDF birleştirildi ve özetlendi! ✨` : "PDF özetlendi ve soru çözüm yol haritası oluşturuldu! ✨");
      } else {
        setStatus(res.error || "PDF özetlenemedi.");
      }
    } finally {
      btn.disabled = false; btn.textContent = "✨ Birleştir & Özetle";
    }
  };
  if ($("btnRunStudySummarize")) $("btnRunStudySummarize").addEventListener("click", () => {
    const pasted = ($("inpStudyText")?.value || "").trim();
    if (!_pendingStudyFiles.length && !pasted) { setStatus("Önce en az 1 PDF seç veya metin yapıştır!"); return; }
    // When 2+ PDFs are queued, ask the user whether to Auto-Sort by Chapter # or keep their exact manual order!
    if (_pendingStudyFiles.length >= 2) {
      $("studySortPrompt")?.classList.remove("hidden");
      return;
    }
    executeStudySummarize("manual");
  });
  if ($("btnStudyGoAuto")) $("btnStudyGoAuto").addEventListener("click", () => executeStudySummarize("auto"));
  if ($("btnStudyGoManual")) $("btnStudyGoManual").addEventListener("click", () => executeStudySummarize("manual"));
  if ($("btnStudyCancelPrompt")) $("btnStudyCancelPrompt").addEventListener("click", () => $("studySortPrompt")?.classList.add("hidden"));
  if ($("btnToggleStudyAiBox")) $("btnToggleStudyAiBox").addEventListener("click", () => $("studyAiKeyBox")?.classList.toggle("hidden"));
  document.querySelectorAll(".study-ai-preset").forEach((b) => {
    b.addEventListener("click", () => {
      const inp = $("inpStudyAiPrompt");
      if (inp) { inp.value = b.dataset.prompt || ""; inp.focus(); }
    });
  });
  if ($("btnSaveStudyAiKey")) $("btnSaveStudyAiKey").addEventListener("click", async () => {
    const res = await apiPost("/api/study/ai-key", { apiKey: $("inpStudyGeminiKey")?.value || "" });
    if (res.ok) {
      $("studyAiKeyBox")?.classList.add("hidden");
      loadStudySnapshot();
      setStatus(res.hasAiKey ? "✨ Gemini AI özetleyici aktif edildi!" : "Yerel çevrimdışı özetleyiciye dönüldü.");
    }
  });
  if ($("btnOpenSettings")) $("btnOpenSettings").addEventListener("click", openSettingsWorkspace);
  if ($("btnOpenMail")) $("btnOpenMail").addEventListener("click", openMailWorkspace);
  if ($("selMailProvider")) $("selMailProvider").addEventListener("change", (e) => {
    $("mailCustomImapRow").classList.toggle("hidden", e.target.value !== "custom");
  });
  if ($("btnMailConnect")) $("btnMailConnect").addEventListener("click", async () => {
    const errEl = $("mailConnectErr");
    errEl.classList.add("hidden");
    $("btnMailConnect").textContent = "Bağlanıyor...";
    const res = await apiPost("/api/mail/connect", {
      provider: $("selMailProvider").value,
      email: $("inpMailAddr").value.trim(),
      password: $("inpMailPwd").value,
      host: $("inpMailHost").value.trim(),
      port: Number($("inpMailPort").value || 993),
    });
    $("btnMailConnect").textContent = "Hesabı Bağla & Senkronize Et";
    if (res.ok) {
      $("inpMailPwd").value = "";
      renderMailUI(res);
      setStatus(res.message || "Mail hesabı bağlandı!");
    } else {
      errEl.textContent = res.error || "Bağlantı başarısız!";
      errEl.classList.remove("hidden");
    }
  });
  if ($("btnMailSync")) $("btnMailSync").addEventListener("click", async () => {
    $("mailLastSync").textContent = "Yenileniyor...";
    renderMailUI(await apiPost("/api/mail/sync"));
    setStatus("Gelen kutusu güncellendi.");
  });
  if ($("btnMailDisconnect")) $("btnMailDisconnect").addEventListener("click", async () => {
    renderMailUI(await apiPost("/api/mail/disconnect"));
    setStatus("Mail bağlantısı kaldırıldı.");
  });

  // Followed YouTube Channels
  const doAddYtCh = async () => {
    const q = $("inpYtChannelQuery").value.trim();
    if (!q) return;
    $("btnAddYtChannel").textContent = "Aranıyor...";
    const res = await apiPost("/api/youtube/channels/add", { query: q });
    $("btnAddYtChannel").textContent = "+ Kanalı Takip Et";
    if (res.ok) {
      $("inpYtChannelQuery").value = "";
      renderYtChannelsUI(res);
      setStatus(res.message || "YouTube kanalı eklendi!");
    } else {
      setStatus(res.error || "Kanal bulunamadı.");
    }
  };
  if ($("btnAddYtChannel")) $("btnAddYtChannel").addEventListener("click", doAddYtCh);
  if ($("inpYtChannelQuery")) $("inpYtChannelQuery").addEventListener("keydown", (e) => { if (e.key === "Enter") doAddYtCh(); });
  if ($("inpYtChFilter")) $("inpYtChFilter").addEventListener("input", (e) => { state.ytFilterText = e.target.value; renderYtChannelsUI(null); });
  if ($("btnClearYtSearch")) $("btnClearYtSearch").addEventListener("click", () => {
    state.ytFilterText = "";
    if ($("inpYtChFilter")) $("inpYtChFilter").value = "";
    renderYtChannelsUI(null);
  });
  if ($("btnRefreshYtChannels")) $("btnRefreshYtChannels").addEventListener("click", async () => {
    setStatus("YouTube kanalları taranıyor...");
    renderYtChannelsUI(await apiPost("/api/youtube/channels/refresh"));
    setStatus("YouTube kanalları güncellendi.");
  });
  $("btnRefreshSystem").addEventListener("click", () => { refreshSystemTray(true); setStatus("Sistem bilgileri yenilendi."); });
  $("btnRefreshMonster").addEventListener("click", () => { loadMonsterSnapshot(true); setStatus("Monster donanım ve GPU verileri yenilendi."); });
  $("btnOpenMonsterCC").addEventListener("click", async () => {
    const res = await apiPost("/api/monster/open-cc");
    setStatus(res.message || "Monster Control Center açıldı.");
  });
  $("btnMonOpenCCLight").addEventListener("click", async () => {
    const res = await apiPost("/api/monster/open-cc");
    setStatus(res.message || "Monster Control Center açıldı.");
  });
  document.querySelectorAll(".mon-hub-card").forEach((c) => c.addEventListener("click", () => switchMonsterTab(c.dataset.monTab)));
  $("inpMonSearch").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    let firstMatch = null;
    document.querySelectorAll(".mon-hub-card").forEach((c) => {
      const hay = `${c.textContent} ${c.dataset.keywords || ""}`.toLowerCase();
      const hit = !q || hay.includes(q);
      c.classList.toggle("dimmed", !hit);
      if (hit && !firstMatch) firstMatch = c;
    });
    if (q && firstMatch) switchMonsterTab(firstMatch.dataset.monTab);
  });
  document.querySelectorAll(".mon-fan-btn").forEach((btn) => btn.addEventListener("click", async () => {
    const res = await apiPost("/api/monster/fan-mode", { mode: btn.dataset.fan });
    setStatus(res.message || "Fan modu güncellendi.");
    loadMonsterSnapshot(false);
  }));
  if ($("btnLangTR")) $("btnLangTR").addEventListener("click", () => { applyLanguage("tr"); setStatus("Dil Türkçe olarak ayarlandı."); });
  if ($("btnLangEN")) $("btnLangEN").addEventListener("click", () => { applyLanguage("en"); setStatus("Language switched to English."); });
  document.querySelectorAll(".theme-swatch").forEach((btn) => btn.addEventListener("click", async () => {
    const acc = btn.dataset.accent;
    applyThemeAccent(acc);
    await apiPost("/api/settings", { accent: acc });
    setStatus(`Tema rengi güncellendi: ${btn.title}`);
  }));
  if ($("inpAccentColorPicker")) {
    $("inpAccentColorPicker").addEventListener("input", (e) => applyThemeAccent(e.target.value));
    $("inpAccentColorPicker").addEventListener("change", async (e) => {
      const acc = e.target.value;
      applyThemeAccent(acc);
      await apiPost("/api/settings", { accent: acc });
      setStatus(`Özel tema rengi kaydedildi: ${acc.toUpperCase()}`);
    });
  }
  if ($("inpBgImageFile")) $("inpBgImageFile").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const dataUrl = await compressPcCtImage(file, 1440, 900);
      const op = Number($("slBgOpacity")?.value || 78);
      const bl = Number($("slBgBlur")?.value || 4);
      applyBackgroundSettings(dataUrl, op, bl);
      await apiPost("/api/settings", { bgImage: dataUrl, bgOpacity: op, bgBlur: bl });
      setStatus("🖼️ Arka plan resmi güncellendi (PC & Mobil senkron)!");
    } catch { setStatus("Arka plan resmi yüklenemedi."); }
    e.target.value = "";
  });
  if ($("btnClearBgImage")) $("btnClearBgImage").addEventListener("click", async () => {
    applyBackgroundSettings("", 78, 4);
    await apiPost("/api/settings", { bgImage: "" });
    setStatus("Arka plan siyaha sıfırlandı.");
  });
  if ($("slBgOpacity")) $("slBgOpacity").addEventListener("input", async (e) => {
    const op = Number(e.target.value);
    const bl = Number($("slBgBlur")?.value || 4);
    applyBackgroundSettings(state.appSettings?.bgImage || "", op, bl);
    if (state.appSettings) state.appSettings.bgOpacity = op;
    await apiPost("/api/settings", { bgOpacity: op });
  });
  if ($("slBgBlur")) $("slBgBlur").addEventListener("input", async (e) => {
    const bl = Number(e.target.value);
    const op = Number($("slBgOpacity")?.value || 78);
    applyBackgroundSettings(state.appSettings?.bgImage || "", op, bl);
    if (state.appSettings) state.appSettings.bgBlur = bl;
    await apiPost("/api/settings", { bgBlur: bl });
  });
  if ($("chkPhoneAutoConnect")) $("chkPhoneAutoConnect").addEventListener("change", async (e) => {
    const on = e.target.checked;
    await apiPost("/api/settings", { phoneAutoConnect: on });
    setStatus(on ? "📱 Telefon otomatik bağlantı AÇIK." : "📱 Telefon manuel bağlantı moduna alındı.");
  });
  if ($("chkSetShowSpotify")) $("chkSetShowSpotify").addEventListener("change", (e) => {
    const show = e.target.checked;
    setSpotifyWidgetVisible(show, true);
    setStatus(show ? "🎵 Spotify kısayolu açıldı." : "Spotify kısayolu gizlendi.");
  });
  if ($("btnSysSpotifyToggle")) $("btnSysSpotifyToggle").addEventListener("click", () => {
    const next = !state.spotifyVisible;
    setSpotifyWidgetVisible(next, true);
    setStatus(next ? "🎵 Spotify kısayolu açıldı!" : "Spotify kısayolu gizlendi.");
  });
  if ($("btnResetSpPos")) $("btnResetSpPos").addEventListener("click", () => {
    try { localStorage.removeItem("meleven_spotify_pos"); localStorage.removeItem("meleven_spotify_corner"); localStorage.removeItem("meleven_spotify_size"); } catch {}
    setSpotifyWidgetVisible(true, true);
    const el = $("spotifyCornerWidget");
    if (typeof el._snapReset === "function") el._snapReset();
    setStatus("Spotify kutusu sağ alt köşeye ve orta boyuta sıfırlandı.");
  });
  if ($("chkSetAutostart")) $("chkSetAutostart").addEventListener("change", async (e) => {
    const res = await apiPost("/api/settings", { autostart: e.target.checked });
    setStatus(res.autostart ? "Windows açılınca otomatik başlatma açıldı." : "Otomatik başlatma kapatıldı.");
  });
  if ($("selSetBrowser")) $("selSetBrowser").addEventListener("change", async (e) => {
    await apiPost("/api/settings", { browser: e.target.value });
    setStatus(`Dış link tarayıcısı: ${e.target.selectedOptions[0]?.textContent || e.target.value}`);
  });
  if ($("btnCreateShortcut")) $("btnCreateShortcut").addEventListener("click", async () => {
    const res = await apiPost("/api/settings/shortcut", { adminMode: false });
    setStatus(res.ok ? "✓ Masaüstüne izinsiz hızlı açılış kısayolu güncellendi!" : (res.error || "Kısayol oluşturulamadı."));
  });
  if ($("btnSaveLockPwd")) $("btnSaveLockPwd").addEventListener("click", async () => {
    const oldPassword = ($("inpSetOldLockPwd").value || "").trim();
    const newPassword = ($("inpSetNewLockPwd").value || "").trim();
    const msgEl = $("lockPwdChangeMsg");
    if (!oldPassword) {
      msgEl.textContent = "Önce mevcut (eski) şifreni gir!";
      msgEl.style.color = "#ff4d6d";
      msgEl.classList.remove("hidden");
      $("inpSetOldLockPwd").focus();
      return;
    }
    if (newPassword.length < 3) {
      msgEl.textContent = "Yeni şifre en az 3 karakter olmalı.";
      msgEl.style.color = "#ff4d6d";
      msgEl.classList.remove("hidden");
      $("inpSetNewLockPwd").focus();
      return;
    }
    const res = await apiPost("/api/settings/password", { oldPassword, newPassword });
    if (res.ok) {
      $("inpSetOldLockPwd").value = "";
      $("inpSetNewLockPwd").value = "";
      msgEl.textContent = "✓ Şifre başarıyla değiştirildi!";
      msgEl.style.color = "var(--green)";
      msgEl.classList.remove("hidden");
      setStatus("✓ Ekran kilidi zamanlayıcı şifresi güncellendi!");
    } else {
      msgEl.textContent = res.error || "Mevcut şifre hatalı!";
      msgEl.style.color = "#ff4d6d";
      msgEl.classList.remove("hidden");
      $("inpSetOldLockPwd").select();
    }
  });
  if ($("btnSetOpenPhone")) $("btnSetOpenPhone").addEventListener("click", openPhoneWorkspace);
  $("btnOpenPhoneModal").addEventListener("click", openPhoneWorkspace);
  document.querySelectorAll(".chk-phone-mod").forEach((chk) => chk.addEventListener("change", savePhoneModulesFromUI));
  if ($("btnPhoneModsAll")) $("btnPhoneModsAll").addEventListener("click", () => {
    document.querySelectorAll(".chk-phone-mod").forEach((c) => (c.checked = true));
    savePhoneModulesFromUI();
  });
  if ($("btnPhoneModsMinimal")) $("btnPhoneModsMinimal").addEventListener("click", () => {
    const basic = new Set(["spotify", "audio", "apps", "lockTimer"]);
    document.querySelectorAll(".chk-phone-mod").forEach((c) => (c.checked = basic.has(c.dataset.mod)));
    savePhoneModulesFromUI();
  });
  if ($("btnPhonePreviewLocal")) $("btnPhonePreviewLocal").addEventListener("click", () => {
    openInOpera(state.phoneMobileUrl || `${location.origin}/mobile`);
  });
  $("btnRequestPhoneBioUnlock").addEventListener("click", requestPhoneBiometricUnlock);

  const triggerElevation = async () => {
    const res = await apiPost("/api/monster/elevate");
    setStatus(res.message || "Yönetici yetkisi istendi.");
    if (res.restarting) {
      setTimeout(() => { loadMonsterSnapshot(true); loadAppSettings(); setStatus("✓ Yönetici yetkisiyle yeniden bağlanıldı — Donanım Fan & Laptop RGB aktif!"); }, 2600);
    }
  };
  $("btnMonElevateAdmin").addEventListener("click", triggerElevation);
  if ($("btnMonSetupAutoAdmin")) {
    $("btnMonSetupAutoAdmin").addEventListener("click", async () => {
      setStatus("Tek seferlik izinsiz oto-fan görevi kuruluyor (1 kez onay penceresi açılacak)...");
      const r = await apiPost("/api/monster/setup-auto-admin", {});
      setStatus(r.message || r.error || "Kurulum tamamlandı!");
    });
  }
  if ($("btnSetElevateAdmin")) $("btnSetElevateAdmin").addEventListener("click", triggerElevation);
  if ($("btnMonLapElevate")) $("btnMonLapElevate").addEventListener("click", triggerElevation);
  if ($("btnLapKbdElevate")) $("btnLapKbdElevate").addEventListener("click", triggerElevation);
  if ($("btnLapKbdOpenCC")) $("btnLapKbdOpenCC").addEventListener("click", async () => { const res = await apiPost("/api/monster/open-cc"); setStatus(res.message || "Monster CC açıldı."); });

  // Dedicated Built-in Laptop Keyboard RGB tab controls (synced with Monster EC!)
  const pushLapKbdTab = async (patch = {}) => {
    renderLaptopKbdDeckPreview();
    const res = await apiPost("/api/monster/laptop-kbd", {
      color: state.lapRgbColor,
      mode: $("selLapKbdMode").value,
      brightness: Number($("sliderLapKbdBright").value),
      power: $("selLapKbdMode").value !== "off",
      ...patch,
    });
    setStatus(res.message || "Laptop klavye ışığı güncellendi.");
  };
  document.querySelectorAll(".lap-kbd-swatch").forEach((b) => b.addEventListener("click", () => {
    state.lapRgbColor = b.dataset.color;
    $("inpLapKbdColor").value = state.lapRgbColor;
    document.querySelectorAll(".lap-kbd-swatch").forEach((x) => x.classList.toggle("active", x === b));
    if ($("selLapKbdMode").value === "off") $("selLapKbdMode").value = "static";
    pushLapKbdTab();
  }));
  $("inpLapKbdColor").addEventListener("input", (e) => { state.lapRgbColor = e.target.value; renderLaptopKbdDeckPreview(); });
  $("inpLapKbdColor").addEventListener("change", () => pushLapKbdTab());
  $("selLapKbdMode").addEventListener("change", () => pushLapKbdTab());
  $("sliderLapKbdBright").addEventListener("input", renderLaptopKbdDeckPreview);
  $("sliderLapKbdBright").addEventListener("change", () => pushLapKbdTab());

  // Monster Built-in Laptop Keyboard RGB controls
  const pushLaptopRgb = async (patch) => {
    const res = await apiPost("/api/monster/laptop-kbd", {
      color: state.lapRgbColor,
      mode: $("selLapRgbMode").value,
      brightness: Number($("sliderLapBright").value),
      power: $("selLapRgbMode").value !== "off",
      ...patch,
    });
    setStatus(res.message || "Laptop klavye ışığı güncellendi.");
  };
  document.querySelectorAll(".lap-swatch").forEach((b) => b.addEventListener("click", () => {
    state.lapRgbColor = b.dataset.color;
    $("inpLapRgbColor").value = state.lapRgbColor;
    $("labelLapRgbHex").textContent = state.lapRgbColor.toUpperCase();
    document.querySelectorAll(".lap-swatch").forEach((x) => x.classList.toggle("active", x === b));
    if ($("selLapRgbMode").value === "off") $("selLapRgbMode").value = "static";
    pushLaptopRgb({});
  }));
  $("inpLapRgbColor").addEventListener("change", (e) => {
    state.lapRgbColor = e.target.value;
    $("labelLapRgbHex").textContent = state.lapRgbColor.toUpperCase();
    pushLaptopRgb({});
  });
  $("selLapRgbMode").addEventListener("change", () => pushLaptopRgb({}));
  $("sliderLapBright").addEventListener("input", (e) => ($("labelLapBright").textContent = `${e.target.value} / 4`));
  $("sliderLapBright").addEventListener("change", () => pushLaptopRgb({}));
  $("sliderMonCpuMax").addEventListener("input", (e) => ($("labelMonCpuMax").textContent = `${e.target.value}%`));
  $("sliderMonCpuMax").addEventListener("change", async (e) => {
    const res = await apiPost("/api/monster/cpu-max", { percent: Number(e.target.value) });
    setStatus(res.message || "CPU limiti güncellendi.");
  });
  document.querySelectorAll(".mon-preset-btn").forEach((btn) => btn.addEventListener("click", async () => {
    const res = await apiPost("/api/monster/preset", { preset: btn.dataset.preset });
    setStatus(res.ok ? `Performans profili uygulandı: ${btn.querySelector(".test-pad-kicker").textContent}` : "Profil değiştirilemedi.");
    loadMonsterSnapshot(false);
  }));
  document.querySelectorAll(".mon-bat-btn").forEach((btn) => btn.addEventListener("click", async () => {
    const res = await apiPost("/api/monster/battery-mode", { mode: btn.dataset.bmode });
    setStatus(res.message || "Pil modu güncellendi.");
    loadMonsterSnapshot(false);
  }));
  document.querySelectorAll(".mon-color-btn").forEach((btn) => btn.addEventListener("click", async () => {
    const res = await apiPost("/api/monster/display/profile", { profile: btn.dataset.cprof });
    setStatus(res.message || "Ekran renk modu uygulandı.");
    loadMonsterSnapshot(false);
  }));
  $("sliderMonBright").addEventListener("input", (e) => ($("labelMonBright").textContent = `${e.target.value}%`));
  $("sliderMonBright").addEventListener("change", async (e) => {
    const res = await apiPost("/api/system/brightness", { brightness: Number(e.target.value) });
    setStatus(res.ok ? `Ekran parlaklığı %${res.brightness}.` : "Parlaklık değiştirilemedi.");
  });
  const turnOffScreen = async () => { const res = await apiPost("/api/monster/display/off"); setStatus(res.message || "Ekran kapatıldı."); };
  $("btnMonScreenOff").addEventListener("click", turnOffScreen);
  $("btnMonScreenOffQuick").addEventListener("click", turnOffScreen);
  $("chkMonWinLock").addEventListener("change", (e) => { $("chkLockWin").checked = e.target.checked; apiPost("/api/keyboard/gaming-lock", { blockWinKey: e.target.checked }); });
  $("chkMonTouchpad").addEventListener("change", (e) => { $("chkTpLeaveOn").checked = e.target.checked; updateTouchpadSetting({ leaveOnWithMouse: e.target.checked }); });
  $("btnMonMicToggle").addEventListener("click", async () => { const res = await apiPost("/api/audio/mic-toggle"); $("micMutedTopBadge").classList.toggle("hidden", !res.muted); setStatus(res.muted ? "Mikrofon susturuldu." : "Mikrofon açıldı."); });
  const jumpToCategory = (cat, tabGroup, tabId, preferBlic = false) => {
    const dev = preferBlic
      ? (state.devices.find((d) => d.modelTag === "BLIC_T60") || state.devices.find((d) => d.category === cat))
      : state.devices.find((d) => d.category === cat);
    if (!dev) return;
    state.activeView = "device";
    clearSidebarNavSelection();
    if ($("btnSidebarDevices")) $("btnSidebarDevices").classList.add("selected");
    syncDevicesDockVisibility();
    state.selectedInstanceId = dev.instanceId;
    renderDeviceList(dev.instanceId);
    if (tabGroup && tabId) switchTab(tabGroup, tabId);
  };
  $("btnMonGoBlicRgb").addEventListener("click", () => jumpToCategory("Keyboard", "kbd", "tabKbdLighting", true));
  $("btnMonGoKbdMap").addEventListener("click", () => jumpToCategory("Keyboard", "kbd", "tabKbdMacros", false));
  $("btnMonGoCamera").addEventListener("click", () => jumpToCategory("Camera"));

  // Corner / Floating Draggable Spotify Controller
  initDraggableSpotifyWidget();
  $("btnSpOpen").addEventListener("click", async () => renderSpotifyUI(await apiPost("/api/spotify/control", { action: "open" })));
  $("btnSpCollapse").addEventListener("click", () => {
    const collapsed = $("spotifyCornerWidget").classList.toggle("collapsed");
    $("btnSpCollapse").textContent = collapsed ? "+" : "−";
  });
  $("btnSpPrev").addEventListener("click", async () => renderSpotifyUI(await apiPost("/api/spotify/control", { action: "prev" })));
  $("btnSpPlayPause").addEventListener("click", async () => renderSpotifyUI(await apiPost("/api/spotify/control", { action: "play_pause" })));
  $("btnSpNext").addEventListener("click", async () => renderSpotifyUI(await apiPost("/api/spotify/control", { action: "next" })));
  $("btnSpMute").addEventListener("click", async () => renderSpotifyUI(await apiPost("/api/spotify/control", { action: "toggle_mute" })));
  const pushSpotifyVol = (val) => {
    if (state.spVolTimer) clearTimeout(state.spVolTimer);
    state.spVolTimer = setTimeout(async () => {
      try {
        const res = await apiPost("/api/spotify/volume", { volume: Number(val), muted: Number(val) === 0 });
        if (document.activeElement !== $("sliderSpVol")) renderSpotifyUI(res);
      } catch {}
    }, 85);
  };
  $("sliderSpVol").addEventListener("input", (e) => {
    $("labelSpVol").textContent = `${e.target.value}%`;
    paintSlider(e.target);
    pushSpotifyVol(e.target.value);
  });
  $("sliderSpVol").addEventListener("change", async (e) => {
    if (state.spVolTimer) clearTimeout(state.spVolTimer);
    renderSpotifyUI(await apiPost("/api/spotify/volume", { volume: Number(e.target.value), muted: Number(e.target.value) === 0 }));
  });

  // Running / Launchable Apps & Daily/Weekly/Monthly App Usage Tracker
  $("btnRefreshUsage").addEventListener("click", () => { loadLaunchableApps($("inpAppLaunchSearch")?.value || ""); loadRunningApps(); loadUsageSnapshot(); });
  if ($("btnRefreshOpenApps")) $("btnRefreshOpenApps").addEventListener("click", () => { loadRunningApps(); setStatus("Açık uygulamalar listesi yenilendi."); });
  if ($("inpAppLaunchSearch")) {
    $("inpAppLaunchSearch").addEventListener("input", (e) => renderLaunchableAppsInstant(e.target.value));
    $("inpAppLaunchSearch").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        const first = $("appLaunchResults")?.querySelector(".app-launch-tile");
        if (first) first.click();
      }
    });
  }
  if ($("btnUsageDay")) $("btnUsageDay").addEventListener("click", () => setUsagePeriod("day"));
  if ($("btnUsageWeek")) $("btnUsageWeek").addEventListener("click", () => setUsagePeriod("week"));
  if ($("btnUsageMonth")) $("btnUsageMonth").addEventListener("click", () => setUsagePeriod("month"));
  $("btnResetUsage").addEventListener("click", async () => { await apiPost("/api/usage/reset"); await loadUsageSnapshot(); setStatus("Bugünkü uygulama kullanım süreleri sıfırlandı."); });

  // TV Series Tracker
  $("btnRefreshSeries").addEventListener("click", async () => {
    $("seriesLastUpd").textContent = "Güncelleniyor...";
    renderSeriesUI(await apiPost("/api/series/refresh"));
    setStatus("Dizi gelişmeleri güncellendi.");
  });
  $("btnAddSeries").addEventListener("click", async () => {
    const title = $("inpSeriesTitle").value.trim();
    if (!title) return;
    const dowRaw = $("selSeriesDay").value;
    renderSeriesUI(await apiPost("/api/series/add", {
      title,
      channel: $("inpSeriesChannel").value.trim(),
      dayOfWeek: dowRaw === "" ? null : Number(dowRaw),
      episode: 1,
    }));
    $("inpSeriesTitle").value = "";
    $("inpSeriesChannel").value = "";
    setStatus(`"${title}" takip listesine eklendi.`);
  });

  // Compact Notification Popover (anchored under Bell button, no screen blur!)
  $("btnOpenNotifDrawer").addEventListener("click", async (e) => {
    e.stopPropagation();
    const pop = $("notifPopover");
    const willOpen = pop.classList.contains("hidden");
    pop.classList.toggle("hidden", !willOpen);
    if (willOpen) await loadNotifications();
  });
  document.addEventListener("click", (e) => {
    const pop = $("notifPopover");
    if (pop && !pop.classList.contains("hidden") && !pop.contains(e.target) && !$("btnOpenNotifDrawer").contains(e.target)) {
      pop.classList.add("hidden");
    }
    if (state.armedQuickTile && !state.armedQuickTile.contains(e.target)) {
      disarmQuickTile();
    }
  });
  $("btnNotifReadAll").addEventListener("click", async () => renderNotificationsUI(await apiPost("/api/notifications/read-all")));
  $("btnNotifClear").addEventListener("click", async () => renderNotificationsUI(await apiPost("/api/notifications/clear")));
  const onBatThreshChange = async (e) => {
    renderNotificationsUI(await apiPost("/api/notifications/config", { threshold: Number(e.target.value) }));
    setStatus(`Düşük şarj uyarı eşiği ≤%${e.target.value} olarak ayarlandı.`);
  };
  if ($("selBatAlertThresh")) $("selBatAlertThresh").addEventListener("change", onBatThreshChange);
  if ($("selBatAlertThreshSettings")) $("selBatAlertThreshSettings").addEventListener("change", onBatThreshChange);
  $("btnTestBatAlert").addEventListener("click", async () => {
    renderNotificationsUI(await apiPost("/api/notifications/test-battery"));
  });

  // Lock / Shutdown Timer (up to 10 hours!)
  if ($("btnLockActLock")) $("btnLockActLock").addEventListener("click", () => setPcLockTimerAction("lock"));
  if ($("btnLockActShutdown")) $("btnLockActShutdown").addEventListener("click", () => setPcLockTimerAction("shutdown"));
  document.querySelectorAll(".lock-preset").forEach((btn) => btn.addEventListener("click", async () => {
    const totalMin = Number(btn.dataset.min);
    const hrs = Math.floor(totalMin / 60), mins = totalMin % 60;
    if ($("inpLockHr")) $("inpLockHr").value = hrs;
    $("inpLockMin").value = mins; $("inpLockSec").value = 0;
    const act = state.lockTimerAction || "lock";
    let pwd = "";
    if (state.lockTimerActive) {
      pwd = prompt("Süre şu an aktif! Değişiklik yapmak için şifreni gir:") || "";
      if (!pwd) return;
    }
    const st = await apiPost("/api/system/lock-timer/start", { seconds: totalMin * 60, action: act, password: pwd });
    if (st && st.ok === false) { setStatus(st.error || "Hatalı şifre!"); return; }
    renderLockTimerUI(st);
    setStatus(`${act === "shutdown" ? "PC kapatma" : "Ekran kilitleme"} zamanlayıcısı başladı (${st.formatted}).`);
  }));
  $("btnStartLockTimer").addEventListener("click", async () => {
    const hrs = Math.max(0, Math.min(10, Number($("inpLockHr")?.value) || 0));
    const mins = Math.max(0, Math.min(59, Number($("inpLockMin").value) || 0));
    const secs = Math.max(0, Math.min(59, Number($("inpLockSec").value) || 0));
    const total = hrs * 3600 + mins * 60 + secs;
    if (total < 5) { setStatus("En az 5 saniye süre girmelisin."); return; }
    if (total > 36000) { setStatus("En fazla 10 saat seçebilirsin."); return; }
    const act = state.lockTimerAction || "lock";
    let pwd = "";
    if (state.lockTimerActive) {
      pwd = prompt("Süre şu an aktif! Süreyi veya işlemi değiştirmek için şifreni gir:") || "";
      if (!pwd) return;
    }
    const st = await apiPost("/api/system/lock-timer/start", { seconds: total, action: act, password: pwd });
    if (st && st.ok === false) { setStatus(st.error || "Hatalı şifre!"); return; }
    renderLockTimerUI(st);
    setStatus(`${act === "shutdown" ? "PC kapatma" : "Ekran kilitleme"} zamanlayıcısı başladı (${st.formatted}).`);
  });
  $("btnCancelLockTimer").addEventListener("click", async () => {
    openLockCancelModal();
  });
  $("btnTimerModeLock").addEventListener("click", () => switchTimerMode("lock"));
  $("btnTimerModeSw").addEventListener("click", () => { switchTimerMode("sw"); renderStopwatchUI(); });
  $("btnTimerModeCd").addEventListener("click", () => { switchTimerMode("cd"); loadPcCustomTimers(); });
  $("btnSwStartPause").addEventListener("click", toggleStopwatch);
  $("btnSwLap").addEventListener("click", recordStopwatchLap);
  $("btnSwReset").addEventListener("click", resetStopwatch);
  if ($("btnCdStartPause")) $("btnCdStartPause").addEventListener("click", toggleCountdown);
  if ($("btnCdReset")) $("btnCdReset").addEventListener("click", resetCountdown);
  bindPcCustomTimers();
  document.querySelectorAll(".cd-preset").forEach((btn) => btn.addEventListener("click", () => {
    const totalMin = Number(btn.dataset.min);
    if ($("inpCdHr")) $("inpCdHr").value = Math.floor(totalMin / 60);
    $("inpCdMin").value = totalMin % 60; $("inpCdSec").value = 0;
    state.cdRunning = false; clearInterval(state.cdInterval);
    state.cdTotalSec = totalMin * 60; state.cdRemSec = totalMin * 60;
    $("btnCdStartPause").textContent = "▶ Başlat";
    toggleCountdown();
  }));
  $("btnLockPwdClose").addEventListener("click", closeLockCancelModal);
  $("btnLockPwdAbort").addEventListener("click", closeLockCancelModal);
  $("btnLockPwdConfirm").addEventListener("click", submitLockCancelPassword);
  $("inpLockCancelPwd").addEventListener("keydown", (e) => { if (e.key === "Enter") submitLockCancelPassword(); });
  $("lockCancelModal").addEventListener("click", (e) => { if (e.target === $("lockCancelModal")) closeLockCancelModal(); });

  if ($("chkLolAutoAccept")) $("chkLolAutoAccept").addEventListener("change", async (e) => {
    const res = await apiPost("/api/game/auto-accept", { enabled: e.target.checked, delaySec: Number($("selLolDelay")?.value || 1) });
    renderLolAutoAcceptUI(res);
    setStatus(res.enabled ? "🎮 LoL & CS2 Oto Maç Kabul AÇILDI!" : "Oto Maç Kabul kapatıldı.");
  });
  if ($("btnToggleGameLol")) $("btnToggleGameLol").addEventListener("click", async () => {
    const cur = state.gameAutoAccept?.lolEnabled !== false;
    const res = await apiPost("/api/game/auto-accept", { lolEnabled: !cur });
    renderLolAutoAcceptUI(res);
    setStatus(res.lolEnabled ? "LoL Oto Kabul aktif." : "LoL Oto Kabul devre dışı.");
  });
  if ($("btnToggleGameCs2")) $("btnToggleGameCs2").addEventListener("click", async () => {
    const cur = state.gameAutoAccept?.cs2Enabled !== false;
    const res = await apiPost("/api/game/auto-accept", { cs2Enabled: !cur });
    renderLolAutoAcceptUI(res);
    setStatus(res.cs2Enabled ? "CS2 Oto Kabul aktif." : "CS2 Oto Kabul devre dışı.");
  });
  if ($("selLolDelay")) $("selLolDelay").addEventListener("change", async (e) => {
    const res = await apiPost("/api/game/auto-accept", { delaySec: Number(e.target.value) });
    renderLolAutoAcceptUI(res);
    setStatus(`Oto kabul gecikmesi: ${res.delaySec} sn`);
  });

  // PC Power Controls (2-click safe confirmation to avoid accidental shutdown!)
  let _armedPowerBtn = null;
  let _armedPowerTimer = null;
  const resetPowerArm = () => {
    if (_armedPowerBtn) {
      _armedPowerBtn.textContent = _armedPowerBtn.dataset.label || _armedPowerBtn.textContent;
      _armedPowerBtn.classList.remove("btn-danger");
      if (_armedPowerBtn.id === "btnPcShutdown") _armedPowerBtn.classList.add("btn-danger");
      _armedPowerBtn = null;
    }
    clearTimeout(_armedPowerTimer);
  };
  document.querySelectorAll("[data-power]").forEach((btn) => btn.addEventListener("click", async () => {
    if (_armedPowerBtn !== btn) {
      resetPowerArm();
      _armedPowerBtn = btn;
      btn.textContent = "⚠ Emin misin? Tekrar Tıkla!";
      btn.classList.add("btn-danger");
      _armedPowerTimer = setTimeout(resetPowerArm, 4500);
      return;
    }
    const act = btn.dataset.power;
    const delaySec = Number(btn.dataset.delay || 3);
    resetPowerArm();
    const res = await apiPost("/api/system/power-action", { action: act, delaySec });
    setStatus(res.message || "Güç komutu gönderildi.");
  }));
  if ($("btnPcShutAbort")) $("btnPcShutAbort").addEventListener("click", async () => {
    resetPowerArm();
    const res = await apiPost("/api/system/power-action", { action: "abort" });
    setStatus(res.message || "Kapatma iptal edildi.");
  });

  // System controls
  $("sliderSysBrightness").addEventListener("input", (e) => ($("labelSysBrightness").textContent = `${e.target.value}%`));
  $("sliderSysBrightness").addEventListener("change", async (e) => { const res = await apiPost("/api/system/brightness", { brightness: Number(e.target.value) }); setStatus(res.ok ? `Ekran parlaklığı %${res.brightness}.` : "Parlaklık değiştirilemedi."); });
  document.querySelectorAll(".bright-preset").forEach((btn) => btn.addEventListener("click", async () => { const v = Number(btn.dataset.val); $("sliderSysBrightness").value = v; $("labelSysBrightness").textContent = `${v}%`; paintSlider($("sliderSysBrightness")); await apiPost("/api/system/brightness", { brightness: v }); }));
  $("sliderSysVolume").addEventListener("input", (e) => ($("labelSysVolume").textContent = `${e.target.value}%`));
  $("sliderSysVolume").addEventListener("change", async (e) => { await apiPost("/api/audio/state", { id: "", volume: Number(e.target.value), muted: false }); await refreshSystemTray(false); });
  $("btnSysMuteMaster").addEventListener("click", async () => { await apiPost("/api/audio/state", { id: "", muted: !state.systemTray?.masterAudio?.muted }); await refreshSystemTray(false); });
  $("btnSysMicToggle").addEventListener("click", async () => { const res = await apiPost("/api/audio/mic-toggle"); $("micMutedTopBadge").classList.toggle("hidden", !res.muted); setStatus(res.muted ? "Mikrofon susturuldu." : "Mikrofon açıldı."); });
  $("btnWifiDisconnect").addEventListener("click", async () => { await apiPost("/api/system/wifi-disconnect"); await refreshSystemTray(true); setStatus("Wi-Fi bağlantısı kesildi."); });
  document.querySelectorAll(".sys-action-btn").forEach((btn) => btn.addEventListener("click", async () => {
    const res = await apiPost("/api/system/action", { action: btn.dataset.action, mode: "settings" });
    setStatus(res.message || `Açıldı: ${btn.textContent.trim()}`);
  }));
  document.querySelectorAll(".q-tool-btn").forEach((btn) => btn.addEventListener("click", (e) => {
    e.stopPropagation();
    armQuickTile(btn);
  }));
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      disarmQuickTile();
      if (!$("lockCancelModal").classList.contains("hidden")) closeLockCancelModal();
      if ($("notifPopover") && !$("notifPopover").classList.contains("hidden")) $("notifPopover").classList.add("hidden");
    }
  });

  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => btn.addEventListener("click", () => {
    switchTab(btn.dataset.group, btn.dataset.tab);
    if (btn.dataset.tab === "tabPolling") drawPollingChart();
    if (btn.dataset.tab === "tabKbdLighting") loadLedStatus();
  }));

  // Blic T60 REAL HARDWARE RGB Studio (Hyrax HCK61 Direct USB HID!)
  document.querySelectorAll(".color-swatch").forEach((btn) => btn.addEventListener("click", () => {
    setRgbColor(btn.dataset.color, true, true);
    setStatus(`Blic T60 gerçek donanım rengi uygulandı: ${btn.title}`);
  }));
  $("inpRgbColor").addEventListener("input", (e) => setRgbColor(e.target.value, true, false));
  $("inpRgbColor").addEventListener("change", (e) => setRgbColor(e.target.value, true, true));
  $("selRgbMode").addEventListener("change", () => {
    applyT60RgbPreview();
    pushBlicRgbToHardware(true);
    setStatus(`Blic T60 RGB modu güncellendi: ${$("selRgbMode").selectedOptions[0]?.textContent || ""}`);
  });
  $("sliderRgbBright").addEventListener("input", () => { applyT60RgbPreview(); pushBlicRgbToHardware(false); });
  $("sliderRgbBright").addEventListener("change", () => pushBlicRgbToHardware(true));
  if ($("sliderRgbSpeed")) {
    $("sliderRgbSpeed").addEventListener("input", () => { applyT60RgbPreview(); pushBlicRgbToHardware(false); });
    $("sliderRgbSpeed").addEventListener("change", () => pushBlicRgbToHardware(true));
  }
  $("btnRgbPaintAll").addEventListener("click", () => {
    state.rgbPerKeyColors = {};
    $("selRgbMode").value = "static";
    applyT60RgbPreview();
    pushBlicRgbToHardware(true);
    setStatus(`Blic T60 tüm tuşlar ${state.rgbSelectedColor.toUpperCase()} rengine boyandı!`);
  });
  document.querySelectorAll(".blic-game-preset").forEach((btn) => btn.addEventListener("click", async () => {
    const res = await apiPost("/api/keyboard/blic-rgb", { gamePreset: btn.dataset.preset });
    if (res.perKeyColors) state.rgbPerKeyColors = res.perKeyColors;
    $("selRgbMode").value = "custom";
    applyT60RgbPreview();
    renderBlicRgbStatus(res);
    setStatus(`Oyun Tuş Profili uygulandı: ${btn.textContent}`);
  }));
  $("btnRgbDirLeft").addEventListener("click", () => {
    state.blicRgbDir = "left";
    $("btnRgbDirLeft").className = "btn btn-primary btn-xs";
    $("btnRgbDirRight").className = "btn btn-ghost btn-xs";
    pushBlicRgbToHardware(true, { direction: "left" });
  });
  $("btnRgbDirRight").addEventListener("click", () => {
    state.blicRgbDir = "right";
    $("btnRgbDirRight").className = "btn btn-primary btn-xs";
    $("btnRgbDirLeft").className = "btn btn-ghost btn-xs";
    pushBlicRgbToHardware(true, { direction: "right" });
  });
  if ($("btnRgbReleaseHw")) {
    $("btnRgbReleaseHw").addEventListener("click", () => {
      $("selRgbMode").value = "hardware";
      applyT60RgbPreview();
      pushBlicRgbToHardware(true, { mode: "hardware", active: false });
      setStatus("Klavye kendi dahili Fn ışık moduna bırakıldı.");
    });
  }
  if ($("btnRgbFactoryReset")) {
    $("btnRgbFactoryReset").addEventListener("click", async () => {
      const res = await apiPost("/api/keyboard/blic-rgb/reset");
      state.rgbPerKeyColors = {};
      state.rgbSelectedColor = "#00e664";
      $("selRgbMode").value = "hardware";
      $("sliderRgbBright").value = 100;
      if ($("sliderRgbSpeed")) $("sliderRgbSpeed").value = 5;
      paintAllSliders();
      applyT60RgbPreview();
      renderBlicRgbStatus(res);
      setStatus(res.message || "Blic T60 fabrika ayarlarına döndürüldü!");
    });
  }

  // Google Account OAuth buttons
  if ($("btnSaveGoogleOAuth")) $("btnSaveGoogleOAuth").addEventListener("click", async () => {
    const msgEl = $("googleAuthMsg");
    const res = await apiPost("/api/google/config", {
      clientId: $("inpGoogleClientId").value.trim(),
      clientSecret: $("inpGoogleClientSecret").value.trim(),
    });
    msgEl.textContent = res.ok ? `✓ ${res.message}` : (res.error || "Kaydedilemedi.");
    msgEl.style.color = res.ok ? "var(--green)" : "#ff4d6d";
    msgEl.classList.remove("hidden");
    if (res.ok) renderGoogleStatusUI(res);
  });
  if ($("btnGoogleLogin")) $("btnGoogleLogin").addEventListener("click", async () => {
    const msgEl = $("googleAuthMsg");
    const res = await apiPost("/api/google/login");
    if (res.ok) {
      msgEl.textContent = "Tarayıcıda Google giriş sayfası açıldı — onayladıktan sonra otomatik bağlanacak...";
      msgEl.style.color = "var(--green)";
      msgEl.classList.remove("hidden");
      setStatus("Google giriş sayfası açıldı!");
      const pollG = setInterval(async () => {
        try {
          const st = await apiGet("/api/google/status");
          if (st.connected) {
            clearInterval(pollG);
            renderGoogleStatusUI(st);
            msgEl.textContent = `✓ Bağlandı: ${st.email} — Gmail ve YouTube abonelikleri aktarılıyor!`;
            loadMailSnapshot();
            loadYtChannels();
          }
        } catch {}
      }, 2000);
      setTimeout(() => clearInterval(pollG), 120000);
    } else {
      msgEl.textContent = res.error || "Önce Google Client ID girip kaydet.";
      msgEl.style.color = "#ff4d6d";
      msgEl.classList.remove("hidden");
    }
  });
  if ($("btnGoogleSync")) $("btnGoogleSync").addEventListener("click", async () => {
    setStatus("Google Gmail & YouTube abonelikleri senkronize ediliyor...");
    const res = await apiPost("/api/google/sync");
    if (res.mail) renderMailUI(res.mail);
    loadYtChannels();
    setStatus(`✓ Senkron tamamlandı! (+${res.ytAdded || 0} yeni YouTube kanalı eklendi)`);
  });
  if ($("btnGoogleDisconnect")) $("btnGoogleDisconnect").addEventListener("click", async () => {
    renderGoogleStatusUI(await apiPost("/api/google/disconnect"));
    loadMailSnapshot();
    setStatus("Google hesabı bağlantısı kaldırıldı.");
  });
  if ($("btnCopyGoogleRedirect")) $("btnCopyGoogleRedirect").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("googleRedirectUriText").textContent); setStatus("Redirect URI kopyalandı!"); } catch {}
  });
  if ($("btnOpenGoogleConsole")) $("btnOpenGoogleConsole").addEventListener("click", () => openInOpera("https://console.cloud.google.com/apis/credentials"));
  if ($("btnMailGoGoogle")) $("btnMailGoGoogle").addEventListener("click", openSettingsWorkspace);
  if ($("btnYtGoGoogle")) $("btnYtGoGoogle").addEventListener("click", openSettingsWorkspace);

  // Camera
  $("btnCamToggle").addEventListener("click", () => (state.camStream ? stopCameraStream() : startCameraStream()));
  $("btnCamSnap").addEventListener("click", captureCameraPhoto);
  $("selCamRes").addEventListener("change", () => { if (state.camStream) startCameraStream(); });
  $("chkCamMirror").addEventListener("change", updateCameraFilter);
  $("chkCamGrid").addEventListener("change", (e) => $("camGridOverlay").classList.toggle("hidden", !e.target.checked));
  ["sliderCamBright", "sliderCamContrast", "sliderCamSat", "sliderCamZoom"].forEach((id) => $(id).addEventListener("input", updateCameraFilter));
  $("btnCamResetFx").addEventListener("click", () => { $("sliderCamBright").value = 100; $("sliderCamContrast").value = 100; $("sliderCamSat").value = 100; $("sliderCamZoom").value = 10; paintAllSliders(); updateCameraFilter(); });

  // Unified Audio
  $("sliderOutMaster").addEventListener("input", (e) => ($("labelOutMaster").textContent = `${e.target.value}%`));
  $("sliderOutMaster").addEventListener("change", (e) => updateAudioOutput({ volume: Number(e.target.value), muted: false }, `Çıkış sesi %${e.target.value}.`));
  $("sliderAudioLeft").addEventListener("input", (e) => ($("labelAudioLeft").textContent = `${e.target.value}%`));
  $("sliderAudioLeft").addEventListener("change", (e) => updateAudioOutput({ leftVolume: Number(e.target.value), rightVolume: Number($("sliderAudioRight").value) }, `Sol kulak %${e.target.value}.`));
  $("sliderAudioRight").addEventListener("input", (e) => ($("labelAudioRight").textContent = `${e.target.value}%`));
  $("sliderAudioRight").addEventListener("change", (e) => updateAudioOutput({ leftVolume: Number($("sliderAudioLeft").value), rightVolume: Number(e.target.value) }, `Sağ kulak %${e.target.value}.`));
  $("btnBalanceEqual").addEventListener("click", () => { const v = Number($("sliderOutMaster").value); updateAudioOutput({ leftVolume: v, rightVolume: v }, `Kanallar %${v} eşitlendi.`); });
  document.querySelectorAll(".audio-preset").forEach((btn) => btn.addEventListener("click", () => { const v = Number(btn.dataset.vol); updateAudioOutput({ volume: v, leftVolume: v, rightVolume: v, muted: false }, `Ses %${v}.`); }));
  $("btnAudioOutMute").addEventListener("click", () => updateAudioOutput({ muted: !state.audioPair.output?.muted }));
  $("btnAudioOutSetDefault").addEventListener("click", async () => { const d = getSelectedDevice(); if (d?.outputEndpointId) { await apiPost("/api/audio/set-default", { id: d.outputEndpointId }); await loadAudioPair(d); } });
  $("sliderInMaster").addEventListener("input", (e) => ($("labelInMaster").textContent = `${e.target.value}%`));
  $("sliderInMaster").addEventListener("change", (e) => updateAudioInput({ volume: Number(e.target.value), muted: false }));
  $("btnAudioInMute").addEventListener("click", () => updateAudioInput({ muted: !state.audioPair.input?.muted }));
  $("btnAudioInSetDefault").addEventListener("click", async () => { const d = getSelectedDevice(); if (d?.inputEndpointId) { await apiPost("/api/audio/set-default", { id: d.inputEndpointId }); await loadAudioPair(d); } });
  $("chkMicHotkey").addEventListener("change", (e) => apiPost("/api/audio/mic-hotkey", { enabled: e.target.checked }));
  $("btnTestLeftEar").addEventListener("click", () => playStereoTest("left"));
  $("btnTestRightEar").addEventListener("click", () => playStereoTest("right"));
  $("btnTestStereoPan").addEventListener("click", () => playStereoTest("pan"));
  $("btnStopTone").addEventListener("click", stopTestTone);
  document.querySelectorAll(".freq-btn").forEach((btn) => btn.addEventListener("click", () => playFreqTest(Number(btn.dataset.hz))));

  // Touchpad
  $("sliderTpSpeed").addEventListener("input", (e) => ($("labelTpSpeed").textContent = `${e.target.value} / 20`));
  $("sliderTpSpeed").addEventListener("change", (e) => updateTouchpadSetting({ touchpadSpeed: Number(e.target.value) }));
  $("sliderTpPalm").addEventListener("input", (e) => ($("labelTpPalm").textContent = PALM_LABELS[Number(e.target.value)] || e.target.value));
  $("sliderTpPalm").addEventListener("change", (e) => updateTouchpadSetting({ palmRejection: Number(e.target.value) }));
  $("chkTpLeaveOn").addEventListener("change", (e) => updateTouchpadSetting({ leaveOnWithMouse: e.target.checked }));
  $("chkTpTap").addEventListener("change", (e) => updateTouchpadSetting({ tapToClick: e.target.checked }));
  $("chkTpTwoFinger").addEventListener("change", (e) => updateTouchpadSetting({ twoFingerRightClick: e.target.checked }));
  $("chkTpNaturalScroll").addEventListener("change", (e) => updateTouchpadSetting({ naturalScroll: e.target.checked }));
  $("chkTpZoom").addEventListener("change", (e) => updateTouchpadSetting({ pinchZoom: e.target.checked }));
  $("btnOpenWinTouchpad").addEventListener("click", () => apiPost("/api/touchpad/open-windows"));
  const tpSurf = $("tpTestSurface");
  tpSurf.addEventListener("mousemove", (e) => ($("tpTestReadout").textContent = `Hareket · X: ${e.offsetX}  Y: ${e.offsetY}`));
  tpSurf.addEventListener("mousedown", (e) => ($("tpTestReadout").textContent = e.button === 2 ? "İki parmak / Sağ tık algılandı!" : "Dokunma / Sol tık algılandı!"));
  tpSurf.addEventListener("wheel", (e) => { e.preventDefault(); $("tpTestReadout").textContent = `Kaydırma: ${e.deltaY > 0 ? "Aşağı ▼" : "Yukarı ▲"}`; });
  tpSurf.addEventListener("contextmenu", (e) => e.preventDefault());

  // Mouse
  $("sliderSpeed").addEventListener("input", (e) => ($("labelSpeed").textContent = Number(e.target.value) === 10 ? "10 / 20 (1:1 Saf)" : `${e.target.value} / 20`));
  $("sliderSpeed").addEventListener("change", (e) => updateMouseSetting({ pointerSpeed: Number(e.target.value) }));
  $("chkAccel").addEventListener("change", (e) => updateMouseSetting({ enhancePointerPrecision: e.target.checked }));
  $("chkSwap").addEventListener("change", (e) => updateMouseSetting({ swapPrimaryButtons: e.target.checked }));
  $("sliderScroll").addEventListener("input", (e) => ($("labelScroll").textContent = `${e.target.value} satır`));
  $("sliderScroll").addEventListener("change", (e) => updateMouseSetting({ scrollLines: Number(e.target.value) }));
  $("sliderDoubleClick").addEventListener("input", (e) => ($("labelDoubleClick").textContent = `${e.target.value} ms`));
  $("sliderDoubleClick").addEventListener("change", (e) => updateMouseSetting({ doubleClickTimeMs: Number(e.target.value) }));
  $("btnDoubleClickTest").addEventListener("click", () => {
    const now = performance.now(), pad = $("btnDoubleClickTest"), fb = $("doubleClickFeedback"), th = state.mouseSettings.doubleClickTimeMs || 500;
    if (state.lastDoubleClickMs > 0 && now - state.lastDoubleClickMs <= th) { pad.classList.add("success"); fb.textContent = `Çift tıklama! (${Math.round(now - state.lastDoubleClickMs)} ms)`; state.lastDoubleClickMs = 0; return; }
    pad.classList.remove("success"); fb.textContent = "1. tıklama — hızlıca 2. tıkla..."; state.lastDoubleClickMs = now;
  });
  $("btnReadSystem").addEventListener("click", loadMouseSettings);
  $("btnResetDefaults").addEventListener("click", async () => renderMouseSettingsUI(await apiPost("/api/mouse/reset")));
  $("profileSelect").addEventListener("change", async (e) => {
    state.selectedProfileId = e.target.value; const p = getActiveProfile(); if (!p) return;
    await updateMouseSetting(p.settings, `"${p.name}" profili uygulandı.`); renderMacros();
    await apiPost("/api/mouse/macros/sync", { macros: p.macros || [] });
  });
  $("btnSaveProfile").addEventListener("click", async () => { const p = getActiveProfile(); if (!p) return; p.settings = { ...state.mouseSettings }; await persistProfilesAndSync(); setStatus(`"${p.name}" kaydedildi.`); });
  $("btnTogglePolling").addEventListener("click", async () => { state.pollingActive = !state.pollingActive; if (state.pollingActive) state.pollingHistory = []; await apiPost("/api/mouse/polling/toggle", { active: state.pollingActive }); $("btnTogglePolling").textContent = state.pollingActive ? "Ölçümü Durdur" : "Ölçümü Başlat"; drawPollingChart(); });
  $("btnResetPolling").addEventListener("click", async () => { await apiPost("/api/mouse/polling/reset"); state.pollingHistory = []; ["kpiCurrentHz", "kpiPeakHz", "kpiAvgHz", "kpiReports"].forEach((id) => ($(id).textContent = "0")); $("kpiMinMs").textContent = "0.00"; drawPollingChart(); });

  $("chkRapidMaster").addEventListener("change", (e) => updateRapidFire({ enabled: e.target.checked }));
  $("chkRapidLeft").addEventListener("change", (e) => updateRapidFire({ leftEnabled: e.target.checked }));
  $("chkRapidRight").addEventListener("change", (e) => updateRapidFire({ rightEnabled: e.target.checked }));
  $("chkRfHotkey").addEventListener("change", (e) => updateRapidFire({ hotkeyEnabled: e.target.checked }));
  $("sliderRfInterval").addEventListener("input", (e) => ($("labelRfInterval").textContent = `${e.target.value} ms (~${Math.round(1000 / Number(e.target.value))} CPS)`));
  $("sliderRfInterval").addEventListener("change", (e) => updateRapidFire({ intervalMs: Number(e.target.value) }));
  $("sliderRfHold").addEventListener("input", (e) => ($("labelRfHold").textContent = `${e.target.value} ms`));
  $("sliderRfHold").addEventListener("change", (e) => updateRapidFire({ holdDelayMs: Number(e.target.value) }));
  $("rfTestPad").addEventListener("mousedown", (e) => { if (e.button === 0) $("rfLeftCount").textContent = ++state.rfLeftClicks; else if (e.button === 2) $("rfRightCount").textContent = ++state.rfRightClicks; });
  $("rfTestPad").addEventListener("contextmenu", (e) => e.preventDefault());

  $("chkMacroEngine").addEventListener("change", async (e) => { const p = getActiveProfile(); await apiPost("/api/mouse/macros/sync", { macros: p ? p.macros : [] }); await apiPost("/api/mouse/macros/toggle", { active: e.target.checked }); });
  $("selMacroAction").addEventListener("change", (e) => { const a = e.target.value; $("macroPayloadRow").classList.toggle("hidden", a === "RapidFireLeftClick"); $("macroRapidRow").classList.toggle("hidden", a !== "RapidFireLeftClick"); $("lblPayloadHint").textContent = PAYLOAD_HINTS[a] || ""; $("inpMacroPayload").value = PAYLOAD_DEFAULTS[a] ?? ""; });
  $("btnAddMacro").addEventListener("click", async () => {
    const p = getActiveProfile(); if (!p) return; p.macros = p.macros || [];
    p.macros.push({ id: (crypto.randomUUID ? crypto.randomUUID() : String(Date.now())).replace(/-/g, ""), name: $("inpMacroName").value.trim() || "Makro", isEnabled: true, triggerButton: $("selMacroTrigger").value, actionType: $("selMacroAction").value, payload: $("inpMacroPayload").value.trim(), repeatCount: Math.max(1, Math.min(20, Number($("inpRapidCount").value) || 3)), delayMs: Math.max(10, Math.min(1000, Number($("inpRapidDelay").value) || 40)), suppressOriginalClick: $("chkMacroSuppress").checked });
    renderMacros(); await persistProfilesAndSync();
  });
  $("btnClearLogs").addEventListener("click", async () => { await apiPost("/api/mouse/macros/clear-logs"); $("macroLogBox").textContent = "Henüz tetiklenen makro yok."; });

  // Keyboard
  $("sliderKbdDelay").addEventListener("input", (e) => ($("labelKbdDelay").textContent = DELAY_LABELS[Number(e.target.value)] || e.target.value));
  $("sliderKbdDelay").addEventListener("change", (e) => updateKeyboardSetting({ repeatDelay: Number(e.target.value) }));
  $("sliderKbdSpeed").addEventListener("input", (e) => ($("labelKbdSpeed").textContent = Number(e.target.value) >= 31 ? "31 / 31 (En Hızlı)" : `${e.target.value} / 31`));
  $("sliderKbdSpeed").addEventListener("change", (e) => updateKeyboardSetting({ repeatSpeed: Number(e.target.value) }));
  $("sliderKbdBlink").addEventListener("input", (e) => ($("labelKbdBlink").textContent = `${e.target.value} ms`));
  $("sliderKbdBlink").addEventListener("change", (e) => updateKeyboardSetting({ caretBlinkMs: Number(e.target.value) }));
  $("chkStickyKeys").addEventListener("change", (e) => updateKeyboardSetting({ stickyKeysHotkey: e.target.checked }));
  $("chkFilterKeys").addEventListener("change", (e) => updateKeyboardSetting({ filterKeysHotkey: e.target.checked }));
  $("chkLockWin").addEventListener("change", (e) => apiPost("/api/keyboard/gaming-lock", { blockWinKey: e.target.checked }));
  $("chkLockAltTab").addEventListener("change", (e) => apiPost("/api/keyboard/gaming-lock", { blockAltTab: e.target.checked }));
  $("chkLockAltF4").addEventListener("change", (e) => apiPost("/api/keyboard/gaming-lock", { blockAltF4: e.target.checked }));
  $("btnKbdPresetGame").addEventListener("click", async () => { await updateKeyboardSetting({ repeatDelay: 0, repeatSpeed: 31, stickyKeysHotkey: false, filterKeysHotkey: false }); await apiPost("/api/keyboard/gaming-lock", { blockWinKey: true }); $("chkLockWin").checked = true; setStatus("Oyun Modu uygulandı."); });
  $("btnKbdReset").addEventListener("click", async () => { renderKeyboardSettingsUI(await apiPost("/api/keyboard/reset")); await apiPost("/api/keyboard/gaming-lock", { blockWinKey: false, blockAltTab: false, blockAltF4: false }); $("chkLockWin").checked = $("chkLockAltTab").checked = $("chkLockAltF4").checked = false; });

  document.querySelectorAll(".led-chip").forEach((btn) => btn.addEventListener("click", async () => renderLedUI(await apiPost("/api/keyboard/leds/toggle", { name: btn.dataset.led, on: !btn.classList.contains("on") }))));
  document.querySelectorAll(".fx-btn[data-fx]").forEach((btn) => btn.addEventListener("click", async () => renderLedUI(await apiPost("/api/keyboard/leds/effect", { mode: btn.dataset.fx, speedMs: Number($("sliderLedSpeed").value) }))));
  $("sliderLedSpeed").addEventListener("input", (e) => ($("labelLedSpeed").textContent = `${e.target.value} ms`));
  $("sliderLedSpeed").addEventListener("change", async (e) => renderLedUI(await apiPost("/api/keyboard/leds/effect", { mode: state.ledStatus.mode, speedMs: Number(e.target.value) })));
  if ($("btnWinDynamicLighting")) $("btnWinDynamicLighting").addEventListener("click", () => apiPost("/api/keyboard/dynamic-lighting"));

  $("chkKbdTurbo").addEventListener("change", (e) => apiPost("/api/keyboard/turbo", { enabled: e.target.checked, key: $("selTurboKey").value }));
  $("selTurboKey").addEventListener("change", (e) => apiPost("/api/keyboard/turbo", { key: e.target.value }));
  $("sliderTurboInterval").addEventListener("input", (e) => ($("labelTurboInterval").textContent = `${e.target.value} ms`));
  $("sliderTurboInterval").addEventListener("change", (e) => apiPost("/api/keyboard/turbo", { intervalMs: Number(e.target.value) }));
  $("sliderTurboHold").addEventListener("input", (e) => ($("labelTurboHold").textContent = `${e.target.value} ms`));
  $("sliderTurboHold").addEventListener("change", (e) => apiPost("/api/keyboard/turbo", { holdDelayMs: Number(e.target.value) }));

  $("chkKbdMacroEngine").addEventListener("change", async (e) => { await apiPost("/api/keyboard/macros", { macros: state.kbdMacros }); await apiPost("/api/keyboard/macros/toggle", { active: e.target.checked }); });
  $("selKbdAction").addEventListener("change", (e) => { $("lblKbdPayloadHint").textContent = PAYLOAD_HINTS[e.target.value] || ""; $("inpKbdPayload").value = PAYLOAD_DEFAULTS[e.target.value] ?? ""; });
  $("btnAddKbdMacro").addEventListener("click", async () => {
    state.kbdMacros.push({ id: (crypto.randomUUID ? crypto.randomUUID() : String(Date.now())).replace(/-/g, ""), name: $("inpKbdMacroName").value.trim() || "Klavye Makrosu", isEnabled: true, triggerKey: $("selKbdTrigger").value, actionType: $("selKbdAction").value, payload: $("inpKbdPayload").value.trim(), suppressOriginalKey: $("chkKbdSuppress").checked });
    renderKeyboardMacros(); await apiPost("/api/keyboard/macros", { macros: state.kbdMacros });
  });
  $("btnClearKbdLogs").addEventListener("click", async () => { await apiPost("/api/keyboard/macros/clear-logs"); $("kbdLogBox").textContent = "Henüz tetiklenen makro yok."; });

  window.addEventListener("keydown", (e) => handleKeyTesterEvent(e, true));
  window.addEventListener("keyup", (e) => handleKeyTesterEvent(e, false));
  $("btnResetKeyTester").addEventListener("click", () => { state.pressedKeys.clear(); state.maxNkro = 0; $("kpiLastKey").textContent = "—"; $("kpiActiveKeys").textContent = "0"; $("kpiMaxNkro").textContent = "0"; document.querySelectorAll(".vk-key").forEach((k) => k.classList.remove("active", "tested")); });
  window.addEventListener("resize", () => { drawPollingChart(); });
  bindGlobalServiceSearch();
  bindPcWheelTimerInputs();
  bindPcNotesWorkspace();
  bindFaz2Tools();
  bindFaz3Modules();
  bindFaz4Modules();
  bindV7SportsAndRemote();
  bindMobileControlWorkspace();
}

// ==================== FAZ 4: LAYOUT CUSTOMIZER (#14), SMARTWATCH (#8), MANUAL DRIVERS (#11), AUTO-ADAPT (#12) ====================
const PC_NAV_META = {
  devices: { btnId: "btnSidebarDevices", label: "🔌 Donanım" },
  system:  { btnId: "btnSidebarSystem",  label: "📊 Sistem" },
  monster: { btnId: "btnSidebarMonster", label: "⚡ Monster / Performans" },
  usage:   { btnId: "btnSidebarUsage",   label: "🪟 Uygulama" },
  series:  { btnId: "btnSidebarSeries",  label: "🎬 Sosyal Medya" },
  study:   { btnId: "btnSidebarStudy",   label: "📚 PDF Özet" },
  deals:   { btnId: "btnSidebarDeals",   label: "🏷️ İndirimler" },
  notes:   { btnId: "btnSidebarNotes",   label: "📓 Defter" },
  tools:   { btnId: "btnSidebarTools",   label: "⬇️ Araçlar" },
  creator:    { btnId: "btnSidebarCreator",    label: "📈 Üretici" },
  sports:     { btnId: "btnSidebarSports",     label: "⚽ Spor" },
  mobilectrl: { btnId: "btnSidebarMobileCtrl", label: "📱 Mobil Kontrol" },
};

// ==================== v8.0 LIVE SPORTS ACCORDION & TAB CUSTOMIZER + REMOTE ACCESS ====================
const PC_SPORTS_DEFAULT_CATS = [
  { key: "all", label: "🔥 Tümü" },
  { key: "live", label: "🔴 Canlı" },
  { key: "favorites", label: "⭐ Favoriler" },
  { key: "football", label: "⚽ Futbol" },
  { key: "basketball", label: "🏀 Basketbol" },
  { key: "esports", label: "🎮 E-Spor" },
  { key: "tennis", label: "🎾 Tenis" },
  { key: "motorsport", label: "🏎️ F1" },
  { key: "mma", label: "🥊 MMA" },
  { key: "other", label: "🏅 Diğer" },
];
let pcSportsCat = "all";
let pcSportsCache = null;
let pcSportsOpenGroup = ""; // Accordion: ONLY ONE section open at a time!
let pcSportsTabEdit = false;
let pcSportsCatPrefs = (() => {
  try {
    const p = JSON.parse(localStorage.getItem("m11_pc_sp_cat_prefs") || "null");
    if (p && Array.isArray(p.order)) return p;
  } catch {}
  return { order: PC_SPORTS_DEFAULT_CATS.map((c) => c.key), hidden: {} };
})();
let remPollTmr = null;

function savePcSportsCatPrefs() {
  try { localStorage.setItem("m11_pc_sp_cat_prefs", JSON.stringify(pcSportsCatPrefs)); } catch {}
}

function renderPcSportsCatBar() {
  const bar = $("spCatBar");
  if (!bar) return;
  const allMap = Object.fromEntries(PC_SPORTS_DEFAULT_CATS.map((c) => [c.key, c]));
  const ord = pcSportsCatPrefs.order.filter((k) => allMap[k]);
  PC_SPORTS_DEFAULT_CATS.forEach((c) => { if (!ord.includes(c.key)) ord.push(c.key); });
  pcSportsCatPrefs.order = ord;
  const hid = pcSportsCatPrefs.hidden || {};

  bar.innerHTML = ord.map((k, idx) => {
    const c = allMap[k];
    const isHid = !!hid[k];
    if (!pcSportsTabEdit && isHid) return "";
    const active = pcSportsCat === k;
    if (pcSportsTabEdit) {
      return `<div style="display:inline-flex;align-items:center;gap:3px;padding:3px 6px;border-radius:9px;border:1px dashed ${isHid ? "rgba(255,77,109,0.6)" : "rgba(0,230,100,0.55)"};background:rgba(6,13,9,0.9);opacity:${isHid ? "0.45" : "1"};">
        <button type="button" class="btn btn-ghost btn-xs" style="padding:1px 5px;" data-sp-mv="${idx}" data-dir="-1" ${idx === 0 ? "disabled" : ""}>◀</button>
        <span style="font-size:11.5px;font-weight:800;">${escapeHtml(c.label)}</span>
        <button type="button" class="btn btn-ghost btn-xs" style="padding:1px 5px;" data-sp-mv="${idx}" data-dir="1" ${idx === ord.length - 1 ? "disabled" : ""}>▶</button>
        <button type="button" class="btn btn-ghost btn-xs" style="padding:1px 5px;" data-sp-eye="${k}">${isHid ? "🚫" : "👁️"}</button>
      </div>`;
    }
    return `<button type="button" class="btn btn-xs ${active ? "btn-primary" : "btn-ghost"} sp-cat-btn" data-cat="${k}">${escapeHtml(c.label)}</button>`;
  }).join("");

  bar.querySelectorAll(".sp-cat-btn").forEach((b) => b.addEventListener("click", () => {
    pcSportsCat = b.dataset.cat || "all";
    pcSportsOpenGroup = "";
    renderPcSportsCatBar();
    loadPcSports(false);
  }));
  bar.querySelectorAll("[data-sp-mv]").forEach((b) => b.addEventListener("click", () => {
    const i = Number(b.dataset.spMv), d = Number(b.dataset.dir), n = i + d;
    if (n < 0 || n >= ord.length) return;
    [ord[i], ord[n]] = [ord[n], ord[i]];
    pcSportsCatPrefs.order = ord;
    savePcSportsCatPrefs();
    renderPcSportsCatBar();
  }));
  bar.querySelectorAll("[data-sp-eye]").forEach((b) => b.addEventListener("click", () => {
    const k = b.dataset.spEye;
    pcSportsCatPrefs.hidden = { ...(pcSportsCatPrefs.hidden || {}), [k]: !hid[k] };
    savePcSportsCatPrefs();
    renderPcSportsCatBar();
  }));
}

async function loadPcSports(force = false) {
  renderPcSportsCatBar();
  try {
    const d = await apiGet(`/api/sports?cat=${encodeURIComponent(pcSportsCat)}&force=${force ? "1" : "0"}`);
    pcSportsCache = d;
    renderPcSports(d);
  } catch {}
}

function renderPcSports(d) {
  if (!d) return;
  if ($("spLiveCountBadge")) $("spLiveCountBadge").textContent = `${d.liveCount || 0} Canlı`;
  if ($("spUpdatedAt")) $("spUpdatedAt").textContent = d.updatedAt || "--:--";

  // Favorite teams chips
  const chips = $("spFavTeamsChips");
  if (chips) {
    chips.innerHTML = (d.favoriteTeams || []).map((t) => `
      <span class="badge-cat" style="display:inline-flex;align-items:center;gap:5px;">
        ⭐ ${escapeHtml(t)}
        <button type="button" data-sp-rm-team="${escapeHtml(t)}" style="background:none;border:none;color:#ff6b7a;cursor:pointer;font-weight:900;">✕</button>
      </span>`).join("");
    chips.querySelectorAll("[data-sp-rm-team]").forEach((b) => b.addEventListener("click", async () => {
      await apiPost("/api/sports/favorite-team", { action: "remove", team: b.dataset.spRmTeam });
      loadPcSports(false);
    }));
  }

  // League catalog toggle buttons
  const lgGrid = $("spLeagueGrid");
  if (lgGrid && Array.isArray(d.catalog)) {
    const enSet = new Set(d.enabledLeagues || []);
    lgGrid.innerHTML = d.catalog.map((c) => {
      const on = enSet.has(c.key);
      return `<button type="button" class="btn btn-xs ${on ? "btn-primary" : "btn-ghost"}" data-sp-lg="${escapeHtml(c.key)}">${c.ico} ${escapeHtml(c.name)} ${on ? "✓" : "+"}</button>`;
    }).join("");
    lgGrid.querySelectorAll("[data-sp-lg]").forEach((b) => b.addEventListener("click", async () => {
      const r = await apiPost("/api/sports/toggle-league", { key: b.dataset.spLg });
      setStatus(r.message || "Güncellendi");
      loadPcSports(true);
    }));
  }

  const grid = $("spMatchesGrid");
  if (!grid) return;
  const list = d.matches || [];
  if (!list.length) {
    grid.innerHTML = `<div class="card text-muted" style="text-align:center;font-size:12px;">Bu kategoride şu an maç yok. Yukarıdan <strong>⚙️ Lig / Spor Seç</strong> veya <strong>+ Özel Maç/Spor</strong> ekleyebilirsin!</div>`;
    return;
  }

  // Group matches by League / Game so ONLY clicked section expands (Accordion #4)!
  const groups = new Map();
  list.forEach((m) => {
    const gk = m.leagueName || "Diğer";
    if (!groups.has(gk)) groups.set(gk, { key: gk, icon: m.leagueIcon || "🏅", matches: [], live: 0 });
    const g = groups.get(gk);
    g.matches.push(m);
    if (m.isLive) g.live++;
  });

  grid.innerHTML = Array.from(groups.values()).map((g) => {
    const isOpen = pcSportsOpenGroup === g.key;
    const matchCards = isOpen ? `<div class="grid-2" style="gap:9px;margin-top:10px;">` + g.matches.map((m) => `
      <div class="card sp-match-card" data-sp-open="${escapeHtml(m.id)}" style="cursor:pointer;padding:10px 12px;border-left:3px solid ${m.isLive ? "#ff4d6d" : (m.isFavorite ? "#facc15" : "var(--accent,#00e664)")};">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:6px;">
          <span style="font-size:10.5px;font-weight:900;color:${m.isLive ? "#ff4d6d" : "var(--accent,#00e664)"};">${escapeHtml(m.statusLabel)}</span>
          <div style="display:flex;align-items:center;gap:5px;">
            <button type="button" class="btn btn-ghost btn-xs" data-sp-fav="${escapeHtml(m.id)}" title="Favoriye Ekle" style="padding:2px 6px;">${m.isFavorite ? "⭐" : "☆"}</button>
            ${m.isCustom ? `<button type="button" class="btn btn-danger btn-xs" data-sp-del="${escapeHtml(m.id)}" style="padding:2px 6px;">✕</button>` : ""}
          </div>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <div style="flex:1;min-width:0;display:flex;align-items:center;gap:6px;">
            ${m.homeLogo ? `<img src="${escapeHtml(m.homeLogo)}" alt="" style="width:18px;height:18px;object-fit:contain;" />` : ""}
            <strong style="font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(m.homeName)}</strong>
          </div>
          <div style="padding:3px 9px;border-radius:8px;background:rgba(0,0,0,0.45);border:1px solid rgba(255,255,255,0.1);font-size:13.5px;font-weight:900;color:${m.isLive ? "#ff6b7a" : "#fff"};flex-shrink:0;">
            ${escapeHtml(m.homeScore)} : ${escapeHtml(m.awayScore)}
          </div>
          <div style="flex:1;min-width:0;display:flex;align-items:center;justify-content:flex-end;gap:6px;">
            <strong style="font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:right;">${escapeHtml(m.awayName)}</strong>
            ${m.awayLogo ? `<img src="${escapeHtml(m.awayLogo)}" alt="" style="width:18px;height:18px;object-fit:contain;" />` : ""}
          </div>
        </div>
        ${(m.events && m.events.length) ? `<div style="margin-top:5px;font-size:10px;color:var(--text-sec);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${m.events.slice(-3).map((e) => `${e.isGoal ? "⚽" : (e.isRed ? "🟥" : "🟨")} ${escapeHtml(e.clock)} ${escapeHtml(e.player)}`).join(" · ")}</div>` : ""}
      </div>`).join("") + `</div>` : "";

    return `
      <div class="card" style="padding:10px 13px;border-color:${isOpen ? "var(--green)" : "var(--border)"};">
        <div data-sp-grp="${escapeHtml(g.key)}" style="display:flex;align-items:center;justify-content:space-between;gap:10px;cursor:pointer;">
          <div style="display:flex;align-items:center;gap:8px;min-width:0;">
            <span style="font-size:17px;">${g.icon}</span>
            <strong style="font-size:13.5px;">${escapeHtml(g.key)}</strong>
            <span class="badge-cat">${g.matches.length} maç</span>
            ${g.live > 0 ? `<span class="badge-ready" style="background:rgba(255,77,109,0.18);border-color:rgba(255,77,109,0.55);color:#ff6b7a;">🔴 ${g.live} Canlı</span>` : ""}
          </div>
          <span style="font-size:12px;font-weight:900;color:var(--green);">${isOpen ? "▲ Kapat" : "▼ Maçları Gör"}</span>
        </div>
        ${matchCards}
      </div>`;
  }).join("");

  grid.querySelectorAll("[data-sp-grp]").forEach((hdr) => hdr.addEventListener("click", () => {
    const gk = hdr.dataset.spGrp;
    pcSportsOpenGroup = pcSportsOpenGroup === gk ? "" : gk;
    renderPcSports(d);
  }));
  grid.querySelectorAll("[data-sp-fav]").forEach((b) => b.addEventListener("click", async (e) => {
    e.stopPropagation();
    const r = await apiPost("/api/sports/favorite-match", { id: b.dataset.spFav });
    setStatus(r.message || "Güncellendi");
    loadPcSports(false);
  }));
  grid.querySelectorAll("[data-sp-del]").forEach((b) => b.addEventListener("click", async (e) => {
    e.stopPropagation();
    await apiPost("/api/sports/delete-custom", { id: b.dataset.spDel });
    loadPcSports(false);
  }));
  grid.querySelectorAll("[data-sp-open]").forEach((card) => card.addEventListener("click", async () => {
    const m = list.find((x) => x.id === card.dataset.spOpen);
    if (!m) return;
    $("spDetailCard")?.classList.remove("hidden");
    if ($("spDetailTitle")) $("spDetailTitle").textContent = `${m.leagueIcon || "⚽"} ${m.homeName} ${m.homeScore} - ${m.awayScore} ${m.awayName} (${m.statusLabel})`;
    if ($("spDetailBody")) $("spDetailBody").innerHTML = `<div class="text-muted">Maç istatistikleri ve olayları yükleniyor...</div>`;
    let html = `<div><strong>Lig:</strong> ${escapeHtml(m.leagueName)}${m.venue ? ` · <strong>Stadyum / Yer:</strong> ${escapeHtml(m.venue)}` : ""}</div>`;
    if (m.canFetchDetail && m.eventId) {
      const det = await apiGet(`/api/sports/detail?sport=${encodeURIComponent(m.sport)}&league=${encodeURIComponent(m.leagueKey)}&eventId=${encodeURIComponent(m.eventId)}`);
      if (det && det.ok) {
        if (det.stats && det.stats.length) {
          html += `<div style="margin-top:8px;display:grid;grid-template-columns:1fr 1fr;gap:5px;">` + det.stats.map((s) =>
            `<div style="display:flex;justify-content:space-between;padding:5px 8px;border-radius:8px;background:rgba(255,255,255,0.04);"><strong>${escapeHtml(s.home)}</strong><span class="text-muted">${escapeHtml(s.label)}</span><strong>${escapeHtml(s.away)}</strong></div>`
          ).join("") + `</div>`;
        }
        if (det.keyEvents && det.keyEvents.length) {
          html += `<div style="margin-top:8px;"><strong>Maç Olayları:</strong>` + det.keyEvents.map((e) =>
            `<div>${e.isGoal ? "⚽" : "•"} <strong>${escapeHtml(e.clock)}</strong> ${escapeHtml(e.text || e.type)}</div>`
          ).join("") + `</div>`;
        }
      }
    } else if (m.events && m.events.length) {
      html += `<div style="margin-top:6px;">` + m.events.map((e) => `<div>${e.isGoal ? "⚽" : "•"} ${escapeHtml(e.clock)} ${escapeHtml(e.player)} (${escapeHtml(e.type)})</div>`).join("") + `</div>`;
    }
    if ($("spDetailBody")) $("spDetailBody").innerHTML = html;
    $("spDetailCard")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }));
}

let lastRemPairingCode = "";
async function loadRemoteAccessStatus() {
  try {
    const r = await apiGet("/api/remote-access");
    lastRemPairingCode = r.pairingCode || "";
    if ($("remDevId")) $("remDevId").textContent = `${r.deviceName || "PC"} (${r.deviceId || "--"})`;
    if ($("chkRemAutoStart")) $("chkRemAutoStart").checked = !!r.autoStart;
    if ($("remStatusBadge")) {
      const map = { active: "🟢 İnternet Tüneli Aktif", starting: "⏳ Başlatılıyor...", downloading: "⬇️ Araç İndiriliyor...", error: "⚠️ Hata", stopped: "⚪ Kapalı" };
      $("remStatusBadge").textContent = map[r.status] || "⚪ Kapalı";
      $("remStatusBadge").className = r.active ? "badge-ready" : "badge-cat";
    }
    if ($("remTunnelUrl")) {
      $("remTunnelUrl").textContent = r.tunnelUrl || (r.error ? `Hata: ${r.error}` : "Kapalı — Aç tuşuna basınca güvenli internet tüneli kurulur");
    }
    if ((r.status === "starting" || r.status === "downloading") && !remPollTmr) {
      remPollTmr = setInterval(loadRemoteAccessStatus, 2000);
    } else if (r.status !== "starting" && r.status !== "downloading" && remPollTmr) {
      clearInterval(remPollTmr); remPollTmr = null;
    }
  } catch {}
}

function bindV7SportsAndRemote() {
  renderPcSportsCatBar();
  if ($("btnSpEditTabs")) $("btnSpEditTabs").addEventListener("click", () => {
    pcSportsTabEdit = !pcSportsTabEdit;
    $("btnSpEditTabs").classList.toggle("btn-primary", pcSportsTabEdit);
    $("btnSpEditTabs").classList.toggle("btn-ghost", !pcSportsTabEdit);
    $("btnSpEditTabs").textContent = pcSportsTabEdit ? "✓ Bitti" : "🧩 Sekme Düzenle";
    renderPcSportsCatBar();
  });
  if ($("btnSpRefresh")) $("btnSpRefresh").addEventListener("click", () => { setStatus("Canlı skorlar yenileniyor..."); loadPcSports(true); });
  if ($("btnSpToggleLeagues")) $("btnSpToggleLeagues").addEventListener("click", () => $("spLeaguePickerCard")?.classList.toggle("hidden"));
  if ($("btnSpToggleCustom")) $("btnSpToggleCustom").addEventListener("click", () => $("spCustomMatchCard")?.classList.toggle("hidden"));
  if ($("btnSpDetailClose")) $("btnSpDetailClose").addEventListener("click", () => $("spDetailCard")?.classList.add("hidden"));
  if ($("btnSpAddFavTeam")) $("btnSpAddFavTeam").addEventListener("click", async () => {
    const t = ($("inpSpFavTeam")?.value || "").trim();
    if (!t) return;
    $("inpSpFavTeam").value = "";
    const r = await apiPost("/api/sports/favorite-team", { action: "add", team: t });
    setStatus(r.message || "Takım eklendi");
    loadPcSports(false);
  });
  if ($("btnSpCustCancel")) $("btnSpCustCancel").addEventListener("click", () => {
    if ($("inpSpCustHome")) $("inpSpCustHome").value = "";
    if ($("inpSpCustAway")) $("inpSpCustAway").value = "";
    if ($("inpSpCustStatus")) $("inpSpCustStatus").value = "";
    if ($("inpSpCustLeague")) $("inpSpCustLeague").value = "";
    $("spCustomMatchCard")?.classList.add("hidden");
  });
  if ($("btnSpCustSave")) $("btnSpCustSave").addEventListener("click", async () => {
    const r = await apiPost("/api/sports/custom-match", {
      cat: $("selSpCustCat")?.value || "esports",
      sportName: $("inpSpCustLeague")?.value || "Özel Spor",
      homeName: $("inpSpCustHome")?.value || "",
      awayName: $("inpSpCustAway")?.value || "",
      statusLabel: $("inpSpCustStatus")?.value || "Yaklaşan",
    });
    if (r.ok) {
      $("inpSpCustHome").value = ""; $("inpSpCustAway").value = ""; $("inpSpCustStatus").value = "";
      $("spCustomMatchCard")?.classList.add("hidden");
      setStatus(r.message || "Eklendi!");
      loadPcSports(false);
    } else setStatus(r.error || "Hata");
  });

  if ($("btnRemStart")) $("btnRemStart").addEventListener("click", async () => {
    setStatus("🌐 İnternetten uzaktan bağlantı tüneli başlatılıyor...");
    const r = await apiPost("/api/remote-access/start", {});
    setStatus(r.message || "Başlatıldı");
    loadRemoteAccessStatus();
  });
  if ($("btnRemStop")) $("btnRemStop").addEventListener("click", async () => {
    const r = await apiPost("/api/remote-access/stop", {});
    setStatus(r.message || "Kapatıldı");
    loadRemoteAccessStatus();
  });
  if ($("btnRemCopyCode")) $("btnRemCopyCode").addEventListener("click", async () => {
    if (!lastRemPairingCode) await loadRemoteAccessStatus();
    try {
      await navigator.clipboard.writeText(lastRemPairingCode);
      setStatus("📋 Uzaktan eşleştirme kodu kopyalandı! Telefondaki Bağlan → Uzaktan Cihaz Ekle'ye yapıştırabilirsin.");
    } catch {
      prompt("Bu kodu kopyalayıp telefona yapıştır:", lastRemPairingCode);
    }
  });
  if ($("chkRemAutoStart")) $("chkRemAutoStart").addEventListener("change", async (e) => {
    await apiPost("/api/remote-access/prefs", { autoStart: e.target.checked });
    setStatus(e.target.checked ? "PC açılınca uzaktan bağlantı otomatik açılacak." : "Otomatik uzaktan bağlantı kapatıldı.");
  });
}

function applyHostAutoAdapt(hp) {
  if (!hp) return;
  const monSpan = document.querySelector("#btnSidebarMonster span");
  if (monSpan && !hp.isMonster) monSpan.textContent = hp.perfTabLabel || "Performans";
  const box = $("pcHostProfileBox");
  if (box) {
    box.innerHTML = `
      <div><strong>Algılanan Sistem:</strong> ${escapeHtml(hp.displayTitle || "Windows PC")}</div>
      <div><strong>İşlemci:</strong> ${escapeHtml(hp.cpuName || "-")}</div>
      <div><strong>Profil Modu:</strong> <span class="text-green">${hp.isMonster ? "Monster Notebook Özel Modu (EC + 144Hz)" : "Evrensel Windows Performans Modu (Oto Uyum)"}</span></div>`;
  }
}

let pcEditMode = false;
let pcDragSrcKey = null;

function syncPcNavOrderWithDom() {
  const rail = document.querySelector(".nav-rail");
  if (!rail) return Object.keys(PC_NAV_META);
  // Auto-discover any newly added .rail-btn in the DOM so future tabs ALWAYS join Edit Mode automatically!
  rail.querySelectorAll(".rail-btn").forEach((btn) => {
    if (!btn.id) return;
    const existing = Object.keys(PC_NAV_META).find((k) => PC_NAV_META[k].btnId === btn.id);
    if (!existing) {
      const autoKey = btn.id.replace(/^btnSidebar/i, "").toLowerCase() || btn.id;
      const lbl = btn.querySelector("span")?.textContent?.trim() || autoKey;
      PC_NAV_META[autoKey] = { btnId: btn.id, label: lbl };
    }
  });
  const allKeys = Object.keys(PC_NAV_META).filter((k) => !!$(PC_NAV_META[k].btnId));
  const saved = Array.isArray(state.pcNavOrder) ? state.pcNavOrder : [];
  const merged = saved.filter((k) => allKeys.includes(k));
  allKeys.forEach((k) => { if (!merged.includes(k)) merged.push(k); });
  state.pcNavOrder = merged;
  return merged;
}

function applyPcNavLayout() {
  const rail = document.querySelector(".nav-rail");
  if (!rail) return;
  const order = syncPcNavOrderWithDom();
  const enabled = state.pcNavEnabled || {};
  order.forEach((key) => {
    const meta = PC_NAV_META[key];
    if (!meta) return;
    const btn = $(meta.btnId);
    if (!btn) return;
    btn.dataset.navKey = key;
    const isHidden = enabled[key] === false;
    btn.classList.toggle("nav-is-hidden", isHidden);
    btn.classList.toggle("hidden", !pcEditMode && isHidden);
    btn.draggable = pcEditMode;
    let eye = btn.querySelector(".nav-eye-btn");
    if (!eye) {
      eye = document.createElement("span");
      eye.className = "nav-eye-btn";
      eye.title = "Gizle / Göster";
      eye.addEventListener("click", async (e) => {
        e.stopPropagation();
        e.preventDefault();
        const k = btn.dataset.navKey;
        const cur = (state.pcNavEnabled || {})[k] !== false;
        state.pcNavEnabled = { ...(state.pcNavEnabled || {}), [k]: !cur };
        applyPcNavLayout();
        await apiPost("/api/settings", { pcNavOrder: state.pcNavOrder, pcNavEnabled: state.pcNavEnabled });
        setStatus(!cur ? `👁️ ${PC_NAV_META[k]?.label || k} gösterildi.` : `🙈 ${PC_NAV_META[k]?.label || k} gizlendi.`);
      });
      btn.appendChild(eye);
    }
    eye.textContent = isHidden ? "🚫" : "👁️";
    rail.appendChild(btn);
  });
}

function setPcEditMode(on) {
  pcEditMode = !!on;
  document.body.classList.toggle("pc-edit-mode", pcEditMode);
  if ($("pcEditModeBar")) $("pcEditModeBar").classList.toggle("hidden", !pcEditMode);
  if ($("chkPcEditMode")) $("chkPcEditMode").checked = pcEditMode;
  if ($("btnTopEditMode")) $("btnTopEditMode").classList.toggle("active", pcEditMode);
  applyPcNavLayout();
  setStatus(pcEditMode
    ? "🧩 Düzenleme Modu AÇIK — sol menü öğelerini fareyle sürükleyip sırala veya 👁️ ile gizle."
    : "✓ Düzenleme Modu kapatıldı ve düzen kaydedildi.");
}

function bindPcNavDragAndDrop() {
  const rail = document.querySelector(".nav-rail");
  if (!rail || rail.dataset.dndBound) return;
  rail.dataset.dndBound = "1";

  rail.addEventListener("dragstart", (e) => {
    if (!pcEditMode) { e.preventDefault(); return; }
    const btn = e.target.closest(".rail-btn");
    if (!btn) return;
    pcDragSrcKey = btn.dataset.navKey;
    btn.classList.add("dragging");
    try { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", pcDragSrcKey || ""); } catch {}
  });

  rail.addEventListener("dragover", (e) => {
    if (!pcEditMode) return;
    e.preventDefault();
    const btn = e.target.closest(".rail-btn");
    rail.querySelectorAll(".rail-btn.drag-over").forEach((b) => b.classList.remove("drag-over"));
    if (btn && btn.dataset.navKey !== pcDragSrcKey) btn.classList.add("drag-over");
  });

  rail.addEventListener("dragleave", (e) => {
    const btn = e.target.closest(".rail-btn");
    if (btn) btn.classList.remove("drag-over");
  });

  rail.addEventListener("drop", async (e) => {
    if (!pcEditMode) return;
    e.preventDefault();
    const targetBtn = e.target.closest(".rail-btn");
    rail.querySelectorAll(".rail-btn").forEach((b) => b.classList.remove("drag-over", "dragging"));
    if (!targetBtn || !pcDragSrcKey) return;
    const dstKey = targetBtn.dataset.navKey;
    if (!dstKey || dstKey === pcDragSrcKey) return;
    const order = [...syncPcNavOrderWithDom()];
    const fromIdx = order.indexOf(pcDragSrcKey);
    const toIdx = order.indexOf(dstKey);
    if (fromIdx < 0 || toIdx < 0) return;
    order.splice(fromIdx, 1);
    order.splice(toIdx, 0, pcDragSrcKey);
    state.pcNavOrder = order;
    applyPcNavLayout();
    await apiPost("/api/settings", { pcNavOrder: state.pcNavOrder, pcNavEnabled: state.pcNavEnabled });
    setStatus("✓ Menü sırası fareyle güncellendi!");
  });

  rail.addEventListener("dragend", () => {
    pcDragSrcKey = null;
    rail.querySelectorAll(".rail-btn").forEach((b) => b.classList.remove("drag-over", "dragging"));
  });
}

function openCustomDriverWorkspace(drvId) {
  const dr = (state.customDrivers || []).find((x) => x.id === drvId);
  if (!dr) return;
  stopCameraStream();
  ALL_WORKSPACES.forEach((id) => $(id)?.classList.add("hidden"));
  $("customDriverWorkspace")?.classList.remove("hidden");
  const catIco = { Fare: "🖱️", Klavye: "⌨️", Kulaklık: "🎧", Kamera: "📷", Kontrolcü: "🎮", Diğer: "🔌" };
  const s = dr.settings || {};
  if ($("cdHeroIcon")) $("cdHeroIcon").textContent = catIco[dr.category] || "🔌";
  if ($("cdHeroName")) $("cdHeroName").textContent = dr.name || "Özel Driver";
  if ($("cdHeroCat")) $("cdHeroCat").textContent = dr.category || "Donanım";
  if ($("cdHeroPath")) $("cdHeroPath").textContent = dr.driverPath || "Meleven Dahili Sürücü Profili";
  if ($("btnCdLaunch")) $("btnCdLaunch").classList.toggle("hidden", !dr.driverPath);
  if ($("slCdDpi")) { $("slCdDpi").value = s.dpi || 1600; paintSlider($("slCdDpi")); }
  if ($("lblCdDpi")) $("lblCdDpi").textContent = `${s.dpi || 1600} DPI`;
  document.querySelectorAll(".cd-hz-btn").forEach((b) => {
    const active = Number(b.dataset.hz) === Number(s.pollingHz || 1000);
    b.classList.toggle("active", active);
    b.classList.toggle("btn-primary", active);
    b.classList.toggle("btn-ghost", !active);
  });
  if ($("selCdProfile")) $("selCdProfile").value = s.profile || "Oyun";
  const rgb = s.rgbColor || "#00e664";
  if ($("inpCdRgbColor")) $("inpCdRgbColor").value = rgb;
  if ($("lblCdRgbHex")) $("lblCdRgbHex").textContent = rgb.toUpperCase();
  if ($("selCdRgbMode")) $("selCdRgbMode").value = s.rgbMode || "Statik";
  if ($("slCdRgbBright")) { $("slCdRgbBright").value = s.rgbBrightness ?? 80; paintSlider($("slCdRgbBright")); }
  if ($("lblCdRgbBright")) $("lblCdRgbBright").textContent = `${s.rgbBrightness ?? 80}%`;
  if ($("slCdVol")) { $("slCdVol").value = s.volume ?? 100; paintSlider($("slCdVol")); }
  if ($("lblCdVol")) $("lblCdVol").textContent = `${s.volume ?? 100}%`;
  if ($("txtCdNotes")) $("txtCdNotes").value = dr.notes || "";
}

async function loadPcSmartwatches(scan = false) {
  try { renderPcSmartwatches(await apiGet(`/api/smartwatch?scan=${scan ? "1" : "0"}`)); } catch {}
}

function renderPcSmartwatches(d) {
  const box = $("pcWatchList");
  if (!box || !d) return;
  const list = d.watches || [];
  if (!list.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;">Henüz saat eklenmedi. Yukarıdan marka ve model ekleyebilirsin.</div>`;
    return;
  }
  box.innerHTML = list.map((w) => `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;border-radius:10px;background:rgba(6,13,9,0.86);border:1px solid ${w.connected ? "rgba(0,230,100,0.55)" : "rgba(255,255,255,0.08)"};">
      <div style="min-width:0;flex:1;">
        <div style="font-size:12.5px;font-weight:800;">⌚ ${escapeHtml(w.brand)} ${escapeHtml(w.model)}</div>
        <div style="font-size:10.5px;color:${w.connected ? "var(--accent,#00e664)" : "var(--text-sec)"};margin-top:2px;">
          ${w.connected ? `🟢 Bluetooth Bağlı${w.battery != null ? ` · 🔋 %${w.battery}` : ""}` : `⚪ Bluetooth Bekliyor · Mobil Uygulama: ${escapeHtml(w.appName || "Galaxy Wearable")}`}
        </div>
      </div>
      <button type="button" class="btn btn-danger btn-xs" data-sw-del="${escapeHtml(w.id)}">✕</button>
    </div>`).join("");
  box.querySelectorAll("[data-sw-del]").forEach((b) => b.addEventListener("click", async () => {
    renderPcSmartwatches(await apiPost("/api/smartwatch/delete", { id: b.dataset.swDel }));
  }));
}

async function loadPcCustomDrivers() {
  try { renderPcCustomDrivers(await apiGet("/api/custom-drivers")); } catch {}
}

function renderPcCustomDrivers(d) {
  const list = (d && d.drivers) ? d.drivers : [];
  state.customDrivers = list;
  const box = $("pcCustomDriversList");
  if ($("customDrvCount")) $("customDrvCount").textContent = `${list.length} kayıt`;
  if (box) {
    if (!list.length) {
      box.innerHTML = `<div class="text-muted" style="font-size:11.5px;">Henüz manuel eklenen driver yok.</div>`;
    } else {
      box.innerHTML = list.map((dr) => `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;padding:7px 9px;border-radius:10px;background:rgba(6,12,9,0.85);border:1px solid rgba(255,255,255,0.08);">
          <div style="min-width:0;flex:1;">
            <div style="font-size:12.5px;font-weight:800;">🔌 ${escapeHtml(dr.name)} <span style="font-size:10px;color:var(--text-sec);">(${escapeHtml(dr.category)})</span></div>
            <div style="font-size:10px;color:var(--text-sec);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(dr.driverPath || "Meleven Dahili Sürücü Arayüzü")}</div>
          </div>
          <button type="button" class="btn btn-primary btn-xs" data-drv-studio="${escapeHtml(dr.id)}">🎛️ Arayüz</button>
          ${dr.driverPath ? `<button type="button" class="btn btn-ghost btn-xs" data-drv-run="${escapeHtml(dr.id)}">▶</button>` : ""}
          <button type="button" class="btn btn-danger btn-xs" data-drv-del="${escapeHtml(dr.id)}">✕</button>
        </div>`).join("");

      box.querySelectorAll("[data-drv-studio]").forEach((b) => b.addEventListener("click", () => {
        state.selectedCustomDriverId = b.dataset.drvStudio;
        openDevicesWorkspace();
        openCustomDriverWorkspace(b.dataset.drvStudio);
      }));
      box.querySelectorAll("[data-drv-run]").forEach((b) => b.addEventListener("click", async () => {
        const r = await apiPost("/api/custom-drivers/launch", { id: b.dataset.drvRun });
        setStatus(r.ok ? (r.message || "Başlatıldı!") : (r.error || "Açılamadı."));
      }));
      box.querySelectorAll("[data-drv-del]").forEach((b) => b.addEventListener("click", async () => {
        if (state.selectedCustomDriverId === b.dataset.drvDel) state.selectedCustomDriverId = null;
        renderPcCustomDrivers(await apiPost("/api/custom-drivers/delete", { id: b.dataset.drvDel }));
      }));
    }
  }
  renderDeviceList(state.selectedInstanceId);
}

function bindFaz4Modules() {
  bindPcNavDragAndDrop();
  if ($("btnDockAddDriver")) $("btnDockAddDriver").addEventListener("click", () => {
    openSettingsWorkspace();
    setTimeout(() => $("manualDriverCard")?.scrollIntoView({ behavior: "smooth", block: "center" }), 120);
  });
  const resetPcNav = async () => {
    state.pcNavOrder = Object.keys(PC_NAV_META);
    state.pcNavEnabled = Object.fromEntries(Object.keys(PC_NAV_META).map((k) => [k, true]));
    applyPcNavLayout();
    await apiPost("/api/settings", { pcNavOrder: state.pcNavOrder, pcNavEnabled: state.pcNavEnabled });
    setStatus("Sol menü varsayılan sıraya döndürüldü.");
  };
  if ($("btnResetPcNav")) $("btnResetPcNav").addEventListener("click", resetPcNav);
  if ($("btnEditBarReset")) $("btnEditBarReset").addEventListener("click", resetPcNav);
  if ($("btnEditBarDone")) $("btnEditBarDone").addEventListener("click", () => setPcEditMode(false));
  if ($("chkPcEditMode")) $("chkPcEditMode").addEventListener("change", (e) => setPcEditMode(e.target.checked));
  if ($("btnTopEditMode")) $("btnTopEditMode").addEventListener("click", () => setPcEditMode(!pcEditMode));

  // Custom Driver Studio live bindings (#1)
  if ($("slCdDpi")) $("slCdDpi").addEventListener("input", () => {
    if ($("lblCdDpi")) $("lblCdDpi").textContent = `${$("slCdDpi").value} DPI`;
    paintSlider($("slCdDpi"));
  });
  if ($("slCdRgbBright")) $("slCdRgbBright").addEventListener("input", () => {
    if ($("lblCdRgbBright")) $("lblCdRgbBright").textContent = `${$("slCdRgbBright").value}%`;
    paintSlider($("slCdRgbBright"));
  });
  if ($("slCdVol")) $("slCdVol").addEventListener("input", () => {
    if ($("lblCdVol")) $("lblCdVol").textContent = `${$("slCdVol").value}%`;
    paintSlider($("slCdVol"));
  });
  if ($("inpCdRgbColor")) $("inpCdRgbColor").addEventListener("input", () => {
    if ($("lblCdRgbHex")) $("lblCdRgbHex").textContent = $("inpCdRgbColor").value.toUpperCase();
  });
  document.querySelectorAll(".cd-hz-btn").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(".cd-hz-btn").forEach((x) => {
      const on = x === b;
      x.classList.toggle("active", on);
      x.classList.toggle("btn-primary", on);
      x.classList.toggle("btn-ghost", !on);
    });
  }));
  if ($("btnCdLaunch")) $("btnCdLaunch").addEventListener("click", async () => {
    if (!state.selectedCustomDriverId) return;
    const r = await apiPost("/api/custom-drivers/launch", { id: state.selectedCustomDriverId });
    setStatus(r.ok ? (r.message || "Driver açıldı!") : (r.error || "Açılamadı."));
  });
  if ($("btnCdDelete")) $("btnCdDelete").addEventListener("click", async () => {
    if (!state.selectedCustomDriverId) return;
    const id = state.selectedCustomDriverId;
    state.selectedCustomDriverId = null;
    renderPcCustomDrivers(await apiPost("/api/custom-drivers/delete", { id }));
    setStatus("Driver kaydı silindi.");
  });
  if ($("btnCdSaveSettings")) $("btnCdSaveSettings").addEventListener("click", async () => {
    if (!state.selectedCustomDriverId) return;
    const activeHzBtn = document.querySelector(".cd-hz-btn.active");
    const r = await apiPost("/api/custom-drivers/settings", {
      id: state.selectedCustomDriverId,
      settings: {
        dpi: Number($("slCdDpi")?.value || 1600),
        pollingHz: Number(activeHzBtn?.dataset.hz || 1000),
        profile: $("selCdProfile")?.value || "Oyun",
        rgbColor: $("inpCdRgbColor")?.value || "#00e664",
        rgbMode: $("selCdRgbMode")?.value || "Statik",
        rgbBrightness: Number($("slCdRgbBright")?.value || 80),
        volume: Number($("slCdVol")?.value || 100),
        notes: $("txtCdNotes")?.value || "",
      },
    });
    if (r.ok) {
      renderPcCustomDrivers(r);
      setStatus("✓ Driver ayarları kaydedildi!");
    }
  });
  if ($("btnSwScanBt")) $("btnSwScanBt").addEventListener("click", async () => { setStatus("Bluetooth saatler taranıyor..."); await loadPcSmartwatches(true); setStatus("Bluetooth taraması tamamlandı!"); });
  if ($("btnSwOpenBt")) $("btnSwOpenBt").addEventListener("click", async () => { const r = await apiPost("/api/smartwatch/open-bt", {}); setStatus(r.message || "Bluetooth ayarları açıldı."); });
  if ($("btnSwAdd")) $("btnSwAdd").addEventListener("click", async () => {
    const r = await apiPost("/api/smartwatch/add", { brand: $("inpSwBrand")?.value || "", model: $("inpSwModel")?.value || "" });
    if (r.ok) { $("inpSwModel").value = ""; renderPcSmartwatches(r); setStatus(r.message || "Saat eklendi!"); }
    else setStatus(r.error || "Hata");
  });
  if ($("btnDrvAdd")) $("btnDrvAdd").addEventListener("click", async () => {
    const r = await apiPost("/api/custom-drivers/add", { name: $("inpDrvName")?.value || "", category: $("selDrvCat")?.value || "Diğer", driverPath: $("inpDrvPath")?.value || "" });
    if (r.ok) {
      $("inpDrvName").value = ""; $("inpDrvPath").value = "";
      renderPcCustomDrivers(r);
      if (r.added?.id) {
        state.selectedCustomDriverId = r.added.id;
        openDevicesWorkspace();
        openCustomDriverWorkspace(r.added.id);
      }
      setStatus(r.message || "Driver eklendi ve arayüzü açıldı!");
    } else setStatus(r.error || "Hata");
  });
}

// ==================== FAZ 3: KICK, SUBSCRIPTIONS, CREATOR STUDIO & TRANSIT CARDS ====================
async function loadKickTracker() {
  try { renderKickTracker(await apiGet("/api/kick")); } catch {}
}

function renderKickTracker(d) {
  if (!d) return;
  if ($("kickLiveBadge")) {
    $("kickLiveBadge").textContent = `${d.liveCount || 0} canlı · ${d.totalCount || 0} kanal`;
    $("kickLiveBadge").className = (d.liveCount || 0) > 0 ? "badge-ready" : "badge-cat";
  }
  if ($("inpKickAccount") && document.activeElement !== $("inpKickAccount") && d.accountUsername) {
    $("inpKickAccount").value = d.accountUsername;
  }
  if ($("chkKickOnlyFav")) $("chkKickOnlyFav").checked = d.onlyFavoritesNotify !== false;
  const grid = $("kickChannelsGrid");
  if (!grid) return;
  const list = d.channels || [];
  if (!list.length) {
    grid.innerHTML = `<div class="text-muted" style="grid-column:1/-1;font-size:11.5px;padding:8px 2px;">Henüz Kick yayıncısı yok. Kick hesabını bağla veya yayıncı adı yazıp ekle!</div>`;
    return;
  }
  grid.innerHTML = list.map((c) => `
    <div style="padding:10px;border-radius:12px;background:rgba(6,13,9,0.9);border:1px solid ${c.isLive ? "rgba(83,252,24,0.65)" : (c.favorite ? "rgba(250,204,21,0.4)" : "rgba(255,255,255,0.08)")};display:flex;flex-direction:column;gap:6px;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
        <strong style="font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${c.isLive ? "🔴 " : ""}${escapeHtml(c.name || c.slug)}</strong>
        <div style="display:flex;gap:4px;flex-shrink:0;">
          <button type="button" class="btn btn-xs ${c.favorite ? "btn-primary" : "btn-ghost"}" data-kick-fav="${escapeHtml(c.slug)}" title="Favori">${c.favorite ? "★" : "☆"}</button>
          <button type="button" class="btn btn-xs btn-danger" data-kick-del="${escapeHtml(c.slug)}" title="Kaldır">✕</button>
        </div>
      </div>
      <div style="font-size:11px;color:${c.isLive ? "#53fc18" : "var(--text-sec)"};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
        ${c.isLive ? `${escapeHtml(c.streamTitle || "Canlı Yayında!")}` : `Çevrimdışı · ${(c.followers || 0).toLocaleString("tr-TR")} takipçi`}
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;font-size:10.5px;color:var(--text-sec);">
        <span>${c.isLive ? `${escapeHtml(c.category || "Kick")} · ${(c.viewers || 0).toLocaleString("tr-TR")} izleyici` : "Bildirim hazır"}</span>
        <button type="button" class="btn btn-xs btn-ghost opera-link-btn" data-url="${escapeHtml(c.url || `https://kick.com/${c.slug}`)}">Aç ↗</button>
      </div>
    </div>`).join("");

  grid.querySelectorAll("[data-kick-fav]").forEach((b) => b.addEventListener("click", async () => {
    const r = await apiPost("/api/kick/favorite", { slug: b.dataset.kickFav });
    renderKickTracker(r);
    if (r.message) setStatus(r.message);
  }));
  grid.querySelectorAll("[data-kick-del]").forEach((b) => b.addEventListener("click", async () => {
    renderKickTracker(await apiPost("/api/kick/remove", { slug: b.dataset.kickDel }));
  }));
  grid.querySelectorAll(".opera-link-btn").forEach((b) => b.addEventListener("click", () => openExternalLink(b.dataset.url)));
}

async function loadSubscriptionsUI() {
  try { renderSubscriptionsUI(await apiGet("/api/subscriptions")); } catch {}
}

function renderSubscriptionsUI(d) {
  if (!d) return;
  const warnBox = $("subWarningsBanner"), warnList = $("subWarningsList");
  const warns = d.warnings || [];
  if (warnBox && warnList) {
    warnBox.classList.toggle("hidden", !warns.length);
    warnList.innerHTML = warns.map((w) => `<div>• <strong>${escapeHtml(w.serviceName)}</strong> (${escapeHtml(w.platform)}) — <strong style="color:#ff6b7a;">${escapeHtml(w.dueText)}</strong> · ${escapeHtml(w.priceText)}</div>`).join("");
  }
  if ($("inpSubKickUser") && document.activeElement !== $("inpSubKickUser") && d.kickUsername) {
    $("inpSubKickUser").value = d.kickUsername;
  }
  if ($("subScanMeta")) {
    const parts = [];
    if (d.googleConnected) parts.push(`Google: ${d.googleEmail}`);
    if (d.kickUsername) parts.push(`Kick: @${d.kickUsername}`);
    $("subScanMeta").textContent = parts.length
      ? `Bağlı: ${parts.join(" · ")} · Son tarama: ${d.lastScanAt || "--"}`
      : "Otomatik tarama için Google hesabını bağla veya yukarıdan Kick kullanıcı adını gir.";
  }
  const box = $("subListBox");
  if (!box) return;
  const list = d.subscriptions || [];
  if (!list.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;text-align:center;padding:12px;">Henüz taranmış abonelik yok. Yukarıdan <strong>🔍 Google Hesabından Tara</strong> butonuna bas!</div>`;
    return;
  }
  box.innerHTML = list.map((s) => `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;border-radius:10px;background:rgba(6,12,9,0.86);border:1px solid ${s.dueSoon ? "rgba(255,77,109,0.55)" : "rgba(255,255,255,0.08)"};">
      <div style="min-width:0;flex:1;">
        <div style="font-size:12.5px;font-weight:800;">${s.icon || "💳"} ${escapeHtml(s.serviceName)} <span style="font-size:10px;color:var(--text-sec);">(${escapeHtml(s.platform)})</span></div>
        <div style="font-size:10.5px;color:${s.dueSoon ? "#ff6b7a" : "var(--text-sec)"};margin-top:2px;">${escapeHtml(s.dueText)} · ${escapeHtml(s.cycle)} · Sonraki: ${escapeHtml(s.nextRenewalDate)}</div>
      </div>
      <strong style="font-size:12.5px;color:var(--accent,#00e664);flex-shrink:0;">${escapeHtml(s.priceText)}</strong>
      <button type="button" class="btn btn-ghost btn-xs" data-sub-dis="${escapeHtml(s.id)}" title="Gizle">✕</button>
    </div>`).join("");

  box.querySelectorAll("[data-sub-dis]").forEach((b) => b.addEventListener("click", async () => {
    renderSubscriptionsUI(await apiPost("/api/subscriptions/dismiss", { id: b.dataset.subDis }));
  }));
}

let crPeriod = "month";
let crFeedFilter = "all";
let crLastData = null;

function _fmtCrDelta(val, suffix = "") {
  const n = Number(val || 0);
  if (n > 0) return { text: `+${n.toLocaleString("tr-TR")}${suffix}`, cls: "pos" };
  if (n < 0) return { text: `${n.toLocaleString("tr-TR")}${suffix}`, cls: "neg" };
  return { text: `0${suffix}`, cls: "" };
}

function _setDeltaBadge(id, val, suffix = "") {
  const el = $(id);
  if (!el) return;
  const f = _fmtCrDelta(val, suffix);
  el.textContent = f.text;
  el.className = `cr-delta-pill ${f.cls}`;
}

async function loadCreatorStudio(period = crPeriod) {
  crPeriod = period || "month";
  document.querySelectorAll(".cr-per-btn").forEach((b) => b.classList.toggle("active", b.dataset.crPeriod === crPeriod));
  try { renderCreatorStudio(await apiGet(`/api/creator?period=${encodeURIComponent(crPeriod)}`)); } catch {}
}

function renderCrActivityFeed() {
  const box = $("crActivityFeedList");
  if (!box) return;
  const all = (crLastData && Array.isArray(crLastData.activityFeed)) ? crLastData.activityFeed : [];
  const items = crFeedFilter === "all" ? all : all.filter((x) => x.platform === crFeedFilter);
  if ($("crFeedCount")) $("crFeedCount").textContent = `${items.length} kayıt`;
  if (!items.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;text-align:center;padding:18px 6px;">Bu platformda henüz gelişme yok.<br/>Hesap ekleyip <strong>🔄 Hepsini Oto-Topla</strong>'ya bas veya yukarıdan yorum/takipçi notu ekle.</div>`;
    return;
  }
  const kindMeta = {
    follow:  { ico: "👥", lbl: "Takipçi" },
    like:    { ico: "❤️", lbl: "Beğeni" },
    comment: { ico: "💬", lbl: "Yorum" },
    repost:  { ico: "🔁", lbl: "Repost" },
    update:  { ico: "📈", lbl: "Değişim" },
  };
  box.innerHTML = items.map((it) => {
    const km = kindMeta[it.kind] || kindMeta.update;
    return `
      <div class="cr-feed-item" style="border-left-color:${it.platformColor || "#00e664"};">
        <div class="cr-feed-head">
          <span style="font-weight:800;color:${it.platformColor || "#00e664"};">${it.platformIcon || "📈"} ${escapeHtml(it.accountName || it.platformLabel)} · ${km.ico} ${km.lbl}</span>
          <span style="color:var(--text-sec);font-size:10px;flex-shrink:0;">${escapeHtml(it.at || "")}</span>
        </div>
        <div class="cr-feed-msg">${escapeHtml(it.message || "")}</div>
      </div>`;
  }).join("");
}

function renderCreatorStudio(d) {
  if (!d) return;
  crLastData = d;
  if (d.period) {
    crPeriod = d.period;
    document.querySelectorAll(".cr-per-btn").forEach((b) => b.classList.toggle("active", b.dataset.crPeriod === crPeriod));
  }
  const an = d.analytics || {};
  if ($("crTotFollowers")) $("crTotFollowers").textContent = Number(an.totalFollowers || 0).toLocaleString("tr-TR");
  if ($("crTotViews")) $("crTotViews").textContent = Number(an.totalViews || 0).toLocaleString("tr-TR");
  if ($("crTotLikes")) $("crTotLikes").textContent = Number(an.totalLikes || 0).toLocaleString("tr-TR");
  if ($("crTotReposts")) $("crTotReposts").textContent = Number(an.totalReposts || 0).toLocaleString("tr-TR");
  if ($("crEngRate")) $("crEngRate").textContent = `%${an.engagementRate || 0}`;
  _setDeltaBadge("crDelFollowers", an.deltaFollowers);
  _setDeltaBadge("crDelViews", an.deltaViews);
  _setDeltaBadge("crDelLikes", an.deltaLikes);
  _setDeltaBadge("crDelReposts", an.deltaReposts);
  _setDeltaBadge("crDelComments", an.deltaComments, " yorum");
  if ($("crPeriodMeta") && an.periodLabel) {
    const netTxt = d.isOnline === false
      ? `📡 Çevrimdışı (${d.offlineSince || "şimdi"}'den beri) · İnternet açılınca oto-toplanacak`
      : `🟢 ${an.periodLabel} · Arka plan oto-toplama aktif`;
    $("crPeriodMeta").textContent = netTxt;
  }
  const repBox = $("crReconnectBanner");
  if (repBox) {
    if (d.reconnectReport && d.reconnectReport.summary) {
      repBox.classList.remove("hidden");
      if ($("crRecTitle")) $("crRecTitle").textContent = d.reconnectReport.title || "📡 Çevrimdışı Takip Raporu Hazır!";
      if ($("crRecBody")) $("crRecBody").textContent = `${d.reconnectReport.summary} (Çevrimdışı: ${d.reconnectReport.offlineSince || "--"} → ${d.reconnectReport.collectedAt || "--"})`;
    } else {
      repBox.classList.add("hidden");
    }
  }
  if ($("crInsightsList")) {
    $("crInsightsList").innerHTML = (an.insights || []).map((t) => `<div>• ${escapeHtml(t)}</div>`).join("");
  }
  renderCrActivityFeed();

  const grid = $("crAccountsGrid");
  if (!grid) return;
  const accs = d.accounts || [];
  if (!accs.length) {
    grid.innerHTML = `<div class="card text-muted" style="grid-column:1/-1;text-align:center;font-size:12px;">Henüz ekli üretici kanalı yok. Sağ üstteki <strong>+ Kanal / Hesap Ekle</strong> butonuyla 𝕏, YouTube, TikTok, Instagram veya Kick hesabını ekle!</div>`;
    return;
  }
  grid.innerHTML = accs.map((a) => {
    const dl = a.periodDelta || {};
    const showRep = a.platform === "x" || Number(a.reposts || 0) > 0;
    const cols = showRep ? 5 : 4;
    const fmtSmD = (v) => (Number(v || 0) > 0 ? `<span style="color:#00e664;font-weight:800;"> (+${Number(v).toLocaleString("tr-TR")})</span>` : "");
    return `
    <div class="card" style="border-left:3px solid ${a.platformColor || "#00e664"};">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;">
        <div style="min-width:0;">
          <strong style="font-size:14px;">${a.platformIcon || "📈"} ${escapeHtml(a.name || a.handle)}</strong>
          <div style="font-size:10.5px;color:var(--text-sec);">${escapeHtml(a.platformLabel)} · Güncelleme: ${escapeHtml(a.updatedAt || "--")}</div>
        </div>
        <div style="display:flex;gap:5px;flex-shrink:0;">
          ${a.notifUrl ? `<button type="button" class="btn btn-ghost btn-xs cr-acc-notif" data-url="${escapeHtml(a.notifUrl)}" title="Platform Bildirimlerini Aç">🔔↗</button>` : ""}
          <button type="button" class="btn btn-ghost btn-xs" data-cr-ref="${escapeHtml(a.id)}" title="Canlı Çek">↻</button>
          <button type="button" class="btn btn-ghost btn-xs" data-cr-edit="${escapeHtml(a.id)}" title="Düzenle">✏️</button>
          <button type="button" class="btn btn-danger btn-xs" data-cr-del="${escapeHtml(a.id)}" title="Sil">🗑</button>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(${cols},minmax(0,1fr));gap:6px;text-align:center;">
        <div style="background:rgba(255,255,255,0.03);padding:6px 4px;border-radius:8px;"><div style="font-size:13.5px;font-weight:900;color:${a.platformColor};">${Number(a.followers || 0).toLocaleString("tr-TR")}</div><div style="font-size:9.5px;color:var(--text-sec);">Takipçi${fmtSmD(dl.followers)}</div></div>
        <div style="background:rgba(255,255,255,0.03);padding:6px 4px;border-radius:8px;"><div style="font-size:13.5px;font-weight:900;">${Number(a.views || 0).toLocaleString("tr-TR")}</div><div style="font-size:9.5px;color:var(--text-sec);">İzlenme${fmtSmD(dl.views)}</div></div>
        <div style="background:rgba(255,255,255,0.03);padding:6px 4px;border-radius:8px;"><div style="font-size:13.5px;font-weight:900;color:#fb7185;">${Number(a.likes || 0).toLocaleString("tr-TR")}</div><div style="font-size:9.5px;color:var(--text-sec);">Beğeni${fmtSmD(dl.likes)}</div></div>
        <div style="background:rgba(255,255,255,0.03);padding:6px 4px;border-radius:8px;"><div style="font-size:13.5px;font-weight:900;">${Number(a.comments || 0).toLocaleString("tr-TR")}</div><div style="font-size:9.5px;color:var(--text-sec);">Yorum${fmtSmD(dl.comments)}</div></div>
        ${showRep ? `<div style="background:rgba(255,255,255,0.05);padding:6px 4px;border-radius:8px;border:1px solid rgba(255,255,255,0.08);"><div style="font-size:13.5px;font-weight:900;color:#e7e9ea;">${Number(a.reposts || 0).toLocaleString("tr-TR")}</div><div style="font-size:9.5px;color:var(--text-sec);">🔁 Repost${fmtSmD(dl.reposts)}</div></div>` : ""}
      </div>
    </div>`;
  }).join("");

  grid.querySelectorAll(".cr-acc-notif").forEach((b) => b.addEventListener("click", () => openExternalLink(b.dataset.url)));
  grid.querySelectorAll("[data-cr-ref]").forEach((b) => b.addEventListener("click", async () => {
    setStatus("Kanal istatistikleri canlı toplanıyor...");
    const r = await apiPost("/api/creator/refresh", { id: b.dataset.crRef, period: crPeriod });
    renderCreatorStudio(r);
    setStatus(r.ok ? (r.message || "Güncellendi!") : (r.error || "Otomatik alınamadı."));
  }));
  grid.querySelectorAll("[data-cr-edit]").forEach((b) => b.addEventListener("click", () => {
    const a = accs.find((x) => x.id === b.dataset.crEdit);
    if (!a) return;
    $("crFormBox")?.classList.remove("hidden");
    $("crEditId").value = a.id;
    $("crPlatform").value = a.platform || "youtube";
    $("crHandle").value = a.handle || a.name || "";
    $("crFollowers").value = a.followers || 0;
    $("crViews").value = a.views || 0;
    $("crLikes").value = a.likes || 0;
    $("crComments").value = a.comments || 0;
    if ($("crReposts")) $("crReposts").value = a.reposts || 0;
  }));
  grid.querySelectorAll("[data-cr-del]").forEach((b) => b.addEventListener("click", async () => {
    renderCreatorStudio(await apiPost("/api/creator/delete", { id: b.dataset.crDel }));
  }));
}

async function loadPcTransitCards() {
  try { renderPcTransitCards(await apiGet("/api/transit")); } catch {}
}

function renderPcTransitCards(d) {
  const box = $("pcTransitList");
  if (!box || !d) return;
  const list = d.cards || [];
  if (!list.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;text-align:center;padding:12px;">Kart yok — '+ Kart Ekle' ile Tokart, İstanbulkart veya başka şehir kartı ekle!</div>`;
    return;
  }
  box.innerHTML = list.map((c) => `
    <div style="padding:10px 11px;border-radius:12px;background:linear-gradient(135deg,${c.color || "#00e664"}20,rgba(7,14,10,0.95));border:1px solid ${c.lowBalance ? "rgba(250,204,21,0.7)" : `${c.color || "#00e664"}55`};">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px;">
        <div>
          <strong style="font-size:13px;">🚌 ${escapeHtml(c.name)}</strong>
          <div style="font-size:10px;color:var(--text-sec);">${escapeHtml(c.city)}${c.cardNo ? ` · No: ${escapeHtml(c.cardNo)}` : ""} · ~${c.ridesLeft} biniş kaldı${c.lowBalance ? " · ⚠️ Düşük Bakiye" : ""}</div>
        </div>
        <strong style="font-size:17px;color:${c.color || "#00e664"};">${Number(c.balance || 0).toFixed(2)} ₺</strong>
      </div>
      <div style="display:flex;gap:5px;flex-wrap:wrap;">
        <button type="button" class="btn btn-xs btn-ghost" data-tc-adj="${escapeHtml(c.id)}" data-delta="-${Number(c.fare || 16)}">−1 Biniş (${c.fare}₺)</button>
        <button type="button" class="btn btn-xs btn-primary" data-tc-adj="${escapeHtml(c.id)}" data-delta="50">+50 ₺</button>
        <button type="button" class="btn btn-xs btn-primary" data-tc-adj="${escapeHtml(c.id)}" data-delta="100">+100 ₺</button>
        ${c.topupUrl ? `<button type="button" class="btn btn-xs btn-ghost opera-link-btn" data-url="${escapeHtml(c.topupUrl)}">Yükleme ↗</button>` : ""}
        <button type="button" class="btn btn-xs btn-danger" style="margin-left:auto;" data-tc-del="${escapeHtml(c.id)}">🗑</button>
      </div>
    </div>`).join("");

  box.querySelectorAll("[data-tc-adj]").forEach((b) => b.addEventListener("click", async () => {
    const r = await apiPost("/api/transit/adjust", { id: b.dataset.tcAdj, delta: Number(b.dataset.delta) });
    renderPcTransitCards(r);
    if (r.message) setStatus(r.message);
  }));
  box.querySelectorAll("[data-tc-del]").forEach((b) => b.addEventListener("click", async () => {
    renderPcTransitCards(await apiPost("/api/transit/delete", { id: b.dataset.tcDel }));
  }));
  box.querySelectorAll(".opera-link-btn").forEach((b) => b.addEventListener("click", () => openExternalLink(b.dataset.url)));
}

function bindFaz3Modules() {
  if ($("btnKickConnect")) $("btnKickConnect").addEventListener("click", async () => {
    const u = ($("inpKickAccount")?.value || "").trim();
    if (!u) { setStatus("Kick kullanıcı adını gir!"); return; }
    setStatus("Kick hesabı bağlanıyor...");
    const r = await apiPost("/api/kick/connect", { username: u });
    renderKickTracker(r);
    setStatus(r.message || r.error || "Tamamlandı");
  });
  if ($("btnKickAddChan")) $("btnKickAddChan").addEventListener("click", async () => {
    const sl = ($("inpKickAddChan")?.value || "").trim();
    if (!sl) return;
    $("inpKickAddChan").value = "";
    setStatus("Kick yayıncısı ekleniyor...");
    const r = await apiPost("/api/kick/add", { slug: sl, favorite: true });
    renderKickTracker(r);
    setStatus(r.message || r.error || "Eklendi");
  });
  if ($("btnKickRefresh")) $("btnKickRefresh").addEventListener("click", async () => {
    setStatus("Kick canlı yayınları yenileniyor...");
    renderKickTracker(await apiPost("/api/kick/refresh", {}));
    setStatus("Kick güncellendi!");
  });
  if ($("chkKickOnlyFav")) $("chkKickOnlyFav").addEventListener("change", async (e) => {
    const r = await apiPost("/api/kick/prefs", { onlyFavoritesNotify: e.target.checked });
    if (r.message) setStatus(r.message);
  });

  if ($("btnSubScanGoogle")) $("btnSubScanGoogle").addEventListener("click", async () => {
    setStatus("Google hesabından abonelikler taranıyor...");
    const r = await apiPost("/api/subscriptions/scan", {});
    renderSubscriptionsUI(r);
    setStatus(r.message || r.error || "Tarama tamamlandı");
  });
  if ($("btnSubConnectKick")) $("btnSubConnectKick").addEventListener("click", async () => {
    const u = ($("inpSubKickUser")?.value || "").trim();
    if (!u) { setStatus("Kick kullanıcı adını yaz!"); return; }
    setStatus("Kick hesabı aboneliklere bağlanıyor...");
    const r = await apiPost("/api/subscriptions/connect-kick", { username: u });
    renderSubscriptionsUI(r);
    setStatus(r.message || r.error || "Kick bağlandı!");
  });

  document.querySelectorAll(".cr-per-btn").forEach((b) => b.addEventListener("click", () => loadCreatorStudio(b.dataset.crPeriod)));
  document.querySelectorAll(".cr-feed-flt").forEach((b) => b.addEventListener("click", () => {
    crFeedFilter = b.dataset.crFlt || "all";
    document.querySelectorAll(".cr-feed-flt").forEach((x) => x.classList.toggle("active", x === b));
    renderCrActivityFeed();
  }));
  document.querySelectorAll(".cr-notif-jump").forEach((b) => b.addEventListener("click", () => openExternalLink(b.dataset.url)));
  if ($("btnCrDismissRep")) $("btnCrDismissRep").addEventListener("click", async () => {
    renderCreatorStudio(await apiPost("/api/creator/dismiss-report", {}));
  });
  if ($("btnCrRefreshAll")) $("btnCrRefreshAll").addEventListener("click", async () => {
    setStatus("Tüm sosyal medya hesapları otomatik taranıyor...");
    const r = await apiPost("/api/creator/refresh-all", { period: crPeriod });
    renderCreatorStudio(r);
    setStatus(r.message || "Tüm hesaplar tarandı!");
  });
  if ($("btnCrActAdd")) $("btnCrActAdd").addEventListener("click", async () => {
    const msg = ($("inpCrActMsg")?.value || "").trim();
    if (!msg) { setStatus("Akışa eklemek için yorum/gelişme yaz!"); return; }
    const r = await apiPost("/api/creator/activity", {
      platform: $("selCrActPlat")?.value || "x",
      kind: $("selCrActKind")?.value || "comment",
      author: ($("inpCrActAuthor")?.value || "").trim(),
      message: msg,
    });
    if (r.ok) {
      $("inpCrActAuthor").value = "";
      $("inpCrActMsg").value = "";
      renderCreatorStudio(r);
      setStatus("🔔 Canlı gelişme akışına eklendi!");
    } else setStatus(r.error || "Hata");
  });
  if ($("btnCreatorToggleForm")) $("btnCreatorToggleForm").addEventListener("click", () => {
    $("crEditId").value = "";
    $("crHandle").value = ""; $("crFollowers").value = ""; $("crViews").value = ""; $("crLikes").value = ""; $("crComments").value = "";
    if ($("crReposts")) $("crReposts").value = "";
    $("crFormBox")?.classList.toggle("hidden");
  });
  if ($("btnCrCancel")) $("btnCrCancel").addEventListener("click", () => $("crFormBox")?.classList.add("hidden"));
  if ($("btnCrSave")) $("btnCrSave").addEventListener("click", async () => {
    setStatus("Kanal kaydediliyor ve istatistikler çekiliyor...");
    const r = await apiPost("/api/creator/save", {
      id: $("crEditId")?.value || "",
      platform: $("crPlatform")?.value || "youtube",
      handle: $("crHandle")?.value || "",
      followers: Number($("crFollowers")?.value || 0),
      views: Number($("crViews")?.value || 0),
      likes: Number($("crLikes")?.value || 0),
      comments: Number($("crComments")?.value || 0),
      reposts: Number($("crReposts")?.value || 0),
    });
    if (r.ok) {
      $("crFormBox")?.classList.add("hidden");
      loadCreatorStudio(crPeriod);
      setStatus(r.message || "Kanal kaydedildi!");
    } else setStatus(r.error || "Hata");
  });

  if ($("btnTransitToggleForm")) $("btnTransitToggleForm").addEventListener("click", () => $("pcTransitForm")?.classList.toggle("hidden"));
  if ($("btnPcTransitSave")) $("btnPcTransitSave").addEventListener("click", async () => {
    const r = await apiPost("/api/transit/save", {
      templateKey: $("selPcTransitTpl")?.value || "tokart",
      name: $("inpPcTransitName")?.value || "",
      balance: Number($("inpPcTransitBal")?.value || 0),
      fare: Number($("inpPcTransitFare")?.value || 16),
      cardNo: $("inpPcTransitNo")?.value || "",
      topupUrl: $("inpPcTransitUrl")?.value || "",
    });
    if (r.ok) {
      $("pcTransitForm")?.classList.add("hidden");
      $("inpPcTransitName").value = ""; $("inpPcTransitNo").value = ""; $("inpPcTransitUrl").value = "";
      renderPcTransitCards(r);
      setStatus(r.message || "Kart eklendi!");
    }
  });
}

// ==================== FAZ 2: MEDYA İNDİRİCİ, GOODBYEDPI, SPOTIFY DESKTOP WIDGET & PLANLAYICI ====================
let mediaPollTmr = null;
let desktopSpWidgetOpen = false;
let spDesktopPollTmr = null;

async function floatUnifiedSpotifyToDesktop(wantOpen) {
  const r = await apiPost("/api/spotify/desktop-widget", { open: !!wantOpen });
  desktopSpWidgetOpen = !!r.open;
  const box = $("spotifyCornerWidget");
  const showSp = state.appSettings?.showSpotify !== false;
  if (box) box.classList.toggle("hidden", desktopSpWidgetOpen || !showSp);
  if (desktopSpWidgetOpen) {
    if (!spDesktopPollTmr) {
      spDesktopPollTmr = setInterval(async () => {
        try {
          const st = await apiGet("/api/spotify/desktop-widget");
          if (!st.open) {
            desktopSpWidgetOpen = false;
            clearInterval(spDesktopPollTmr);
            spDesktopPollTmr = null;
            const showNow = state.appSettings?.showSpotify !== false;
            if ($("spotifyCornerWidget")) $("spotifyCornerWidget").classList.toggle("hidden", !showNow);
            setStatus("🔒 Spotify oynatıcı uygulamaya geri döndü.");
          }
        } catch {}
      }, 2000);
    }
    setStatus("🔓 Spotify serbest modda — tüm masaüstünde istediğin yere sürükleyebilirsin!");
  } else {
    if (spDesktopPollTmr) { clearInterval(spDesktopPollTmr); spDesktopPollTmr = null; }
    if (r.message) setStatus(r.message);
  }
}

async function loadMediaStatus() {
  try {
    const d = await apiGet("/api/media/status");
    renderMediaJobsAndHistory(d);
    const hasActive = (d.activeJobs || []).some((j) => j.status === "downloading");
    if (hasActive && !mediaPollTmr) {
      mediaPollTmr = setInterval(loadMediaStatus, 1200);
    } else if (!hasActive && mediaPollTmr) {
      clearInterval(mediaPollTmr);
      mediaPollTmr = null;
    }
  } catch {}
}

function renderMediaJobsAndHistory(d) {
  const jBox = $("mediaJobsList");
  const hBox = $("mediaHistoryList");
  if (jBox) {
    const jobs = (d.activeJobs || []).filter((j) => j.status === "downloading" || j.status === "error").slice(-3);
    jBox.innerHTML = jobs.map((j) => `
      <div style="padding:7px 9px;border-radius:9px;background:rgba(0,230,100,0.08);border:1px solid ${j.status === "error" ? "rgba(255,79,98,0.5)" : "rgba(0,230,100,0.3)"};margin-bottom:5px;font-size:11.5px;">
        <div style="display:flex;justify-content:space-between;gap:8px;font-weight:800;">
          <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(j.title || j.platform)}</span>
          <span>${escapeHtml(j.message || "")}</span>
        </div>
        ${j.status === "downloading" ? `<div style="height:4px;background:rgba(255,255,255,0.08);border-radius:99px;margin-top:5px;overflow:hidden;"><div style="width:${j.progress || 10}%;height:100%;background:var(--accent,#00e664);"></div></div>` : ""}
      </div>`).join("");
  }
  if (hBox) {
    const hist = d.history || [];
    if (!hist.length) {
      hBox.innerHTML = `<div class="text-muted" style="font-size:11.5px;">Henüz indirilen dosya yok. Yukarıya link yapıştırıp MP4, Ses veya Resim indirebilirsin.</div>`;
    } else {
      hBox.innerHTML = hist.slice(0, 10).map((h) => `
        <div style="display:flex;align-items:center;gap:8px;padding:7px 9px;border-radius:9px;background:rgba(6,12,9,0.82);border:1px solid rgba(255,255,255,0.07);">
          <div style="min-width:0;flex:1;">
            <div style="font-size:12px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(h.title || h.fileName)}</div>
            <div style="font-size:10px;color:var(--text-sec);">${escapeHtml(h.fileName)} · ${escapeHtml(h.sizeText || "")}</div>
          </div>
          ${h.exists ? `<button type="button" class="btn btn-ghost btn-xs" data-media-folder="${escapeHtml(h.id)}" title="Klasörde Göster">📂</button>` : ""}
          ${h.exists ? `<a class="btn btn-ghost btn-xs" href="/api/media/file?id=${encodeURIComponent(h.id)}" download style="text-decoration:none;" title="İndir">⬇</a>` : ""}
        </div>`).join("");
      hBox.querySelectorAll("[data-media-folder]").forEach((b) => b.addEventListener("click", async () => {
        const r = await apiPost("/api/media/open-folder", { id: b.dataset.mediaFolder });
        setStatus(r.ok ? (r.message || "📂 Klasör açıldı!") : (r.error || "Klasör açılamadı."));
      }));
    }
  }
}

async function loadGoodbyeDpiStatus() {
  try {
    const d = await apiGet("/api/goodbyedpi");
    if ($("gdpiBadge")) {
      $("gdpiBadge").textContent = d.statusLabel || "Hazır";
      $("gdpiBadge").className = d.running ? "badge-ready" : "badge-cat";
    }
    if ($("gdpiDesc")) {
      const pInfo = d.exePath || d.cmdPath || (d.serviceExists ? "Windows Servisi (GoodbyeDPI)" : "Klasör yolu aşağıdan eklenebilir");
      $("gdpiDesc").textContent = `Algılanan: ${pInfo}`;
    }
    if ($("inpGdpiPath") && document.activeElement !== $("inpGdpiPath") && d.customPath) {
      $("inpGdpiPath").value = d.customPath;
    }
  } catch {}
}

let pcPlannerItemsCache = [];
let pcEditingPlanId = "";
const _seenPcSoundIds = new Set();

function playPcAlarmTone(tone = "meleven") {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const seqs = {
      crystal: [[880, 0.14], [1109, 0.14], [1319, 0.16], [1760, 0.28]],
      urgent:  [[960, 0.16], [720, 0.16], [960, 0.16], [720, 0.18], [1046, 0.22]],
      soft:    [[440, 0.22], [554, 0.22], [659, 0.34]],
      classic: [[784, 0.16], [988, 0.28]],
      meleven: [[587, 0.13], [784, 0.13], [1047, 0.26]],
    };
    const notes = seqs[tone] || seqs.meleven;
    let t = ctx.currentTime + 0.02;
    notes.forEach(([freq, dur]) => {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = tone === "urgent" ? "sawtooth" : "sine";
      o.frequency.value = freq;
      g.gain.setValueAtTime(0.001, t);
      g.gain.linearRampToValueAtTime(0.22, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.001, t + dur);
      o.connect(g);
      g.connect(ctx.destination);
      o.start(t);
      o.stop(t + dur + 0.02);
      t += dur + 0.04;
    });
  } catch {}
}

async function loadPcPlanner() {
  try {
    const d = await apiGet("/api/planner");
    renderPcPlanner(d.items || []);
    (d.soundEvents || []).forEach((ev) => {
      if (ev && ev.id && !_seenPcSoundIds.has(ev.id)) {
        _seenPcSoundIds.add(ev.id);
        if (ev.alertStyle === "sound_vibrate" || ev.alertStyle === "sound") {
          playPcAlarmTone(ev.soundTone || "meleven");
        }
      }
    });
  } catch {}
}

function renderPcPlanner(items) {
  pcPlannerItemsCache = Array.isArray(items) ? items : [];
  const box = $("pcPlanList");
  if (!box) return;
  if ($("pcPlanCount")) $("pcPlanCount").textContent = `${pcPlannerItemsCache.length} plan`;
  if (!pcPlannerItemsCache.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;text-align:center;padding:10px;">Henüz günlük plan yok. Saat ve bildirim hedefini seçip ekleyebilirsin!</div>`;
    return;
  }
  box.innerHTML = pcPlannerItemsCache.map((p) => {
    const ts = (Array.isArray(p.times) && p.times.length) ? p.times : (p.time ? [p.time] : []);
    return `
    <div class="mi-row ${p.doneToday ? "done" : ""}">
      <button type="button" class="mi-chk ${p.doneToday ? "on" : ""}" data-pl-tog="${escapeHtml(p.id)}">${p.doneToday ? "✓" : ""}</button>
      <div style="flex-shrink:0;text-align:center;min-width:52px;">
        <strong style="font-size:12px;color:var(--accent,#00e664);font-variant-numeric:tabular-nums;display:block;">${ts.length ? escapeHtml(ts.join(", ")) : "📝 Not"}</strong>
        <span style="font-size:9px;color:var(--text-sec);">${escapeHtml(p.dateLabel || "Her Gün")}</span>
      </div>
      <div style="flex:1;min-width:0;">
        <div class="mi-txt" style="font-size:12.5px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(p.title)}</div>
        <div style="font-size:10px;color:var(--text-sec);">${escapeHtml(p.notifyLabel || "")}${ts.length && p.alertStyleLabel ? ` · ${escapeHtml(p.alertStyleLabel)}` : ""}${ts.length && p.soundToneLabel ? ` · ${escapeHtml(p.soundToneLabel)}` : ""}</div>
      </div>
      <button type="button" class="btn btn-ghost btn-xs" data-pl-edit="${escapeHtml(p.id)}" title="Düzenle">✏️</button>
      <button type="button" class="btn btn-danger btn-xs" data-pl-del="${escapeHtml(p.id)}" title="Sil">✕</button>
    </div>`;
  }).join("");

  box.querySelectorAll("[data-pl-tog]").forEach((b) => b.addEventListener("click", async () => {
    const r = await apiPost("/api/planner/toggle", { id: b.dataset.plTog });
    renderPcPlanner(r.items || []);
  }));
  box.querySelectorAll("[data-pl-edit]").forEach((b) => b.addEventListener("click", () => {
    const p = pcPlannerItemsCache.find((x) => x.id === b.dataset.plEdit);
    if (!p) return;
    pcEditingPlanId = p.id;
    if ($("inpPcPlanTitle")) $("inpPcPlanTitle").value = p.title || "";
    if ($("inpPcPlanDate")) $("inpPcPlanDate").value = p.date || "";
    if ($("inpPcPlanTime")) $("inpPcPlanTime").value = p.time || "20:00";
    if ($("selPcPlanTarget")) $("selPcPlanTarget").value = p.notifyTarget || "both";
    if ($("selPcPlanAlert")) $("selPcPlanAlert").value = p.alertStyle || "sound_vibrate";
    if ($("selPcPlanTone")) $("selPcPlanTone").value = p.soundTone || "meleven";
    if ($("btnPcAddPlan")) $("btnPcAddPlan").textContent = "💾 Güncelle";
    $("btnPcCancelPlanEdit")?.classList.remove("hidden");
    $("inpPcPlanTitle")?.focus();
  }));
  box.querySelectorAll("[data-pl-del]").forEach((b) => b.addEventListener("click", async () => {
    const r = await apiPost("/api/planner/delete", { id: b.dataset.plDel });
    renderPcPlanner(r.items || []);
  }));
}

function bindFaz2Tools() {

  if ($("btnMediaOpenFolder")) $("btnMediaOpenFolder").addEventListener("click", async () => {
    const r = await apiPost("/api/media/open-folder", {});
    setStatus(r.ok ? (r.message || "📂 İndirilenler klasörü açıldı!") : (r.error || "Klasör açılamadı."));
  });
  if ($("btnMediaInspect")) $("btnMediaInspect").addEventListener("click", async () => {
    const u = ($("inpMediaUrl")?.value || "").trim();
    if (!u) { setStatus("Önce bir video veya resim linki yapıştır!"); return; }
    setStatus("Link inceleniyor...");
    const r = await apiPost("/api/media/inspect", { url: u });
    if (!r.ok) { setStatus(r.error || "İncelenemedi."); return; }
    $("mediaPreviewBox")?.classList.remove("hidden");
    if ($("mediaPrevThumb")) { $("mediaPrevThumb").src = r.thumbnail || ""; $("mediaPrevThumb").style.display = r.thumbnail ? "block" : "none"; }
    if ($("mediaPrevTitle")) $("mediaPrevTitle").textContent = r.title || "Medya";
    if ($("mediaPrevMeta")) $("mediaPrevMeta").textContent = `${r.platform || ""}${r.durationText ? ` · ${r.durationText}` : ""}`;
    setStatus("Medya hazır — indirme formatını seç!");
  });
  document.querySelectorAll(".media-dl-btn").forEach((btn) => btn.addEventListener("click", async () => {
    const u = ($("inpMediaUrl")?.value || "").trim();
    if (!u) { setStatus("Önce bir link yapıştır!"); return; }
    const fmt = btn.dataset.fmt || "mp4_best";
    setStatus("İndirme başlatılıyor...");
    const r = await apiPost("/api/media/download", { url: u, format: fmt });
    if (r.ok) {
      renderMediaJobsAndHistory(r);
      if (!mediaPollTmr) mediaPollTmr = setInterval(loadMediaStatus, 1200);
      setStatus("⬇️ İndirme arka planda başladı!");
    } else {
      setStatus(r.error || "İndirilemedi.");
    }
  }));

  if ($("btnGdpiStart")) $("btnGdpiStart").addEventListener("click", async () => {
    setStatus("GoodbyeDPI başlatılıyor...");
    const r = await apiPost("/api/goodbyedpi/toggle", { enabled: true });
    setStatus(r.ok ? (r.message || "GoodbyeDPI açıldı!") : (r.error || "Başlatılamadı."));
    loadGoodbyeDpiStatus();
  });
  if ($("btnGdpiStop")) $("btnGdpiStop").addEventListener("click", async () => {
    setStatus("GoodbyeDPI kapatılıyor...");
    const r = await apiPost("/api/goodbyedpi/toggle", { enabled: false });
    setStatus(r.ok ? (r.message || "GoodbyeDPI kapatıldı.") : (r.error || "Kapatılamadı."));
    loadGoodbyeDpiStatus();
  });
  if ($("btnGdpiSavePath")) $("btnGdpiSavePath").addEventListener("click", async () => {
    const r = await apiPost("/api/goodbyedpi/path", { path: $("inpGdpiPath")?.value || "" });
    setStatus(r.installed ? "✓ GoodbyeDPI yolu kaydedildi ve algılandı!" : "Yol kaydedildi (bu konumda goodbyedpi.exe/.cmd bulunamadı).");
    loadGoodbyeDpiStatus();
  });

  let pcPlanExtraTimes = [];
  let pcPlanSelectedWds = new Set();
  const renderPcPlanExtraTimes = () => {
    const c = $("pcPlanTimesChips");
    if (!c) return;
    c.innerHTML = pcPlanExtraTimes.map((t) => `<span class="badge-cat" style="display:inline-flex;align-items:center;gap:4px;">⏰ ${escapeHtml(t)} <button type="button" data-rm-tm="${escapeHtml(t)}" style="background:none;border:none;color:#ff6b7a;cursor:pointer;font-weight:900;">✕</button></span>`).join("");
    c.querySelectorAll("[data-rm-tm]").forEach((b) => b.addEventListener("click", () => {
      pcPlanExtraTimes = pcPlanExtraTimes.filter((x) => x !== b.dataset.rmTm);
      renderPcPlanExtraTimes();
    }));
  };
  if ($("btnPcPlanAddTime")) $("btnPcPlanAddTime").addEventListener("click", () => {
    const t = $("inpPcPlanTime")?.value || "20:00";
    if (t && !pcPlanExtraTimes.includes(t)) { pcPlanExtraTimes.push(t); pcPlanExtraTimes.sort(); renderPcPlanExtraTimes(); }
  });
  document.querySelectorAll(".pc-plan-wd").forEach((b) => b.addEventListener("click", () => {
    const wd = Number(b.dataset.wd);
    if (pcPlanSelectedWds.has(wd)) pcPlanSelectedWds.delete(wd);
    else pcPlanSelectedWds.add(wd);
    b.classList.toggle("btn-primary", pcPlanSelectedWds.has(wd));
    b.classList.toggle("btn-ghost", !pcPlanSelectedWds.has(wd));
  }));
  if ($("btnPcPlanTestTone")) $("btnPcPlanTestTone").addEventListener("click", () => {
    playPcAlarmTone($("selPcPlanTone")?.value || "meleven");
    setStatus("🔊 Seçili alarm sesi test ediliyor...");
  });
  const resetPcPlanEdit = () => {
    pcEditingPlanId = "";
    if ($("inpPcPlanTitle")) $("inpPcPlanTitle").value = "";
    if ($("inpPcPlanDate")) $("inpPcPlanDate").value = "";
    pcPlanExtraTimes = [];
    pcPlanSelectedWds.clear();
    document.querySelectorAll(".pc-plan-wd").forEach((b) => { b.classList.remove("btn-primary"); b.classList.add("btn-ghost"); });
    renderPcPlanExtraTimes();
    if ($("btnPcAddPlan")) $("btnPcAddPlan").textContent = "+ Ekle";
    $("btnPcCancelPlanEdit")?.classList.add("hidden");
  };
  if ($("btnPcCancelPlanEdit")) $("btnPcCancelPlanEdit").addEventListener("click", resetPcPlanEdit);
  if ($("btnPcAddPlan")) $("btnPcAddPlan").addEventListener("click", async () => {
    const title = ($("inpPcPlanTitle")?.value || "").trim();
    if (!title) { setStatus("Plan başlığı yaz!"); return; }
    const date = $("inpPcPlanDate")?.value || "";
    const curT = $("inpPcPlanTime")?.value || "20:00";
    const times = [...new Set([...pcPlanExtraTimes, ...(curT ? [curT] : [])])].sort();
    const weekdays = Array.from(pcPlanSelectedWds).sort((a, b) => a - b);
    const notifyTarget = $("selPcPlanTarget")?.value || "both";
    const alertStyle = $("selPcPlanAlert")?.value || "sound_vibrate";
    const soundTone = $("selPcPlanTone")?.value || "meleven";
    const r = await apiPost("/api/planner/save", { id: pcEditingPlanId, title, date, times, weekdays, notifyTarget, alertStyle, soundTone });
    if (r.ok) {
      resetPcPlanEdit();
      renderPcPlanner(r.items || []);
      setStatus(r.message || "Plan eklendi!");
    }
  });
}

// ==================== MOBILE-STYLE SCROLL & DRAG WHEEL FOR PC TIMER INPUTS (#24) ====================
function bindPcWheelTimerInputs() {
  const specs = [
    { id: "inpLockHr", min: 0, max: 24 },
    { id: "inpLockMin", min: 0, max: 59 },
    { id: "inpLockSec", min: 0, max: 59 },
  ];
  specs.forEach(({ id, min, max }) => {
    const inp = $(id);
    if (!inp) return;
    inp.max = String(max);
    const cell = inp.closest(".t-cap-cell") || inp;
    const stepVal = (delta) => {
      let v = parseInt(inp.value, 10);
      if (isNaN(v)) v = 0;
      const span = max - min + 1;
      v = ((v - min + delta) % span + span) % span + min;
      inp.value = String(v);
    };
    cell.addEventListener("wheel", (e) => {
      e.preventDefault();
      stepVal(e.deltaY < 0 ? 1 : -1);
    }, { passive: false });
    let dragY = null;
    cell.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      dragY = e.clientY;
    });
    window.addEventListener("pointermove", (e) => {
      if (dragY === null) return;
      const dy = dragY - e.clientY;
      if (Math.abs(dy) >= 14) {
        stepVal(dy > 0 ? 1 : -1);
        dragY = e.clientY;
      }
    });
    window.addEventListener("pointerup", () => { dragY = null; });
  });
}

// ==================== PC DEFTER & EKSİKLER LİSTESİ (#9, #16) ====================
let pcNotebooks = [];
let pcMissing = [];
let pcActiveNbId = "";

async function loadPcNotesFromServer() {
  try {
    const r = await apiGet("/api/notes");
    if (r && r.ok) {
      pcNotebooks = r.notebooks || [];
      pcMissing = r.missingItems || [];
      renderPcNotebooks();
      renderPcMissing();
    }
  } catch {}
}

async function pushPcNotesDelta(nbDelta, miDelta) {
  try {
    const r = await apiPost("/api/notes/sync", {
      notebooks: nbDelta || [],
      missingItems: miDelta || [],
    });
    if (r && r.ok) {
      pcNotebooks = r.notebooks || [];
      pcMissing = r.missingItems || [];
      renderPcNotebooks();
      renderPcMissing();
    }
  } catch {}
}

function renderPcNotebooks() {
  const listEl = $("pcNbPageList");
  if (!listEl) return;
  if (!pcNotebooks.length) {
    listEl.innerHTML = `<div class="text-muted" style="font-size:11.5px;padding:8px 4px;">Henüz başlık yok. <strong>+ Yeni Başlık Aç</strong>'a bas.</div>`;
    if (!pcActiveNbId) {
      if ($("pcNbTitle")) $("pcNbTitle").value = "";
      if ($("pcNbContent")) $("pcNbContent").value = "";
    }
    return;
  }
  if (!pcActiveNbId || !pcNotebooks.some((x) => x.id === pcActiveNbId)) {
    pcActiveNbId = pcNotebooks[0].id;
  }
  listEl.innerHTML = pcNotebooks.map((n) => `
    <button type="button" class="nb-page-item ${n.id === pcActiveNbId ? "active" : ""}" data-nb-id="${escapeHtml(n.id)}">
      <div style="font-size:12.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(n.title || "Başlıksız")}</div>
      <div style="font-size:10px;color:var(--text-sec);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px;">${escapeHtml((n.content || "").slice(0, 40) || "Boş sayfa")}</div>
    </button>`).join("");

  listEl.querySelectorAll("[data-nb-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      pcActiveNbId = btn.dataset.nbId;
      renderPcNotebooks();
    });
  });

  const cur = pcNotebooks.find((x) => x.id === pcActiveNbId);
  if (cur) {
    if ($("pcNbTitle") && document.activeElement !== $("pcNbTitle")) $("pcNbTitle").value = cur.title || "";
    if ($("pcNbContent") && document.activeElement !== $("pcNbContent")) $("pcNbContent").value = cur.content || "";
  }
}

function renderPcMissing() {
  const box = $("pcMiList");
  if (!box) return;
  const openCnt = pcMissing.filter((x) => !x.done).length;
  if ($("pcMiCount")) $("pcMiCount").textContent = `${openCnt} eksik`;
  if (!pcMissing.length) {
    box.innerHTML = `<div class="text-muted" style="font-size:11.5px;text-align:center;padding:14px;">Eksikler listesi boş — PC'den veya telefondan (internetsiz bile!) ekleyebilirsin.</div>`;
    return;
  }
  box.innerHTML = pcMissing.map((m) => `
    <div class="mi-row ${m.done ? "done" : ""}">
      <button type="button" class="mi-chk ${m.done ? "on" : ""}" data-mi-tog="${escapeHtml(m.id)}">${m.done ? "✓" : ""}</button>
      <div style="flex:1;min-width:0;">
        <div class="mi-txt" style="font-size:12.5px;font-weight:700;word-break:break-word;">${escapeHtml(m.text)}</div>
        ${m.qty ? `<div style="font-size:10px;color:var(--text-sec);">${escapeHtml(m.qty)}</div>` : ""}
      </div>
      <button type="button" class="btn btn-danger btn-xs" data-mi-del="${escapeHtml(m.id)}">✕</button>
    </div>`).join("");

  box.querySelectorAll("[data-mi-tog]").forEach((b) => b.addEventListener("click", () => {
    const it = pcMissing.find((x) => x.id === b.dataset.miTog);
    if (!it) return;
    pushPcNotesDelta([], [{ ...it, done: !it.done, updatedAt: Date.now() }]);
  }));
  box.querySelectorAll("[data-mi-del]").forEach((b) => b.addEventListener("click", () => {
    const it = pcMissing.find((x) => x.id === b.dataset.miDel);
    if (!it) return;
    pushPcNotesDelta([], [{ ...it, deleted: true, updatedAt: Date.now() }]);
  }));
}

function bindPcNotesWorkspace() {
  const saveCurrentNb = async () => {
    const title = ($("pcNbTitle")?.value || "").trim() || "Yeni Sayfa";
    const content = $("pcNbContent")?.value || "";
    const id = pcActiveNbId || `nb_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    pcActiveNbId = id;
    await pushPcNotesDelta([{ id, title, content, deleted: false, updatedAt: Date.now() }], []);
    if ($("pcNbSavedHint")) $("pcNbSavedHint").textContent = `✓ Kaydedildi & telefonla eşlendi (${new Date().toLocaleTimeString("tr-TR")})`;
  };
  let nbDebounce = null;
  const scheduleNbSave = () => {
    clearTimeout(nbDebounce);
    nbDebounce = setTimeout(saveCurrentNb, 700);
  };
  if ($("btnPcNewNotebook")) $("btnPcNewNotebook").addEventListener("click", async () => {
    const id = `nb_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    pcActiveNbId = id;
    await pushPcNotesDelta([{ id, title: "Yeni Başlık", content: "", deleted: false, updatedAt: Date.now() }], []);
    $("pcNbTitle")?.focus();
    $("pcNbTitle")?.select();
  });
  if ($("btnPcSaveNb")) $("btnPcSaveNb").addEventListener("click", saveCurrentNb);
  if ($("btnPcSyncNotes")) $("btnPcSyncNotes").addEventListener("click", async () => { await loadPcNotesFromServer(); setStatus("📓 Defter ve Eksikler senkronize edildi!"); });
  if ($("btnPcDelNb")) $("btnPcDelNb").addEventListener("click", async () => {
    if (!pcActiveNbId) return;
    const cur = pcNotebooks.find((x) => x.id === pcActiveNbId);
    if (!cur) return;
    pcActiveNbId = "";
    await pushPcNotesDelta([{ ...cur, deleted: true, updatedAt: Date.now() }], []);
    setStatus(`'${cur.title}' sayfası silindi.`);
  });
  if ($("pcNbTitle")) $("pcNbTitle").addEventListener("input", scheduleNbSave);
  if ($("pcNbContent")) $("pcNbContent").addEventListener("input", scheduleNbSave);

  const addMissing = async () => {
    const text = ($("pcMiText")?.value || "").trim();
    if (!text) return;
    const qty = ($("pcMiQty")?.value || "").trim();
    const id = `mi_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    $("pcMiText").value = "";
    if ($("pcMiQty")) $("pcMiQty").value = "";
    await pushPcNotesDelta([], [{ id, text, qty, done: false, deleted: false, updatedAt: Date.now() }]);
  };
  if ($("btnPcAddMi")) $("btnPcAddMi").addEventListener("click", addMissing);
  if ($("pcMiText")) $("pcMiText").addEventListener("keydown", (e) => { if (e.key === "Enter") addMissing(); });
}

// ==================== CUSTOM UNLIMITED PHOTO TIMERS (PC — SYNCED WITH PHONE!) ====================
let pcCustomTimers = [];
let pcCtMode = "duration";
let pcCtColor = "#00e664";
let pcCtImageData = null;

function fmtPcCtDur(sec) {
  const rem = Math.max(0, Math.floor(sec || 0));
  const d = Math.floor(rem / 86400);
  const h = Math.floor((rem % 86400) / 3600);
  const m = Math.floor((rem % 3600) / 60);
  const s = rem % 60;
  if (d > 0) return `${d}g ${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  if (h > 0) return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function compressPcCtImage(file, maxW = 360, maxH = 220) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = reject;
    reader.onload = () => {
      const img = new Image();
      img.onerror = reject;
      img.onload = () => {
        const scale = Math.min(1, maxW / img.width, maxH / img.height);
        const cv = document.createElement("canvas");
        cv.width = Math.max(1, Math.round(img.width * scale));
        cv.height = Math.max(1, Math.round(img.height * scale));
        cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height);
        resolve(cv.toDataURL("image/jpeg", 0.78));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

async function loadPcCustomTimers() {
  try {
    const r = await apiGet("/api/custom-timers");
    if (r && Array.isArray(r.timers)) {
      pcCustomTimers = r.timers;
      renderPcCustomTimers();
    }
  } catch {}
}

function setPcCtMode(m) {
  pcCtMode = m === "target" ? "target" : "duration";
  $("pcCtModeDur")?.classList.toggle("btn-primary", pcCtMode === "duration");
  $("pcCtModeDur")?.classList.toggle("btn-ghost", pcCtMode !== "duration");
  $("pcCtModeTgt")?.classList.toggle("btn-primary", pcCtMode === "target");
  $("pcCtModeTgt")?.classList.toggle("btn-ghost", pcCtMode !== "target");
  $("pcCtDurWrap")?.classList.toggle("hidden", pcCtMode !== "duration");
  $("pcCtTgtWrap")?.classList.toggle("hidden", pcCtMode !== "target");
}

function pickPcCtColor(col) {
  pcCtColor = col || "#00e664";
  document.querySelectorAll("#pcCtColors .pc-ct-dot").forEach((d) => d.classList.toggle("sel", d.dataset.col === pcCtColor));
}

function resetPcCtForm() {
  if ($("pcCtId")) $("pcCtId").value = "";
  if ($("pcCtName")) $("pcCtName").value = "";
  if ($("pcCtDays")) $("pcCtDays").value = "0";
  if ($("pcCtHrs")) $("pcCtHrs").value = "0";
  if ($("pcCtMins")) $("pcCtMins").value = "15";
  if ($("pcCtSecs")) $("pcCtSecs").value = "0";
  if ($("pcCtTargetIso")) $("pcCtTargetIso").value = "";
  if ($("pcCtFinishAct")) $("pcCtFinishAct").value = "notify";
  setPcCtMode("duration");
  pickPcCtColor("#00e664");
  pcCtImageData = "";
  $("pcCtImgPrev")?.classList.add("hidden");
  $("pcCtImgClr")?.classList.add("hidden");
}

function editPcCustomTimer(id) {
  const t = pcCustomTimers.find((x) => x.id === id);
  if (!t) return;
  $("pcCtForm")?.classList.remove("hidden");
  $("pcCtId").value = t.id;
  $("pcCtName").value = t.name || "";
  setPcCtMode(t.mode || "duration");
  if (t.mode === "target") {
    $("pcCtTargetIso").value = (t.targetIso || "").slice(0, 16);
  } else {
    const tot = t.totalSeconds || 60;
    $("pcCtDays").value = Math.floor(tot / 86400);
    $("pcCtHrs").value = Math.floor((tot % 86400) / 3600);
    $("pcCtMins").value = Math.floor((tot % 3600) / 60);
    $("pcCtSecs").value = tot % 60;
  }
  pickPcCtColor(t.color || "#00e664");
  if ($("pcCtFinishAct")) $("pcCtFinishAct").value = t.finishAction || "notify";
  pcCtImageData = null;
  if (t.imageData) {
    $("pcCtImgPrev").src = t.imageData;
    $("pcCtImgPrev").classList.remove("hidden");
    $("pcCtImgClr").classList.remove("hidden");
  } else {
    $("pcCtImgPrev").classList.add("hidden");
    $("pcCtImgClr").classList.add("hidden");
  }
}

function renderPcCustomTimers() {
  const box = $("pcCtGrid");
  if (!box) return;
  if (!pcCustomTimers.length) {
    box.innerHTML = `<div class="text-muted" style="grid-column:1/-1;font-size:11.5px;text-align:center;padding:16px 6px;">Henüz özel sayacın yok. Yukarıdan <strong>+ Yeni Sayaç Ekle</strong> diyerek isim, resim ve istediğin süreyle sayaç oluşturabilirsin!</div>`;
    return;
  }
  box.innerHTML = pcCustomTimers.map((t) => {
    const col = t.color || "#00e664";
    const pct = t.totalSeconds > 0 ? Math.max(0, Math.min(100, Math.round((t.remainingSeconds / t.totalSeconds) * 100))) : 0;
    const stTxt = t.finished ? "✅ BİTTİ!" : (t.running ? "● ÇALIŞIYOR" : "⏸ DURAKLATILDI");
    return `
      <div class="pc-ct-card" style="border-color:${col}55;">
        ${t.imageData ? `<img class="pc-ct-banner" src="${t.imageData}" alt="${escapeHtml(t.name)}" />` : ""}
        <div class="pc-ct-body">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
            <strong style="font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(t.name)}</strong>
            <span style="font-size:10px;font-weight:800;color:${col};flex-shrink:0;">${escapeHtml(t.finishActionLabel || "🔔 Bildir")}</span>
          </div>
          <div class="pc-ct-digits" style="color:${col};" data-pcct-dig="${escapeHtml(t.id)}">${fmtPcCtDur(t.remainingSeconds)}</div>
          <div class="pc-ct-prog"><div style="width:${pct}%;background:${col};" data-pcct-bar="${escapeHtml(t.id)}"></div></div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;margin-top:auto;">
            <span style="font-size:10px;color:var(--text-sec);font-weight:700;">${stTxt}</span>
            <div style="display:flex;gap:4px;">
              ${t.mode !== "target" ? `<button type="button" class="btn btn-xs ${t.running ? "btn-ghost" : "btn-primary"}" data-ct-act="toggle" data-ct-id="${escapeHtml(t.id)}">${t.running ? "⏸" : "▶"}</button>` : ""}
              ${t.mode !== "target" ? `<button type="button" class="btn btn-xs btn-ghost" data-ct-act="reset" data-ct-id="${escapeHtml(t.id)}" title="Sıfırla">↺</button>` : ""}
              <button type="button" class="btn btn-xs btn-ghost" data-ct-act="edit" data-ct-id="${escapeHtml(t.id)}" title="Düzenle">✏️</button>
              <button type="button" class="btn btn-xs btn-danger" data-ct-act="delete" data-ct-id="${escapeHtml(t.id)}" title="Sil">🗑</button>
            </div>
          </div>
        </div>
      </div>`;
  }).join("");

  box.querySelectorAll("[data-ct-act]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.ctId;
      const act = btn.dataset.ctAct;
      if (act === "edit") { editPcCustomTimer(id); return; }
      const r = await apiPost("/api/custom-timers/control", { id, action: act });
      if (r.ok) {
        pcCustomTimers = r.timers || [];
        renderPcCustomTimers();
        if (r.message) setStatus(r.message);
      }
    });
  });
}

function bindPcCustomTimers() {
  if ($("btnPcCtToggleForm")) $("btnPcCtToggleForm").addEventListener("click", () => {
    const f = $("pcCtForm");
    if (!f) return;
    const willShow = f.classList.contains("hidden");
    f.classList.toggle("hidden", !willShow);
    if (willShow) resetPcCtForm();
  });
  if ($("btnPcCtCancel")) $("btnPcCtCancel").addEventListener("click", () => { $("pcCtForm")?.classList.add("hidden"); resetPcCtForm(); });
  if ($("pcCtModeDur")) $("pcCtModeDur").addEventListener("click", () => setPcCtMode("duration"));
  if ($("pcCtModeTgt")) $("pcCtModeTgt").addEventListener("click", () => setPcCtMode("target"));
  document.querySelectorAll("#pcCtColors .pc-ct-dot").forEach((d) => d.addEventListener("click", () => pickPcCtColor(d.dataset.col)));
  if ($("pcCtImgInp")) $("pcCtImgInp").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const dataUrl = await compressPcCtImage(file);
      pcCtImageData = dataUrl;
      $("pcCtImgPrev").src = dataUrl;
      $("pcCtImgPrev").classList.remove("hidden");
      $("pcCtImgClr").classList.remove("hidden");
    } catch { setStatus("Resim yüklenemedi."); }
    e.target.value = "";
  });
  if ($("pcCtImgClr")) $("pcCtImgClr").addEventListener("click", () => {
    pcCtImageData = "";
    $("pcCtImgPrev")?.classList.add("hidden");
    $("pcCtImgClr")?.classList.add("hidden");
  });
  if ($("btnPcCtSave")) $("btnPcCtSave").addEventListener("click", async () => {
    const payload = {
      id: $("pcCtId")?.value || "",
      name: ($("pcCtName")?.value || "").trim() || "Özel Sayaç",
      mode: pcCtMode,
      days: Number($("pcCtDays")?.value || 0),
      hours: Number($("pcCtHrs")?.value || 0),
      mins: Number($("pcCtMins")?.value || 0),
      secs: Number($("pcCtSecs")?.value || 0),
      targetIso: $("pcCtTargetIso")?.value || "",
      color: pcCtColor,
      finishAction: $("pcCtFinishAct")?.value || "notify",
      autoStart: true,
    };
    if (pcCtImageData !== null) payload.imageData = pcCtImageData;
    const r = await apiPost("/api/custom-timers/save", payload);
    if (r.ok) {
      pcCustomTimers = r.timers || [];
      $("pcCtForm")?.classList.add("hidden");
      resetPcCtForm();
      renderPcCustomTimers();
      setStatus(r.message || "Özel sayaç kaydedildi!");
    } else {
      setStatus(r.error || "Sayaç kaydedilemedi.");
    }
  });
  setInterval(() => {
    for (const t of pcCustomTimers) {
      if (t.running && t.remainingSeconds > 0) {
        t.remainingSeconds = Math.max(0, t.remainingSeconds - 1);
        const dEl = document.querySelector(`[data-pcct-dig="${t.id}"]`);
        if (dEl) dEl.textContent = fmtPcCtDur(t.remainingSeconds);
        const bEl = document.querySelector(`[data-pcct-bar="${t.id}"]`);
        if (bEl && t.totalSeconds > 0) bEl.style.width = `${Math.round((t.remainingSeconds / t.totalSeconds) * 100)}%`;
      }
    }
  }, 1000);
}

// ==================== GLOBAL SERVICE SEARCH (PC — Ctrl+K) ====================
function normTrGlobal(s) {
  return String(s || "").toLowerCase()
    .replace(/ç/g, "c").replace(/ğ/g, "g").replace(/ı/g, "i").replace(/İ/g, "i")
    .replace(/ö/g, "o").replace(/ş/g, "s").replace(/ü/g, "u")
    .replace(/[^a-z0-9]/g, "");
}

function selectPcDeviceCategory(cat) {
  openDevicesWorkspace();
  const list = state.devices || [];
  const hit = list.find((d) => String(d.category || "").toLowerCase().includes(cat.toLowerCase()));
  if (hit) {
    const card = document.querySelector(`.device-card[data-id="${CSS.escape(hit.instanceId)}"]`);
    if (card) card.click();
  }
}

const PC_SERVICES = [
  { ico: "🏷️", title: "Steam & Epic Oyun İndirimleri", sub: "Canlı TL fiyatları, favoriler, ücretsiz oyunlar", cat: "İndirimler", kw: "indirim steam epic games ucuz oyun bedava ucretsiz firsat tl", go: () => { openDealsWorkspace(); $("btnDealsSubAll")?.click(); } },
  { ico: "🎉", title: "Özel & Mevsimsel İndirimler", sub: "Yaz, Kış, MEGA ve etkinlik indirimleri", cat: "İndirimler", kw: "ozel indirim yaz indirimleri kis sonbahar bahar mega cadilar bayrami", go: () => { openDealsWorkspace(); $("btnDealsSubSpecial")?.click(); } },
  { ico: "📚", title: "PDF Özet & Birleştirici (20 PDF)", sub: "PDF birleştir, bölüm sırasına göre özetle", cat: "PDF Özet", kw: "pdf ozet birlestir ders calisma not soru rehber merge", go: () => openStudyWorkspace() },
  { ico: "📓", title: "Defterim & Eksikler Listesi", sub: "Başlıklı düz defter ve PC + Mobil senkron eksikler listesi", cat: "Defter", kw: "defter not baslik eksikler alisveris liste senkron", go: () => openNotesWorkspace() },
  { ico: "⬇️", title: "Link ile Video, Ses & Resim İndirici", sub: "YouTube, Instagram, TikTok, X, Kick video/MP3/resim indir", cat: "Araçlar", kw: "video indir resim indir mp4 mp3 savefrom ytdlp link medya", go: () => openToolsWorkspace() },
  { ico: "🛡️", title: "GoodbyeDPI Tek Tık Aç / Kapat", sub: "PC GoodbyeDPI kontrolü ve özel klasör ayarı", cat: "Araçlar", kw: "goodbyedpi dpi engelleme ac kapat turkey dns", go: () => openToolsWorkspace() },
  { ico: "📅", title: "Günlük Planlayıcı & Hedefli Bildirim", sub: "Saatli rutin planla (Sadece PC / Mobil / İkisi / Sessiz)", cat: "Araçlar", kw: "planlayici gunluk plan saat hatirlatici bildirim rutin", go: () => openToolsWorkspace() },
  { ico: "🎵", title: "Bağımsız Ekran Üstü Spotify Widget'ı", sub: "Tüm Windows ekranında sürüklenebilir mini Spotify penceresi", cat: "Ayarlar", kw: "spotify widget mini pencere ekran ustu masaustu", go: () => toggleDesktopSpotifyWidget(true) },
  { ico: "🟢", title: "Kick Canlı Yayın Takibi & Favoriler", sub: "Kick hesabı bağla, favori yayıncılar canlı olunca bildirim al", cat: "Sosyal Medya", kw: "kick canli yayin yayinci favori takip bildirim", go: () => { openSeriesWorkspace(); loadKickTracker(); return "kickChannelsGrid"; } },
  { ico: "💳", title: "Abonelik Takibi (Google Play & Kick)", sub: "Google hesabından otomatik abonelik ve yaklaşan ödeme uyarıları", cat: "Araçlar", kw: "abonelik play store google play kick odeme fatura yenileme", go: () => { openToolsWorkspace(); return "subListBox"; } },
  { ico: "📈", title: "İçerik Üretici Stüdyosu & Analiz", sub: "YouTube, TikTok, Instagram, Kick istatistikleri ve büyüme analizi", cat: "Üretici", kw: "icerik uretici analiz istatistik youtube tiktok instagram takipci abone begeni yorum", go: () => openCreatorWorkspace() },
  { ico: "⌚", title: "Akıllı Kol Saati & Bluetooth", sub: "Samsung Galaxy Watch 6, manuel model ekleme ve Bluetooth bağlantısı", cat: "Ayarlar", kw: "saat akilli saat samsung watch 6 galaxy wearable bluetooth kol saati", go: () => { openSettingsWorkspace(); loadPcSmartwatches(false); return "pcWatchList"; } },
  { ico: "🔌", title: "Manuel Cihaz & Driver Ekleme", sub: "Kendi fare, klavye veya donanım sürücünü ekle ve tek tıkla aç", cat: "Ayarlar", kw: "manuel driver surucu cihaz ekle logitech razer donanim", go: () => { openSettingsWorkspace(); loadPcCustomDrivers(); return "manualDriverCard"; } },
  { ico: "⚽", title: "Canlı Skor & Spor Merkezi", sub: "Mackolik / SofaScore tarzı Futbol, Basketbol, E-Spor, Tenis, F1 & MMA", cat: "Spor", kw: "spor mac futbol super lig sampiyonlar ligi nba espor lol dota tenis f1 mma mackolik sofascore", go: () => { openSportsWorkspace(); return "spMatchesGrid"; } },
  { ico: "🌐", title: "İnternetten Uzaktan Bağlantı", sub: "Aynı Wi-Fi'da olmadan kayıtlı telefondan PC'ye internet üzerinden bağlan", cat: "Telefon", kw: "uzaktan internet tunel disaridan baglan cihaz kaydet cloudflare", go: () => { openPhoneWorkspace(); return "remInfoBox"; } },
  { ico: "🧩", title: "Fare ile Düzenleme Modu", sub: "Sol menüdeki sekmeleri fareyle sürükle-bırak ile sırala ve gizle", cat: "Ayarlar", kw: "duzen sira ozellestir menu yer degistir gizle goster surukle", go: () => { openSettingsWorkspace(); return "chkPcEditMode"; } },
  { ico: "🎮", title: "LoL & CS2 Oto Maç Kabul", sub: "LoL ve CS2 maç bulunca sessizce onayla", cat: "Sistem", kw: "lol cs2 cs go oto kabul mac kabul auto accept aram oyun", go: () => { openSystemWorkspace(); return "lolAutoAcceptCard"; } },
  { ico: "🌀", title: "Monster Fan Modları & 144Hz", sub: "Turbo / Oyun / Ofis / Sessiz fan, güç profili, batarya", cat: "Monster", kw: "monster abra fan turbo sessiz ofis oyun 144hz ekran pil sicaklik gpu", go: () => openMonsterWorkspace() },
  { ico: "🌈", title: "Monster Laptop Klavye Işığı", sub: "Laptop klavye rengi ve parlaklık", cat: "Monster", kw: "laptop klavye isik rgb renk parlaklik monster", go: () => openMonsterWorkspace() },
  { ico: "⌨️", title: "Harici Klavye & Blic T60 RGB", sub: "Blic T60 RGB efektler, fabrika ayarı, oyun tuş kilidi", cat: "Donanım", kw: "klavye keyboard blic t60 rgb efekt fabrika sifirla tus testi makro", go: () => selectPcDeviceCategory("keyboard") },
  { ico: "🖱️", title: "Fare Hassasiyeti, Seri Tık (F8) & Makro", sub: "DPI, hız, Rapid Fire, fare makroları", cat: "Donanım", kw: "fare mouse hassasiyet dpi rapid fire seri tiklama f8 makro ivme", go: () => selectPcDeviceCategory("mouse") },
  { ico: "👆", title: "Touchpad Ayarları", sub: "Dokunmatik yüzey aç/kapat ve kaydırma", cat: "Donanım", kw: "touchpad dokunmatik yuzey trackpad", go: () => selectPcDeviceCategory("touchpad") },
  { ico: "🎧", title: "Ses, Kulaklık, Mikrofon & Sol/Sağ Denge", sub: "Hoparlör, kulaklık, L/R denge, mikrofon kapat (F7)", cat: "Donanım", kw: "ses audio kulaklik hoparlor mikrofon mic f7 denge balance volume", go: () => selectPcDeviceCategory("audio") },
  { ico: "🔌", title: "Bağlı Donanımlar", sub: "Tüm USB / Bluetooth aygıtları ve pil durumları", cat: "Donanım", kw: "donanim aygitlar usb bluetooth kamera cihaz tara", go: () => openDevicesWorkspace() },
  { ico: "🔒", title: "Ekran Kilitleme Zamanlayıcısı & Kronometre", sub: "Süre bitince ekran kilitle, kronometre, geri sayım", cat: "Sistem", kw: "zamanlayici kilit ekran kapat kronometre sayac geri sayim timer", go: () => openSystemWorkspace() },
  { ico: "⏻", title: "PC Kapat / Yeniden Başlat / Uyku", sub: "Zamanlı veya anında güvenli PC güç kontrolü", cat: "Sistem", kw: "pc kapat shutdown yeniden baslat restart uyku sleep guc power iptal", go: () => openSystemWorkspace() },
  { ico: "☀️", title: "Sistem, Hava Durumu, Wi-Fi & Parlaklık", sub: "Canlı hava durumu, Wi-Fi, pil ve sistem kısayolları", cat: "Sistem", kw: "sistem hava durumu weather wifi parlaklik gece isigi pil", go: () => openSystemWorkspace() },
  { ico: "🪟", title: "Uygulama Ara/Aç, Kapat & Kullanım Süresi", sub: "Anında uygulama başlat, çalışanları kapat, günlük/haftalık süre", cat: "Uygulama", kw: "uygulama ara ac program kapat ram kullanim suresi gunluk haftalik aylik", go: () => openUsageWorkspace() },
  { ico: "🎬", title: "Sosyal Medya: Diziler & YouTube Kanalları", sub: "Dizi fragman takibi ve YouTube abonelik videoları", cat: "Sosyal Medya", kw: "sosyal medya dizi fragman bolum youtube kanal video abonelik favori", go: () => openSeriesWorkspace() },
  { ico: "📧", title: "Maillerim Özel Kutusu", sub: "Gmail / IMAP gelen kutusu ve Google bağlantısı", cat: "Mail", kw: "mail eposta gmail gelen kutusu inbox google hesap", go: () => openMailWorkspace() },
  { ico: "📱", title: "Telefon Kontrolü, QR & Mobil Özelleştirme", sub: "Telefon eşleştir, biyometrik kilit, mobil sekmeleri düzenle", cat: "Telefon", kw: "telefon mobil qr pin eslestir biyometrik sekme duzenle apk android", go: () => openPhoneWorkspace() },
  { ico: "🔔", title: "Bildirim Kutusu", sub: "Favori kanal, dizi ve indirim bildirimleri", cat: "Üst Menü", kw: "bildirim kutusu notification uyari can", go: () => $("btnOpenNotifDrawer")?.click() },
  { ico: "⚙️", title: "Ayarlar (Tema, Şifre, Google, Başlangıç)", sub: "Accent renk, kilit şifresi, tarayıcı, kısayol, oto başlatma", cat: "Ayarlar", kw: "ayarlar settings tema renk sifre degistir google kisayol dil baslangic", go: () => openSettingsWorkspace() },
];

function bindGlobalServiceSearch() {
  const inp = $("pcGlobalSearch");
  const drop = $("pcGlobalResults");
  const wrap = $("pcGSearchWrap");
  if (!inp || !drop) return;

  let curMatches = [];
  let activeIdx = 0;

  const closeDrop = () => { drop.classList.add("hidden"); drop.innerHTML = ""; curMatches = []; activeIdx = 0; };

  const runJump = (svc) => {
    inp.value = "";
    closeDrop();
    if (!svc) return;
    const targetId = svc.go();
    if (targetId) {
      setTimeout(() => {
        const el = $(targetId);
        if (el) {
          el.scrollIntoView({ behavior: "smooth", block: "center" });
          el.classList.remove("pc-jump-pulse");
          void el.offsetWidth;
          el.classList.add("pc-jump-pulse");
        }
      }, 90);
    }
  };

  const renderMatches = (raw) => {
    const qRaw = String(raw || "").trim();
    if (!qRaw) { closeDrop(); return; }
    const q = normTrGlobal(qRaw);
    const words = qRaw.toLowerCase().split(/\s+/).filter(Boolean).map(normTrGlobal).filter(Boolean);
    const scored = [];
    for (const s of PC_SERVICES) {
      const hay = normTrGlobal(`${s.title} ${s.sub} ${s.cat} ${s.kw}`);
      const titleN = normTrGlobal(s.title);
      let score = 0;
      if (titleN.startsWith(q)) score += 120;
      else if (titleN.includes(q)) score += 80;
      else if (hay.includes(q)) score += 50;
      if (words.length > 1 && words.every((w) => hay.includes(w))) score += 45;
      else words.forEach((w) => { if (w && hay.includes(w)) score += 18; });
      if (score > 0) scored.push({ s, score });
    }
    scored.sort((a, b) => b.score - a.score);
    curMatches = scored.slice(0, 9).map((x) => x.s);
    activeIdx = 0;

    if (!curMatches.length) {
      drop.innerHTML = `<div style="padding:12px;font-size:12px;color:var(--text-sec);text-align:center;">"${escapeHtml(qRaw)}" için hizmet bulunamadı.</div>`;
      drop.classList.remove("hidden");
      return;
    }
    drop.innerHTML = curMatches.map((s, i) => `
      <button type="button" class="pc-gsearch-item ${i === activeIdx ? "active" : ""}" data-gs-idx="${i}">
        <div class="pc-gsearch-ico">${s.ico}</div>
        <div style="min-width:0;flex:1;">
          <div style="font-size:12.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(s.title)}</div>
          <div style="font-size:10.8px;color:var(--text-sec);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(s.sub)}</div>
        </div>
        <span class="pc-gsearch-cat">${escapeHtml(s.cat)}</span>
      </button>`).join("");
    drop.classList.remove("hidden");
    drop.querySelectorAll("[data-gs-idx]").forEach((btn) => {
      btn.addEventListener("click", () => runJump(curMatches[Number(btn.dataset.gsIdx)]));
    });
  };

  inp.addEventListener("input", () => renderMatches(inp.value));
  inp.addEventListener("focus", () => { if (inp.value.trim()) renderMatches(inp.value); });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { inp.value = ""; closeDrop(); inp.blur(); return; }
    if (!curMatches.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeIdx = (activeIdx + 1) % curMatches.length;
      drop.querySelectorAll(".pc-gsearch-item").forEach((b, i) => b.classList.toggle("active", i === activeIdx));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeIdx = (activeIdx - 1 + curMatches.length) % curMatches.length;
      drop.querySelectorAll(".pc-gsearch-item").forEach((b, i) => b.classList.toggle("active", i === activeIdx));
    } else if (e.key === "Enter") {
      e.preventDefault();
      runJump(curMatches[activeIdx] || curMatches[0]);
    }
  });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      inp.focus();
      inp.select();
    }
  });
  document.addEventListener("click", (e) => {
    if (wrap && !wrap.contains(e.target)) closeDrop();
  });
}

// ===== UNIVERSAL PC OBSIDIAN-EMERALD CUSTOM SELECT PICKER (ALL <select> ELEMENTS!) =====
let pcSelPopEl = null;
let pcActiveSel = null;
let pcActiveSelBtn = null;

function closePcSelectPop() {
  if (pcSelPopEl) pcSelPopEl.classList.add("hidden");
  if (pcActiveSelBtn) pcActiveSelBtn.classList.remove("open");
  pcActiveSel = null;
  pcActiveSelBtn = null;
}

function openPcSelectPop(sel, btn) {
  if (pcActiveSel === sel && pcSelPopEl && !pcSelPopEl.classList.contains("hidden")) {
    closePcSelectPop();
    return;
  }
  closePcSelectPop();
  if (!pcSelPopEl) {
    pcSelPopEl = document.createElement("div");
    pcSelPopEl.className = "pc-sel-pop hidden";
    document.body.appendChild(pcSelPopEl);
    document.addEventListener("click", (e) => {
      if (pcSelPopEl && !pcSelPopEl.classList.contains("hidden") && !pcSelPopEl.contains(e.target) && e.target !== pcActiveSelBtn && !pcActiveSelBtn?.contains(e.target)) {
        closePcSelectPop();
      }
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closePcSelectPop(); });
    window.addEventListener("resize", closePcSelectPop);
  }
  pcActiveSel = sel;
  pcActiveSelBtn = btn;
  btn.classList.add("open");

  const opts = Array.from(sel.options || []);
  pcSelPopEl.innerHTML = opts.map((o, idx) => {
    const on = o.value === sel.value;
    return `<button type="button" class="pc-sel-opt ${on ? "active" : ""}" data-idx="${idx}">
      <span>${escapeHtml(o.textContent || o.value)}</span>
      <span class="pc-sel-chk">${on ? "✓" : ""}</span>
    </button>`;
  }).join("");

  pcSelPopEl.querySelectorAll(".pc-sel-opt").forEach((ob) => {
    ob.addEventListener("click", () => {
      const ch = opts[Number(ob.dataset.idx)];
      if (ch && pcActiveSel) {
        pcActiveSel.value = ch.value;
        pcActiveSel.dispatchEvent(new Event("change", { bubbles: true }));
      }
      closePcSelectPop();
    });
  });

  const rect = btn.getBoundingClientRect();
  pcSelPopEl.style.width = `${Math.max(170, Math.round(rect.width))}px`;
  pcSelPopEl.classList.remove("hidden");
  const popH = Math.min(270, pcSelPopEl.scrollHeight + 12);
  const spaceBelow = window.innerHeight - rect.bottom - 12;
  const top = spaceBelow >= popH || spaceBelow >= rect.top ? rect.bottom + 4 : Math.max(8, rect.top - popH - 4);
  const left = Math.max(8, Math.min(window.innerWidth - Math.max(170, rect.width) - 8, rect.left));
  pcSelPopEl.style.top = `${Math.round(top)}px`;
  pcSelPopEl.style.left = `${Math.round(left)}px`;
}

function initPcCustomSelects() {
  document.querySelectorAll("select").forEach((sel) => {
    if (sel.dataset.pcUpgraded) return;
    sel.dataset.pcUpgraded = "1";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pc-sel-btn";
    if (sel.style.width) btn.style.width = sel.style.width;
    if (sel.style.flex) btn.style.flex = sel.style.flex;
    if (sel.style.marginBottom) btn.style.marginBottom = sel.style.marginBottom;
    btn.innerHTML = `<span class="pc-sel-lbl"></span><span class="pc-sel-chev">▾</span>`;

    const syncLbl = () => {
      const cur = sel.options[sel.selectedIndex] || sel.options[0];
      const sp = btn.querySelector(".pc-sel-lbl");
      if (sp) sp.textContent = cur ? (cur.textContent || cur.value) : "Seç...";
    };

    const desc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
    if (desc && desc.get && desc.set) {
      Object.defineProperty(sel, "value", {
        configurable: true,
        get() { return desc.get.call(this); },
        set(v) { desc.set.call(this, v); syncLbl(); },
      });
    }
    new MutationObserver(syncLbl).observe(sel, { childList: true, subtree: true, characterData: true });
    sel.addEventListener("change", syncLbl);
    btn.addEventListener("click", (e) => { e.stopPropagation(); openPcSelectPop(sel, btn); });

    sel.classList.add("pc-native-hidden");
    sel.parentNode.insertBefore(btn, sel.nextSibling);
    syncLbl();
  });
}

async function boot() {
  applyLanguage(state.lang);
  syncDevicesDockVisibility();
  buildT60RgbDeck();
  buildVisualKeyboard();
  bindEvents();
  initPcCustomSelects();
  await Promise.all([
    loadAppSettings(),
    refreshDevices(false),
    loadMouseSettings(),
    loadRapidFire(),
    loadProfiles(),
    loadKeyboardSettings(),
    loadKeyboardMacros(),
    loadLedStatus(),
    loadBlicRgbState(),
    refreshSystemTray(true),
    loadWeather(false),
    loadSpotifyState(),
    loadNotifications(),
    loadLaunchableApps(""),
    loadRunningApps(),
    loadUsageSnapshot(),
    loadSeriesSnapshot(),
    loadYtChannels(),
    loadMailSnapshot(),
    loadGoogleStatus(),
    loadLolAutoAccept(),
    loadPcCustomTimers(),
    loadPcNotesFromServer(),
    loadKickTracker(),
    loadSubscriptionsUI(),
    loadCreatorStudio(),
    loadPcTransitCards(),
    loadPcSmartwatches(false),
    loadPcCustomDrivers(),
  ]);
  paintAllSliders();
  setInterval(fastMetricsLoop, 150);
  setInterval(liveSecondLoop, 1000);
  setInterval(() => { pollHotplugAndSystem(); loadLolAutoAccept(); }, 2500);
  bindPcAppUpdater();
  setTimeout(() => checkPcAppUpdate(false), 4000);
  setInterval(() => checkPcAppUpdate(false), 30 * 60 * 1000);
}

let _pcLatestUpdateVer = "";
async function checkPcAppUpdate(force = false) {
  try {
    const d = await apiGet(`/api/app/update-check${force ? "?force=1" : ""}`);
    const btn = $("btnTopAppUpdate");
    if (!btn) return;
    if (d && d.ok && d.updateAvailable) {
      _pcLatestUpdateVer = d.latestVersion || "";
      btn.textContent = _pcLatestUpdateVer ? `⬆ Yeni Sürümü Yükle (v${_pcLatestUpdateVer})` : "⬆ Yeni Sürümü Yükle";
      btn.title = d.notes ? `${d.notes} — Tek tıkla yükle ve yeniden başlat` : "Yeni Sürümü Tek Tıkla Yükle";
      btn.classList.remove("hidden");
    } else {
      btn.classList.add("hidden");
    }
  } catch {}
}

function bindPcAppUpdater() {
  const btn = $("btnTopAppUpdate");
  if (!btn || btn.dataset.bound) return;
  btn.dataset.bound = "1";
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    const prevTxt = btn.textContent;
    btn.textContent = "⬇️ Yükleniyor...";
    setStatus("Yeni sürüm indiriliyor ve kuruluyor...");
    try {
      const r = await apiPost("/api/app/self-update", {});
      if (r && r.ok) {
        btn.textContent = "♻️ Yeniden başlatılıyor...";
        setStatus(r.message || "Yeni sürüm yüklendi — yeniden başlatılıyor...");
      } else {
        btn.disabled = false;
        btn.textContent = prevTxt;
        setStatus((r && r.error) || "Güncelleme başarısız oldu.");
      }
    } catch {
      btn.disabled = false;
      btn.textContent = prevTxt;
      setStatus("Güncelleme sırasında bağlantı hatası oluştu.");
    }
  });
}

// ==================== v12.0 PC -> MOBILE CONTROL CENTER (SAME CONNECTION!) ====================
let _mcStateCache = null;
let _mcTorchState = false;
let _mcPollTimer = null;

async function sendPhoneControlCmd(action, payload = {}, okToast = "") {
  try {
    const r = await apiPost("/api/phone-ctrl/command", { action, payload });
    if (r && r.ok) {
      if (okToast) setStatus(okToast);
      setTimeout(() => loadMobileControlState(), 700);
      return true;
    }
    setStatus((r && r.error) || "Telefon bağlı değil.");
    return false;
  } catch {
    setStatus("Telefona komut gönderilemedi.");
    return false;
  }
}

function renderMobileControlApps() {
  const grid = $("mcAppsGrid");
  if (!grid) return;
  const apps = (_mcStateCache && Array.isArray(_mcStateCache.apps)) ? _mcStateCache.apps : [];
  const q = ($("inpMcAppSearch")?.value || "").trim().toLowerCase();
  const filtered = q ? apps.filter(a => String(a.name || "").toLowerCase().includes(q) || String(a.pkg || "").toLowerCase().includes(q)) : apps;
  if (!apps.length) {
    grid.innerHTML = `<div style="font-size:12px;color:var(--muted);">Telefon bağlıysa yukarıdaki <strong>↻ Listeyi Çek</strong> butonuna bas veya birkaç saniye bekle.</div>`;
    return;
  }
  if (!filtered.length) {
    grid.innerHTML = `<div style="font-size:12px;color:var(--muted);">"${escapeHtml(q)}" ile eşleşen telefon uygulaması yok.</div>`;
    return;
  }
  grid.innerHTML = filtered.slice(0, 120).map(a => `
    <button class="btn btn-ghost btn-xs mc-app-launch-btn" type="button" data-pkg="${escapeHtml(a.pkg)}" data-name="${escapeHtml(a.name)}"
      style="justify-content:flex-start;text-align:left;padding:8px 10px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;"
      title="${escapeHtml(a.name)} (${escapeHtml(a.pkg)})">
      📱 ${escapeHtml(a.name)}
    </button>
  `).join("");
  grid.querySelectorAll(".mc-app-launch-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const pkg = btn.dataset.pkg || "";
      const name = btn.dataset.name || pkg;
      sendPhoneControlCmd("launch_app", { pkg, name }, `🚀 Telefonda açılıyor: ${name}`);
    });
  });
}

async function loadMobileControlState() {
  try {
    const d = await apiGet("/api/phone-ctrl/state");
    if (!d || !d.ok) return;
    _mcStateCache = d;
    const online = !!d.online;
    const tel = d.telemetry || {};

    if ($("mcConnBadge")) {
      $("mcConnBadge").textContent = online ? `🟢 Bağlı: ${d.deviceName || "Telefon"}` : "⚪ Telefon Bağlı Değil";
      $("mcConnBadge").style.background = online ? "rgba(0,230,100,0.18)" : "rgba(255,255,255,0.06)";
      $("mcConnBadge").style.color = online ? "var(--green)" : "var(--muted)";
    }
    if ($("mcOfflineBanner")) $("mcOfflineBanner").classList.toggle("hidden", online);
    if ($("mcOldApkBanner")) {
      const av = String(tel.apkVersion || "");
      const isOld = online && (!av || av === "web" || parseFloat(av) < 14.0);
      $("mcOldApkBanner").classList.toggle("hidden", !isOld);
      if ($("mcOldApkVer")) $("mcOldApkVer").textContent = av || "v11 veya eski";
    }
    if ($("mcDeviceMeta")) {
      $("mcDeviceMeta").textContent = online
        ? `Aynı bağlantı üzerinden canlı bağlı (${tel.androidVersion || "Android"} · APK v${tel.apkVersion || "?"}) — tüm kontroller aktif.`
        : "Telefondan Meleven M11'i PC'ye bağladığında ekstra bağlantı gerekmeden anında aktif olur.";
    }

    if ($("mcKpiDevice")) $("mcKpiDevice").textContent = online ? (d.deviceName || "Telefon") : "—";
    if ($("mcKpiAndroid")) $("mcKpiAndroid").textContent = online ? (tel.androidVersion || "Android") : "Bağlı değil";
    const bat = typeof tel.batteryPct === "number" && tel.batteryPct >= 0 ? tel.batteryPct : null;
    if ($("mcKpiBat")) $("mcKpiBat").textContent = bat !== null ? `%${bat}` : "--%";
    if ($("mcKpiCharge")) $("mcKpiCharge").textContent = bat !== null ? (tel.charging ? "⚡ Şarj Oluyor" : "🔋 Pil Kullanımda") : "Durum bekleniyor";

    const rm = tel.ringerMode || "normal";
    const rmLbl = rm === "silent" ? "🔕 Sessiz" : (rm === "vibrate" ? "📳 Titreşim" : "🔔 Normal");
    if ($("mcKpiRinger")) $("mcKpiRinger").textContent = online ? rmLbl : "—";

    const mVol = typeof tel.mediaVol === "number" ? tel.mediaVol : 50;
    const rVol = typeof tel.ringVol === "number" ? tel.ringVol : 50;
    const aVol = typeof tel.alarmVol === "number" ? tel.alarmVol : 80;
    const brVal = typeof tel.brightness === "number" && tel.brightness >= 0 ? tel.brightness : null;
    if ($("mcKpiVolMini")) $("mcKpiVolMini").textContent = online ? `Medya %${mVol} · Zil %${rVol}` : "Medya --%";
    if ($("mcLblMediaVol")) $("mcLblMediaVol").textContent = `%${mVol}`;
    if ($("mcLblRingVol")) $("mcLblRingVol").textContent = `%${rVol}`;
    if ($("mcLblAlarmVol")) $("mcLblAlarmVol").textContent = `%${aVol}`;
    if ($("mcLblBright")) $("mcLblBright").textContent = brVal !== null ? `%${brVal}` : "--%";
    if ($("mcRngMediaVol") && document.activeElement !== $("mcRngMediaVol")) $("mcRngMediaVol").value = mVol;
    if ($("mcRngRingVol") && document.activeElement !== $("mcRngRingVol")) $("mcRngRingVol").value = rVol;
    if ($("mcRngAlarmVol") && document.activeElement !== $("mcRngAlarmVol")) $("mcRngAlarmVol").value = aVol;
    if ($("mcRngBright") && brVal !== null && document.activeElement !== $("mcRngBright")) $("mcRngBright").value = brVal;

    if ($("mcBgBadge")) {
      const bgOn = online && !!d.bgService;
      $("mcBgBadge").textContent = bgOn ? "🔄 Arka Plan: Aktif" : "🔄 Arka Plan: Bekleniyor";
      $("mcBgBadge").style.color = bgOn ? "var(--green)" : "var(--muted)";
    }
    if ($("mcAccBadge")) {
      const accOn = online && !!d.accessibilityOn;
      $("mcAccBadge").textContent = accOn ? "🔓 Tam Kontrol: AÇIK" : "🔒 Tam Kontrol: İzin Gerekli";
      $("mcAccBadge").style.color = accOn ? "var(--green)" : "var(--warn)";
    }
    if ($("mcScreenBadge")) {
      const scOn = online && !!d.screenActive;
      $("mcScreenBadge").textContent = scOn ? "🟢 Canlı" : "Kapalı";
      $("mcScreenBadge").style.color = scOn ? "var(--green)" : "var(--muted)";
    }
    const imgEl = $("mcLiveScreenImg");
    if (online && d.screenActive && state.activeView === "mobilectrl") {
      if (imgEl && !imgEl.dataset.streaming) {
        imgEl.dataset.streaming = "1";
        imgEl.src = `/api/phone-ctrl/stream.mjpg?t=${Date.now()}`;
        imgEl.classList.remove("hidden");
        $("mcScreenPlaceholder")?.classList.add("hidden");
      }
    } else {
      if (imgEl && imgEl.dataset.streaming) {
        imgEl.dataset.streaming = "";
        imgEl.src = "";
      }
      imgEl?.classList.add("hidden");
      $("mcScreenPlaceholder")?.classList.remove("hidden");
    }

    _mcTorchState = !!tel.torchOn;
    if ($("mcKpiTorch")) {
      $("mcKpiTorch").textContent = _mcTorchState ? "🔦 Açık" : "Kapalı";
      $("mcKpiTorch").style.color = _mcTorchState ? "var(--green)" : "var(--text)";
    }
    if ($("btnMcTorch")) $("btnMcTorch").textContent = _mcTorchState ? "🔦 Feneri Kapat" : "🔦 Feneri Aç";
    if ($("mcKpiAppsCount")) $("mcKpiAppsCount").textContent = `${d.appsCount || 0} Uygulama`;

    ["Normal", "Vibrate", "Silent"].forEach(k => {
      const el = $(`btnMcRing${k}`);
      if (el) el.classList.toggle("btn-primary", rm === k.toLowerCase());
    });

    renderMobileControlApps();
    loadPcTransferFiles();
  } catch {}
}

async function loadPcTransferFiles() {
  const listEl = $("mcTransferList");
  if (!listEl) return;
  try {
    const d = await apiGet("/api/transfer/list");
    const files = (d && Array.isArray(d.files)) ? d.files : [];
    if (!files.length) {
      listEl.innerHTML = `<div style="color:var(--muted);">Henüz dosya gönderilmedi. Yukarıdan dosya seçip telefona yollayabilir veya telefondan PC'ye dosya gönderebilirsin.</div>`;
      return;
    }
    listEl.innerHTML = files.map(f => `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid rgba(0,230,100,0.14);">
        <div style="min-width:0;flex:1;">
          <div style="font-weight:800;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${f.sender === "phone" ? "📱→🖥️" : "🖥️→📱"} ${escapeHtml(f.name)}</div>
          <div style="font-size:11px;color:var(--muted);">${escapeHtml(f.sizeText)} · ${escapeHtml(f.at)}</div>
        </div>
        <div style="display:flex;gap:5px;flex-shrink:0;">
          <a class="btn btn-primary btn-xs" href="/api/transfer/file/${encodeURIComponent(f.id)}" download="${escapeHtml(f.name)}" style="text-decoration:none;">⬇ İndir</a>
          <button class="btn btn-ghost btn-xs mc-tr-del" data-id="${escapeHtml(f.id)}" type="button">✕</button>
        </div>
      </div>`).join("");
    listEl.querySelectorAll(".mc-tr-del").forEach(b => {
      b.addEventListener("click", async () => {
        await apiPost("/api/transfer/delete", { id: b.dataset.id });
        loadPcTransferFiles();
      });
    });
  } catch {}
}

function bindMobileControlWorkspace() {
  $("btnMcRefresh")?.addEventListener("click", () => { loadMobileControlState(); setStatus("📱 Telefon durumu yenilendi"); });
  $("btnMcOpenQr")?.addEventListener("click", () => $("btnOpenPhoneModal")?.click());
  $("btnMcOfflineQr")?.addEventListener("click", () => $("btnOpenPhoneModal")?.click());

  $("mcRngMediaVol")?.addEventListener("input", (e) => { if ($("mcLblMediaVol")) $("mcLblMediaVol").textContent = `%${e.target.value}`; });
  $("mcRngMediaVol")?.addEventListener("change", (e) => sendPhoneControlCmd("set_volume", { stream: "media", level: Number(e.target.value) }, `🔊 Telefon medya sesi %${e.target.value}`));
  $("mcRngRingVol")?.addEventListener("input", (e) => { if ($("mcLblRingVol")) $("mcLblRingVol").textContent = `%${e.target.value}`; });
  $("mcRngRingVol")?.addEventListener("change", (e) => sendPhoneControlCmd("set_volume", { stream: "ring", level: Number(e.target.value) }, `🔔 Telefon zil sesi %${e.target.value}`));
  $("mcRngAlarmVol")?.addEventListener("input", (e) => { if ($("mcLblAlarmVol")) $("mcLblAlarmVol").textContent = `%${e.target.value}`; });
  $("mcRngAlarmVol")?.addEventListener("change", (e) => sendPhoneControlCmd("set_volume", { stream: "alarm", level: Number(e.target.value) }, `⏰ Telefon alarm sesi %${e.target.value}`));

  $("btnMcRingNormal")?.addEventListener("click", () => sendPhoneControlCmd("set_ringer", { mode: "normal" }, "🔔 Telefon Normal moda alındı"));
  $("btnMcRingVibrate")?.addEventListener("click", () => sendPhoneControlCmd("set_ringer", { mode: "vibrate" }, "📳 Telefon Titreşim moduna alındı"));
  $("btnMcRingSilent")?.addEventListener("click", () => sendPhoneControlCmd("set_ringer", { mode: "silent" }, "🔕 Telefon Sessiz moda alındı"));

  $("btnMcMediaPrev")?.addEventListener("click", () => sendPhoneControlCmd("media_key", { key: "prev" }, "⏮ Telefonda önceki parça"));
  $("btnMcMediaPlay")?.addEventListener("click", () => sendPhoneControlCmd("media_key", { key: "play_pause" }, "⏯ Telefonda oynat / duraklat"));
  $("btnMcMediaNext")?.addEventListener("click", () => sendPhoneControlCmd("media_key", { key: "next" }, "⏭ Telefonda sonraki parça"));

  $("btnMcTorch")?.addEventListener("click", () => {
    const nextOn = !_mcTorchState;
    sendPhoneControlCmd("toggle_torch", { on: nextOn }, nextOn ? "🔦 Telefon feneri açılıyor..." : "🔦 Telefon feneri kapatılıyor...");
  });
  $("btnMcFindPhone")?.addEventListener("click", () => sendPhoneControlCmd("find_phone", { tone: "urgent" }, "📢 Telefonu Bul çaldırılıyor!"));
  $("btnMcVibrate")?.addEventListener("click", () => sendPhoneControlCmd("vibrate", { ms: 400 }, "📳 Telefon titretildi"));

  $("btnMcSendNotif")?.addEventListener("click", () => {
    const title = ($("inpMcNotifTitle")?.value || "").trim();
    const body = ($("inpMcNotifBody")?.value || "").trim();
    if (!body) { setStatus("Gönderilecek mesajı yaz!"); return; }
    sendPhoneControlCmd("notify", { title, body }, `🔔 Gönderildi: ${body}`);
    if ($("inpMcNotifBody")) $("inpMcNotifBody").value = "";
  });
  $("btnMcSendClip")?.addEventListener("click", () => {
    const text = ($("inpMcClipText")?.value || "").trim();
    if (!text) { setStatus("Kopyalanacak metni yaz!"); return; }
    sendPhoneControlCmd("copy_clipboard", { text }, "📋 Telefon panosuna gönderildi!");
    if ($("inpMcClipText")) $("inpMcClipText").value = "";
  });
  $("btnMcOpenUrl")?.addEventListener("click", () => {
    const url = ($("inpMcOpenUrl")?.value || "").trim();
    if (!url) { setStatus("Açılacak linki yaz!"); return; }
    sendPhoneControlCmd("open_url", { url }, `🌐 Telefonda açılıyor: ${url}`);
    if ($("inpMcOpenUrl")) $("inpMcOpenUrl").value = "";
  });

  $("inpMcAppSearch")?.addEventListener("input", () => renderMobileControlApps());
  $("btnMcSyncApps")?.addEventListener("click", () => sendPhoneControlCmd("sync_apps", {}, "📱 Telefon uygulama listesi yenileniyor..."));

  // Brightness, Full Control Nav, Text Input & Interactive Live Phone Screen (v13.0)
  $("mcRngBright")?.addEventListener("input", (e) => { if ($("mcLblBright")) $("mcLblBright").textContent = `%${e.target.value}`; });
  $("mcRngBright")?.addEventListener("change", (e) => sendPhoneControlCmd("set_brightness", { level: Number(e.target.value) }, `☀️ Telefon parlaklığı %${e.target.value}`));

  document.querySelectorAll(".mc-nav-btn").forEach((b) => {
    b.addEventListener("click", () => {
      const nav = b.dataset.nav || "home";
      sendPhoneControlCmd("nav_action", { nav }, `🎮 Telefon tuşu: ${b.textContent.trim()}`);
    });
  });

  const sendTypeText = () => {
    const text = ($("inpMcTypeText")?.value || "");
    if (!text) return;
    sendPhoneControlCmd("input_text", { text }, "⌨️ Telefona yazı gönderildi!");
    if ($("inpMcTypeText")) $("inpMcTypeText").value = "";
  };
  $("btnMcTypeText")?.addEventListener("click", sendTypeText);
  $("inpMcTypeText")?.addEventListener("keydown", (e) => { if (e.key === "Enter") sendTypeText(); });

  $("btnMcStartScreen")?.addEventListener("click", () => sendPhoneControlCmd("request_screen_start", {}, "📺 Telefonda Canlı Ekran izni istendi — onaylayınca yayın başlar!"));
  $("btnMcStopScreen")?.addEventListener("click", () => sendPhoneControlCmd("stop_screen", {}, "⏹ Canlı ekran paylaşımı durduruldu"));

  // Interactive Touch-Tap & Drag-Swipe directly on the live phone screen!
  const stage = $("mcScreenStage");
  if (stage && !stage.dataset.bound) {
    stage.dataset.bound = "1";
    let downX = 0, downY = 0, downTs = 0, isDown = false;
    const normCoords = (ev) => {
      const target = ($("mcLiveScreenImg") && !$("mcLiveScreenImg").classList.contains("hidden")) ? $("mcLiveScreenImg") : stage;
      const r = target.getBoundingClientRect();
      const nx = Math.max(0.01, Math.min(0.99, (ev.clientX - r.left) / Math.max(1, r.width)));
      const ny = Math.max(0.01, Math.min(0.99, (ev.clientY - r.top) / Math.max(1, r.height)));
      return { nx, ny };
    };
    stage.addEventListener("pointerdown", (e) => {
      isDown = true;
      const c = normCoords(e);
      downX = c.nx; downY = c.ny; downTs = Date.now();
      try { stage.setPointerCapture(e.pointerId); } catch {}
    });
    stage.addEventListener("pointerup", (e) => {
      if (!isDown) return;
      isDown = false;
      try { stage.releasePointerCapture(e.pointerId); } catch {}
      const c = normCoords(e);
      const dist = Math.hypot(c.nx - downX, c.ny - downY);
      if (dist < 0.03) {
        sendPhoneControlCmd("touch_tap", { nx: c.nx, ny: c.ny }, "");
      } else {
        const dur = Math.max(120, Math.min(900, Date.now() - downTs));
        sendPhoneControlCmd("touch_swipe", { nx1: downX, ny1: downY, nx2: c.nx, ny2: c.ny, duration: dur }, "");
      }
    });
    stage.addEventListener("pointercancel", () => { isDown = false; });
  }

  // PC <-> Phone File Transfer bindings (v14.0)
  $("mcFileInp")?.addEventListener("change", async (e) => {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;
    for (const f of files) {
      setStatus(`📤 Gönderiliyor: ${f.name}...`);
      try {
        const resp = await fetch(`/api/transfer/upload?name=${encodeURIComponent(f.name)}&sender=pc`, {
          method: "POST",
          headers: { "X-File-Name": encodeURIComponent(f.name), "X-File-Sender": "pc" },
          body: f,
        });
        const r = await resp.json();
        if (r && r.ok) setStatus(`✅ Telefona hazır: ${f.name}`);
        else setStatus((r && r.error) || "Dosya gönderilemedi.");
      } catch {
        setStatus(`Dosya gönderilemedi: ${f.name}`);
      }
    }
    e.target.value = "";
    loadPcTransferFiles();
  });
  $("btnMcOpenTransferDir")?.addEventListener("click", () => apiPost("/api/transfer/open-folder", {}));
  $("btnMcRefreshTransfer")?.addEventListener("click", () => loadPcTransferFiles());

  if (!_mcPollTimer) {
    _mcPollTimer = setInterval(() => {
      if (state.activeView === "mobilectrl") {
        loadMobileControlState();
      } else {
        const imgEl = $("mcLiveScreenImg");
        if (imgEl && imgEl.dataset.streaming) {
          imgEl.dataset.streaming = "";
          imgEl.src = "";
        }
      }
    }, 2500);
  }
}

boot();

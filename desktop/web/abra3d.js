/**
 * Meleven Driver v1.0 — Real-Photo 360° Interactive Monster Abra A5 V20.4 Viewer
 * Uses the 5 authentic studio photographs of the Monster Abra A5 V20.4 (transparent PNG cutouts):
 * - 360° drag-to-rotate turntable + smooth 3D perspective tilt + scroll zoom + side chevrons
 * - Pixel-accurate interactive hotspots pinned directly onto real hardware features
 * - Click any hotspot OR directly on any part of the real laptop photo to open its driver controls
 * - Zero Three.js / WebGL overhead — crisp, instant, photorealistic on both PC & Mobile
 */
(function () {
  "use strict";

  const PART_META = {
    fans: {
      title: "Alt Soğutma Fanları & Egzoz Izgaraları",
      question: "Alt soğutma fanlarına tıkladın — fan modlarını mı değiştirelim (Ofis / Oyun / Turbo)?",
      badge: "ÇİFT FANLI SOĞUTMA",
      icon: "🌀",
    },
    display: {
      title: '15.6" FHD 144Hz IPS Mat Ekran',
      question: "Ekrana tıkladın — parlaklık, yenileme hızı (144Hz / 60Hz) veya gece ışığını mı ayarlayalım?",
      badge: "144Hz IPS PANEL",
      icon: "🖥️",
    },
    keyboard: {
      title: "Türkçe Q Tek Bölge RGB Klavye",
      question: "Klavyeye tıkladın — RGB aydınlatma rengini, parlaklığı veya Win tuş kilidini mi değiştirelim?",
      badge: "RGB KLAVYE",
      icon: "⌨️",
    },
    touchpad: {
      title: "Hassas Cam Touchpad",
      question: "Touchpad'e tıkladın — dokunarak tıkla, iki parmak sağ tık ve kaydırma ayarlarını mı düzenleyelim?",
      badge: "TOUCHPAD",
      icon: "👆",
    },
    webcam: {
      title: "HD Webcam & Çift Mikrofon",
      question: "Üst kameraya tıkladın — canlı kamera önizlemesi veya mikrofon kontrolü mü yapalım?",
      badge: "KAMERA",
      icon: "📷",
    },
    speakers: {
      title: "3.5mm Kulaklık / Mikrofon & Sound Blaster Ses",
      question: "Ses bölümüne tıkladın — ses seviyesi, susturma veya çıkış aygıtını mı değiştirelim?",
      badge: "SES SİSTEMİ",
      icon: "🔊",
    },
    power: {
      title: "Güç Tuşu, Arka DC-IN Şarj & Batarya",
      question: "Güç / batarya bölümüne tıkladın — güç planını, uyku veya kapatma işlemini mi seçelim?",
      badge: "GÜÇ & BATARYA",
      icon: "🔋",
    },
    ports: {
      title: "Arka & Yan Portlar (HDMI, Mini-DP, USB-C, RJ-45 LAN, USB 3.2, SD)",
      question: "Portlara tıkladın — Wi-Fi, Bluetooth, HDMI ekran çıkışı veya bağlı USB aygıtlarını mı yönetelim?",
      badge: "PORTLAR & AĞ",
      icon: "📡",
    },
    chassis: {
      title: "Monster Abra A5 V20.4",
      question: "Monster kasasına tıkladın — genel performans profili (Ofis / Oyun / Turbo) ve sistem bilgilerine mi bakalım?",
      badge: "ABRA A5 V20.4",
      icon: "⚡",
    },
  };

  const ASSET_PREFIX = (typeof location !== "undefined" && location.origin && location.origin.startsWith("http")) ? "/" : "";

  // Natural 360° turntable order matching the 5 real official Monster Abra A5 V20.4 photos
  const VIEWS = [
    {
      id: "front",
      camKey: "front",
      label: "Ön Görünüm",
      src: `${ASSET_PREFIX}abra_view_front.png`,
      hotspots: [
        { part: "webcam",   x: 50,   y: 5,  short: "Kamera" },
        { part: "display",  x: 50,   y: 26, short: "144Hz Ekran" },
        { part: "fans",     x: 73,   y: 49, short: "Fan Modu" },
        { part: "power",    x: 78,   y: 49, short: "Güç" },
        { part: "keyboard", x: 49,   y: 65, short: "RGB Klavye" },
        { part: "touchpad", x: 43.5, y: 86, short: "Touchpad" },
      ],
    },
    {
      id: "right",
      camKey: "right",
      label: "Sağ 3/4 Açı",
      src: `${ASSET_PREFIX}abra_view_right.png`,
      hotspots: [
        { part: "webcam",   x: 65,   y: 7,  short: "Kamera" },
        { part: "display",  x: 65,   y: 31, short: "144Hz Ekran" },
        { part: "power",    x: 81,   y: 63, short: "Güç & Mod" },
        { part: "keyboard", x: 53,   y: 68, short: "RGB Klavye" },
        { part: "touchpad", x: 31.5, y: 78, short: "Touchpad" },
        { part: "ports",    x: 77.5, y: 80, short: "USB 3.2 & SD" },
        { part: "fans",     x: 88.5, y: 70, short: "Sağ Egzoz" },
      ],
    },
    {
      id: "bottom",
      camKey: "fans",
      label: "Alt Fanlar & Arka Portlar",
      src: `${ASSET_PREFIX}abra_view_bottom.png`,
      hotspots: [
        { part: "chassis",  x: 31,   y: 26, short: "Monster Kapak" },
        { part: "ports",    x: 36,   y: 68, short: "HDMI · USB-C · LAN" },
        { part: "power",    x: 45,   y: 69, short: "DC-IN Güç" },
        { part: "fans",     x: 52,   y: 79, short: "Alt Fan Izgaraları" },
        { part: "fans",     x: 76,   y: 79, short: "Yan Egzoz" },
        { part: "speakers", x: 89,   y: 89, short: "Ses Jakı" },
      ],
    },
    {
      id: "lid",
      camKey: "lid",
      label: "Monster Kapağı",
      src: `${ASSET_PREFIX}abra_view_lid.png`,
      hotspots: [
        { part: "chassis",  x: 61,   y: 24, short: "Monster Logo" },
        { part: "keyboard", x: 24,   y: 54, short: "RGB Klavye" },
        { part: "touchpad", x: 58,   y: 61, short: "Touchpad" },
        { part: "fans",     x: 14,   y: 57, short: "Sol Egzoz" },
        { part: "speakers", x: 27,   y: 74, short: "Ses & USB" },
      ],
    },
    {
      id: "left",
      camKey: "left",
      label: "Sol 3/4 Açı",
      src: `${ASSET_PREFIX}abra_view_left.png`,
      hotspots: [
        { part: "webcam",   x: 34.5, y: 7,  short: "Kamera" },
        { part: "display",  x: 34.5, y: 31, short: "144Hz Ekran" },
        { part: "keyboard", x: 47,   y: 67, short: "RGB Klavye" },
        { part: "touchpad", x: 61.5, y: 81, short: "Touchpad" },
        { part: "fans",     x: 13,   y: 72, short: "Sol Egzoz" },
        { part: "speakers", x: 30,   y: 84, short: "Ses & Mik Jakı" },
      ],
    },
  ];

  // Preload all 5 real cutouts for 0ms instant turntable switching
  VIEWS.forEach((v) => {
    const im = new Image();
    im.src = v.src;
  });

  class AbraA5V204Viewer {
    constructor(containerEl, tooltipEl, onSelectPart) {
      this.container = containerEl;
      this.tooltip = tooltipEl;
      this.onSelectPart = onSelectPart;

      this.viewIdx = 0;
      this.activePart = "fans";
      this.zoom = 1.0;
      this.targetZoom = 1.0;
      this.panY = 0;
      this.targetPanY = 0;

      this.tiltX = 0;
      this.tiltY = 0;
      this.targetTiltX = 0;
      this.targetTiltY = 0;

      this.autoSpin = false;
      this.spinTimer = null;
      this.fanMode = "gaming";
      this.glowColor = "#00e664";
      this.screenState = { cpu: 18, ram: 32, battery: 100, brightness: 92, hz: 144, fanMode: "Oyun" };

      this._buildDOM();
      this._renderView(0, false);
      this._bindEvents();
      this._animate();
    }

    _buildDOM() {
      this.container.innerHTML = "";
      this.stage = document.createElement("div");
      this.stage.className = "abra-photo-stage";

      this.glowEl = document.createElement("div");
      this.glowEl.className = "abra-studio-glow";
      this.stage.appendChild(this.glowEl);

      this.shadowEl = document.createElement("div");
      this.shadowEl.className = "abra-ground-shadow";
      this.stage.appendChild(this.shadowEl);

      this.tiltLayer = document.createElement("div");
      this.tiltLayer.className = "abra-tilt-layer";
      this.stage.appendChild(this.tiltLayer);

      this.photoWrap = document.createElement("div");
      this.photoWrap.className = "abra-photo-wrap";
      this.tiltLayer.appendChild(this.photoWrap);

      this.imgEl = document.createElement("img");
      this.imgEl.className = "abra-photo-img";
      this.imgEl.alt = "Monster Abra A5 V20.4";
      this.imgEl.draggable = false;
      this.photoWrap.appendChild(this.imgEl);

      this.hotspotLayer = document.createElement("div");
      this.hotspotLayer.className = "abra-hotspot-layer";
      this.photoWrap.appendChild(this.hotspotLayer);

      this.btnPrev = document.createElement("button");
      this.btnPrev.type = "button";
      this.btnPrev.className = "abra-nav-arrow left";
      this.btnPrev.title = "Önceki Açı (Sola Döndür)";
      this.btnPrev.innerHTML = "&#8249;";
      this.btnPrev.addEventListener("click", (e) => {
        e.stopPropagation();
        this._stopSpin();
        this.stepView(-1);
      });
      this.stage.appendChild(this.btnPrev);

      this.btnNext = document.createElement("button");
      this.btnNext.type = "button";
      this.btnNext.className = "abra-nav-arrow right";
      this.btnNext.title = "Sonraki Açı (Sağa Döndür)";
      this.btnNext.innerHTML = "&#8250;";
      this.btnNext.addEventListener("click", (e) => {
        e.stopPropagation();
        this._stopSpin();
        this.stepView(1);
      });
      this.stage.appendChild(this.btnNext);

      this.anglePill = document.createElement("div");
      this.anglePill.className = "abra-angle-pill";
      this.stage.appendChild(this.anglePill);

      this.container.appendChild(this.stage);
    }

    _renderView(idx, animate) {
      const n = VIEWS.length;
      this.viewIdx = ((idx % n) + n) % n;
      const view = VIEWS[this.viewIdx];

      if (animate) {
        this.photoWrap.classList.add("switching");
        setTimeout(() => {
          this.imgEl.src = view.src;
          this._renderHotspots(view);
          this.photoWrap.classList.remove("switching");
        }, 90);
      } else {
        this.imgEl.src = view.src;
        this._renderHotspots(view);
      }

      this.anglePill.textContent = `${view.label} · ${this.viewIdx + 1}/${n}`;

      try {
        this.container.dispatchEvent(new CustomEvent("abra-view-change", {
          detail: { viewId: view.id, camKey: view.camKey, label: view.label },
        }));
      } catch {}
    }

    _renderHotspots(view) {
      this.hotspotLayer.innerHTML = "";
      view.hotspots.forEach((hs) => {
        const meta = PART_META[hs.part] || PART_META.chassis;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "abra-hotspot" + (hs.part === this.activePart ? " active" : "");
        btn.dataset.part = hs.part;
        btn.style.left = `${hs.x}%`;
        btn.style.top = `${hs.y}%`;
        btn.title = `${meta.icon} ${meta.title}`;

        const flipDown = hs.y < 16 ? " below" : "";
        btn.innerHTML = `
          <span class="abra-hs-pulse"></span>
          <span class="abra-hs-dot"></span>
          <span class="abra-hs-tag${flipDown}">${meta.icon} ${hs.short}</span>
        `;

        btn.addEventListener("pointerdown", (e) => e.stopPropagation());
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          this._selectPart(hs.part);
        });
        btn.addEventListener("pointerenter", () => {
          if (this.tooltip) this.tooltip.classList.add("hidden");
        });

        this.hotspotLayer.appendChild(btn);
      });
    }

    _selectPart(partKey) {
      this.activePart = partKey;
      this.hotspotLayer.querySelectorAll(".abra-hotspot").forEach((el) => {
        el.classList.toggle("active", el.dataset.part === partKey);
      });
      if (this.onSelectPart) {
        this.onSelectPart(partKey, PART_META[partKey] || PART_META.chassis);
      }
    }

    _findNearestPart(clientX, clientY) {
      const rect = this.photoWrap.getBoundingClientRect();
      if (!rect.width || !rect.height) return null;
      const px = ((clientX - rect.left) / rect.width) * 100;
      const py = ((clientY - rect.top) / rect.height) * 100;
      if (px < -4 || px > 104 || py < -4 || py > 104) return null;

      const view = VIEWS[this.viewIdx];
      let best = null;
      let bestDist = Infinity;
      for (const hs of view.hotspots) {
        const d = Math.hypot(px - hs.x, py - hs.y);
        if (d < bestDist) {
          bestDist = d;
          best = hs.part;
        }
      }
      return bestDist <= 28 ? best : "chassis";
    }

    stepView(delta) {
      this.targetPanY = 0;
      if (this.targetZoom > 1.15) this.targetZoom = 1.0;
      this._renderView(this.viewIdx + delta, true);
    }

    _stopSpin() {
      this.autoSpin = false;
      if (this.spinTimer) {
        clearInterval(this.spinTimer);
        this.spinTimer = null;
      }
    }

    _bindEvents() {
      let dragging = false;
      let startX = 0;
      let lastStepX = 0;
      let totalMove = 0;

      this.stage.addEventListener("pointerdown", (e) => {
        if (e.target.closest(".abra-hotspot") || e.target.closest(".abra-nav-arrow")) return;
        dragging = true;
        this._stopSpin();
        startX = e.clientX;
        lastStepX = e.clientX;
        totalMove = 0;
        this.stage.classList.add("dragging");
        try { this.stage.setPointerCapture(e.pointerId); } catch {}
      });

      this.stage.addEventListener("pointermove", (e) => {
        const rect = this.stage.getBoundingClientRect();
        const nx = ((e.clientX - rect.left) / Math.max(1, rect.width)) * 2 - 1;
        const ny = ((e.clientY - rect.top) / Math.max(1, rect.height)) * 2 - 1;

        if (dragging) {
          const dx = e.clientX - lastStepX;
          totalMove += Math.abs(e.clientX - startX);
          startX = e.clientX;

          this.targetTiltY = Math.max(-14, Math.min(14, dx * 0.22));
          this.targetTiltX = Math.max(-8, Math.min(8, -ny * 5));

          if (Math.abs(dx) >= 78) {
            const dir = dx < 0 ? 1 : -1;
            lastStepX = e.clientX;
            this.stepView(dir);
          }
          if (this.tooltip) this.tooltip.classList.add("hidden");
        } else {
          this.targetTiltY = nx * 6.5;
          this.targetTiltX = -ny * 4.5;

          if (this.tooltip && !e.target.closest(".abra-hotspot") && !e.target.closest(".abra-nav-arrow")) {
            const part = this._findNearestPart(e.clientX, e.clientY);
            if (part && PART_META[part]) {
              const m = PART_META[part];
              const lx = e.clientX - rect.left;
              const ly = e.clientY - rect.top;
              this.tooltip.innerHTML = `<strong>${m.icon} ${m.title}</strong><span>Tıkla ve kontrol et</span>`;
              this.tooltip.style.left = `${Math.min(this.container.clientWidth - 235, Math.max(12, lx + 16))}px`;
              this.tooltip.style.top = `${Math.max(12, ly - 16)}px`;
              this.tooltip.classList.remove("hidden");
            } else {
              this.tooltip.classList.add("hidden");
            }
          }
        }
      });

      const finishDrag = (e) => {
        if (!dragging) return;
        dragging = false;
        this.stage.classList.remove("dragging");
        try { this.stage.releasePointerCapture(e.pointerId); } catch {}
        this.targetTiltY = 0;
        this.targetTiltX = 0;

        if (totalMove < 10) {
          const hit = this._findNearestPart(e.clientX, e.clientY);
          if (hit) this._selectPart(hit);
        }
      };

      this.stage.addEventListener("pointerup", finishDrag);
      this.stage.addEventListener("pointercancel", finishDrag);

      this.stage.addEventListener("pointerleave", () => {
        if (!dragging) {
          this.targetTiltX = 0;
          this.targetTiltY = 0;
        }
        if (this.tooltip) this.tooltip.classList.add("hidden");
      });

      this.stage.addEventListener("dblclick", (e) => {
        if (e.target.closest(".abra-hotspot") || e.target.closest(".abra-nav-arrow")) return;
        this.targetZoom = 1.0;
        this.targetPanY = 0;
      });

      this.stage.addEventListener("wheel", (e) => {
        e.preventDefault();
        const next = this.targetZoom - e.deltaY * 0.0012;
        this.targetZoom = Math.max(0.84, Math.min(1.62, next));
        if (this.targetZoom <= 1.02) this.targetPanY = 0;
      }, { passive: false });
    }

    resize() {}

    setCameraPreset(preset) {
      this._stopSpin();
      this.targetPanY = 0;
      this.targetZoom = 1.0;

      if (preset === "spin") {
        this.autoSpin = true;
        this.stepView(1);
        this.spinTimer = setInterval(() => {
          if (this.autoSpin) this.stepView(1);
        }, 2100);
        return;
      }

      if (preset === "kb") {
        this.targetZoom = 1.24;
        this.targetPanY = -12;
        this._renderView(0, true);
        return;
      }

      if (preset === "fans" || preset === "rear" || preset === "bottom") {
        this.targetZoom = 1.04;
        this._renderView(2, true);
        return;
      }

      const map = { front: 0, right: 1, bottom: 2, lid: 3, left: 4 };
      const idx = map[preset];
      if (typeof idx === "number") {
        this._renderView(idx, true);
      }
    }

    setFanModeVisual(mode) {
      const m = String(mode || "gaming").toLowerCase();
      this.fanMode = m;
      let col = "#00e664";
      if (m === "office") col = "#38bdf8";
      else if (m === "turbo") col = "#ff4d6d";
      this.glowColor = col;
      this.stage.style.setProperty("--abra-glow", col);
      this.stage.dataset.fanMode = m;
    }

    setKeyboardRgbVisual(hex) {
      if (!hex) return;
      this.glowColor = hex;
      this.stage.style.setProperty("--abra-glow", hex);
    }

    updateLiveState(st) {
      Object.assign(this.screenState, st || {});
      const br = typeof this.screenState.brightness === "number" ? this.screenState.brightness : 92;
      const factor = br < 55 ? Math.max(0.72, 0.72 + (br / 55) * 0.28) : 1.0;
      if (this.imgEl) {
        this.imgEl.style.filter = `drop-shadow(0 26px 36px rgba(0, 0, 0, 0.82)) brightness(${factor.toFixed(2)})`;
      }
    }

    _animate() {
      requestAnimationFrame(() => this._animate());
      this.tiltX += (this.targetTiltX - this.tiltX) * 0.12;
      this.tiltY += (this.targetTiltY - this.tiltY) * 0.12;
      this.zoom += (this.targetZoom - this.zoom) * 0.13;
      this.panY += (this.targetPanY - this.panY) * 0.13;

      if (this.tiltLayer) {
        this.tiltLayer.style.transform =
          `perspective(1100px) translateY(${this.panY.toFixed(2)}%) scale(${this.zoom.toFixed(4)}) rotateX(${this.tiltX.toFixed(2)}deg) rotateY(${this.tiltY.toFixed(2)}deg)`;
      }
    }
  }

  window.AbraA5V204Viewer = AbraA5V204Viewer;
  window.ABRA_PART_META = PART_META;
})();

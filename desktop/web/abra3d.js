/**
 * Meleven Driver v1.0 — Interactive 360° 3D Monster Abra A5 V20.4 Engine (Three.js r128)
 * Authentic 1:1 physical proportions (360mm x 244mm x 23mm):
 * - Matte-black Tongfang Abra V20.4 chassis, sculpted lid with glowing Monster Eye emblem
 * - 15.6" 144Hz thin-bezel IPS live-HUD screen + top HD webcam & dual mics
 * - Full-size Turkish Q chiclet RGB keyboard + numpad + precision touchpad + Mode LED + power button
 * - Authentic Rear I/O (DC-IN, RJ-45 LAN, Mini-DP 1.4, HDMI 2.1, USB-C 3.2) + Left/Right USB/Audio/SD ports
 * - Flip 360° underneath to see Dual Spinning 3D Turbine Cooling Fans + 4 Copper Heatpipes + CPU/GPU coldplates!
 * - Full raycast hover highlight + click-to-control every single hardware zone!
 */
(function () {
  "use strict";

  const PART_META = {
    fans: {
      title: "Çift Turbo Fan & 4 Bakır Isı Borusu",
      question: "Alt soğutma fanlarına tıkladın — fan modlarını mı değiştirelim?",
      badge: "SOĞUTMA SİSTEMİ",
      icon: "🌀",
    },
    display: {
      title: "15.6\" FHD 144Hz IPS Mat Ekran",
      question: "Ekrana tıkladın — parlaklık, yenileme hızı (144Hz) veya gece ışığını mı ayarlayalım?",
      badge: "GÖRÜNTÜ PANELİ",
      icon: "🖥️",
    },
    keyboard: {
      title: "Tek Bölge RGB Aydınlatmalı Klavye",
      question: "Klavyeye tıkladın — RGB ışık rengini, parlaklığı veya modunu mu değiştirelim?",
      badge: "RGB KLAVYE",
      icon: "⌨️",
    },
    touchpad: {
      title: "Hassas Çoklu Dokunmatik Touchpad",
      question: "Touchpad'e tıkladın — dokunma, sağ tık ve kaydırma ayarlarını mı düzenleyelim?",
      badge: "TOUCHPAD",
      icon: "👆",
    },
    webcam: {
      title: "HD Webcam & Çift Mikrofon",
      question: "Üst kameraya tıkladın — canlı kamera önizlemesi veya mikrofon kontrolü mü yapalım?",
      badge: "KAMERA & MİKROFON",
      icon: "📷",
    },
    speakers: {
      title: "Sound Blaster Studio Ses & 3.5mm Jak",
      question: "Ses bölümüne tıkladın — ses seviyesi, susturma veya çıkış aygıtını mı değiştirelim?",
      badge: "SES SİSTEMİ",
      icon: "🔊",
    },
    power: {
      title: "Güç Planı, Pil & Arka DC-IN Şarj",
      question: "Güç / pil bölümüne tıkladın — güç planını, uyku veya kapatma işlemini mi seçelim?",
      badge: "GÜÇ & BATARYA",
      icon: "🔋",
    },
    ports: {
      title: "Arka & Yan Portlar (HDMI, Mini-DP, LAN, USB-C, Wi-Fi 6)",
      question: "Bağlantı portlarına tıkladın — Wi-Fi, Bluetooth, ekran çıkışı veya bağlı USB aygıtları mı yönetelim?",
      badge: "AĞ & BAĞLANTI",
      icon: "📡",
    },
    chassis: {
      title: "Monster Abra A5 V20.4 — Sistem Çekirdeği",
      question: "Monster kapağına/gövdesine tıkladın — performans profili, RTX 4050 GPU ve sistem özetine mi bakalım?",
      badge: "i5-12450H · RTX 4050",
      icon: "⚡",
    },
  };

  function makeLidLogoTexture() {
    const c = document.createElement("canvas");
    c.width = 512; c.height = 512;
    const g = c.getContext("2d");
    g.clearRect(0, 0, 512, 512);
    // Glowing Monster-style angular shield + cyber eye emblem
    g.save();
    g.translate(256, 256);
    g.shadowColor = "#00e664";
    g.shadowBlur = 28;
    // Outer angular crest
    g.strokeStyle = "#00e664";
    g.lineWidth = 10;
    g.beginPath();
    g.moveTo(0, -140);
    g.lineTo(118, -72);
    g.lineTo(94, 72);
    g.lineTo(0, 148);
    g.lineTo(-94, 72);
    g.lineTo(-118, -72);
    g.closePath();
    g.stroke();
    g.fillStyle = "rgba(0, 230, 100, 0.12)";
    g.fill();
    // Glowing inner eye
    g.beginPath();
    g.moveTo(-76, -6);
    g.quadraticCurveTo(0, -64, 76, -6);
    g.quadraticCurveTo(0, 54, -76, -6);
    g.closePath();
    g.fillStyle = "#00e664";
    g.fill();
    // Slit pupil
    g.fillStyle = "#04120a";
    g.beginPath();
    g.ellipse(0, -5, 13, 34, 0, 0, Math.PI * 2);
    g.fill();
    g.restore();
    // "MONSTER" wordmark below
    g.fillStyle = "#00e664";
    g.font = "900 34px 'Segoe UI', sans-serif";
    g.textAlign = "center";
    g.fillText("MONSTER", 256, 456);
    const tex = new THREE.CanvasTexture(c);
    tex.anisotropy = 4;
    return tex;
  }

  function makeKeyboardTexture(rgbHex) {
    const c = document.createElement("canvas");
    c.width = 1024; c.height = 384;
    const g = c.getContext("2d");
    g.fillStyle = "#090c0b";
    g.fillRect(0, 0, c.width, c.height);

    // Subtle RGB under-glow plate
    g.fillStyle = rgbHex || "#00e664";
    g.globalAlpha = 0.24;
    g.fillRect(10, 10, c.width - 20, c.height - 20);
    g.globalAlpha = 1.0;

    const rows = [
      ["ESC","F1","F2","F3","F4","F5","F6","F7","F8","F9","F10","F11","F12","DEL","","NUM","/","*","-"],
      ["\"","1","2","3","4","5","6","7","8","9","0","*","-","BS","","7","8","9","+"],
      ["TAB","Q","W","E","R","T","Y","U","I","O","P","Ğ","Ü",",","","4","5","6","+"],
      ["CAPS","A","S","D","F","G","H","J","K","L","Ş","İ","ENT","","","1","2","3","EN"],
      ["SHFT","Z","X","C","V","B","N","M","Ö","Ç",".","SHFT","↑","","","0","0",".","EN"],
      ["CTRL","FN","WIN","ALT","SPACE","SPACE","SPACE","SPACE","ALT","CTRL","←","↓","→","","","0",".",""]
    ];

    const padX = 16, padY = 16;
    const cellW = (c.width - padX * 2) / 19;
    const cellH = (c.height - padY * 2) / 6;

    for (let r = 0; r < rows.length; r++) {
      for (let col = 0; col < rows[r].length; col++) {
        const lbl = rows[r][col];
        if (!lbl) continue;
        const x = padX + col * cellW + 3;
        const y = padY + r * cellH + 3;
        const w = cellW - 6;
        const h = cellH - 6;
        const isWasd = (lbl === "W" || lbl === "A" || lbl === "S" || lbl === "D");

        // RGB backlight halo around each keycap
        g.strokeStyle = isWasd ? "#ffffff" : (rgbHex || "#00e664");
        g.lineWidth = isWasd ? 2.4 : 1.5;
        g.fillStyle = "#141918";
        g.beginPath();
        g.roundRect ? g.roundRect(x, y, w, h, 5) : g.rect(x, y, w, h);
        g.fill();
        g.stroke();

        // Key legend
        g.fillStyle = isWasd ? "#ffffff" : (rgbHex || "#00e664");
        g.font = lbl.length > 2 ? "700 11px 'Segoe UI', sans-serif" : "800 14px 'Segoe UI', sans-serif";
        g.textAlign = "center";
        g.textBaseline = "middle";
        g.fillText(lbl === "SPACE" ? "" : lbl, x + w / 2, y + h / 2);
      }
    }
    const tex = new THREE.CanvasTexture(c);
    tex.anisotropy = 4;
    return tex;
  }

  function makeScreenCanvas() {
    const c = document.createElement("canvas");
    c.width = 768; c.height = 432;
    return c;
  }

  function drawScreenHud(canvas, st) {
    const g = canvas.getContext("2d");
    const w = canvas.width, h = canvas.height;
    const bright = Math.max(0.18, Math.min(1.0, (st.brightness ?? 85) / 100));

    // Obsidian Aurora wallpaper on the 3D laptop screen
    const bg = g.createLinearGradient(0, 0, w, h);
    bg.addColorStop(0, "#04110b");
    bg.addColorStop(0.5, "#071a12");
    bg.addColorStop(1, "#030a08");
    g.fillStyle = bg;
    g.fillRect(0, 0, w, h);

    // Emerald ambient glow
    const rad = g.createRadialGradient(w * 0.5, h * 0.35, 10, w * 0.5, h * 0.35, 320);
    rad.addColorStop(0, "rgba(0, 230, 100, 0.28)");
    rad.addColorStop(1, "rgba(0, 230, 100, 0)");
    g.fillStyle = rad;
    g.fillRect(0, 0, w, h);

    // Subtle grid
    g.strokeStyle = "rgba(0, 230, 100, 0.08)";
    g.lineWidth = 1;
    for (let x = 0; x < w; x += 48) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); }
    for (let y = 0; y < h; y += 48) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }

    // Header bar
    g.fillStyle = "#00e664";
    g.font = "900 28px 'Segoe UI', sans-serif";
    g.textAlign = "left";
    g.fillText("MELEVEN DRIVER v1.0", 36, 56);
    g.fillStyle = "#8aa899";
    g.font = "700 16px 'Segoe UI', sans-serif";
    g.fillText("MONSTER ABRA A5 V20.4 · i5-12450H · RTX 4050", 36, 84);

    // Refresh rate & Fan mode pill
    g.fillStyle = "rgba(0, 230, 100, 0.16)";
    g.strokeStyle = "rgba(0, 230, 100, 0.55)";
    g.lineWidth = 2;
    g.fillRect(w - 220, 32, 184, 40);
    g.strokeRect(w - 220, 32, 184, 40);
    g.fillStyle = "#34ffa0";
    g.font = "800 17px 'Segoe UI', sans-serif";
    g.textAlign = "center";
    g.fillText(`${st.hz || 144}Hz · ${(st.fanMode || "OYUN").toUpperCase()}`, w - 128, 58);

    // 4 Live Telemetry Tiles
    const tiles = [
      { k: "İŞLEMCİ (CPU)", v: `${st.cpu ?? 0}%`, c: "#00e664" },
      { k: "BELLEK (RAM)", v: `${st.ram ?? 0}%`, c: "#06d6a0" },
      { k: "BATARYA", v: `${st.battery ?? 100}%`, c: "#34ffa0" },
      { k: "PARLAKLIK", v: `%${st.brightness ?? 85}`, c: "#38bdf8" },
    ];
    tiles.forEach((t, idx) => {
      const tx = 36 + idx * 176;
      const ty = 136;
      g.fillStyle = "rgba(10, 22, 16, 0.85)";
      g.strokeStyle = "rgba(0, 230, 100, 0.28)";
      g.lineWidth = 1.5;
      g.fillRect(tx, ty, 162, 114);
      g.strokeRect(tx, ty, 162, 114);
      g.fillStyle = "#8aa899";
      g.font = "700 13px 'Segoe UI', sans-serif";
      g.textAlign = "left";
      g.fillText(t.k, tx + 14, ty + 30);
      g.fillStyle = t.c;
      g.font = "900 34px 'Segoe UI', sans-serif";
      g.fillText(t.v, tx + 14, ty + 84);
    });

    // Bottom hint
    g.fillStyle = "rgba(0, 230, 100, 0.12)";
    g.fillRect(36, 290, w - 72, 96);
    g.strokeStyle = "rgba(0, 230, 100, 0.35)";
    g.strokeRect(36, 290, w - 72, 96);
    g.fillStyle = "#f4faf7";
    g.font = "800 20px 'Segoe UI', sans-serif";
    g.textAlign = "center";
    g.fillText("360° ÇEVİR VE HERHANGİ BİR PARÇAYA TIKLA", w / 2, 332);
    g.fillStyle = "#8aa899";
    g.font = "600 15px 'Segoe UI', sans-serif";
    g.fillText("Alt Fanlar · Ekran · RGB Klavye · Touchpad · Kamera · Portlar · Pil", w / 2, 362);

    // Apply brightness dim overlay
    if (bright < 0.99) {
      g.fillStyle = `rgba(0, 0, 0, ${(1 - bright) * 0.72})`;
      g.fillRect(0, 0, w, h);
    }
  }

  class AbraA5V204Viewer {
    constructor(containerEl, tooltipEl, onSelectPart) {
      this.container = containerEl;
      this.tooltip = tooltipEl;
      this.onSelectPart = onSelectPart;

      this.rotY = -0.42;
      this.rotX = 0.34;
      this.targetRotY = -0.42;
      this.targetRotX = 0.34;
      this.zoom = 5.6;
      this.targetZoom = 5.6;
      this.autoSpin = false;

      this.fanSpeed = 0.22; // office=0.10, gaming=0.25, turbo=0.58
      this.rgbColor = "#00e664";
      this.screenState = { cpu: 18, ram: 32, battery: 100, brightness: 85, hz: 144, fanMode: "Oyun" };

      this.interactives = [];
      this.hoveredPart = null;
      this.selectedPart = null;
      this.fans = [];
      this.fanRings = [];

      this._initThree();
      this._buildLaptop();
      this._bindEvents();
      this._animate();
    }

    _initThree() {
      const w = Math.max(300, this.container.clientWidth || 720);
      const h = Math.max(300, this.container.clientHeight || 520);

      this.scene = new THREE.Scene();
      this.camera = new THREE.PerspectiveCamera(36, w / h, 0.1, 100);
      this.camera.position.set(0, 0.4, this.zoom);

      this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
      this.renderer.setSize(w, h);
      this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      this.renderer.outputEncoding = THREE.sRGBEncoding;
      this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
      this.renderer.toneMappingExposure = 1.18;
      this.container.innerHTML = "";
      this.container.appendChild(this.renderer.domElement);

      // Studio 3-point + emerald rim lighting
      this.scene.add(new THREE.AmbientLight(0xd9f5e6, 0.62));
      const key = new THREE.DirectionalLight(0xffffff, 1.18);
      key.position.set(5, 7, 6);
      this.scene.add(key);

      const fill = new THREE.DirectionalLight(0x88f7c4, 0.55);
      fill.position.set(-6, 3, 4);
      this.scene.add(fill);

      const rim = new THREE.DirectionalLight(0x00e664, 0.72);
      rim.position.set(0, -5, -6);
      this.scene.add(rim);

      const underLight = new THREE.PointLight(0x00e664, 0.65, 10);
      underLight.position.set(0, -2.8, 0.5);
      this.scene.add(underLight);

      this.pivot = new THREE.Group();
      this.scene.add(this.pivot);

      // Subtle holographic turntable ring beneath laptop
      const ringGeo = new THREE.RingGeometry(2.35, 2.42, 72);
      const ringMat = new THREE.MeshBasicMaterial({ color: 0x00e664, transparent: true, opacity: 0.22, side: THREE.DoubleSide });
      this.holoRing = new THREE.Mesh(ringGeo, ringMat);
      this.holoRing.rotation.x = -Math.PI / 2;
      this.holoRing.position.y = -0.92;
      this.scene.add(this.holoRing);

      this.raycaster = new THREE.Raycaster();
      this.pointer = new THREE.Vector2(-99, -99);
    }

    _tag(mesh, partKey) {
      mesh.userData.partKey = partKey;
      this.interactives.push(mesh);
      return mesh;
    }

    _buildLaptop() {
      // Exact Monster Abra A5 V20.4 dimensions in units (1 unit = 10cm -> 3.60 x 2.44 x 0.23)
      const W = 3.60, D = 2.44, H = 0.16;

      const matBody = new THREE.MeshStandardMaterial({ color: 0x161b1a, roughness: 0.44, metalness: 0.42 });
      const matDark = new THREE.MeshStandardMaterial({ color: 0x0c100f, roughness: 0.55, metalness: 0.35 });
      const matCopper = new THREE.MeshStandardMaterial({ color: 0xd9753b, roughness: 0.24, metalness: 0.88 });
      const matSilver = new THREE.MeshStandardMaterial({ color: 0x8ea098, roughness: 0.28, metalness: 0.85 });
      const matBlueUsb = new THREE.MeshStandardMaterial({ color: 0x1d8cf8, roughness: 0.35, metalness: 0.4 });
      const matRubber = new THREE.MeshStandardMaterial({ color: 0x090b0a, roughness: 0.9, metalness: 0.05 });

      // ===== 1) MAIN LOWER CHASSIS =====
      const base = this._tag(new THREE.Mesh(new THREE.BoxGeometry(W, H, D), matBody), "chassis");
      this.pivot.add(base);

      // Front chamfered green accent strip + status LEDs
      const frontStrip = new THREE.Mesh(
        new THREE.BoxGeometry(W * 0.92, 0.025, 0.02),
        new THREE.MeshStandardMaterial({ color: 0x00e664, emissive: 0x00e664, emissiveIntensity: 0.65 })
      );
      frontStrip.position.set(0, -0.02, D / 2 + 0.005);
      this.pivot.add(frontStrip);

      // ===== 2) KEYBOARD DECK (SINGLE-ZONE RGB CHICLET + NUMPAD) =====
      this.kbMat = new THREE.MeshStandardMaterial({
        map: makeKeyboardTexture(this.rgbColor),
        emissive: new THREE.Color(this.rgbColor),
        emissiveIntensity: 0.34,
        roughness: 0.45,
        metalness: 0.2,
      });
      const kbRecess = new THREE.Mesh(new THREE.BoxGeometry(3.26, 0.015, 1.18), matDark);
      kbRecess.position.set(0, H / 2 + 0.005, -0.14);
      this.pivot.add(kbRecess);

      const kbMesh = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(3.20, 1.12), this.kbMat), "keyboard");
      kbMesh.rotation.x = -Math.PI / 2;
      kbMesh.position.set(0, H / 2 + 0.015, -0.14);
      this.pivot.add(kbMesh);

      // Precision Touchpad (slightly left of center like real Abra A5 V20.4!)
      const tpBorder = new THREE.Mesh(
        new THREE.BoxGeometry(1.12, 0.01, 0.72),
        new THREE.MeshStandardMaterial({ color: 0x00e664, emissive: 0x00e664, emissiveIntensity: 0.25, roughness: 0.4 })
      );
      tpBorder.position.set(-0.28, H / 2 + 0.004, 0.79);
      this.pivot.add(tpBorder);

      const tpMesh = this._tag(
        new THREE.Mesh(new THREE.BoxGeometry(1.08, 0.014, 0.68), new THREE.MeshStandardMaterial({ color: 0x1e2624, roughness: 0.22, metalness: 0.5 })),
        "touchpad"
      );
      tpMesh.position.set(-0.28, H / 2 + 0.006, 0.79);
      this.pivot.add(tpMesh);

      // Top Speaker Bar (Sound Blaster Studio)
      const spkBar = this._tag(
        new THREE.Mesh(new THREE.BoxGeometry(2.45, 0.016, 0.16), new THREE.MeshStandardMaterial({ color: 0x111716, roughness: 0.7, metalness: 0.3 })),
        "speakers"
      );
      spkBar.position.set(-0.22, H / 2 + 0.008, -0.96);
      this.pivot.add(spkBar);

      // Top-right Power Button & Fan Mode LED Button!
      this.modeLedMat = new THREE.MeshStandardMaterial({ color: 0x00e664, emissive: 0x00e664, emissiveIntensity: 1.4 });
      const modeBtn = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.02, 0.08), this.modeLedMat), "fans");
      modeBtn.position.set(1.22, H / 2 + 0.01, -0.96);
      this.pivot.add(modeBtn);

      const pwrBtn = this._tag(
        new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.065, 0.022, 24), new THREE.MeshStandardMaterial({ color: 0x1b2421, emissive: 0x00e664, emissiveIntensity: 0.9 })),
        "power"
      );
      pwrBtn.position.set(1.50, H / 2 + 0.01, -0.96);
      this.pivot.add(pwrBtn);

      // ===== 3) BOTTOM PANEL — DUAL SPINNING 3D FANS + 4 COPPER HEATPIPES! =====
      const botPlate = new THREE.Mesh(new THREE.BoxGeometry(W - 0.14, 0.02, D - 0.14), matDark);
      botPlate.position.set(0, -H / 2 - 0.005, 0);
      this.pivot.add(botPlate);

      // 4 Rubber Feet
      [[-1.55, -0.98], [1.55, -0.98], [-1.55, 0.98], [1.55, 0.98]].forEach(([fx, fz]) => {
        const foot = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.04, 0.12), matRubber);
        foot.position.set(fx, -H / 2 - 0.025, fz);
        this.pivot.add(foot);
      });

      // Invisible unified click hitbox over the dual-fan cooling area on the bottom
      const fanClickZone = this._tag(
        new THREE.Mesh(new THREE.BoxGeometry(2.95, 0.08, 1.25), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001 })),
        "fans"
      );
      fanClickZone.position.set(0, -H / 2 - 0.03, -0.35);
      this.pivot.add(fanClickZone);

      // 2 Real Spinning 3D Turbine Fans (Left = CPU Fan, Right = GPU Fan)
      [-0.92, 0.92].forEach((fx) => {
        // Fan housing recess
        const housing = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.48, 0.035, 32), new THREE.MeshStandardMaterial({ color: 0x050807, roughness: 0.8 }));
        housing.position.set(fx, -H / 2 - 0.014, -0.36);
        this.pivot.add(housing);

        // Glowing RPM Ring
        const fRingMat = new THREE.MeshStandardMaterial({ color: 0x00e664, emissive: 0x00e664, emissiveIntensity: 0.9 });
        const fRing = new THREE.Mesh(new THREE.TorusGeometry(0.47, 0.018, 12, 36), fRingMat);
        fRing.rotation.x = Math.PI / 2;
        fRing.position.set(fx, -H / 2 - 0.028, -0.36);
        this.pivot.add(fRing);
        this.fanRings.push(fRingMat);

        // Spinning Turbine Hub + 12 Angled Blades
        const turbine = new THREE.Group();
        turbine.position.set(fx, -H / 2 - 0.022, -0.36);
        const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.03, 20), matSilver);
        turbine.add(hub);
        for (let b = 0; b < 12; b++) {
          const ang = (b / 12) * Math.PI * 2;
          const blade = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.012, 0.055), matBody);
          blade.position.set(Math.cos(ang) * 0.27, 0, Math.sin(ang) * 0.27);
          blade.rotation.y = -ang + 0.35;
          blade.rotation.z = 0.25;
          turbine.add(blade);
        }
        this.pivot.add(turbine);
        this.fans.push(turbine);
      });

      // 4 Gleaming Copper Heatpipes connecting CPU & GPU coldplates!
      [-0.52, -0.42, -0.30, -0.20].forEach((pz, i) => {
        const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.026, 1.85, 14), matCopper);
        pipe.rotation.z = Math.PI / 2;
        pipe.position.set(0, -H / 2 - 0.024, pz);
        this.pivot.add(pipe);
      });
      // CPU & GPU Copper Coldplates
      [-0.25, 0.28].forEach((cx) => {
        const cp = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.025, 0.36), matCopper);
        cp.position.set(cx, -H / 2 - 0.022, -0.36);
        this.pivot.add(cp);
      });

      // Bottom Battery Pack Bay (Front underside)
      const batBay = this._tag(
        new THREE.Mesh(new THREE.BoxGeometry(2.75, 0.025, 0.72), new THREE.MeshStandardMaterial({ color: 0x101815, roughness: 0.6, metalness: 0.25 })),
        "power"
      );
      batBay.position.set(0, -H / 2 - 0.018, 0.65);
      this.pivot.add(batBay);

      // ===== 4) AUTHENTIC REAR I/O SPINE (DC-IN, RJ-45 LAN, MINI-DP, HDMI, USB-C + DUAL COPPER EXHAUSTS) =====
      // Dual Rear Copper Heatsink Grilles
      [-1.25, 1.25].forEach((rx) => {
        const vent = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.86, 0.11, 0.04), matCopper), "fans");
        vent.position.set(rx, 0, -D / 2 - 0.008);
        this.pivot.add(vent);
        for (let k = -4; k <= 4; k++) {
          const fin = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.115, 0.05), matDark);
          fin.position.set(rx + k * 0.09, 0, -D / 2 - 0.012);
          this.pivot.add(fin);
        }
      });

      // Center Rear Ports: USB-C, HDMI 2.1, Mini-DP 1.4, RJ-45 LAN, DC-IN
      const rearPortSpecs = [
        { x: -0.58, w: 0.11, h: 0.045, mat: matSilver, part: "ports" }, // USB-C 3.2
        { x: -0.32, w: 0.18, h: 0.055, mat: matSilver, part: "ports" }, // HDMI 2.1
        { x: -0.04, w: 0.12, h: 0.055, mat: matSilver, part: "ports" }, // Mini-DP 1.4
        { x:  0.26, w: 0.20, h: 0.095, mat: matSilver, part: "ports" }, // RJ-45 LAN
        { x:  0.58, w: 0.11, h: 0.090, mat: matCopper, part: "power" }, // DC-IN Power
      ];
      rearPortSpecs.forEach((p) => {
        const m = this._tag(new THREE.Mesh(new THREE.BoxGeometry(p.w, p.h, 0.04), p.mat), p.part);
        m.position.set(p.x, -0.005, -D / 2 - 0.01);
        this.pivot.add(m);
      });

      // Left Side Ports: Side Exhaust, USB 3.2, USB 2.0, 3.5mm Audio + Mic Jacks
      const leftVent = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.09, 0.62), matCopper), "fans");
      leftVent.position.set(-W / 2 - 0.008, 0, -0.62);
      this.pivot.add(leftVent);

      const usbL1 = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.055, 0.16), matBlueUsb), "ports");
      usbL1.position.set(-W / 2 - 0.008, 0, 0.12);
      this.pivot.add(usbL1);

      const audioJack = this._tag(new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.04, 16), matSilver), "speakers");
      audioJack.rotation.z = Math.PI / 2;
      audioJack.position.set(-W / 2 - 0.008, 0, 0.48);
      this.pivot.add(audioJack);

      // Right Side Ports: Side Exhaust, USB 3.2, SD Card Reader
      const rightVent = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.09, 0.62), matCopper), "fans");
      rightVent.position.set(W / 2 + 0.008, 0, -0.62);
      this.pivot.add(rightVent);

      const usbR1 = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.055, 0.16), matBlueUsb), "ports");
      usbR1.position.set(W / 2 + 0.008, 0, 0.14);
      this.pivot.add(usbR1);

      const sdSlot = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.03, 0.24), matSilver), "ports");
      sdSlot.position.set(W / 2 + 0.008, 0, 0.52);
      this.pivot.add(sdSlot);

      // ===== 5) HINGED 15.6" 144Hz DISPLAY LID + WEBCAM + MONSTER EYE BACK COVER =====
      this.lidPivot = new THREE.Group();
      this.lidPivot.position.set(0, H / 2, -D / 2 + 0.06);
      this.lidPivot.rotation.x = -0.34; // Open ~110° natural viewing angle!
      this.pivot.add(this.lidPivot);

      // Twin Hinge Barrels
      [-1.08, 1.08].forEach((hx) => {
        const hg = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.42, 16), matDark);
        hg.rotation.z = Math.PI / 2;
        hg.position.set(hx, 0.02, 0);
        this.lidPivot.add(hg);
      });

      const lidH = 2.26, lidT = 0.075;
      const lidShell = this._tag(new THREE.Mesh(new THREE.BoxGeometry(W, lidH, lidT), matBody), "chassis");
      lidShell.position.set(0, lidH / 2 + 0.02, 0);
      this.lidPivot.add(lidShell);

      // Front 15.6" Thin-Bezel Live HUD Screen
      this.screenCanvas = makeScreenCanvas();
      drawScreenHud(this.screenCanvas, this.screenState);
      this.screenTex = new THREE.CanvasTexture(this.screenCanvas);
      this.screenTex.anisotropy = 4;
      const screenMat = new THREE.MeshBasicMaterial({ map: this.screenTex });
      const screenMesh = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(W - 0.22, lidH - 0.30), screenMat), "display");
      screenMesh.position.set(0, lidH / 2 + 0.06, lidT / 2 + 0.005);
      this.lidPivot.add(screenMesh);

      // Top Bezel HD Webcam + Green Indicator Ring
      const camLens = this._tag(
        new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.042, 0.02, 18), new THREE.MeshStandardMaterial({ color: 0x050907, emissive: 0x00e664, emissiveIntensity: 0.7 })),
        "webcam"
      );
      camLens.rotation.x = Math.PI / 2;
      camLens.position.set(0, lidH - 0.035, lidT / 2 + 0.005);
      this.lidPivot.add(camLens);

      // Back of Lid: Glowing Monster Eye Emblem + Twin Angular Accent Lines
      const logoMat = new THREE.MeshBasicMaterial({ map: makeLidLogoTexture(), transparent: true });
      const logoPlane = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(1.15, 1.15), logoMat), "chassis");
      logoPlane.rotation.y = Math.PI;
      logoPlane.position.set(0, lidH / 2 + 0.08, -lidT / 2 - 0.005);
      this.lidPivot.add(logoPlane);

      [-1.12, 1.12].forEach((lx) => {
        const line = new THREE.Mesh(
          new THREE.BoxGeometry(0.035, 1.55, 0.015),
          new THREE.MeshStandardMaterial({ color: 0x00e664, emissive: 0x00e664, emissiveIntensity: 0.55 })
        );
        line.position.set(lx, lidH / 2 + 0.04, -lidT / 2 - 0.008);
        line.rotation.z = lx < 0 ? -0.18 : 0.18;
        this.lidPivot.add(line);
      });

      // Center laptop vertically in frame
      this.pivot.position.y = -0.58;
    }

    _bindEvents() {
      const dom = this.renderer.domElement;
      let dragging = false, startX = 0, startY = 0, moved = 0;

      dom.addEventListener("pointerdown", (e) => {
        dragging = true;
        this.autoSpin = false;
        startX = e.clientX;
        startY = e.clientY;
        moved = 0;
        dom.setPointerCapture(e.pointerId);
      });

      dom.addEventListener("pointermove", (e) => {
        const rect = dom.getBoundingClientRect();
        this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

        if (dragging) {
          const dx = e.clientX - startX;
          const dy = e.clientY - startY;
          moved += Math.hypot(dx, dy);
          startX = e.clientX;
          startY = e.clientY;
          this.targetRotY += dx * 0.0095;
          // Full 360° vertical rotation so user can flip straight underneath to the fans!
          this.targetRotX += dy * 0.0095;
          if (this.tooltip) this.tooltip.classList.add("hidden");
        } else {
          this._updateHover(e.clientX - rect.left, e.clientY - rect.top);
        }
      });

      dom.addEventListener("pointerup", (e) => {
        if (!dragging) return;
        dragging = false;
        try { dom.releasePointerCapture(e.pointerId); } catch {}
        if (moved < 7) {
          const rect = dom.getBoundingClientRect();
          this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
          this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
          const hit = this._pickPart();
          if (hit && this.onSelectPart) {
            this.selectedPart = hit;
            this.onSelectPart(hit, PART_META[hit] || PART_META.chassis);
          }
        }
      });

      dom.addEventListener("pointerleave", () => {
        if (this.tooltip) this.tooltip.classList.add("hidden");
      });

      dom.addEventListener("wheel", (e) => {
        e.preventDefault();
        this.targetZoom = Math.max(3.1, Math.min(8.4, this.targetZoom + e.deltaY * 0.004));
      }, { passive: false });

      window.addEventListener("resize", () => this.resize());
    }

    resize() {
      if (!this.container || !this.renderer) return;
      const w = Math.max(260, this.container.clientWidth || 720);
      const h = Math.max(260, this.container.clientHeight || 520);
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(w, h);
    }

    _pickPart() {
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const hits = this.raycaster.intersectObjects(this.interactives, false);
      if (hits.length > 0) {
        return hits[0].object.userData.partKey || null;
      }
      return null;
    }

    _updateHover(lx, ly) {
      const part = this._pickPart();
      this.hoveredPart = part;
      this.renderer.domElement.style.cursor = part ? "pointer" : "grab";
      if (this.tooltip) {
        if (part && PART_META[part]) {
          const m = PART_META[part];
          this.tooltip.innerHTML = `<strong>${m.icon} ${m.title}</strong><span>Tıkla ve kontrol et</span>`;
          this.tooltip.style.left = `${Math.min(this.container.clientWidth - 220, Math.max(12, lx + 16))}px`;
          this.tooltip.style.top = `${Math.max(12, ly - 14)}px`;
          this.tooltip.classList.remove("hidden");
        } else {
          this.tooltip.classList.add("hidden");
        }
      }
    }

    setCameraPreset(preset) {
      this.autoSpin = false;
      if (preset === "front")   { this.targetRotY = -0.38; this.targetRotX = 0.32; this.targetZoom = 5.4; }
      if (preset === "fans")    { this.targetRotY = 0.0;   this.targetRotX = -1.48; this.targetZoom = 4.6; }
      if (preset === "kb")      { this.targetRotY = 0.0;   this.targetRotX = 0.92; this.targetZoom = 4.2; }
      if (preset === "rear")    { this.targetRotY = Math.PI; this.targetRotX = 0.18; this.targetZoom = 4.8; }
      if (preset === "lid")     { this.targetRotY = Math.PI - 0.35; this.targetRotX = 0.25; this.targetZoom = 5.2; }
      if (preset === "spin")    { this.autoSpin = true; this.targetRotX = 0.28; this.targetZoom = 5.6; }
    }

    setFanModeVisual(mode) {
      const m = String(mode || "gaming").toLowerCase();
      let col = 0x00e664;
      if (m === "office") { this.fanSpeed = 0.09; col = 0x38bdf8; }
      else if (m === "turbo") { this.fanSpeed = 0.62; col = 0xff4d6d; }
      else { this.fanSpeed = 0.26; col = 0x00e664; }
      if (this.modeLedMat) {
        this.modeLedMat.color.setHex(col);
        this.modeLedMat.emissive.setHex(col);
      }
      this.fanRings.forEach((rm) => {
        rm.color.setHex(col);
        rm.emissive.setHex(col);
      });
      this.screenState.fanMode = m === "office" ? "Ofis" : (m === "turbo" ? "Turbo" : "Oyun");
      this._refreshScreen();
    }

    setKeyboardRgbVisual(hex) {
      if (!hex) return;
      this.rgbColor = hex;
      if (this.kbMat) {
        this.kbMat.map = makeKeyboardTexture(hex);
        this.kbMat.emissive.set(hex);
        this.kbMat.needsUpdate = true;
      }
    }

    updateLiveState(st) {
      Object.assign(this.screenState, st || {});
      this._refreshScreen();
    }

    _refreshScreen() {
      if (!this.screenCanvas || !this.screenTex) return;
      drawScreenHud(this.screenCanvas, this.screenState);
      this.screenTex.needsUpdate = true;
    }

    _animate() {
      requestAnimationFrame(() => this._animate());
      if (this.autoSpin) this.targetRotY += 0.008;

      this.rotY += (this.targetRotY - this.rotY) * 0.11;
      this.rotX += (this.targetRotX - this.rotX) * 0.11;
      this.zoom += (this.targetZoom - this.zoom) * 0.12;

      this.pivot.rotation.y = this.rotY;
      this.pivot.rotation.x = this.rotX;
      this.camera.position.z = this.zoom;

      // Spin the 2 real 3D cooling fans under the Abra A5 V20.4!
      this.fans.forEach((f, idx) => {
        f.rotation.y += idx === 0 ? this.fanSpeed : -this.fanSpeed;
      });
      if (this.holoRing) {
        this.holoRing.rotation.z += 0.003;
      }
      this.renderer.render(this.scene, this.camera);
    }
  }

  window.AbraA5V204Viewer = AbraA5V204Viewer;
  window.ABRA_PART_META = PART_META;
})();

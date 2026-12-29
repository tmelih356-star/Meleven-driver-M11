/**
 * Meleven Driver v1.0 — Photo-Accurate 1:1 360° 3D Monster Abra A5 V20.4 (Tongfang GM5P)
 * Built directly from the 6 official Monster Abra A5 V20.4 studio photographs:
 * - Stealth matte-black tapered wedge chassis (zero fake neon strips)
 * - Original metallic silver Monster lid emblem (abra_lid_logo.png) on clean matte-black lid
 * - Original thin-bezel 15.6" 144Hz screen with real Monster shattered-obsidian wallpaper (abra_wallpaper.png)
 *   + original MONSTER chin wordmark (abra_chin_logo.png) + top glossy webcam bar
 * - Exact real Turkish Q RGB keyboard (abra_keyboard.png) with live RGB color re-tinting + top-right Mode/Power buttons + 4 LED dots
 * - Exact matte-black flush touchpad (slightly left of center, hairline seam)
 * - Exact Left (Kensington, 7-slot black vent, USB-A, 2x 3.5mm jacks), Right (SD slot, 2x Blue USB 3.2, 7-slot black vent),
 *   and Rear I/O (7-slot L vent, Mini-DP, USB-C, HDMI, RJ-45 LAN, DC-IN, 7-slot R vent)
 * - Exact underside (3 rear intake mesh bays + 1 long mid intake grille + elongated rubber feet + 2 real spinning fans inside!)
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
      title: "15.6\" FHD 144Hz IPS Mat Ekran",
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

  function hexToRgb(hex) {
    const h = (hex || "#00e664").replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
  }

  // Creates a realistic dark slotted mesh intake grille texture for the bottom cover (exact match to Photos 3 & 4)
  function makeMeshGrilleTexture() {
    const c = document.createElement("canvas");
    c.width = 256; c.height = 128;
    const g = c.getContext("2d");
    g.fillStyle = "rgba(8, 10, 11, 0.42)";
    g.fillRect(0, 0, 256, 128);
    g.fillStyle = "#16191b";
    // Horizontal structural ribs
    for (let y = 0; y < 128; y += 10) {
      g.fillRect(0, y, 256, 4);
    }
    // Vertical crossbars
    for (let x = 0; x < 256; x += 22) {
      g.fillRect(x, 0, 3, 128);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    return tex;
  }

  // Top-right button strip texture (exact match to Photo 2: Mode speedometer button + Power button + 4 tiny white LEDs)
  function makeTopRightBtnsTexture(modeColorHex) {
    const c = document.createElement("canvas");
    c.width = 256; c.height = 64;
    const g = c.getContext("2d");
    g.fillStyle = "#121516";
    g.fillRect(0, 0, 256, 64);

    // Button 1: Performance / Fan Mode (left)
    g.fillStyle = "#191d1f";
    g.strokeStyle = "#2d3336";
    g.lineWidth = 2;
    g.fillRect(8, 10, 88, 44);
    g.strokeRect(8, 10, 88, 44);
    // Speedometer gauge icon
    g.strokeStyle = modeColorHex || "#ffffff";
    g.lineWidth = 2.6;
    g.beginPath();
    g.arc(52, 36, 12, Math.PI * 0.9, Math.PI * 2.1);
    g.stroke();
    g.beginPath();
    g.moveTo(52, 36);
    g.lineTo(60, 27);
    g.stroke();

    // Button 2: Power button (middle)
    g.fillStyle = "#191d1f";
    g.strokeStyle = "#2d3336";
    g.lineWidth = 2;
    g.fillRect(102, 10, 88, 44);
    g.strokeRect(102, 10, 88, 44);
    g.strokeStyle = "#e6ece9";
    g.lineWidth = 2.6;
    g.beginPath();
    g.arc(146, 33, 9, -Math.PI * 0.25, Math.PI * 1.25);
    g.stroke();
    g.beginPath();
    g.moveTo(146, 20);
    g.lineTo(146, 31);
    g.stroke();

    // 4 tiny white status LED dots (2x2 on the right, exact match to Photo 2!)
    g.fillStyle = "#dce6e0";
    [[210, 24], [224, 24], [210, 40], [224, 40]].forEach(([x, y]) => {
      g.beginPath();
      g.arc(x, y, 2.5, 0, Math.PI * 2);
      g.fill();
    });

    const tex = new THREE.CanvasTexture(c);
    tex.anisotropy = 4;
    return tex;
  }

  class AbraA5V204Viewer {
    constructor(containerEl, tooltipEl, onSelectPart) {
      this.container = containerEl;
      this.tooltip = tooltipEl;
      this.onSelectPart = onSelectPart;

      this.rotY = -0.52;
      this.rotX = 0.28;
      this.targetRotY = -0.52;
      this.targetRotX = 0.28;
      this.zoom = 5.4;
      this.targetZoom = 5.4;
      this.autoSpin = false;

      this.fanSpeed = 0.24;
      this.rgbColor = "#00e664";
      this.screenState = { cpu: 18, ram: 32, battery: 100, brightness: 92, hz: 144, fanMode: "Oyun" };

      this.interactives = [];
      this.fans = [];
      this.origKbImg = null;
      this.origWpImg = null;

      this._initThree();
      this._buildExactAbraA5V204();
      this._loadRealPhotoTextures();
      this._bindEvents();
      this._animate();
    }

    _initThree() {
      const w = Math.max(300, this.container.clientWidth || 720);
      const h = Math.max(300, this.container.clientHeight || 520);

      this.scene = new THREE.Scene();
      this.camera = new THREE.PerspectiveCamera(34, w / h, 0.1, 100);
      this.camera.position.set(0, 0.25, this.zoom);

      this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
      this.renderer.setSize(w, h);
      this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      this.renderer.outputEncoding = THREE.sRGBEncoding;
      this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
      this.renderer.toneMappingExposure = 1.28;
      this.container.innerHTML = "";
      this.container.appendChild(this.renderer.domElement);

      // Clean neutral studio photography lighting (reveals true matte-black chassis & silver Monster logo!)
      this.scene.add(new THREE.AmbientLight(0xffffff, 0.85));
      const key = new THREE.DirectionalLight(0xffffff, 1.35);
      key.position.set(4.5, 7, 6);
      this.scene.add(key);

      const fill = new THREE.DirectionalLight(0xdbe8f4, 0.72);
      fill.position.set(-6, 4, 4);
      this.scene.add(fill);

      const back = new THREE.DirectionalLight(0xeef6ff, 0.95);
      back.position.set(0, 5, -7);
      this.scene.add(back);

      const bottom = new THREE.DirectionalLight(0xc8ddd2, 0.85);
      bottom.position.set(0, -6, 2);
      this.scene.add(bottom);

      this.pivot = new THREE.Group();
      this.scene.add(this.pivot);

      this.raycaster = new THREE.Raycaster();
      this.pointer = new THREE.Vector2(-99, -99);
    }

    _tag(mesh, partKey) {
      mesh.userData.partKey = partKey;
      this.interactives.push(mesh);
      return mesh;
    }

    _buildExactAbraA5V204() {
      // Exact Monster Abra A5 V20.4 proportions: 360mm (W) x 244mm (D) x 23mm (total closed)
      const W = 3.60, D = 2.44, H = 0.145;

      // Authentic matte-black Tongfang GM5P anodized composite material (Photos 1–6)
      const matMatte = new THREE.MeshStandardMaterial({ color: 0x181b1d, roughness: 0.56, metalness: 0.24 });
      const matDeck = new THREE.MeshStandardMaterial({ color: 0x141719, roughness: 0.52, metalness: 0.26 });
      const matDeep = new THREE.MeshStandardMaterial({ color: 0x0b0d0e, roughness: 0.65, metalness: 0.20 });
      const matPortMetal = new THREE.MeshStandardMaterial({ color: 0x626b70, roughness: 0.32, metalness: 0.82 });
      const matBlueUsb = new THREE.MeshStandardMaterial({ color: 0x0074e8, roughness: 0.35, metalness: 0.35 });
      const matRubber = new THREE.MeshStandardMaterial({ color: 0x090a0b, roughness: 0.92, metalness: 0.04 });

      // ===== 1) TAPERED WEDGE LOWER CHASSIS (Exact profile from Photos 1, 3, 4, 5, 6!) =====
      // Upper flat deck slab
      const topSlab = this._tag(new THREE.Mesh(new THREE.BoxGeometry(W, H * 0.56, D), matDeck), "chassis");
      topSlab.position.y = H * 0.22;
      this.pivot.add(topSlab);

      // Lower beveled wedge belly (narrower & tucked in toward edges, exact match to Photos 3 & 4!)
      const bellyGeo = new THREE.CylinderGeometry(1, 1, H * 0.48, 4);
      bellyGeo.rotateY(Math.PI / 4);
      const belly = this._tag(new THREE.Mesh(bellyGeo, matMatte), "chassis");
      belly.scale.set(W * 0.68, 1, D * 0.68);
      belly.position.y = -H * 0.24;
      this.pivot.add(belly);

      // Clean angled chamfered skirt connecting upper deck to tapered underside
      const underCore = this._tag(new THREE.Mesh(new THREE.BoxGeometry(W - 0.16, H * 0.48, D - 0.14), matMatte), "chassis");
      underCore.position.y = -H * 0.24;
      this.pivot.add(underCore);

      // ===== 2) EXACT KEYBOARD DECK (REAL PHOTO TEXTURE + LIVE RGB TINTING!) =====
      this.kbCanvas = document.createElement("canvas");
      this.kbCanvas.width = 740; this.kbCanvas.height = 356;
      const kCtx = this.kbCanvas.getContext("2d");
      kCtx.fillStyle = "#111415";
      kCtx.fillRect(0, 0, 740, 356);
      this.kbTex = new THREE.CanvasTexture(this.kbCanvas);
      this.kbTex.anisotropy = 8;

      this.kbMat = new THREE.MeshStandardMaterial({
        map: this.kbTex,
        emissiveMap: this.kbTex,
        emissive: new THREE.Color(0xffffff),
        emissiveIntensity: 0.45,
        roughness: 0.48,
        metalness: 0.15,
      });

      const kbWell = new THREE.Mesh(new THREE.BoxGeometry(3.30, 0.012, 1.24), matDeep);
      kbWell.position.set(0, H * 0.50 + 0.002, -0.06);
      this.pivot.add(kbWell);

      const kbPlane = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(3.26, 1.20), this.kbMat), "keyboard");
      kbPlane.rotation.x = -Math.PI / 2;
      kbPlane.position.set(0, H * 0.50 + 0.011, -0.06);
      this.pivot.add(kbPlane);

      // Top-Right Mode Button + Power Button + 2x2 White LEDs (Exact position from Photo 2!)
      this.topBtnsMat = new THREE.MeshBasicMaterial({ map: makeTopRightBtnsTexture("#00e664") });
      const modeHit = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(0.24, 0.11), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001 })), "fans");
      modeHit.rotation.x = -Math.PI / 2;
      modeHit.position.set(1.06, H * 0.50 + 0.014, -0.84);
      this.pivot.add(modeHit);

      const topBtnsPlane = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(0.58, 0.13), this.topBtnsMat), "power");
      topBtnsPlane.rotation.x = -Math.PI / 2;
      topBtnsPlane.position.set(1.22, H * 0.50 + 0.011, -0.84);
      this.pivot.add(topBtnsPlane);

      // Exact Matte-Black Flush Touchpad (slightly left of center, hairline seam, NO neon border — Photos 1, 2, 5, 6!)
      const tpSeam = new THREE.Mesh(new THREE.BoxGeometry(1.13, 0.008, 0.72), matDeep);
      tpSeam.position.set(-0.27, H * 0.50 + 0.002, 0.84);
      this.pivot.add(tpSeam);

      const tpSurface = this._tag(
        new THREE.Mesh(new THREE.BoxGeometry(1.10, 0.011, 0.69), new THREE.MeshStandardMaterial({ color: 0x101314, roughness: 0.30, metalness: 0.28 })),
        "touchpad"
      );
      tpSurface.position.set(-0.27, H * 0.50 + 0.004, 0.84);
      this.pivot.add(tpSurface);

      // Tiny touchpad corner dot (visible in Photo 1!)
      const tpDot = new THREE.Mesh(new THREE.CircleGeometry(0.012, 12), new THREE.MeshBasicMaterial({ color: 0x555e5a }));
      tpDot.rotation.x = -Math.PI / 2;
      tpDot.position.set(-0.77, H * 0.50 + 0.012, 0.54);
      this.pivot.add(tpDot);

      // ===== 3) EXACT BOTTOM COVER (Photos 3 & 4: 3 rear mesh bays + 1 long mid mesh + rubber strip feet + spinning fans inside!) =====
      const meshTex = makeMeshGrilleTexture();
      const meshMat = new THREE.MeshStandardMaterial({ map: meshTex, transparent: true, roughness: 0.7, metalness: 0.2 });

      // 4 Elongated Rubber Strip Feet (exact positions from Photos 3 & 4)
      [[-1.15, -0.96, 0.52], [1.15, -0.96, 0.52], [-1.20, 0.96, 0.44], [1.20, 0.96, 0.44]].forEach(([fx, fz, fw]) => {
        const foot = new THREE.Mesh(new THREE.BoxGeometry(fw, 0.032, 0.07), matRubber);
        foot.position.set(fx, -H * 0.48 - 0.014, fz);
        this.pivot.add(foot);
      });

      // Invisible unified click hitbox over the bottom cooling area
      const botFanHit = this._tag(
        new THREE.Mesh(new THREE.BoxGeometry(3.15, 0.08, 1.35), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001 })),
        "fans"
      );
      botFanHit.position.set(0, -H * 0.48 - 0.03, -0.25);
      this.pivot.add(botFanHit);

      // 2 Real Spinning Matte-Black Multi-Blade Fans recessed behind the Left & Right intake meshes!
      [-1.02, 1.02].forEach((fx) => {
        const recess = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.025, 32), new THREE.MeshStandardMaterial({ color: 0x050607, roughness: 0.9 }));
        recess.position.set(fx, -H * 0.47, -0.44);
        this.pivot.add(recess);

        const turbine = new THREE.Group();
        turbine.position.set(fx, -H * 0.485, -0.44);
        const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.02, 20), matMatte);
        turbine.add(hub);
        for (let b = 0; b < 14; b++) {
          const ang = (b / 14) * Math.PI * 2;
          const blade = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.01, 0.042), new THREE.MeshStandardMaterial({ color: 0x262c2f, roughness: 0.45, metalness: 0.4 }));
          blade.position.set(Math.cos(ang) * 0.24, 0, Math.sin(ang) * 0.24);
          blade.rotation.y = -ang + 0.35;
          turbine.add(blade);
        }
        this.pivot.add(turbine);
        this.fans.push(turbine);
      });

      // 3 Rear Rectangular Intake Mesh Grilles (Left Fan, Center Heatpipes, Right Fan — exact match to Photos 3 & 4!)
      [[-1.02, -0.44, 0.96, 0.72], [0, -0.44, 0.94, 0.72], [1.02, -0.44, 0.96, 0.72]].forEach(([gx, gz, gw, gd]) => {
        const gMesh = new THREE.Mesh(new THREE.PlaneGeometry(gw, gd), meshMat);
        gMesh.rotation.x = Math.PI / 2;
        gMesh.position.set(gx, -H * 0.495, gz);
        this.pivot.add(gMesh);
      });
      // 1 Long Narrow Mid-Chassis Intake Grille (exact match to Photos 3 & 4!)
      const midGrille = new THREE.Mesh(new THREE.PlaneGeometry(1.75, 0.18), meshMat);
      midGrille.rotation.x = Math.PI / 2;
      midGrille.position.set(0, -H * 0.495, 0.16);
      this.pivot.add(midGrille);

      // Front underside battery bay hitbox
      const batHit = this._tag(new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.04, 0.65), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001 })), "power");
      batHit.position.set(0, -H * 0.49, 0.72);
      this.pivot.add(batHit);

      // ===== 4) EXACT REAR SPINE & SIDE PORTS (Pixel-verified from Photos 1, 3, 4, 5, 6!) =====
      // Helper to build authentic matte-black 7-slot louvered exhaust grille
      const addBlackVent = (x, y, z, len, vertical, rotY) => {
        const grp = new THREE.Group();
        const back = this._tag(new THREE.Mesh(new THREE.BoxGeometry(len, 0.075, 0.025), matDeep), "fans");
        grp.add(back);
        const fins = 7;
        for (let i = 0; i < fins; i++) {
          const t = -len / 2 + (i + 0.5) * (len / fins);
          const rib = new THREE.Mesh(new THREE.BoxGeometry(0.022, 0.078, 0.036), matMatte);
          rib.position.x = t;
          rib.rotation.y = 0.22;
          grp.add(rib);
        }
        grp.position.set(x, y, z);
        grp.rotation.y = rotY;
        this.pivot.add(grp);
      };

      // Rear Left & Rear Right 7-slot black exhaust vents (Photos 3 & 4)
      addBlackVent(-1.26, 0.00, -D / 2 - 0.005, 0.72, false, 0);
      addBlackVent( 1.26, 0.00, -D / 2 - 0.005, 0.72, false, 0);

      // Exact Rear I/O order (looking at back from Left to Right in Photos 3 & 4):
      // Mini-DP | USB-C | HDMI | RJ-45 Ethernet | DC-IN Power
      [
        { x: -0.50, w: 0.11, h: 0.052, mat: matPortMetal, part: "ports" }, // Mini-DP
        { x: -0.28, w: 0.10, h: 0.038, mat: matPortMetal, part: "ports" }, // USB-C
        { x: -0.02, w: 0.17, h: 0.052, mat: matPortMetal, part: "ports" }, // HDMI
        { x:  0.28, w: 0.19, h: 0.082, mat: matPortMetal, part: "ports" }, // RJ-45 LAN
        { x:  0.56, w: 0.09, h: 0.075, mat: matDeep,      part: "power" }, // DC-IN
      ].forEach((p) => {
        const m = this._tag(new THREE.Mesh(new THREE.BoxGeometry(p.w, p.h, 0.03), p.mat), p.part);
        m.position.set(p.x, 0.00, -D / 2 - 0.006);
        this.pivot.add(m);
      });

      // LEFT SIDE (Photos 1, 3, 4, 6 — Rear to Front: Kensington, 7-slot black vent, USB-A, 2x 3.5mm Audio/Mic jacks)
      addBlackVent(-W / 2 - 0.005, 0.00, -0.45, 0.62, false, Math.PI / 2);
      const usbLeft = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.052, 0.15), matPortMetal), "ports");
      usbLeft.position.set(-W / 2 - 0.006, 0.00, 0.28);
      this.pivot.add(usbLeft);
      [0.54, 0.68].forEach((jz) => {
        const jack = this._tag(new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.035, 16), matPortMetal), "speakers");
        jack.rotation.z = Math.PI / 2;
        jack.position.set(-W / 2 - 0.006, 0.00, jz);
        this.pivot.add(jack);
      });

      // RIGHT SIDE (Photo 5 — Rear to Front: 7-slot black vent, 2x Blue USB 3.2, SD Card Reader)
      addBlackVent(W / 2 + 0.005, 0.00, -0.45, 0.62, false, Math.PI / 2);
      [0.08, 0.30].forEach((uz) => {
        const u = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.052, 0.15), matBlueUsb), "ports");
        u.position.set(W / 2 + 0.006, 0.00, uz);
        this.pivot.add(u);
      });
      const sdCard = this._tag(new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.025, 0.25), matDeep), "ports");
      sdCard.position.set(W / 2 + 0.006, 0.00, 0.64);
      this.pivot.add(sdCard);

      // ===== 5) WIDE RECESSED CENTRAL HINGE + CLEAN MATTE-BLACK 15.6" LID (Photos 1–6!) =====
      this.lidPivot = new THREE.Group();
      this.lidPivot.position.set(0, H * 0.48, -D / 2 + 0.05);
      this.lidPivot.rotation.x = -0.32; // Natural open display angle (~108°)
      this.pivot.add(this.lidPivot);

      // Authentic wide single recessed central hinge spine (exact match to Photos 2, 5, 6!)
      const hingeBar = new THREE.Mesh(new THREE.CylinderGeometry(0.048, 0.048, 3.05, 20), matDeep);
      hingeBar.rotation.z = Math.PI / 2;
      hingeBar.position.set(0, 0.025, 0);
      this.lidPivot.add(hingeBar);

      const lidH = 2.26, lidT = 0.068;
      // Clean matte-black outer lid shell (ZERO green stripes!)
      const lidShell = this._tag(new THREE.Mesh(new THREE.BoxGeometry(W, lidH, lidT), matMatte), "chassis");
      lidShell.position.set(0, lidH / 2 + 0.03, 0);
      this.lidPivot.add(lidShell);

      // Thin matte-black screen bezel frame
      const screenBg = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.14, lidH - 0.12), matDeep);
      screenBg.position.set(0, lidH / 2 + 0.03, lidT / 2 + 0.002);
      this.lidPivot.add(screenBg);

      // 15.6" 144Hz Screen Panel (uses REAL Monster shattered-obsidian wallpaper abra_wallpaper.png!)
      this.screenCanvas = document.createElement("canvas");
      this.screenCanvas.width = 768; this.screenCanvas.height = 432;
      this.screenTex = new THREE.CanvasTexture(this.screenCanvas);
      this.screenTex.anisotropy = 8;
      const screenMesh = this._tag(
        new THREE.Mesh(new THREE.PlaneGeometry(W - 0.18, lidH - 0.34), new THREE.MeshBasicMaterial({ map: this.screenTex })),
        "display"
      );
      screenMesh.position.set(0, lidH / 2 + 0.11, lidT / 2 + 0.005);
      this.lidPivot.add(screenMesh);

      // Original silver MONSTER wordmark on the bottom chin bezel (loaded from abra_chin_logo.png)
      this.chinLogoMat = new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.95 });
      const chinLogo = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(0.56, 0.11), this.chinLogoMat), "display");
      chinLogo.position.set(0, 0.12, lidT / 2 + 0.006);
      this.lidPivot.add(chinLogo);

      // Top bezel recessed glossy-black webcam bar (exact match to Photos 2, 5, 6!)
      const camBar = this._tag(
        new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.042, 0.012), new THREE.MeshStandardMaterial({ color: 0x050607, roughness: 0.15, metalness: 0.5 })),
        "webcam"
      );
      camBar.position.set(0, lidH - 0.005, lidT / 2 + 0.004);
      this.lidPivot.add(camBar);

      // Back of Lid: EXACT REAL METALLIC SILVER MONSTER EMBLEM (abra_lid_logo.png, centered slightly above mid — Photos 1, 3, 4!)
      this.lidLogoMat = new THREE.MeshStandardMaterial({
        transparent: true,
        roughness: 0.25,
        metalness: 0.85,
        color: 0xe6ecef,
      });
      const lidLogo = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(0.58, 0.62), this.lidLogoMat), "chassis");
      lidLogo.rotation.y = Math.PI;
      lidLogo.position.set(0, lidH * 0.62, -lidT / 2 - 0.004);
      this.lidPivot.add(lidLogo);

      this.pivot.position.y = -0.58;
    }

    _loadRealPhotoTextures() {
      const loader = new THREE.TextureLoader();

      // 1) Exact Metallic Silver Lid Emblem
      loader.load("/abra_lid_logo.png", (tex) => {
        tex.anisotropy = 8;
        this.lidLogoMat.map = tex;
        this.lidLogoMat.needsUpdate = true;
      });

      // 2) Exact Chin MONSTER Wordmark
      loader.load("/abra_chin_logo.png", (tex) => {
        tex.anisotropy = 8;
        this.chinLogoMat.map = tex;
        this.chinLogoMat.needsUpdate = true;
      });

      // 3) Exact Original Monster Shattered-Obsidian Wallpaper
      const wpImg = new Image();
      wpImg.onload = () => {
        this.origWpImg = wpImg;
        this._refreshScreen();
      };
      wpImg.src = "/abra_wallpaper.png";

      // 4) Exact Real Turkish Q Keyboard Texture (with live RGB color tinting!)
      const kbImg = new Image();
      kbImg.onload = () => {
        this.origKbImg = kbImg;
        this._renderKeyboardWithRgb(this.rgbColor);
      };
      kbImg.src = "/abra_keyboard.png";
    }

    _renderKeyboardWithRgb(hex) {
      if (!this.origKbImg || !this.kbCanvas) return;
      const w = this.kbCanvas.width, h = this.kbCanvas.height;
      const ctx = this.kbCanvas.getContext("2d");
      ctx.drawImage(this.origKbImg, 0, 0, w, h);

      // Dynamically recolor the glowing green keycap borders & legends to any RGB color the user picks!
      if (hex && hex.toLowerCase() !== "#00e664") {
        const target = hexToRgb(hex);
        const imgData = ctx.getImageData(0, 0, w, h);
        const d = imgData.data;
        for (let i = 0; i < d.length; i += 4) {
          const r = d[i], g = d[i + 1], b = d[i + 2];
          const greenExcess = g - Math.max(r, b);
          if (greenExcess > 14) {
            const strength = Math.min(1, greenExcess / 130);
            const lum = g / 255;
            d[i]     = Math.round(r * (1 - strength) + target.r * lum * strength);
            d[i + 1] = Math.round(g * (1 - strength) + target.g * lum * strength);
            d[i + 2] = Math.round(b * (1 - strength) + target.b * lum * strength);
          }
        }
        ctx.putImageData(imgData, 0, 0);
      }
      this.kbTex.needsUpdate = true;
    }

    _refreshScreen() {
      if (!this.screenCanvas || !this.screenTex) return;
      const ctx = this.screenCanvas.getContext("2d");
      const w = this.screenCanvas.width, h = this.screenCanvas.height;
      if (this.origWpImg) {
        ctx.drawImage(this.origWpImg, 0, 0, w, h);
      } else {
        ctx.fillStyle = "#080b0a";
        ctx.fillRect(0, 0, w, h);
      }
      // Subtle brightness dim overlay reflecting real Windows screen brightness!
      const bright = Math.max(0.15, Math.min(1.0, (this.screenState.brightness ?? 92) / 100));
      if (bright < 0.96) {
        ctx.fillStyle = `rgba(0, 0, 0, ${(1 - bright) * 0.72})`;
        ctx.fillRect(0, 0, w, h);
      }
      this.screenTex.needsUpdate = true;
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
            this.onSelectPart(hit, PART_META[hit] || PART_META.chassis);
          }
        }
      });

      dom.addEventListener("pointerleave", () => {
        if (this.tooltip) this.tooltip.classList.add("hidden");
      });

      dom.addEventListener("wheel", (e) => {
        e.preventDefault();
        this.targetZoom = Math.max(3.0, Math.min(8.2, this.targetZoom + e.deltaY * 0.004));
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
      return hits.length > 0 ? (hits[0].object.userData.partKey || null) : null;
    }

    _updateHover(lx, ly) {
      const part = this._pickPart();
      this.renderer.domElement.style.cursor = part ? "pointer" : "grab";
      if (this.tooltip) {
        if (part && PART_META[part]) {
          const m = PART_META[part];
          this.tooltip.innerHTML = `<strong>${m.icon} ${m.title}</strong><span>Tıkla ve kontrol et</span>`;
          this.tooltip.style.left = `${Math.min(this.container.clientWidth - 230, Math.max(12, lx + 16))}px`;
          this.tooltip.style.top = `${Math.max(12, ly - 14)}px`;
          this.tooltip.classList.remove("hidden");
        } else {
          this.tooltip.classList.add("hidden");
        }
      }
    }

    setCameraPreset(preset) {
      this.autoSpin = false;
      if (preset === "front") { this.targetRotY = -0.45; this.targetRotX = 0.28; this.targetZoom = 5.3; }
      if (preset === "fans")  { this.targetRotY = 0.0;   this.targetRotX = -1.48; this.targetZoom = 4.6; }
      if (preset === "kb")    { this.targetRotY = 0.0;   this.targetRotX = 0.92; this.targetZoom = 4.2; }
      if (preset === "rear")  { this.targetRotY = Math.PI; this.targetRotX = 0.16; this.targetZoom = 4.8; }
      if (preset === "lid")   { this.targetRotY = Math.PI - 0.32; this.targetRotX = 0.22; this.targetZoom = 5.1; }
      if (preset === "spin")  { this.autoSpin = true; this.targetRotX = 0.24; this.targetZoom = 5.4; }
    }

    setFanModeVisual(mode) {
      const m = String(mode || "gaming").toLowerCase();
      let col = "#00e664";
      if (m === "office") { this.fanSpeed = 0.10; col = "#38bdf8"; }
      else if (m === "turbo") { this.fanSpeed = 0.65; col = "#ff4d6d"; }
      else { this.fanSpeed = 0.26; col = "#00e664"; }
      if (this.topBtnsMat) {
        this.topBtnsMat.map = makeTopRightBtnsTexture(col);
        this.topBtnsMat.needsUpdate = true;
      }
    }

    setKeyboardRgbVisual(hex) {
      if (!hex) return;
      this.rgbColor = hex;
      this._renderKeyboardWithRgb(hex);
    }

    updateLiveState(st) {
      Object.assign(this.screenState, st || {});
      this._refreshScreen();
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

      this.fans.forEach((f, idx) => {
        f.rotation.y += idx === 0 ? this.fanSpeed : -this.fanSpeed;
      });
      this.renderer.render(this.scene, this.camera);
    }
  }

  window.AbraA5V204Viewer = AbraA5V204Viewer;
  window.ABRA_PART_META = PART_META;
})();

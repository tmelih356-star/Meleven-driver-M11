/**
 * Meleven Driver v1.0 — Photorealistic True-360° 3D Monster Abra A5 V20.4 (Tongfang GM5P)
 * 100% textured with projective-rectified surfaces from the real official Monster Abra A5 V20.4 HD photos:
 * - abra_tex_screen.png (Real thin bezels, webcam bar, shattered-obsidian Monster eye wallpaper & MONSTER chin)
 * - abra_tex_deck.png   (Real Turkish Q RGB keyboard with live RGB re-tinting, Mode/Power buttons, 4 LEDs & flush touchpad)
 * - abra_tex_lid.png    (Real matte-black anodized lid & metallic silver Monster emblem)
 * - abra_tex_bottom.png (Real underside cover with micro-slotted intake meshes & live spinning fans visible inside!)
 * - abra_tex_rear.png   (Real rear exhaust vents, Mini-DP, USB-C, HDMI, RJ-45 LAN & DC-IN)
 * - abra_tex_left.png   (Real Kensington, 5-bay left exhaust vent, USB-A & 2x 3.5mm audio/mic jacks)
 * - abra_tex_right.png  (Real SD card slot, 2x blue USB 3.2 & right exhaust vent)
 *
 * Smooth CAD-beveled tapered wedge geometry + studio softbox PMREM environment map + free 360°x360° orbit + inertia!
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
  const TEX_V = "?v=1603";

  function hexToRgb(hex) {
    const h = (hex || "#00e664").replace("#", "");
    const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
    return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
  }

  function makeRoundedRectShape(w, h, r) {
    const s = new THREE.Shape();
    const x = -w / 2, y = -h / 2;
    s.moveTo(x + r, y);
    s.lineTo(x + w - r, y);
    s.quadraticCurveTo(x + w, y, x + w, y + r);
    s.lineTo(x + w, y + h - r);
    s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    s.lineTo(x + r, y + h);
    s.quadraticCurveTo(x, y + h, x, y + h - r);
    s.lineTo(x, y + r);
    s.quadraticCurveTo(x, y, x + r, y);
    return s;
  }

  // Builds a smooth studio softbox equirectangular reflection texture for authentic anodized black metallic sheen
  function createStudioEnvMap(renderer) {
    const c = document.createElement("canvas");
    c.width = 512;
    c.height = 256;
    const g = c.getContext("2d");

    const bg = g.createLinearGradient(0, 0, 0, 256);
    bg.addColorStop(0.0, "#242c30");
    bg.addColorStop(0.35, "#151a1d");
    bg.addColorStop(0.55, "#0d1114");
    bg.addColorStop(1.0, "#121a17");
    g.fillStyle = bg;
    g.fillRect(0, 0, 512, 256);

    // Overhead main softbox
    const soft1 = g.createRadialGradient(256, 42, 8, 256, 42, 130);
    soft1.addColorStop(0, "rgba(255,255,255,0.92)");
    soft1.addColorStop(0.45, "rgba(230,242,248,0.42)");
    soft1.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = soft1;
    g.fillRect(0, 0, 512, 256);

    // Left rim light strip
    const rimL = g.createRadialGradient(78, 105, 4, 78, 105, 85);
    rimL.addColorStop(0, "rgba(210,235,255,0.58)");
    rimL.addColorStop(1, "rgba(210,235,255,0)");
    g.fillStyle = rimL;
    g.fillRect(0, 0, 512, 256);

    // Right rim light strip
    const rimR = g.createRadialGradient(435, 100, 4, 435, 100, 85);
    rimR.addColorStop(0, "rgba(215,255,235,0.52)");
    rimR.addColorStop(1, "rgba(215,255,235,0)");
    g.fillStyle = rimR;
    g.fillRect(0, 0, 512, 256);

    // Subtle bottom floor bounce (keeps underside vents readable!)
    const bounce = g.createRadialGradient(256, 226, 8, 256, 226, 125);
    bounce.addColorStop(0, "rgba(180,210,198,0.34)");
    bounce.addColorStop(1, "rgba(180,210,198,0)");
    g.fillStyle = bounce;
    g.fillRect(0, 0, 512, 256);

    const equirect = new THREE.CanvasTexture(c);
    equirect.mapping = THREE.EquirectangularReflectionMapping;
    if (THREE.sRGBEncoding) equirect.encoding = THREE.sRGBEncoding;

    try {
      const pmrem = new THREE.PMREMGenerator(renderer);
      pmrem.compileEquirectangularShader();
      const rt = pmrem.fromEquirectangular(equirect);
      equirect.dispose();
      pmrem.dispose();
      return rt.texture;
    } catch {
      return equirect;
    }
  }

  // Builds a sleek custom-lofted Tongfang GM5P tapered stealth chassis body (smooth chamfered bottom taper, ZERO stacked boxes!)
  function buildTaperedBaseGeometry(W, D, Htop, Hbot, insetX, insetFront, insetRear) {
    // 2D rounded perimeter sampler returning N points clockwise in XZ plane
    const sampleRoundedLoop = (w, d, r, segsPerCorner) => {
      const pts = [];
      const hx = w / 2 - r;
      const hz = d / 2 - r;
      const corners = [
        [ hx,  hz, 0,            Math.PI * 0.5],
        [-hx,  hz, Math.PI * 0.5, Math.PI],
        [-hx, -hz, Math.PI,      Math.PI * 1.5],
        [ hx, -hz, Math.PI * 1.5, Math.PI * 2.0],
      ];
      for (const [cx, cz, a0, a1] of corners) {
        for (let i = 0; i <= segsPerCorner; i++) {
          const a = a0 + (a1 - a0) * (i / segsPerCorner);
          pts.push([cx + Math.cos(a) * r, cz + Math.sin(a) * r]);
        }
      }
      return pts;
    };

    const segs = 4;
    const rings = [
      // Top bevel micro-edge
      { y: Htop,            pts: sampleRoundedLoop(W - 0.016, D - 0.016, 0.036, segs), zOff: 0 },
      // Upper crisp deck belt
      { y: Htop - 0.012,    pts: sampleRoundedLoop(W,         D,         0.042, segs), zOff: 0 },
      // Mid belt (port wall height)
      { y: Hbot + 0.056,    pts: sampleRoundedLoop(W - 0.018, D - 0.018, 0.040, segs), zOff: -0.004 },
      // Lower sleek chamfer taper inward toward bottom plate
      { y: Hbot + 0.012,    pts: sampleRoundedLoop(W - insetX * 1.65, D - insetFront - insetRear, 0.048, segs), zOff: (insetRear - insetFront) * 0.5 },
      // Bottom flat cover perimeter
      { y: Hbot,            pts: sampleRoundedLoop(W - insetX * 1.85, D - insetFront * 1.15 - insetRear * 1.15, 0.044, segs), zOff: (insetRear - insetFront) * 0.5 },
    ];

    const ringLen = rings[0].pts.length;
    const positions = [];
    const indices = [];

    for (let r = 0; r < rings.length; r++) {
      const ring = rings[r];
      for (let i = 0; i < ringLen; i++) {
        positions.push(ring.pts[i][0], ring.y, ring.pts[i][1] + ring.zOff);
      }
    }

    // Side loft quads between consecutive rings (outward CCW winding!)
    for (let r = 0; r < rings.length - 1; r++) {
      const a0 = r * ringLen;
      const b0 = (r + 1) * ringLen;
      for (let i = 0; i < ringLen; i++) {
        const next = (i + 1) % ringLen;
        indices.push(a0 + i, b0 + next, b0 + i);
        indices.push(a0 + i, a0 + next, b0 + next);
      }
    }

    // Top cap fan (normal +Y)
    const topCenterIdx = positions.length / 3;
    positions.push(0, Htop, 0);
    for (let i = 0; i < ringLen; i++) {
      const next = (i + 1) % ringLen;
      indices.push(topCenterIdx, i, next);
    }

    // Bottom cap fan (normal -Y)
    const botCenterIdx = positions.length / 3;
    const lastR = rings.length - 1;
    positions.push(0, Hbot, rings[lastR].zOff);
    const botStart = lastR * ringLen;
    for (let i = 0; i < ringLen; i++) {
      const next = (i + 1) % ringLen;
      indices.push(botCenterIdx, botStart + next, botStart + i);
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.setIndex(indices);
    geo.computeVertexNormals();
    return geo;
  }

  class AbraA5V204Viewer {
    constructor(containerEl, tooltipEl, onSelectPart) {
      this.container = containerEl;
      this.tooltip = tooltipEl;
      this.onSelectPart = onSelectPart;

      // Smooth true-360° free orbit angles (unclamped X & Y!) + inertia velocity
      this.rotY = -0.44;
      this.rotX = 0.28;
      this.targetRotY = -0.44;
      this.targetRotX = 0.28;
      this.velY = 0;
      this.velX = 0;

      this.zoom = 6.95;
      this.targetZoom = 6.95;
      this.autoSpin = false;
      this._paused = false;
      this._rafId = 0;
      this._idleTimer = 0;
      this._lastFrameMs = 0;
      this._dirty = true;
      this._pinsDirty = true;
      this._dragging = false;
      this._lastHoverMs = 0;

      this.fanSpeed = 0.28;
      this.fanMode = "gaming";
      this.rgbColor = "#00e664";
      this.rgbBrightness = 4;
      this.rgbPower = true;
      this.rgbMode = "static";
      this._lastDeckKey = "";
      this.activePart = "fans";
      this.screenState = { cpu: 18, ram: 32, battery: 100, brightness: 92, hz: 144, fanMode: "Oyun" };
      this.liveFlags = { webcamActive: false, batteryPlugged: true, touchpadEnabled: true, capsLock: false, winKeyLock: false };
      this._clockPhase = 0;

      this.interactives = [];
      this.occluders = [];
      this.fans = [];
      this.pins = [];
      this.portPlugs = {};
      this.portCallouts = [];
      this.portOverlayMode = "occupied"; // "occupied" | "all" | "off"
      this.portsData = null;
      this.origDeckImg = null;
      this.origScreenImg = null;
      this.origBottomImg = null;

      this._initThree();
      this._buildPhotorealAbraA5();
      this._build3DPortPlugs();
      this._loadRealPhotoTextures();
      this._build3DPins();
      this._build3DPortCallouts();
      this._bindEvents();
      try {
        const camQ = new URLSearchParams(location.search).get("cam");
        if (camQ) {
          this.setCameraPreset(camQ);
          this.rotX = this.targetRotX;
          this.rotY = this.targetRotY;
          this.zoom = this.targetZoom;
        }
      } catch {}
      this._animate();
    }

    _initThree() {
      const w = Math.max(280, this.container.clientWidth || 720);
      const h = Math.max(260, this.container.clientHeight || 520);

      this.container.innerHTML = "";
      this.wrapper = document.createElement("div");
      this.wrapper.className = "abra-3d-wrap";
      this.wrapper.style.cssText = "position:relative;width:100%;height:100%;overflow:hidden;";
      this.container.appendChild(this.wrapper);

      // Subtle ambient studio under-glow synced with Fan Mode / RGB
      this.glowBg = document.createElement("div");
      this.glowBg.className = "abra-studio-glow";
      this.wrapper.appendChild(this.glowBg);

      this.scene = new THREE.Scene();
      this.camera = new THREE.PerspectiveCamera(33, w / h, 0.1, 100);
      this.camera.position.set(0, 0.18, this.zoom);

      this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
      this.renderer.setSize(w, h);
      this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.25));
      if (THREE.sRGBEncoding) this.renderer.outputEncoding = THREE.sRGBEncoding;
      this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
      this.renderer.toneMappingExposure = 1.06;
      this.renderer.domElement.style.cssText = "position:relative;z-index:2;display:block;width:100%;height:100%;touch-action:none;";
      this.wrapper.appendChild(this.renderer.domElement);

      // Pin overlay layer (follows 3D model vertices & auto-hides back-facing pins!)
      this.pinLayer = document.createElement("div");
      this.pinLayer.className = "abra-3d-pins";
      this.pinLayer.style.cssText = "position:absolute;inset:0;z-index:6;pointer-events:none;overflow:hidden;";
      this.wrapper.appendChild(this.pinLayer);

      // Real-time physical hardware status pills (bottom-left of 3D stage)
      this.liveHud = document.createElement("div");
      this.liveHud.className = "abra-live-hud";
      this.wrapper.appendChild(this.liveHud);

      // Studio Softbox PBR Environment Reflection Map
      this.scene.environment = createStudioEnvMap(this.renderer);

      // Stealth matte-black studio photography lighting (deep obsidian chassis, crisp rim highlights, zero whitewash!)
      this.scene.add(new THREE.AmbientLight(0xf2f7f4, 0.62));

      const keyLight = new THREE.DirectionalLight(0xffffff, 0.72);
      keyLight.position.set(5.5, 7.0, 5.5);
      this.scene.add(keyLight);

      const fillLight = new THREE.DirectionalLight(0xd8e8f5, 0.42);
      fillLight.position.set(-6.0, 3.5, 4.0);
      this.scene.add(fillLight);

      const rimLight = new THREE.DirectionalLight(0xeef7ff, 0.82);
      rimLight.position.set(0.5, 5.0, -7.5);
      this.scene.add(rimLight);

      const underLight = new THREE.DirectionalLight(0xe8f5ef, 1.05);
      underLight.position.set(0, -7.5, 2.5);
      this.scene.add(underLight);

      this.pivot = new THREE.Group();
      this.scene.add(this.pivot);

      // True geometric-center inner container so 360° flip (including upside-down fans & lid!) stays 100% centered!
      this.modelRoot = new THREE.Group();
      this.modelRoot.position.set(0, -0.78, 0.22);
      this.pivot.add(this.modelRoot);

      this.raycaster = new THREE.Raycaster();
      this.pinRaycaster = new THREE.Raycaster();
      this.pointer = new THREE.Vector2(-99, -99);
    }

    _tag(mesh, partKey) {
      mesh.userData.partKey = partKey;
      this.interactives.push(mesh);
      return mesh;
    }

    _buildPhotorealAbraA5() {
      // Exact Monster Abra A5 V20.4 real-world proportions (1 unit = 100mm)
      const W = 3.602;
      const D = 2.435;
      const Htop = 0.082;
      const Hbot = -0.078;
      const lidH = 2.265;
      const lidT = 0.054;

      const matChassis = new THREE.MeshStandardMaterial({
        color: 0x101315,
        roughness: 0.66,
        metalness: 0.18,
        envMapIntensity: 0.36,
      });
      const matHinge = new THREE.MeshStandardMaterial({
        color: 0x0b0d0e,
        roughness: 0.52,
        metalness: 0.28,
        envMapIntensity: 0.40,
      });
      const matRubber = new THREE.MeshStandardMaterial({
        color: 0x08090a,
        roughness: 0.92,
        metalness: 0.04,
      });

      // ===== 1) SMOOTH LOFTED TAPERED WEDGE LOWER CHASSIS =====
      const baseGeo = buildTaperedBaseGeometry(W, D, Htop, Hbot, 0.055, 0.068, 0.042);
      const baseShell = this._tag(new THREE.Mesh(baseGeo, matChassis), "chassis");
      this.modelRoot.add(baseShell);
      this.occluders.push(baseShell);

      // ===== 2) FULL-DECK REAL PHOTO SURFACE (Turkish Q RGB Keyboard + Mode/Power Buttons + Touchpad!) =====
      this.deckCanvas = document.createElement("canvas");
      this.deckCanvas.width = 1024;
      this.deckCanvas.height = 694;
      const dCtx = this.deckCanvas.getContext("2d");
      dCtx.fillStyle = "#101314";
      dCtx.fillRect(0, 0, 1024, 694);
      this.deckTex = new THREE.CanvasTexture(this.deckCanvas);
      this.deckTex.anisotropy = 4;
      if (THREE.sRGBEncoding) this.deckTex.encoding = THREE.sRGBEncoding;

      // Emissive mask canvas ONLY for glowing keyboard keys & LEDs!
      this.deckEmissiveCanvas = document.createElement("canvas");
      this.deckEmissiveCanvas.width = 1024;
      this.deckEmissiveCanvas.height = 694;
      this.deckEmissiveTex = new THREE.CanvasTexture(this.deckEmissiveCanvas);
      this.deckEmissiveTex.anisotropy = 4;
      if (THREE.sRGBEncoding) this.deckEmissiveTex.encoding = THREE.sRGBEncoding;

      this.deckMat = new THREE.MeshStandardMaterial({
        color: 0xd0d4d2,
        map: this.deckTex,
        emissiveMap: this.deckEmissiveTex,
        emissive: new THREE.Color(0xffffff),
        emissiveIntensity: 1.85,
        roughness: 0.90,
        metalness: 0.04,
        envMapIntensity: 0.08,
      });

      const deckPlane = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.036, D - 0.036), this.deckMat);
      deckPlane.rotation.x = -Math.PI / 2;
      deckPlane.position.y = Htop + 0.0018;
      this.modelRoot.add(deckPlane);

      // Precision invisible click hitboxes mapped cleanly over exact photo zones on the top deck
      const addDeckHit = (x, z, w, d, partKey) => {
        const hit = this._tag(
          new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001, depthWrite: false })),
          partKey
        );
        hit.rotation.x = -Math.PI / 2;
        hit.position.set(x, Htop + 0.005, z);
        this.modelRoot.add(hit);
      };
      addDeckHit( 0.00, -0.08, 3.36, 1.24, "keyboard"); // Full Turkish Q RGB keyboard + Numpad
      addDeckHit(-0.27,  0.84, 1.18, 0.74, "touchpad"); // Flush glass touchpad
      addDeckHit( 1.00, -0.94, 0.30, 0.18, "fans");     // Top-right Fan/Mode button
      addDeckHit( 1.32, -0.94, 0.34, 0.18, "power");    // Top-right Power button + LEDs

      // ===== 3) FULL UNDERSIDE REAL PHOTO + LIVE SPINNING FANS BEHIND REAL INTAKE GRILLES =====
      this.botCanvas = document.createElement("canvas");
      this.botCanvas.width = 1024;
      this.botCanvas.height = 694;
      const bCtx = this.botCanvas.getContext("2d");
      bCtx.fillStyle = "#101314";
      bCtx.fillRect(0, 0, 1024, 694);
      this.botTex = new THREE.CanvasTexture(this.botCanvas);
      this.botTex.anisotropy = 4;
      if (THREE.sRGBEncoding) this.botTex.encoding = THREE.sRGBEncoding;

      const botMat = new THREE.MeshStandardMaterial({
        map: this.botTex,
        transparent: true,
        roughness: 0.78,
        metalness: 0.12,
        envMapIntensity: 0.22,
      });

      // Exact orientation verified mathematically: rotateX(+90°) then rotateY(180°) matches abra_tex_bottom.png!
      const botW = W - 0.21;
      const botD = D - 0.22;
      const botPlane = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(botW, botD), botMat), "fans");
      botPlane.rotation.order = "YXZ";
      botPlane.rotation.x = Math.PI / 2;
      botPlane.rotation.y = Math.PI;
      botPlane.position.set(0, Hbot - 0.0018, -0.012);
      this.modelRoot.add(botPlane);

      // 2 Real Spinning Multi-Blade Turbine Fans tucked cleanly inside the left & right underside intake bays!
      const fanBladeMat = new THREE.MeshStandardMaterial({ color: 0x3b444a, roughness: 0.38, metalness: 0.58 });
      const fanHubMat = new THREE.MeshStandardMaterial({ color: 0x22272a, roughness: 0.4, metalness: 0.65 });
      [-1.12, 1.12].forEach((fx) => {
        const backPlate = new THREE.Mesh(
          new THREE.CircleGeometry(0.42, 28),
          new THREE.MeshBasicMaterial({ color: 0x050708, side: THREE.DoubleSide })
        );
        backPlate.rotation.x = Math.PI / 2;
        backPlate.position.set(fx, Hbot + 0.022, -0.52);
        this.modelRoot.add(backPlate);

        const turbine = new THREE.Group();
        turbine.position.set(fx, Hbot + 0.010, -0.52);
        const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.014, 18), fanHubMat);
        turbine.add(hub);
        for (let b = 0; b < 15; b++) {
          const ang = (b / 15) * Math.PI * 2;
          const blade = new THREE.Mesh(new THREE.BoxGeometry(0.27, 0.008, 0.044), fanBladeMat);
          blade.position.set(Math.cos(ang) * 0.23, 0, Math.sin(ang) * 0.23);
          blade.rotation.y = -ang + 0.38;
          turbine.add(blade);
        }
        this.modelRoot.add(turbine);
        this.fans.push(turbine);
      });

      // Subtle low-profile 3D rubber feet matching exact photo positions
      [[-1.12, -0.96, 0.54], [1.12, -0.96, 0.54], [-1.18, 0.94, 0.44], [1.18, 0.94, 0.44]].forEach(([fx, fz, fw]) => {
        const foot = new THREE.Mesh(new THREE.BoxGeometry(fw, 0.018, 0.064), matRubber);
        foot.position.set(fx, Hbot - 0.009, fz);
        this.modelRoot.add(foot);
      });

      // Front underside battery hitbox
      const batHit = this._tag(
        new THREE.Mesh(new THREE.PlaneGeometry(2.5, 0.72), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001, depthWrite: false })),
        "power"
      );
      batHit.rotation.x = Math.PI / 2;
      batHit.position.set(0, Hbot - 0.006, 0.72);
      this.modelRoot.add(batHit);

      // ===== 4) REAL PHOTO-MAPPED REAR I/O SPINE & LEFT / RIGHT PORT WALLS =====
      const sideMatOpts = { roughness: 0.74, metalness: 0.16, envMapIntensity: 0.28 };
      this.rearMat  = new THREE.MeshStandardMaterial({ color: 0xffffff, ...sideMatOpts });
      this.leftMat  = new THREE.MeshStandardMaterial({ color: 0xffffff, ...sideMatOpts });
      this.rightMat = new THREE.MeshStandardMaterial({ color: 0xffffff, ...sideMatOpts });

      const wallH = 0.088;
      const wallY = 0.024;

      // Rear I/O strip (facing -Z)
      const rearStrip = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(W - 0.08, wallH), this.rearMat), "ports");
      rearStrip.rotation.y = Math.PI;
      rearStrip.position.set(0, wallY, -D / 2 - 0.0015);
      this.modelRoot.add(rearStrip);

      // Specific rear hitboxes for Rear Exhaust Vents & DC-IN Power
      const addRearHit = (x, w, partKey) => {
        const m = this._tag(
          new THREE.Mesh(new THREE.PlaneGeometry(w, wallH + 0.03), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001, depthWrite: false })),
          partKey
        );
        m.rotation.y = Math.PI;
        m.position.set(x, wallY, -D / 2 - 0.005);
        this.modelRoot.add(m);
      };
      addRearHit(-1.28, 0.84, "fans");
      addRearHit( 1.28, 0.84, "fans");
      addRearHit( 0.54, 0.24, "power");

      // Left side wall (facing -X: Kensington, 5-bay exhaust vent, USB-A, 2x 3.5mm Audio/Mic jacks)
      const leftStrip = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(D - 0.14, wallH), this.leftMat), "speakers");
      leftStrip.rotation.y = -Math.PI / 2;
      leftStrip.position.set(-W / 2 - 0.0015, wallY, 0.02);
      this.modelRoot.add(leftStrip);

      const leftVentHit = this._tag(
        new THREE.Mesh(new THREE.PlaneGeometry(0.86, wallH + 0.03), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001, depthWrite: false })),
        "fans"
      );
      leftVentHit.rotation.y = -Math.PI / 2;
      leftVentHit.position.set(-W / 2 - 0.005, wallY, -0.56);
      this.modelRoot.add(leftVentHit);

      // Right side wall (facing +X: SD Card, 2x Blue USB 3.2, Right exhaust vent)
      const rightStrip = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(D - 0.14, wallH), this.rightMat), "ports");
      rightStrip.rotation.y = Math.PI / 2;
      rightStrip.position.set(W / 2 + 0.0015, wallY, 0.02);
      this.modelRoot.add(rightStrip);

      const rightVentHit = this._tag(
        new THREE.Mesh(new THREE.PlaneGeometry(0.86, wallH + 0.03), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001, depthWrite: false })),
        "fans"
      );
      rightVentHit.rotation.y = Math.PI / 2;
      rightVentHit.position.set(W / 2 + 0.005, wallY, -0.56);
      this.modelRoot.add(rightVentHit);

      // ===== 5) SLEEK RECESSED HINGE + ULTRA-THIN BEVELED 15.6" LID =====
      this.lidPivot = new THREE.Group();
      this.lidPivot.position.set(0, Htop - 0.006, -D / 2 + 0.068);
      this.lidPivot.rotation.x = -0.32; // Natural ergonomic ~108° open angle
      this.modelRoot.add(this.lidPivot);

      // Authentic sleek recessed wide central barrel hinge
      const hingeBar = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.038, 2.74, 24), matHinge);
      hingeBar.rotation.z = Math.PI / 2;
      hingeBar.position.set(0, 0.022, 0.004);
      this.lidPivot.add(hingeBar);

      // Smooth rounded beveled lid shell (ExtrudeGeometry — ZERO sharp Lego corners!)
      const lidShape = makeRoundedRectShape(W - 0.024, lidH - 0.024, 0.032);
      const lidGeo = new THREE.ExtrudeGeometry(lidShape, {
        depth: lidT - 0.020,
        bevelEnabled: true,
        bevelThickness: 0.010,
        bevelSize: 0.012,
        bevelSegments: 4,
        curveSegments: 8,
      });
      lidGeo.translate(0, lidH / 2 + 0.028, -(lidT - 0.020) / 2);
      const lidShell = this._tag(new THREE.Mesh(lidGeo, matChassis), "chassis");
      this.lidPivot.add(lidShell);
      this.occluders.push(lidShell);

      // Front of Lid: FULL-FACE REAL PHOTO SCREEN + THIN BEZELS + WEBCAM BAR + SILVER MONSTER CHIN!
      this.screenCanvas = document.createElement("canvas");
      this.screenCanvas.width = 1024;
      this.screenCanvas.height = 644;
      const sCtx = this.screenCanvas.getContext("2d");
      sCtx.fillStyle = "#080b0a";
      sCtx.fillRect(0, 0, 1024, 644);
      this.screenTex = new THREE.CanvasTexture(this.screenCanvas);
      this.screenTex.anisotropy = 4;
      if (THREE.sRGBEncoding) this.screenTex.encoding = THREE.sRGBEncoding;

      const screenFaceMat = new THREE.MeshStandardMaterial({
        map: this.screenTex,
        emissiveMap: this.screenTex,
        emissive: new THREE.Color(0xffffff),
        emissiveIntensity: 0.78,
        roughness: 0.84,
        metalness: 0.04,
        envMapIntensity: 0.10,
      });
      const screenFace = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(W - 0.024, lidH - 0.024), screenFaceMat), "display");
      screenFace.position.set(0, lidH / 2 + 0.028, lidT / 2 + 0.0018);
      this.lidPivot.add(screenFace);

      // Precision top-bezel Webcam hitbox + Live Webcam Active LED!
      const camHit = this._tag(
        new THREE.Mesh(new THREE.PlaneGeometry(0.68, 0.14), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.001, depthWrite: false })),
        "webcam"
      );
      camHit.position.set(0, lidH - 0.02, lidT / 2 + 0.006);
      this.lidPivot.add(camHit);

      this.camLedMat = new THREE.MeshBasicMaterial({ color: 0x22ff88, transparent: true, opacity: 0.0 });
      const camLed = new THREE.Mesh(new THREE.CircleGeometry(0.017, 14), this.camLedMat);
      camLed.position.set(0.14, lidH - 0.018, lidT / 2 + 0.004);
      this.lidPivot.add(camLed);

      // Live AC Charging LED + Live Physical Port Status LEDs on Rear, Left & Right Chassis Walls!
      const addPortLed = (x, y, z, rotY, colorHex = 0x00ff77) => {
        const mat = new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.0 });
        const led = new THREE.Mesh(new THREE.CircleGeometry(0.019, 14), mat);
        led.rotation.y = rotY;
        led.position.set(x, y, z);
        this.modelRoot.add(led);
        return mat;
      };
      // Rear I/O wall (-Z): DC-IN, RJ-45 Ethernet, HDMI, USB-C, Mini-DP
      this.chargeLedMat    = addPortLed( 0.54, 0.045, -D / 2 - 0.004, Math.PI, 0x00ff77);
      this.rj45LedMat      = addPortLed( 0.24, 0.045, -D / 2 - 0.004, Math.PI, 0x38bdf8);
      this.hdmiLedMat      = addPortLed(-0.06, 0.045, -D / 2 - 0.004, Math.PI, 0x00ff88);
      this.usbcLedMat      = addPortLed(-0.27, 0.045, -D / 2 - 0.004, Math.PI, 0x4ef2c8);
      this.dpLedMat        = addPortLed(-0.48, 0.045, -D / 2 - 0.004, Math.PI, 0x38bdf8);
      // Left wall (-X): USB-A, 3.5mm Audio/Mic Jack
      this.usbLeftLedMat   = addPortLed(-W / 2 - 0.004, 0.045, 0.22, -Math.PI / 2, 0x00ff88);
      this.jackLedMat      = addPortLed(-W / 2 - 0.004, 0.045, 0.54, -Math.PI / 2, 0xa855f7);
      // Right wall (+X): 2x USB 3.2, SD Card Reader
      this.usbRight1LedMat = addPortLed( W / 2 + 0.004, 0.045, 0.14,  Math.PI / 2, 0x00ff88);
      this.usbRight2LedMat = addPortLed( W / 2 + 0.004, 0.045, 0.34,  Math.PI / 2, 0x00ff88);
      this.sdLedMat        = addPortLed( W / 2 + 0.004, 0.045, 0.62,  Math.PI / 2, 0xf59e0b);
      this._lastPortLedSig = "";
      this._lastHudHtml = "";

      // Live Touchpad-Disabled Amber Corner LED on Flush Touchpad
      this.tpLedMat = new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.0 });
      const tpLed = new THREE.Mesh(new THREE.CircleGeometry(0.016, 14), this.tpLedMat);
      tpLed.rotation.x = -Math.PI / 2;
      tpLed.position.set(-0.78, Htop + 0.004, 0.54);
      this.modelRoot.add(tpLed);

      // Back of Lid: FULL-FACE REAL PHOTO MATTE LID + METALLIC SILVER MONSTER EMBLEM!
      this.outerLidMat = new THREE.MeshStandardMaterial({
        color: 0xffffff,
        roughness: 0.72,
        metalness: 0.16,
        envMapIntensity: 0.30,
      });
      const outerLidFace = this._tag(new THREE.Mesh(new THREE.PlaneGeometry(W - 0.024, lidH - 0.024), this.outerLidMat), "chassis");
      outerLidFace.rotation.y = Math.PI;
      outerLidFace.position.set(0, lidH / 2 + 0.028, -lidT / 2 - 0.0018);
      this.lidPivot.add(outerLidFace);
    }

    // ===== REALISTIC 3D PLUGGED-IN CONNECTORS & DONGLES VISIBLE IN 360° POV! =====
    _build3DPortPlugs() {
      const W = 3.602, D = 2.435, Y = 0.024;
      const matBody = new THREE.MeshStandardMaterial({ color: 0x181f1d, roughness: 0.42, metalness: 0.45 });
      const matMetal = new THREE.MeshStandardMaterial({ color: 0x9aa8a4, roughness: 0.28, metalness: 0.85 });
      const matCable = new THREE.MeshStandardMaterial({ color: 0x0f1413, roughness: 0.75, metalness: 0.12 });
      const makeGlow = (hex) => new THREE.MeshBasicMaterial({ color: hex });

      const tagGroup = (grp, partKey, portId) => {
        grp.traverse((child) => {
          if (child.isMesh) {
            child.userData.partKey = partKey;
            child.userData.portId = portId;
            this.interactives.push(child);
          }
        });
        grp.visible = false;
        this.modelRoot.add(grp);
        this.portPlugs[portId] = grp;
        return grp;
      };

      const makeRearPlug = (portId, x, w, h, len, glowHex, partKey, isBarrel = false, hasCable = true) => {
        const g = new THREE.Group();
        g.position.set(x, Y, -D / 2 - 0.002);
        const body = isBarrel
          ? new THREE.Mesh(new THREE.CylinderGeometry(h * 0.55, h * 0.55, len, 14), matBody)
          : new THREE.Mesh(new THREE.BoxGeometry(w, h, len), matBody);
        if (isBarrel) body.rotation.x = Math.PI / 2;
        body.position.set(0, 0, -len / 2);
        g.add(body);
        const ring = isBarrel
          ? new THREE.Mesh(new THREE.CylinderGeometry(h * 0.62, h * 0.62, 0.018, 14), makeGlow(glowHex))
          : new THREE.Mesh(new THREE.BoxGeometry(w + 0.008, h * 0.34, 0.022), makeGlow(glowHex));
        if (isBarrel) ring.rotation.x = Math.PI / 2;
        ring.position.set(0, isBarrel ? 0 : h * 0.25, -len * 0.72);
        g.add(ring);
        if (hasCable) {
          const tail = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.014, 0.16, 10), matCable);
          tail.rotation.x = Math.PI / 2;
          tail.position.set(0, 0, -len - 0.075);
          g.add(tail);
        }
        return tagGroup(g, partKey, portId);
      };

      const makeSidePlug = (portId, sideSign, z, d, h, len, glowHex, partKey, kind = "usb") => {
        const g = new THREE.Group();
        g.position.set(sideSign * (W / 2 + 0.002), Y, z);
        if (kind === "jack") {
          const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.035, 12), matMetal);
          collar.rotation.z = Math.PI / 2;
          collar.position.set(sideSign * 0.018, 0, 0);
          g.add(collar);
          const grip = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.025, 0.11, 12), matBody);
          grip.rotation.z = Math.PI / 2;
          grip.position.set(sideSign * 0.09, 0, 0);
          g.add(grip);
          const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.030, 0.030, 0.018, 12), makeGlow(glowHex));
          ring.rotation.z = Math.PI / 2;
          ring.position.set(sideSign * 0.075, 0, 0);
          g.add(ring);
        } else if (kind === "sd") {
          const card = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.018, 0.15), matBody);
          card.position.set(sideSign * 0.042, 0, 0);
          g.add(card);
          const edge = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.022, 0.14), makeGlow(glowHex));
          edge.position.set(sideSign * 0.080, 0, 0);
          g.add(edge);
        } else {
          const body = new THREE.Mesh(new THREE.BoxGeometry(len, h, d), matBody);
          body.position.set(sideSign * (len / 2), 0, 0);
          g.add(body);
          const strip = new THREE.Mesh(new THREE.BoxGeometry(0.020, h * 0.42, d + 0.008), makeGlow(glowHex));
          strip.position.set(sideSign * (len * 0.78), 0.006, 0);
          g.add(strip);
          if (kind === "usb_cable") {
            const tail = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.013, 0.14, 10), matCable);
            tail.rotation.z = Math.PI / 2;
            tail.position.set(sideSign * (len + 0.068), 0, 0);
            g.add(tail);
          }
        }
        return tagGroup(g, partKey, portId);
      };

      // Rear I/O 3D Plugs
      makeRearPlug("dc_in",   0.54, 0.08, 0.056, 0.14, 0x00ff77, "power",   true,  true);
      makeRearPlug("rj45",    0.24, 0.11, 0.062, 0.15, 0x38bdf8, "ports",   false, true);
      makeRearPlug("hdmi",   -0.06, 0.13, 0.048, 0.15, 0x00ff88, "display", false, true);
      makeRearPlug("usbc",   -0.27, 0.08, 0.040, 0.12, 0x4ef2c8, "ports",   false, true);
      makeRearPlug("minidp", -0.48, 0.09, 0.048, 0.14, 0x38bdf8, "display", false, true);

      // Left Wall 3D Plugs (USB-A + 3.5mm Audio Jack)
      makeSidePlug("usb_left",   -1, 0.22, 0.105, 0.048, 0.14, 0x00ff88, "ports",    "usb_cable");
      makeSidePlug("audio_jack", -1, 0.54, 0.060, 0.048, 0.13, 0xa855f7, "speakers", "jack");

      // Right Wall 3D Plugs (USB 3.2 #1 Nano Dongle, USB 3.2 #2 Plug, SD Card)
      makeSidePlug("usb_right_1", 1, 0.14, 0.102, 0.046, 0.085, 0x00ff88, "ports", "dongle");
      makeSidePlug("usb_right_2", 1, 0.36, 0.105, 0.048, 0.135, 0x4ef2c8, "ports", "usb_cable");
      makeSidePlug("sd_card",     1, 0.64, 0.150, 0.020, 0.085, 0xf59e0b, "ports", "sd");
    }

    _build3DPortCallouts() {
      const W = 3.602, D = 2.435, Y = 0.03;
      const defs = [
        { id: "dc_in",       part: "power",    baseLabel: "DC-IN",   icon: "⚡", pos: new THREE.Vector3( 0.54, Y, -D / 2 - 0.16), normal: new THREE.Vector3( 0, 0, -1) },
        { id: "rj45",        part: "ports",    baseLabel: "RJ-45",   icon: "🌐", pos: new THREE.Vector3( 0.24, Y, -D / 2 - 0.16), normal: new THREE.Vector3( 0, 0, -1) },
        { id: "hdmi",        part: "display",  baseLabel: "HDMI",    icon: "🖥️", pos: new THREE.Vector3(-0.06, Y, -D / 2 - 0.16), normal: new THREE.Vector3( 0, 0, -1) },
        { id: "usbc",        part: "ports",    baseLabel: "USB-C",   icon: "🔌", pos: new THREE.Vector3(-0.27, Y, -D / 2 - 0.14), normal: new THREE.Vector3( 0, 0, -1) },
        { id: "minidp",      part: "display",  baseLabel: "Mini-DP", icon: "🖥️", pos: new THREE.Vector3(-0.48, Y, -D / 2 - 0.16), normal: new THREE.Vector3( 0, 0, -1) },
        { id: "usb_left",    part: "ports",    baseLabel: "USB-A",   icon: "🔌", pos: new THREE.Vector3(-W / 2 - 0.16, Y, 0.22),  normal: new THREE.Vector3(-1, 0,  0) },
        { id: "audio_jack",  part: "speakers", baseLabel: "3.5mm",   icon: "🎧", pos: new THREE.Vector3(-W / 2 - 0.15, Y, 0.54),  normal: new THREE.Vector3(-1, 0,  0) },
        { id: "usb_right_1", part: "ports",    baseLabel: "USB 3.2", icon: "🔌", pos: new THREE.Vector3( W / 2 + 0.12, Y, 0.14),  normal: new THREE.Vector3( 1, 0,  0) },
        { id: "usb_right_2", part: "ports",    baseLabel: "USB 3.2", icon: "🔌", pos: new THREE.Vector3( W / 2 + 0.16, Y, 0.36),  normal: new THREE.Vector3( 1, 0,  0) },
        { id: "sd_card",     part: "ports",    baseLabel: "SD Kart", icon: "💾", pos: new THREE.Vector3( W / 2 + 0.12, Y, 0.64),  normal: new THREE.Vector3( 1, 0,  0) },
      ];
      this.portCallouts = defs.map((d) => {
        const el = document.createElement("button");
        el.type = "button";
        el.className = "abra-port-tag empty";
        el.innerHTML = `<i class="pt-dot"></i><span>${d.icon} ${d.baseLabel}</span>`;
        el.style.opacity = "0";
        el.style.pointerEvents = "none";
        el.addEventListener("pointerdown", (e) => e.stopPropagation());
        el.addEventListener("click", (e) => {
          e.stopPropagation();
          const ax = parseFloat(el.style.left) || (this.wrapper.clientWidth * 0.5);
          const ay = parseFloat(el.style.top) || (this.wrapper.clientHeight * 0.5);
          this._selectPart(d.part, { x: ax, y: ay, from3D: true, portId: d.id });
        });
        this.pinLayer.appendChild(el);
        return { ...d, parent: this.modelRoot, el, occupied: false, label: `${d.icon} ${d.baseLabel}`, tooltipText: "" };
      });
    }

    setPortOverlayMode(mode) {
      this.portOverlayMode = mode || "occupied";
      this._pinsDirty = true;
      this._wake();
    }

    applyPortsData(ports) {
      if (!ports || !ports.ok) return;
      this.portsData = ports;
      const leds = ports.leds || {};
      const usbs = Array.isArray(ports.usbDevices) ? ports.usbDevices : [];
      const phys = Array.isArray(ports.physicalPorts) ? ports.physicalPorts : [];
      const byId = {};
      phys.forEach((p) => { byId[p.id] = p; });

      const shortName = (s, max = 16) => {
        const t = String(s || "").replace(/\s*\(.*?\)\s*/g, "").trim();
        return t.length > max ? t.slice(0, max - 1) + "…" : t;
      };

      const slotInfo = {
        dc_in:       { occ: !!leds.dc_in,       txt: leds.dc_in ? `⚡ Şarj` : "⚡ DC-IN",                               tip: byId.dc_in?.device || "DC-IN Güç" },
        rj45:        { occ: !!leds.rj45,        txt: leds.rj45 ? `🌐 LAN` : "🌐 RJ-45",                                 tip: byId.rj45?.device || "RJ-45 Ethernet" },
        hdmi:        { occ: !!leds.hdmi,        txt: leds.hdmi ? `🖥️ HDMI` : "🖥️ HDMI",                                  tip: byId.hdmi?.device || "HDMI 2.1" },
        minidp:      { occ: !!leds.minidp,      txt: leds.minidp ? `🖥️ Mini-DP` : "🖥️ Mini-DP",                          tip: byId.minidp?.device || "Mini-DisplayPort" },
        audio_jack:  { occ: !!leds.audio_jack,  txt: leds.audio_jack ? `🎧 3.5mm` : "🎧 3.5mm",                         tip: byId.audio_jack?.device || "3.5mm Jak" },
        sd_card:     { occ: !!leds.sd_card,     txt: leds.sd_card ? `💾 SD Kart` : "💾 SD",                             tip: byId.sd_card?.device || "SD Kart Okuyucu" },
        usb_left:    { occ: !!usbs[0],          txt: usbs[0] ? `${usbs[0].icon || "🔌"} ${shortName(usbs[0].name)}` : "🔌 USB-A",   tip: usbs[0] ? `${usbs[0].portLabel} · ${usbs[0].name}` : "Sol USB-A (Boş)" },
        usb_right_1: { occ: !!usbs[1],          txt: usbs[1] ? `${usbs[1].icon || "🔌"} ${shortName(usbs[1].name)}` : "🔌 USB 3.2", tip: usbs[1] ? `${usbs[1].portLabel} · ${usbs[1].name}` : "Sağ USB 3.2 (Boş)" },
        usb_right_2: { occ: !!usbs[2],          txt: usbs[2] ? `${usbs[2].icon || "🔌"} ${shortName(usbs[2].name)}` : "🔌 USB 3.2", tip: usbs[2] ? `${usbs[2].portLabel} · ${usbs[2].name}` : "Sağ USB 3.2 (Boş)" },
        usbc:        { occ: !!usbs[3],          txt: usbs[3] ? `${usbs[3].icon || "🔌"} ${shortName(usbs[3].name)}` : "🔌 USB-C",   tip: usbs[3] ? `${usbs[3].portLabel} · ${usbs[3].name}` : "Arka USB-C (Boş)" },
      };

      let changed = false;
      for (const c of this.portCallouts) {
        const info = slotInfo[c.id];
        if (!info) continue;
        if (c.occupied !== info.occ || c.label !== info.txt) changed = true;
        c.occupied = info.occ;
        c.label = info.txt;
        c.tooltipText = info.tip;
        c.el.className = "abra-port-tag " + (info.occ ? "occupied" : "empty");
        c.el.title = `${info.tip}${info.occ ? " · TAKILI" : " · Boş"}`;
        c.el.innerHTML = `<i class="pt-dot"></i><span>${info.txt}</span>`;
        if (this.portPlugs[c.id]) {
          this.portPlugs[c.id].visible = info.occ;
        }
      }
      if (changed) {
        this._pinsDirty = true;
        this._wake();
      }
    }

    _loadRealPhotoTextures() {
      const loader = new THREE.TextureLoader();
      const applyTex = (url, mat) => {
        loader.load(`${ASSET_PREFIX}${url}${TEX_V}`, (tex) => {
          tex.anisotropy = 4;
          if (THREE.sRGBEncoding) tex.encoding = THREE.sRGBEncoding;
          mat.map = tex;
          mat.needsUpdate = true;
          this._wake();
        });
      };

      // Static photo-mapped faces
      applyTex("abra_tex_lid.png",   this.outerLidMat);
      applyTex("abra_tex_rear.png",  this.rearMat);
      applyTex("abra_tex_left.png",  this.leftMat);
      applyTex("abra_tex_right.png", this.rightMat);

      // Dynamic Top Deck (supports real-time RGB key color re-tinting + emissive key glow!)
      const deckImg = new Image();
      deckImg.onload = () => {
        this.origDeckImg = deckImg;
        this._renderDeckWithRgb(this.rgbColor);
      };
      deckImg.src = `${ASSET_PREFIX}abra_tex_deck.png${TEX_V}`;

      // Dynamic Screen Face (supports real-time Windows brightness dimming on screen panel only!)
      const scrImg = new Image();
      scrImg.onload = () => {
        this.origScreenImg = scrImg;
        this._refreshScreen();
      };
      scrImg.src = `${ASSET_PREFIX}abra_tex_screen.png${TEX_V}`;

      // Underside Real Photo (punches subtle alpha through the real dark louver slots so real 3D fans spin visibly behind!)
      const botImg = new Image();
      botImg.onload = () => {
        this.origBottomImg = botImg;
        this._renderBottomWithFanSlots();
      };
      botImg.src = `${ASSET_PREFIX}abra_tex_bottom.png${TEX_V}`;
    }

    _renderDeckWithRgb(hex, brightness = this.rgbBrightness, power = this.rgbPower) {
      if (!this.origDeckImg || !this.deckCanvas) return;
      const lvl = power ? Math.max(0, Math.min(4, Number(brightness ?? 4))) : 0;
      const key = `${(hex || "#00e664").toLowerCase()}|${lvl}`;
      if (key === this._lastDeckKey) return;
      this._lastDeckKey = key;

      const w = this.deckCanvas.width, h = this.deckCanvas.height;
      const ctx = this.deckCanvas.getContext("2d");
      const eCtx = this.deckEmissiveCanvas.getContext("2d");

      ctx.drawImage(this.origDeckImg, 0, 0, w, h);
      const srcData = ctx.getImageData(0, 0, w, h);
      const d = srcData.data;
      const emData = eCtx.createImageData(w, h);
      const e = emData.data;

      const intensity = lvl / 4.0;
      const recolor = lvl === 0 || (hex && hex.toLowerCase() !== "#00e664");
      const target = hexToRgb(hex);

      for (let i = 0; i < d.length; i += 4) {
        const r = d[i], g = d[i + 1], b = d[i + 2];
        const greenExcess = g - Math.max(r, b);
        if (greenExcess > 14) {
          const strength = Math.min(1, greenExcess / 95);
          const lum = Math.min(1, (g / 255) * 1.25);
          let nr = r, ng = g, nb = b;
          if (lvl === 0) {
            // Physically turned off: mute neon green glow into matte dark keycap plastic!
            const dark = Math.round(24 + lum * 18);
            nr = Math.round(r * (1 - strength) + dark * strength);
            ng = Math.round(g * (1 - strength) + dark * strength);
            nb = Math.round(b * (1 - strength) + dark * strength);
            d[i] = nr; d[i + 1] = ng; d[i + 2] = nb;
          } else if (recolor) {
            nr = Math.round(r * (1 - strength) + target.r * lum * strength);
            ng = Math.round(g * (1 - strength) + target.g * lum * strength);
            nb = Math.round(b * (1 - strength) + target.b * lum * strength);
            d[i] = nr; d[i + 1] = ng; d[i + 2] = nb;
          }
          e[i]     = Math.round(nr * strength * intensity);
          e[i + 1] = Math.round(ng * strength * intensity);
          e[i + 2] = Math.round(nb * strength * intensity);
          e[i + 3] = 255;
        } else {
          e[i] = 0; e[i + 1] = 0; e[i + 2] = 0; e[i + 3] = 255;
        }
      }

      ctx.putImageData(srcData, 0, 0);
      eCtx.putImageData(emData, 0, 0);
      this.deckTex.needsUpdate = true;
      this.deckEmissiveTex.needsUpdate = true;
      if (this.deckMat) {
        this.deckMat.emissiveIntensity = lvl === 0 ? 0.0 : (0.55 + intensity * 1.45);
      }
      this._wake();
    }

    applyHardwareProfile(profile) {
      if (!profile || !profile.textures) return;
      const tex = profile.textures;
      const loader = new THREE.TextureLoader();
      const loadMat = (url, mat) => {
        if (!url || !mat) return;
        loader.load(url, (t) => {
          t.anisotropy = 8;
          if (THREE.sRGBEncoding) t.encoding = THREE.sRGBEncoding;
          mat.map = t;
          mat.needsUpdate = true;
        });
      };
      if (!profile.isBuiltInAbra) {
        if (tex.lid)   loadMat(tex.lid,   this.outerLidMat);
        if (tex.rear)  loadMat(tex.rear,  this.rearMat);
        if (tex.left)  loadMat(tex.left,  this.leftMat);
        if (tex.right) loadMat(tex.right, this.rightMat);
        if (tex.screen) {
          const im = new Image();
          im.crossOrigin = "anonymous";
          im.onload = () => { this.origScreenImg = im; this._refreshScreen(); };
          im.src = tex.screen;
        }
        if (tex.deck) {
          const im = new Image();
          im.crossOrigin = "anonymous";
          im.onload = () => { this.origDeckImg = im; this._lastDeckKey = ""; this._renderDeckWithRgb(this.rgbColor); };
          im.src = tex.deck;
        }
        if (tex.bottom) {
          const im = new Image();
          im.crossOrigin = "anonymous";
          im.onload = () => { this.origBottomImg = im; this._renderBottomWithFanSlots(); };
          im.src = tex.bottom;
        }
      }
    }

    applyLiveMirror(m) {
      if (!m) return;
      let visualChanged = false;
      if (typeof m.brightness === "number" && m.brightness !== this.screenState.brightness) {
        this.screenState.brightness = m.brightness;
        this._refreshScreen();
        visualChanged = true;
      }
      if (m.fanMode && m.fanMode !== this.fanMode) {
        this.setFanModeVisual(m.fanMode);
        visualChanged = true;
      }
      if (m.laptopKbd) {
        const k = m.laptopKbd;
        const nextCol = k.color || this.rgbColor;
        const nextBr = typeof k.brightness === "number" ? k.brightness : this.rgbBrightness;
        const nextPwr = k.power !== false;
        const nextMode = k.mode || "static";
        this.rgbMode = nextMode;
        if (nextCol !== this.rgbColor || nextBr !== this.rgbBrightness || nextPwr !== this.rgbPower) {
          this.rgbColor = nextCol;
          this.rgbBrightness = nextBr;
          this.rgbPower = nextPwr;
          this._renderDeckWithRgb(nextCol, nextBr, nextPwr);
          if (this.wrapper && nextPwr && nextBr > 0) {
            this.wrapper.style.setProperty("--abra-glow", nextCol);
          }
          visualChanged = true;
        }
      }

      const leds = m.portLeds || {};
      const ledSig = `${!!m.webcamActive}|${!!m.batteryPlugged}|${m.touchpadEnabled !== false}|${!!leds.rj45}|${!!leds.hdmi}|${!!leds.minidp}|${!!leds.usbc}|${!!leds.usb_left}|${!!leds.usb_right_1}|${!!leds.usb_right_2}|${!!leds.audio_jack}|${!!leds.sd_card}`;
      if (ledSig !== this._lastPortLedSig) {
        this._lastPortLedSig = ledSig;
        if (this.camLedMat) this.camLedMat.opacity = m.webcamActive ? 0.96 : 0.0;
        if (this.chargeLedMat) this.chargeLedMat.opacity = m.batteryPlugged ? 0.92 : 0.0;
        if (this.tpLedMat) this.tpLedMat.opacity = m.touchpadEnabled === false ? 0.95 : 0.0;
        if (this.rj45LedMat) this.rj45LedMat.opacity = leds.rj45 ? 0.95 : 0.0;
        if (this.hdmiLedMat) this.hdmiLedMat.opacity = leds.hdmi ? 0.95 : 0.0;
        if (this.dpLedMat) this.dpLedMat.opacity = leds.minidp ? 0.95 : 0.0;
        if (this.usbcLedMat) this.usbcLedMat.opacity = leds.usbc ? 0.95 : 0.0;
        if (this.usbLeftLedMat) this.usbLeftLedMat.opacity = leds.usb_left ? 0.95 : 0.0;
        if (this.usbRight1LedMat) this.usbRight1LedMat.opacity = leds.usb_right_1 ? 0.95 : 0.0;
        if (this.usbRight2LedMat) this.usbRight2LedMat.opacity = leds.usb_right_2 ? 0.95 : 0.0;
        if (this.jackLedMat) this.jackLedMat.opacity = leds.audio_jack ? 0.95 : 0.0;
        if (this.sdLedMat) this.sdLedMat.opacity = leds.sd_card ? 0.95 : 0.0;
        // Also immediately sync 3D plug visibility from live mirror portLeds!
        for (const pid of ["dc_in", "rj45", "hdmi", "usbc", "minidp", "usb_left", "audio_jack", "usb_right_1", "usb_right_2", "sd_card"]) {
          if (this.portPlugs[pid]) this.portPlugs[pid].visible = !!leds[pid];
        }
        this._pinsDirty = true;
        visualChanged = true;
      }

      this.liveFlags = {
        webcamActive: !!m.webcamActive,
        batteryPlugged: !!m.batteryPlugged,
        touchpadEnabled: m.touchpadEnabled !== false,
        capsLock: !!m.capsLock,
        winKeyLock: !!m.winKeyLock,
      };
      if (visualChanged) this._wake();

      // Dynamically update 3D Port pin tags with real occupied port counts!
      if (this.pins && this.pins.length) {
        const rearCnt = (leds.dc_in ? 1 : 0) + (leds.hdmi ? 1 : 0) + (leds.minidp ? 1 : 0) + (leds.rj45 ? 1 : 0);
        const usbCnt = Number(m.usbCount || 0);
        for (const p of this.pins) {
          const tag = p.el.querySelector(".abra-hs-tag");
          if (!tag) continue;
          if (p.short === "Arka Portlar") {
            tag.textContent = `📡 Arka Portlar${rearCnt > 0 ? ` · ${rearCnt} Takılı` : ""}`;
          } else if (p.short === "USB 3.2 & SD") {
            tag.textContent = `🔌 USB${usbCnt > 0 ? ` · ${usbCnt} Takılı` : " & SD"}`;
          }
        }
      }

      if (this.liveHud) {
        const pills = [];
        pills.push(`<span class="lh-pill" style="border-color:${this.rgbPower && this.rgbBrightness > 0 ? this.rgbColor : 'rgba(255,255,255,0.14)'};"><i style="background:${this.rgbPower && this.rgbBrightness > 0 ? this.rgbColor : '#444'};"></i>Klavye ${this.rgbPower && this.rgbBrightness > 0 ? `${Math.round(this.rgbBrightness * 25)}%` : "Kapalı"}</span>`);
        if (m.refreshHz) pills.push(`<span class="lh-pill">${m.refreshHz}Hz · %${m.brightness ?? 85}</span>`);
        if (m.cpuTempC != null || m.gpuTempC != null) {
          const cT = m.cpuTempC != null ? `CPU ${Math.round(m.cpuTempC)}°C` : "";
          const gT = m.gpuTempC != null ? `GPU ${Math.round(m.gpuTempC)}°C` : "";
          const mxT = Math.max(Number(m.cpuTempC || 0), Number(m.gpuTempC || 0));
          const tCls = mxT >= 85 ? "warn" : (mxT >= 72 ? "warn" : "hot");
          pills.push(`<span class="lh-pill ${tCls} clickable" data-hud-part="fans">🌡️ ${[cT, gT].filter(Boolean).join(" · ")}</span>`);
        }
        if (typeof m.volume === "number") pills.push(`<span class="lh-pill">${m.muted ? "🔇 Sessiz" : `🔊 %${m.volume}`}</span>`);
        if (typeof m.portsOccupied === "number") {
          pills.push(`<span class="lh-pill hot clickable" data-hud-part="ports">🔌 ${m.portsOccupied} Port Takılı</span>`);
        }
        if (m.webcamActive) pills.push(`<span class="lh-pill hot">📷 Kamera Açık</span>`);
        if (m.micActive) pills.push(`<span class="lh-pill hot">🎙️ Mic Aktif</span>`);
        if (m.winKeyLock) pills.push(`<span class="lh-pill warn">🔒 Win Kilit</span>`);
        if (m.touchpadEnabled === false) pills.push(`<span class="lh-pill warn">👆 Touchpad Kapalı</span>`);
        if (m.capsLock) pills.push(`<span class="lh-pill">CAPS</span>`);
        const nextHtml = pills.join("");
        if (nextHtml !== this._lastHudHtml) {
          this._lastHudHtml = nextHtml;
          this.liveHud.innerHTML = nextHtml;
          this.liveHud.querySelectorAll("[data-hud-part]").forEach((el) => {
            el.addEventListener("click", (ev) => {
              ev.stopPropagation();
              this.setCameraPreset("rear");
              this._selectPart(el.dataset.hudPart, null);
            });
          });
        }
      }
    }

    _refreshScreen() {
      if (!this.screenCanvas || !this.screenTex) return;
      const ctx = this.screenCanvas.getContext("2d");
      const w = this.screenCanvas.width, h = this.screenCanvas.height;
      if (this.origScreenImg) {
        ctx.drawImage(this.origScreenImg, 0, 0, w, h);
      } else {
        ctx.fillStyle = "#080b0a";
        ctx.fillRect(0, 0, w, h);
      }
      // Dim ONLY the active 15.6" IPS panel area (keeps top webcam bar & bottom MONSTER chin crisp!)
      const bright = Math.max(0.22, Math.min(1.0, (this.screenState.brightness ?? 92) / 100));
      if (bright < 0.94) {
        ctx.fillStyle = `rgba(0, 0, 0, ${((1 - bright) * 0.68).toFixed(3)})`;
        ctx.fillRect(w * 0.015, h * 0.045, w * 0.97, h * 0.865);
      }
      this.screenTex.needsUpdate = true;
      this._wake();
    }

    _renderBottomWithFanSlots() {
      if (!this.origBottomImg || !this.botCanvas) return;
      const w = this.botCanvas.width, h = this.botCanvas.height;
      const ctx = this.botCanvas.getContext("2d");
      ctx.drawImage(this.origBottomImg, 0, 0, w, h);
      const imgData = ctx.getImageData(0, 0, w, h);
      const d = imgData.data;

      // In the left & right fan intake mesh rectangles, make the deepest dark gaps semi-transparent so the real 3D fans spin visibly inside!
      const isFanMeshPixel = (x, y) => {
        if (y < h * 0.07 || y > h * 0.41) return false;
        const inLeftBay  = x >= w * 0.06 && x <= w * 0.27;
        const inRightBay = x >= w * 0.72 && x <= w * 0.94;
        return inLeftBay || inRightBay;
      };

      for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
          if (!isFanMeshPixel(x, y)) continue;
          const idx = (y * w + x) * 4;
          const lum = (d[idx] + d[idx + 1] + d[idx + 2]) / 3;
          if (lum < 28) {
            d[idx + 3] = 105; // Peek-through slot showing live spinning blades behind!
          }
        }
      }
      ctx.putImageData(imgData, 0, 0);
      this.botTex.needsUpdate = true;
      this._wake();
    }

    // Floating 3D-tracked interactive hardware hotspots (with real 3D raycast occlusion so pins NEVER bleed through!)
    _build3DPins() {
      const specs = [
        { part: "webcam",   short: "Kamera",       parent: this.lidPivot,  pos: new THREE.Vector3( 0.00, 2.24,  0.04), normal: new THREE.Vector3( 0,  0,  1) },
        { part: "display",  short: "144Hz Ekran",  parent: this.lidPivot,  pos: new THREE.Vector3( 0.00, 1.18,  0.04), normal: new THREE.Vector3( 0,  0,  1) },
        { part: "chassis",  short: "Monster Kapak",parent: this.lidPivot,  pos: new THREE.Vector3( 0.00, 1.48, -0.04), normal: new THREE.Vector3( 0,  0, -1) },
        { part: "keyboard", short: "RGB Klavye",   parent: this.modelRoot, pos: new THREE.Vector3( 0.00, 0.10, -0.08), normal: new THREE.Vector3( 0,  1,  0) },
        { part: "touchpad", short: "Touchpad",     parent: this.modelRoot, pos: new THREE.Vector3(-0.27, 0.10,  0.84), normal: new THREE.Vector3( 0,  1,  0) },
        { part: "power",    short: "Güç",          parent: this.modelRoot, pos: new THREE.Vector3( 1.28, 0.10, -0.94), normal: new THREE.Vector3( 0,  1,  0) },
        { part: "fans",     short: "Alt Fanlar",   parent: this.modelRoot, pos: new THREE.Vector3( 0.00,-0.10, -0.45), normal: new THREE.Vector3( 0, -1,  0) },
        { part: "ports",    short: "Arka Portlar", parent: this.modelRoot, pos: new THREE.Vector3( 0.00, 0.01, -1.24), normal: new THREE.Vector3( 0,  0, -1) },
        { part: "speakers", short: "Ses & Jak",    parent: this.modelRoot, pos: new THREE.Vector3(-1.82, 0.01,  0.48), normal: new THREE.Vector3(-1,  0,  0) },
        { part: "ports",    short: "USB 3.2 & SD", parent: this.modelRoot, pos: new THREE.Vector3( 1.82, 0.01,  0.22), normal: new THREE.Vector3( 1,  0,  0) },
      ];

      this.pins = specs.map((sp) => {
        const meta = PART_META[sp.part] || PART_META.chassis;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "abra-hotspot" + (sp.part === this.activePart ? " active" : "");
        btn.dataset.part = sp.part;
        btn.title = `${meta.icon} ${meta.title}`;
        btn.innerHTML = `
          <span class="abra-hs-pulse"></span>
          <span class="abra-hs-dot"></span>
          <span class="abra-hs-tag">${meta.icon} ${sp.short}</span>
        `;
        btn.addEventListener("pointerdown", (e) => e.stopPropagation());
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          const ax = parseFloat(btn.style.left) || (this.wrapper.clientWidth * 0.5);
          const ay = parseFloat(btn.style.top) || (this.wrapper.clientHeight * 0.5);
          this._selectPart(sp.part, { x: ax, y: ay, from3D: true });
        });
        btn.addEventListener("pointerenter", () => {
          if (this.tooltip) this.tooltip.classList.add("hidden");
        });
        this.pinLayer.appendChild(btn);
        return { ...sp, el: btn };
      });
    }

    _selectPart(partKey, anchor = null) {
      this.activePart = partKey;
      this.pins.forEach((p) => p.el.classList.toggle("active", p.part === partKey));
      if (this.onSelectPart) {
        this.onSelectPart(partKey, PART_META[partKey] || PART_META.chassis, anchor);
      }
    }

    _updatePinsProjection() {
      if (!this.pins.length) return;
      const w = this.wrapper.clientWidth || 1;
      const h = this.wrapper.clientHeight || 1;
      const vPos = new THREE.Vector3();
      const vNorm = new THREE.Vector3();
      const camDir = new THREE.Vector3();
      const rayDir = new THREE.Vector3();
      const normMat = new THREE.Matrix3();

      this.pivot.updateMatrixWorld(true);

      for (const p of this.pins) {
        vPos.copy(p.pos).applyMatrix4(p.parent.matrixWorld);
        normMat.getNormalMatrix(p.parent.matrixWorld);
        vNorm.copy(p.normal).applyMatrix3(normMat).normalize();

        camDir.subVectors(this.camera.position, vPos);
        const pinDist = camDir.length();
        camDir.divideScalar(Math.max(0.0001, pinDist));
        const facing = vNorm.dot(camDir);

        if (facing <= 0.16) {
          p.el.style.opacity = "0";
          p.el.style.pointerEvents = "none";
          continue;
        }

        // True 3D occlusion check: hide pins physically hidden behind lid or base!
        rayDir.copy(camDir).negate();
        this.pinRaycaster.set(this.camera.position, rayDir);
        this.pinRaycaster.far = Math.max(0.1, pinDist - 0.14);
        if (this.pinRaycaster.intersectObjects(this.occluders, false).length > 0) {
          p.el.style.opacity = "0";
          p.el.style.pointerEvents = "none";
          continue;
        }

        vPos.project(this.camera);
        if (vPos.z > 1) {
          p.el.style.opacity = "0";
          p.el.style.pointerEvents = "none";
          continue;
        }

        const sx = (vPos.x * 0.5 + 0.5) * w;
        const sy = (-vPos.y * 0.5 + 0.5) * h;
        const fade = Math.min(1, (facing - 0.14) / 0.28);
        p.el.style.left = `${sx.toFixed(1)}px`;
        p.el.style.top = `${sy.toFixed(1)}px`;
        p.el.style.opacity = fade.toFixed(2);
        p.el.style.pointerEvents = fade > 0.35 ? "auto" : "none";
      }

      // Project 3D Floating Port Status Callouts (occupied ports always glow clearly in 360° POV!)
      for (const c of this.portCallouts) {
        const showThis =
          this.portOverlayMode === "all" ||
          (this.portOverlayMode === "occupied" && c.occupied);
        if (!showThis) {
          c.el.style.opacity = "0";
          c.el.style.pointerEvents = "none";
          continue;
        }
        vPos.copy(c.pos).applyMatrix4(c.parent.matrixWorld);
        normMat.getNormalMatrix(c.parent.matrixWorld);
        vNorm.copy(c.normal).applyMatrix3(normMat).normalize();

        camDir.subVectors(this.camera.position, vPos);
        const pDist = camDir.length();
        camDir.divideScalar(Math.max(0.0001, pDist));
        const facing = vNorm.dot(camDir);
        // Allow slight oblique visibility (facing > 0.06) so user sees plugged side ports even from 3/4 POV!
        if (facing <= 0.06) {
          c.el.style.opacity = "0";
          c.el.style.pointerEvents = "none";
          continue;
        }

        rayDir.copy(camDir).negate();
        this.pinRaycaster.set(this.camera.position, rayDir);
        this.pinRaycaster.far = Math.max(0.1, pDist - 0.18);
        if (this.pinRaycaster.intersectObjects(this.occluders, false).length > 0) {
          c.el.style.opacity = "0";
          c.el.style.pointerEvents = "none";
          continue;
        }

        vPos.project(this.camera);
        if (vPos.z > 1) {
          c.el.style.opacity = "0";
          c.el.style.pointerEvents = "none";
          continue;
        }

        const sx = (vPos.x * 0.5 + 0.5) * w;
        const sy = (-vPos.y * 0.5 + 0.5) * h;
        const fade = Math.min(1, (facing - 0.05) / 0.25);
        c.el.style.left = `${sx.toFixed(1)}px`;
        c.el.style.top = `${sy.toFixed(1)}px`;
        c.el.style.opacity = (c.occupied ? fade : fade * 0.72).toFixed(2);
        c.el.style.pointerEvents = fade > 0.25 ? "auto" : "none";
      }
    }

    _bindEvents() {
      const dom = this.renderer.domElement;
      let dragging = false;
      let startX = 0, startY = 0, moved = 0;
      const activePointers = new Map();
      let lastPinchDist = 0;

      dom.addEventListener("pointerdown", (e) => {
        activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (activePointers.size === 2) {
          const pts = Array.from(activePointers.values());
          lastPinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
          dragging = false;
          return;
        }
        dragging = true;
        this._dragging = true;
        this.autoSpin = false;
        this.velX = 0;
        this.velY = 0;
        startX = e.clientX;
        startY = e.clientY;
        moved = 0;
        dom.style.cursor = "grabbing";
        try { dom.setPointerCapture(e.pointerId); } catch {}
        this._wake();
      });

      dom.addEventListener("pointermove", (e) => {
        if (activePointers.has(e.pointerId)) {
          activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
        }

        // Two-finger pinch zoom on mobile!
        if (activePointers.size === 2) {
          const pts = Array.from(activePointers.values());
          const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
          if (lastPinchDist > 0) {
            const delta = lastPinchDist - dist;
            this.targetZoom = Math.max(2.6, Math.min(7.8, this.targetZoom + delta * 0.012));
            this._wake();
          }
          lastPinchDist = dist;
          return;
        }

        const rect = dom.getBoundingClientRect();
        this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

        if (dragging) {
          const dx = e.clientX - startX;
          const dy = e.clientY - startY;
          moved += Math.hypot(dx, dy);
          startX = e.clientX;
          startY = e.clientY;
          // Free 360° x 360° rotation with smooth momentum!
          this.targetRotY += dx * 0.0095;
          this.targetRotX += dy * 0.0095;
          this.velY = dx * 0.0045;
          this.velX = dy * 0.0045;
          if (moved > 8) this.container.dispatchEvent(new CustomEvent("abra-drag-start"));
          if (this.tooltip) this.tooltip.classList.add("hidden");
          this._wake();
        } else {
          const nowMs = performance.now();
          if (nowMs - this._lastHoverMs >= 65) {
            this._lastHoverMs = nowMs;
            this._updateHover(e.clientX - rect.left, e.clientY - rect.top);
          }
        }
      });

      const endPointer = (e) => {
        activePointers.delete(e.pointerId);
        if (activePointers.size < 2) lastPinchDist = 0;
        if (!dragging) return;
        dragging = false;
        this._dragging = false;
        dom.style.cursor = "grab";
        try { dom.releasePointerCapture(e.pointerId); } catch {}
        if (moved < 7) {
          this.velX = 0;
          this.velY = 0;
          const rect = dom.getBoundingClientRect();
          this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
          this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
          const hit = this._pickPart();
          if (hit) this._selectPart(hit, { x: e.clientX - rect.left, y: e.clientY - rect.top, from3D: true });
          else this.container.dispatchEvent(new CustomEvent("abra-drag-start"));
        }
        this._wake();
      };

      dom.addEventListener("pointerup", endPointer);
      dom.addEventListener("pointercancel", endPointer);

      dom.addEventListener("pointerleave", () => {
        if (this.tooltip) this.tooltip.classList.add("hidden");
      });

      dom.addEventListener("dblclick", () => {
        this.setCameraPreset("front");
      });

      dom.addEventListener("wheel", (e) => {
        e.preventDefault();
        this.targetZoom = Math.max(3.2, Math.min(10.5, this.targetZoom + e.deltaY * 0.0042));
        this._wake();
      }, { passive: false });

      window.addEventListener("resize", () => this.resize());
    }

    resize() {
      if (!this.container || !this.renderer) return;
      const w = Math.max(240, this.container.clientWidth || 720);
      const h = Math.max(220, this.container.clientHeight || 520);
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(w, h);
      this._pinsDirty = true;
      this._wake();
    }

    _pickHit() {
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const vis = this.interactives.filter((o) => {
        let cur = o;
        while (cur) { if (!cur.visible) return false; cur = cur.parent; }
        return true;
      });
      const hits = this.raycaster.intersectObjects(vis, false);
      return hits.length > 0 ? hits[0].object : null;
    }

    _pickPart() {
      const obj = this._pickHit();
      return obj ? (obj.userData.partKey || null) : null;
    }

    _updateHover(lx, ly) {
      const obj = this._pickHit();
      const part = obj ? (obj.userData.partKey || null) : null;
      const portId = obj ? (obj.userData.portId || null) : null;
      this.renderer.domElement.style.cursor = part ? "pointer" : "grab";
      if (this.tooltip) {
        if (portId) {
          const pc = this.portCallouts.find((x) => x.id === portId);
          this.tooltip.innerHTML = `<strong>${pc ? pc.label : "🔌 Takılı Port"}</strong><span>● TAKILI · ${pc ? pc.tooltipText : "Tıkla ve yönet"}</span>`;
          this.tooltip.style.left = `${Math.min(this.container.clientWidth - 235, Math.max(12, lx + 16))}px`;
          this.tooltip.style.top = `${Math.max(12, ly - 16)}px`;
          this.tooltip.classList.remove("hidden");
        } else if (part && PART_META[part]) {
          const m = PART_META[part];
          this.tooltip.innerHTML = `<strong>${m.icon} ${m.title}</strong><span>Tıkla ve kontrol et</span>`;
          this.tooltip.style.left = `${Math.min(this.container.clientWidth - 235, Math.max(12, lx + 16))}px`;
          this.tooltip.style.top = `${Math.max(12, ly - 16)}px`;
          this.tooltip.classList.remove("hidden");
        } else {
          this.tooltip.classList.add("hidden");
        }
      }
    }

    setCameraPreset(preset) {
      this.autoSpin = false;
      this.velX = 0;
      this.velY = 0;
      if (preset === "front") { this.targetRotY = -0.42;          this.targetRotX =  0.28; this.targetZoom = 6.95; }
      if (preset === "left")  { this.targetRotY =  0.72;          this.targetRotX =  0.26; this.targetZoom = 6.80; }
      if (preset === "right") { this.targetRotY = -0.78;          this.targetRotX =  0.26; this.targetZoom = 6.80; }
      if (preset === "fans" || preset === "bottom") {
        this.targetRotY = 0.0; this.targetRotX = -1.48; this.targetZoom = 6.75;
      }
      if (preset === "kb")    { this.targetRotY =  0.0;           this.targetRotX =  0.94; this.targetZoom = 5.45; }
      if (preset === "rear")  { this.targetRotY =  Math.PI;       this.targetRotX =  0.14; this.targetZoom = 6.55; }
      if (preset === "lid")   { this.targetRotY =  Math.PI - 0.38;this.targetRotX =  0.22; this.targetZoom = 7.15; }
      if (preset === "spin")  { this.autoSpin = true; this.targetRotX = 0.26; this.targetZoom = 6.95; }
      this._wake();
    }

    setPaused(paused) {
      this._paused = !!paused;
      if (this._paused) {
        if (this._rafId) { cancelAnimationFrame(this._rafId); this._rafId = 0; }
        if (this._idleTimer) { clearTimeout(this._idleTimer); this._idleTimer = 0; }
      } else {
        this._pinsDirty = true;
        this._wake();
      }
    }

    _wake() {
      this._dirty = true;
      if (this._paused || document.hidden) return;
      if (this._idleTimer) { clearTimeout(this._idleTimer); this._idleTimer = 0; }
      if (!this._rafId) {
        this._rafId = requestAnimationFrame((ts) => this._animate(ts));
      }
    }

    setFanModeVisual(mode) {
      const m = String(mode || "gaming").toLowerCase();
      this.fanMode = m;
      let col = "#00e664";
      if (m === "office") { this.fanSpeed = 0.11; col = "#38bdf8"; }
      else if (m === "turbo") { this.fanSpeed = 0.68; col = "#ff4d6d"; }
      else { this.fanSpeed = 0.28; col = "#00e664"; }
      if (this.wrapper) {
        this.wrapper.style.setProperty("--abra-glow", col);
        this.wrapper.dataset.fanMode = m;
      }
      this._wake();
    }

    setKeyboardRgbVisual(hex, brightness, power) {
      if (hex) this.rgbColor = hex;
      if (typeof brightness === "number") this.rgbBrightness = brightness;
      if (typeof power === "boolean") this.rgbPower = power;
      this._renderDeckWithRgb(this.rgbColor, this.rgbBrightness, this.rgbPower);
      if (this.wrapper && this.rgbPower && this.rgbBrightness > 0) {
        this.wrapper.style.setProperty("--abra-glow", this.rgbColor);
      }
      this._wake();
    }

    updateLiveState(st) {
      Object.assign(this.screenState, st || {});
      this._refreshScreen();
    }

    _animate(ts = performance.now()) {
      this._rafId = 0;
      if (this._paused || document.hidden) return;

      // Cap active animation cleanly (~36 FPS during drag/lerp, ~28 FPS autoSpin) for cool, silent fans!
      const minStep = this.autoSpin ? 34 : 26;
      if (this._lastFrameMs && (ts - this._lastFrameMs) < minStep) {
        this._rafId = requestAnimationFrame((t) => this._animate(t));
        return;
      }
      this._lastFrameMs = ts;

      let moving = false;
      if (this.autoSpin) {
        this.targetRotY += 0.015;
        moving = true;
      } else if (Math.abs(this.velY) > 0.0004 || Math.abs(this.velX) > 0.0004) {
        this.targetRotY += this.velY;
        this.targetRotX += this.velX;
        this.velY *= 0.88;
        this.velX *= 0.88;
        moving = true;
      } else {
        this.velY = 0;
        this.velX = 0;
      }

      const dY = this.targetRotY - this.rotY;
      const dX = this.targetRotX - this.rotX;
      const dZ = this.targetZoom - this.zoom;
      if (Math.abs(dY) > 0.0008 || Math.abs(dX) > 0.0008 || Math.abs(dZ) > 0.003) {
        this.rotY += dY * 0.18;
        this.rotX += dX * 0.18;
        this.zoom += dZ * 0.18;
        moving = true;
        this._pinsDirty = true;
      } else {
        this.rotY = this.targetRotY;
        this.rotX = this.targetRotX;
        this.zoom = this.targetZoom;
      }

      // Check if underside fans are actually facing the user (normalize rotX into [-PI, PI])
      const normX = Math.atan2(Math.sin(this.rotX), Math.cos(this.rotX));
      const fansVisible = normX < -0.55 || normX > 2.35;
      const breathing = !!(this.deckMat && this.rgbPower && this.rgbBrightness > 0 && this.rgbMode === "breathe");

      if (fansVisible) {
        this.fans.forEach((f, idx) => {
          f.rotation.y += (idx === 0 ? this.fanSpeed : -this.fanSpeed) * 1.4;
        });
      }
      if (breathing) {
        this._clockPhase += 0.09;
        const baseI = 0.55 + (this.rgbBrightness / 4.0) * 1.45;
        this.deckMat.emissiveIntensity = baseI * (0.45 + 0.55 * (0.5 + 0.5 * Math.sin(this._clockPhase)));
      }

      this.pivot.rotation.y = this.rotY;
      this.pivot.rotation.x = this.rotX;
      this.camera.position.z = this.zoom;

      this.renderer.render(this.scene, this.camera);
      if (this._pinsDirty) {
        this._updatePinsProjection();
        this._pinsDirty = false;
      }
      this._dirty = false;

      // Smart Zero-CPU Sleep:
      // 1) Actively dragging/spinning/lerping -> keep rAF running
      // 2) Settled, but fans visible or breathing RGB -> ultra-light 10 FPS idle tick (~0.4% CPU)
      // 3) Settled on front/lid/keyboard -> COMPLETE SLEEP (0 FPS, 0.0% CPU & GPU!)
      if (moving || this._dragging || this.autoSpin) {
        this._rafId = requestAnimationFrame((t) => this._animate(t));
      } else if (fansVisible || breathing) {
        this._idleTimer = setTimeout(() => this._wake(), 100);
      }
    }
  }

  window.AbraA5V204Viewer = AbraA5V204Viewer;
  window.ABRA_PART_META = PART_META;
})();

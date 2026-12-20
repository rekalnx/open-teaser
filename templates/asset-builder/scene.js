// HALDE: a fictional speaker, built to produce a product asset pack (stills and short clips).
// One scene, many camera "shots"; `poseAt(t)` reads only t and the shot variable.

export function createScene(THREE, { aspect, shot, transparent, colorway }) {
  const scene = new THREE.Scene();
  const ground = colorway === "sand" ? "#d9d2c5" : "#0b0c0e";
  scene.background = transparent ? null : new THREE.Color(colorway === "sand" ? "#b8b0a2" : "#020203");
  scene.environment = studioEnvironment(THREE);
  scene.environmentIntensity = 0.9;

  const camera = new THREE.PhysicalCamera(30, aspect, 0.01, 100);

  // ---------- materials ----------
  const knitCol = colorway === "sand" ? "#b9ad99" : "#2a2c30";
  const metalCol = colorway === "sand" ? "#d8d4cc" : "#8b8f96";
  const fabric = new THREE.MeshPhysicalMaterial({
    color: knitCol,
    roughness: 0.92,
    sheen: 1,
    sheenRoughness: 0.55,
    sheenColor: new THREE.Color(colorway === "sand" ? "#fff4e0" : "#9aa3b5"),
    normalMap: knitNormal(THREE),
    normalScale: new THREE.Vector2(1.3, 1.3),
  });
  fabric.normalMap.repeat.set(44, 58);
  const alu = new THREE.MeshPhysicalMaterial({
    color: metalCol,
    metalness: 1,
    roughness: 0.32,
    anisotropy: 0.85,
    anisotropyMap: concentricAniso(THREE),
    normalMap: grooveNormal(THREE),
    normalScale: new THREE.Vector2(0.18, 0.18),
  });
  const aluEdge = new THREE.MeshPhysicalMaterial({ color: metalCol, metalness: 1, roughness: 0.18 });
  const rubber = new THREE.MeshStandardMaterial({ color: "#111214", roughness: 0.75 });
  const ringCol = new THREE.Color("#ff6a1a");
  const ringMat = new THREE.MeshStandardMaterial({ color: "#1a1410", emissive: ringCol, emissiveIntensity: 0 });
  // seamless sweep (cyclorama); a cutout keeps only the shadow, on a shadow catcher
  const floorMat = transparent
    ? new THREE.ShadowMaterial({ opacity: 0.55 })
    : new THREE.MeshStandardMaterial({ color: colorway === "sand" ? "#cfc7b8" : "#2a2c31", roughness: 0.95, side: THREE.DoubleSide });

  const product = new THREE.Group();
  scene.add(product);
  const add = (geo, mat, parent = product) => {
    const m = new THREE.Mesh(geo, mat);
    m.castShadow = true;
    m.receiveShadow = true;
    parent.add(m);
    return m;
  };

  // body: fabric barrel, lathed from a profile (radius, height)
  const R = 0.62, H = 1.78;
  const body = [];
  for (let i = 0; i <= 48; i++) {
    const y = 0.06 + (H - 0.06) * (i / 48);
    const bulge = 0.012 * Math.sin(Math.PI * (i / 48));
    body.push(new THREE.Vector2(R + bulge, y));
  }
  add(new THREE.LatheGeometry(body, 160), fabric);
  // rubber foot with fillet
  const foot = [new THREE.Vector2(0, 0), new THREE.Vector2(0.55, 0), new THREE.Vector2(0.6, 0.02), new THREE.Vector2(0.615, 0.06)];
  add(new THREE.LatheGeometry(foot, 160), rubber);
  // aluminium shoulder: fillet from the fabric up to the cap
  const shoulder = [];
  for (let i = 0; i <= 16; i++) {
    const a = (i / 16) * (Math.PI / 2);
    shoulder.push(new THREE.Vector2(R - 0.06 + 0.065 * Math.cos(a), H + 0.065 * Math.sin(a)));
  }
  add(new THREE.LatheGeometry(shoulder, 160), aluEdge);
  // light ring: a thin groove between the shoulder and the cap
  const ring = add(new THREE.TorusGeometry(0.5, 0.012, 24, 200), ringMat);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = H + 0.066;
  // cap: concentric-machined disc
  const cap = add(new THREE.CircleGeometry(0.485, 160), alu);
  cap.rotation.x = -Math.PI / 2;
  cap.position.y = H + 0.067;
  // control dimple and a tiny LED
  const dimple = add(new THREE.SphereGeometry(0.06, 48, 24, 0, Math.PI * 2, 0, Math.PI / 2), aluEdge);
  dimple.scale.y = -0.18;
  dimple.position.set(0, H + 0.0675, 0.3);
  const led = add(new THREE.SphereGeometry(0.008, 16, 8), ringMat);
  led.position.set(0, H + 0.07, 0.4);

  const floor = add(transparent ? flatFloor(THREE) : sweep(THREE), floorMat, scene);
  floor.castShadow = false;

  // ---------- lights ----------
  const key = new THREE.PhysicalSpotLight("#fff1e0", 90);
  key.position.set(-3.2, 5.2, 3.0);
  key.angle = 0.42;
  key.penumbra = 0.7;
  key.radius = 0.9;
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.0002;
  key.shadow.radius = 6;
  key.target.position.set(0, 0.9, 0);
  scene.add(key, key.target);
  const rim = new THREE.PhysicalSpotLight("#cfe0ff", 60);
  rim.position.set(3.6, 3.2, -3.4);
  rim.angle = 0.5;
  rim.penumbra = 0.8;
  rim.radius = 0.6;
  rim.target.position.set(0, 1.0, 0);
  scene.add(rim, rim.target);

  // ---------- shots ----------
  const ease = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2); // power2.inOut
  const clamp = (v) => Math.min(Math.max(v, 0), 1);
  const look = (x, y, z, tx, ty, tz, fov, focus, fstop) => {
    camera.position.set(x, y, z);
    camera.fov = fov;
    camera.lookAt(tx, ty, tz);
    camera.focusDistance = focus ?? camera.position.distanceTo(new THREE.Vector3(tx, ty, tz));
    camera.fStop = fstop ?? 16;
    camera.updateProjectionMatrix();
  };
  const SHOTS = {
    // stills (t ignored)
    hero: () => look(4.0, 3.5, 6.6, 0, 0.9, 0, 24),
    front: () => look(0, 1.05, 8.4, 0, 0.92, 0, 24),
    top: () => look(0.001, 6.2, 0.0, 0, 1.85, 0, 16),
    "macro-fabric": () => look(0.95, 1.05, 0.55, 0.5, 1.0, 0.32, 18, null, 2.2),
    "macro-ring": () => look(0.42, 2.02, 0.78, 0.18, 1.85, 0.42, 20, null, 1.8),
    "macro-cap": () => look(0.0, 2.6, 1.05, 0.0, 1.85, 0.05, 22, null, 3.0),
    silhouette: () => look(0, 1.05, 8.4, 0, 0.92, 0, 24),
    // clips (t in seconds)
    turntable: (t) => {
      const p = ease(clamp(t / 4));
      const a = -0.5 + 0.9 * p;
      look(Math.sin(a) * 6.2, 1.5 + 0.3 * p, Math.cos(a) * 6.2, 0, 0.95, 0, 25);
    },
    "ring-on": (t) => {
      const p = clamp(t / 3);
      look(0.5 - 0.08 * p, 2.08 - 0.03 * p, 0.92 - 0.1 * p, 0.12, 1.85, 0.4, 20, null, 2.0);
    },
    "fabric-pan": (t) => {
      const p = clamp(t / 3);
      look(0.95 - 0.5 * p, 1.2 - 0.25 * p, 0.6 + 0.35 * p, 0.45 - 0.3 * p, 1.05 - 0.2 * p, 0.35 + 0.15 * p, 18, null, 2.4);
    },
  };

  function poseAt(t) {
    (SHOTS[shot] || SHOTS.hero)(t);
    // light ring: off in stills except ring shots; powers on in ring-on
    let glow = shot === "macro-ring" || shot === "hero" || shot === "top" ? 0.9 : 0;
    if (shot === "ring-on") glow = 1.0 * Math.pow(clamp((t - 0.6) / 1.4), 2);
    ringMat.emissiveIntensity = glow;
    if (shot === "silhouette") {
      key.intensity = 0;
      scene.environmentIntensity = 0.02;
      rim.intensity = 420;
      rim.position.set(2.2, 3.6, -3.8);
      rim.angle = 0.6;
    }
    camera.updateMatrixWorld();
    scene.updateMatrixWorld(true);
  }

  return { scene, camera, poseAt };
}

// Floor that bends up into a back wall with no visible horizon.
function sweep(THREE) {
  const g = new THREE.PlaneGeometry(60, 1, 1, 160);
  const pos = g.attributes.position;
  const prof = (k) => {
    // k 0..1 along the profile: floor from z=+25 to z=-5, quarter circle r=5, wall to y=40
    const L1 = 30, L2 = (Math.PI / 2) * 5, L3 = 35, L = L1 + L2 + L3, d = k * L;
    if (d < L1) return [0, 25 - d];
    if (d < L1 + L2) { const a = (d - L1) / 5; return [5 - 5 * Math.cos(a), -5 - 5 * Math.sin(a)]; }
    return [5 + (d - L1 - L2), -10];
  };
  for (let i = 0; i < pos.count; i++) {
    const k = pos.getY(i) + 0.5;
    const [y, z] = prof(1 - k);
    pos.setXYZ(i, pos.getX(i), y, z);
  }
  g.computeVertexNormals();
  return g;
}
function flatFloor(THREE) {
  const g = new THREE.PlaneGeometry(60, 60);
  g.rotateX(-Math.PI / 2);
  return g;
}

// Seamless studio backdrop: soft radial pool of light, falling off to the edges.
function backdrop(THREE, colorway) {
  const c = document.createElement("canvas");
  c.width = 512; c.height = 512;
  const g = c.getContext("2d");
  const sand = colorway === "sand";
  const grad = g.createRadialGradient(256, 300, 10, 256, 300, 420);
  grad.addColorStop(0, sand ? "#e8e2d6" : "#1c1e22");
  grad.addColorStop(0.55, sand ? "#d6cfc1" : "#0e0f12");
  grad.addColorStop(1, sand ? "#bdb5a6" : "#050506");
  g.fillStyle = grad;
  g.fillRect(0, 0, 512, 512);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// Studio: one big overhead softbox, a warm strip left, a cool strip right, dark elsewhere.
function studioEnvironment(THREE) {
  const w = 512, h = 256;
  const px = new Float32Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const u = x / w, v = y / h;
      // overhead strip softbox (not a full dome), two tall side strips, a low bounce card
      const top = Math.exp(-(((u - 0.4) / 0.12) ** 6) - ((v - 0.08) / 0.05) ** 6) * 6;
      const warm = Math.exp(-(((u - 0.13) / 0.045) ** 6) - ((v - 0.36) / 0.2) ** 6) * 7;
      const cool = Math.exp(-(((u - 0.63) / 0.03) ** 6) - ((v - 0.38) / 0.22) ** 6) * 5;
      const card = Math.exp(-(((u - 0.88) / 0.08) ** 4) - ((v - 0.56) / 0.06) ** 4) * 0.8;
      const base = 0.015 + 0.04 * Math.max(0, Math.cos(v * Math.PI)) + card;
      const i = (y * w + x) * 4;
      px[i] = base + top + warm + cool * 0.75;
      px[i + 1] = base + top + warm * 0.88 + cool * 0.88;
      px[i + 2] = base + top + warm * 0.72 + cool;
      px[i + 3] = 1;
    }
  }
  const t = new THREE.DataTexture(px, w, h, THREE.RGBAFormat, THREE.FloatType);
  t.mapping = THREE.EquirectangularReflectionMapping;
  t.needsUpdate = true;
  return t;
}

// Knit: rows of interlocking V loops, as a height field turned into a tangent-space normal map.
function knitNormal(THREE) {
  const n = 256;
  const hgt = new Float32Array(n * n);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const u = x / n, v = y / n;
      const col = u * 8, row = v * 8;
      const cx = col - Math.floor(col) - 0.5;
      const cy = row - Math.floor(row) - 0.5;
      const side = cx < 0 ? -1 : 1;
      const d = Math.abs(cy - side * cx * 0.9 + 0.1);
      const loop = Math.max(0, 1 - d * 4.2) * (1 - Math.abs(cx) * 1.2);
      const fuzz = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
      hgt[y * n + x] = loop + 0.06 * Math.sin(u * 300 + v * 40) + 0.12 * (fuzz - Math.floor(fuzz));
    }
  }
  return heightToNormal(THREE, hgt, n, 2.5, true);
}

// Fine concentric grooves for the machined cap, centred in UV space.
function grooveNormal(THREE) {
  const n = 2048;
  const hgt = new Float32Array(n * n);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const r = Math.hypot(x / n - 0.5, y / n - 0.5);
      hgt[y * n + x] = 0.5 + 0.5 * Math.sin(r * 2600);
    }
  }
  return heightToNormal(THREE, hgt, n, 1.2, false);
}

// Anisotropy direction along circles around the cap centre (RG = direction, B = strength).
function concentricAniso(THREE) {
  const n = 256;
  const data = new Uint8Array(n * n * 4);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const dx = x / n - 0.5, dy = y / n - 0.5;
      const l = Math.hypot(dx, dy) || 1;
      const tx = -dy / l, ty = dx / l;
      const i = (y * n + x) * 4;
      data[i] = Math.round((tx * 0.5 + 0.5) * 255);
      data[i + 1] = Math.round((ty * 0.5 + 0.5) * 255);
      data[i + 2] = 255;
      data[i + 3] = 255;
    }
  }
  const t = new THREE.DataTexture(data, n, n, THREE.RGBAFormat);
  t.needsUpdate = true;
  return t;
}

function heightToNormal(THREE, hgt, n, strength, wrap) {
  const data = new Uint8Array(n * n * 4);
  const at = (x, y) => {
    if (wrap) return hgt[((y + n) % n) * n + ((x + n) % n)];
    return hgt[Math.min(n - 1, Math.max(0, y)) * n + Math.min(n - 1, Math.max(0, x))];
  };
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * strength;
      const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
      const l = Math.hypot(dx, dy, 1);
      const i = (y * n + x) * 4;
      data[i] = Math.round((-dx / l * 0.5 + 0.5) * 255);
      data[i + 1] = Math.round((-dy / l * 0.5 + 0.5) * 255);
      data[i + 2] = Math.round((1 / l * 0.5 + 0.5) * 255);
      data[i + 3] = 255;
    }
  }
  const t = new THREE.DataTexture(data, n, n, THREE.RGBAFormat);
  t.wrapS = t.wrapT = wrap ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}

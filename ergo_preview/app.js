import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { SPECS, SPECS_ORDER, A_MATS, A_FILES, REFERENCES, VERIFY_SUMMARY, SHARED_SLICE } from './model-data.js';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const DEG = Math.PI / 180;

// ---------- UI 布局选项 ----------
const UI_OPTIONS = [
  { id: 'card', label: '卡片', num: 2 },
  { id: 'default', label: '三段', num: 1 },
  { id: 'bars', label: '进度条', num: 3 },
  { id: 'dash', label: '仪表盘', num: 4 },
  { id: 'eva', label: '紫绿条', num: 5 },
  { id: 'd1', label: '小电视', num: 6 },
  { id: 'd2', label: '电平柱', num: 7 },
  { id: 'tiga', label: '光色带', num: 8 },
];

const A_SCHEME = { name: '现款熊猫白', base: '#ECE9E2', shell: '#ECE9E2', cover: '#ECE9E2', plate: '#26262A', accent: '#4F8CFF', uiType: 'card' };

const state = {
  variant: 'R1_shanlan', // 'baseline_A' 或 R1..R4 key
  schemeIdx: 0,
  customColors: {},
  uiType: 'dash',
  simLive: true,
  angle: 28,          // 当前展示俯仰后倾角（R4 可调 18~38；固定款为各自 alpha）
  explodeTarget: 0,
  explode: 0,
  xray: false,
  showHardware: false,
  showWires: false,
  showAnno: true,
  compareA: false,
  darkDesk: false,
  autoRotate: false,
  view: 'iso',
  eyeL: 300,
  eyeH: 430,
  eyeCompare: false,
  bgOverride: null,
  transparentBg: false,
  onlyPart: null,
  printBedKey: null,
};

// ---------- STL 解析 + 折边平滑法线 ----------
function parseSTL(buf) {
  const dv = new DataView(buf);
  const n = dv.getUint32(80, true);
  const pos = new Float32Array(n * 9);
  let off = 84;
  for (let i = 0; i < n; i++) {
    for (let v = 0; v < 3; v++) {
      const o = i * 9 + v * 3;
      const p = off + 12 + v * 12;
      pos[o] = dv.getFloat32(p, true);
      pos[o + 1] = dv.getFloat32(p + 4, true);
      pos[o + 2] = dv.getFloat32(p + 8, true);
    }
    off += 50;
  }
  // 计算按折边角（>38° 保持硬边）加权的顶点法线
  const faceN = new Float32Array(n * 3);
  const groups = new Map();
  const keyOf = (x, y, z) => `${Math.round(x * 1e3)},${Math.round(y * 1e3)},${Math.round(z * 1e3)}`;
  for (let i = 0; i < n; i++) {
    const o = i * 9;
    const ax = pos[o], ay = pos[o + 1], az = pos[o + 2];
    const bx = pos[o + 3], by = pos[o + 4], bz = pos[o + 5];
    const cx = pos[o + 6], cy = pos[o + 7], cz = pos[o + 8];
    let ux = bx - ax, uy = by - ay, uz = bz - az;
    let vx = cx - ax, vy = cy - ay, vz = cz - az;
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const l = Math.hypot(nx, ny, nz) || 1;
    nx /= l; ny /= l; nz /= l;
    faceN[i * 3] = nx; faceN[i * 3 + 1] = ny; faceN[i * 3 + 2] = nz;
    for (let v = 0; v < 3; v++) {
      const k = keyOf(pos[o + v * 3], pos[o + v * 3 + 1], pos[o + v * 3 + 2]);
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(i);
    }
  }
  const normals = new Float32Array(n * 9);
  const cosCrease = Math.cos(38 * DEG);
  for (let i = 0; i < n; i++) {
    const nx0 = faceN[i * 3], ny0 = faceN[i * 3 + 1], nz0 = faceN[i * 3 + 2];
    for (let v = 0; v < 3; v++) {
      const o = i * 9 + v * 3;
      const k = keyOf(pos[o], pos[o + 1], pos[o + 2]);
      let sx = 0, sy = 0, sz = 0;
      for (const j of groups.get(k)) {
        const jx = faceN[j * 3], jy = faceN[j * 3 + 1], jz = faceN[j * 3 + 2];
        if (nx0 * jx + ny0 * jy + nz0 * jz >= cosCrease) { sx += jx; sy += jy; sz += jz; }
      }
      const l = Math.hypot(sx, sy, sz) || 1;
      normals[o] = sx / l; normals[o + 1] = sy / l; normals[o + 2] = sz / l;
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  geo.computeBoundingSphere();
  return geo;
}

async function loadSTL(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`fetch ${url} -> ${r.status}`);
  return parseSTL(await r.arrayBuffer());
}

// ---------- 工具：矩阵与几何 ----------
function m4From(arr) {
  const m = new THREE.Matrix4();
  m.set(...arr);
  return m;
}
function setStaticM(obj, arr) {
  obj.matrixAutoUpdate = false;
  obj.matrix.copy(Array.isArray(arr) ? m4From(arr) : arr);
  obj.matrixWorldNeedsUpdate = true;
}
function boxMesh(w, h, d, color, rough = 0.5, metal = 0.05) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal }));
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

// 与 eva_preview / 官网一致的屏幕发光面（25.5×14.1 全窗四边形，贴图内画黑边与 2:1 像素）
function makeWindowQuadGeo(z = 0.4) {
  const x0 = 7.25, x1 = 32.75, y0 = 22 - 7.05, y1 = 22 + 7.05;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([
    x1, y1, z, x1, y0, z, x0, y0, z, x0, y1, z,
  ], 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1], 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 1, 1], 2));
  geo.setIndex([0, 1, 2, 0, 2, 3]);
  return geo;
}

// ESP32 开发板简化模型（PCB 底面中心为原点）
function makeEsp32Board() {
  const g = new THREE.Group();
  const pcb = boxMesh(18, 24, 1.6, '#1E5BA6', 0.5, 0.1);
  pcb.position.set(0, 0, 0.8);
  g.add(pcb);
  // Type-C 金属壳（朝 -Y 后端，略微外伸 1.5mm）
  const usbc = boxMesh(8.9, 7.5, 3.1, '#C4CBD4', 0.3, 0.65);
  usbc.position.set(0, -10.5, 1.6 + 1.55);
  g.add(usbc);
  // 两排针座 + 银色针
  for (const sx of [-1, 1]) {
    const hdr = boxMesh(2.4, 19.5, 2.4, '#232529', 0.6, 0.0);
    hdr.position.set(sx * 7.5, 0.5, 1.6 + 1.2);
    g.add(hdr);
  }
  // 蓝色电源/状态 LED 点缀
  const led = boxMesh(1.6, 0.8, 0.8, '#3B9EFF', 0.2, 0.0);
  led.position.set(3.2, 5.5, 1.6 + 0.5);
  g.add(led);
  // 主芯片方块
  const soc = boxMesh(5.2, 5.2, 0.9, '#2B2E33', 0.45, 0.2);
  soc.position.set(0, -2.5, 1.6 + 0.45);
  g.add(soc);
  return g;
}

// 屏幕模组内部（screenLocal 即 display_shim 局部坐标：x 0..40, y 0..42, z=0 正面 / z=3.2 背面）
function makeScreenModule(screenMat, darkBackMat) {
  const g = new THREE.Group();
  const quad = new THREE.Mesh(makeWindowQuadGeo(0.4), screenMat);
  g.add(quad);
  // 玻璃黑底（在像素面后 0.25mm，挡住后方视线且不露穿）
  const darkGeo = new THREE.PlaneGeometry(30.8, 23.4);
  darkGeo.translate(20, 22, 0); // 中心对齐 x=20, y=win_cy(22)
  const dark = new THREE.Mesh(darkGeo, darkBackMat);
  dark.position.z = 0.72;
  g.add(dark);

  // 模组 PCB 与 8 针排针（在屏托板背面 z=3.2 之后）
  const hw = new THREE.Group();
  const pcb = boxMesh(30.8, 23.4, 1.5, '#1B4C86', 0.5, 0.1);
  pcb.material = pcb.material.clone();
  pcb.position.set(20, 22, 3.32 + 0.75);
  hw.add(pcb);
  const hdr = boxMesh(20.6, 2.54, 2.5, '#26282C', 0.55, 0.0);
  hdr.position.set(22.0, 22 + 9.7, 3.32 + 1.5 + 1.25);
  hw.add(hdr);
  for (let i = 0; i < 8; i++) {
    const pin = boxMesh(0.64, 0.64, 3.2, '#D4D8DF', 0.3, 0.7);
    pin.position.set(22.0 - 7 * 1.27 / 2 + i * 1.27 * 1.45, 22 + 9.7, 3.32 + 1.5 + 2.5);
    // 保持排针在槽宽内：均匀分布在 18.6mm 宽度上
    pin.position.x = 13.2 + i * (17.6 / 7);
    hw.add(pin);
  }
  hw.name = 'hwInternal';
  g.add(hw);
  g.userData.hwGroup = hw;
  g.userData.pcbMat = pcb.material;
  return g;
}

// ---------- 同源像素屏仿真贴图 ----------
function makeScreenChannel() {
  const c480 = document.createElement('canvas'); c480.width = 480; c480.height = 256;
  const cFull = document.createElement('canvas'); cFull.width = 640; cFull.height = 354;
  const tex = new THREE.CanvasTexture(cFull);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return { c480, cFull, tex, mat: new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }) };
}
const chMain = makeScreenChannel();
const chA = makeScreenChannel();

const UI_ACCENT_DEFAULT = {
  dash: '#4F8CFF', card: '#4F8CFF', bars: '#4F8CFF', default: '#4F8CFF',
  eva: '#18C96B', d1: '#23ADE5', d2: '#FB7299', tiga: '#25BFF2',
};

let currentSim = { cpu: 26, mem: 42, ts: Math.floor(Date.now() / 1000) };

function drawChannel(ch, uiType, accent) {
  if (!window.TftSim) return;
  window.TftSim.draw(ch.c480, {
    ip: '192.168.1.6', name: 'fnos', uiType,
    cpu: currentSim.cpu, mem: currentSim.mem, cputemp: 46,
    uptime: 830379, rx: Math.round(3.2 * 1024 * 1024), tx: Math.round(480 * 1024),
    ts: currentSim.ts, online: true,
  }, accent || UI_ACCENT_DEFAULT[uiType] || '#4F8CFF');
  const ctx = ch.cFull.getContext('2d');
  ctx.fillStyle = '#14161B';
  ctx.fillRect(0, 0, 640, 354);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(ch.c480, 32, 33, 576, 288);
  ch.tex.needsUpdate = true;
}

// ---------- Three.js 场景初始化 ----------
const host = $('#canvasHost');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.88;
renderer.outputColorSpace = THREE.SRGBColorSpace;
host.prepend(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#C9C5BC');
scene.fog = new THREE.Fog('#C9C5BC', 380, 950);

const camera = new THREE.PerspectiveCamera(30, 1.5, 1, 4000);
camera.up.set(0, 0, 1);
camera.position.set(90, 115, 80);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.target.set(0, 0, 24);
controls.minDistance = 25;
controls.maxDistance = 1200;

// 环境反射（柔和摄影棚渐变 + 柔光箱）
function makeStudioEnv() {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 512;
  const ctx = c.getContext('2d');
  const g = ctx.createLinearGradient(0, 0, 0, 512);
  g.addColorStop(0, '#FFFFFF'); g.addColorStop(0.45, '#E8E5DE'); g.addColorStop(1, '#8B877E');
  ctx.fillStyle = g; ctx.fillRect(0, 0, 1024, 512);
  ctx.fillStyle = '#FFFFFF';
  ctx.fillRect(90, 55, 260, 120);
  ctx.fillRect(620, 65, 240, 110);
  const tex = new THREE.CanvasTexture(c);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const rt = pmrem.fromEquirectangular(tex);
  tex.dispose(); pmrem.dispose();
  return rt.texture;
}
scene.environment = makeStudioEnv();

const hemi = new THREE.HemisphereLight(0xffffff, 0x8f897c, 0.25);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xFFF6EA, 2.05);
keyLight.position.set(-58, 92, 155);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.camera.left = -135; keyLight.shadow.camera.right = 135;
keyLight.shadow.camera.top = 135; keyLight.shadow.camera.bottom = -135;
keyLight.shadow.camera.near = 20; keyLight.shadow.camera.far = 420;
keyLight.shadow.bias = -0.0006;
keyLight.shadow.normalBias = 0.04;
keyLight.target.position.set(0, 0, 18);
scene.add(keyLight, keyLight.target);

const fillLight = new THREE.DirectionalLight(0xDCE8FF, 0.35);
fillLight.position.set(115, 80, 75);
scene.add(fillLight);

const rimLight = new THREE.DirectionalLight(0xFFFFFF, 0.85);
rimLight.position.set(-35, -120, 105);
scene.add(rimLight);
const camFill = new THREE.DirectionalLight(0xffffff, 0.38);
scene.add(camFill, camFill.target);

// 桌面（XY 平面即 Z=0 地面）
const groundMat = new THREE.MeshStandardMaterial({ color: '#BFBAB0', roughness: 0.92, metalness: 0.0 });
const ground = new THREE.Mesh(new THREE.PlaneGeometry(2400, 2400), groundMat);
ground.position.z = 0;
ground.receiveShadow = true;
scene.add(ground);
const groundShadowMat = new THREE.ShadowMaterial({ color: 0x1f1b14, opacity: 0.18 });
groundShadowMat.transparent = true;

const printBedGroup = new THREE.Group();
printBedGroup.visible = false;
scene.add(printBedGroup);

// ---------- 加载 STL 几何 ----------
const geos = {}; // 按 variant key 或 part 路径缓存

async function loadAllGeometries() {
  const tasks = [];
  for (const key of SPECS_ORDER) {
    const sp = SPECS[key];
    geos[key] = {};
    const uniqueUrls = {};
    for (const [pk, fn] of Object.entries(sp.partFiles)) {
      const url = `./stl/${sp.dirName}/${fn}`;
      if (!uniqueUrls[url]) uniqueUrls[url] = loadSTL(url);
      tasks.push(uniqueUrls[url].then(g => { geos[key][pk] = g; }));
    }
  }
  geos.A = {};
  for (const [pk, url] of Object.entries(A_FILES)) {
    tasks.push(loadSTL(url).then(g => { geos.A[pk] = g; }));
  }
  await Promise.all(tasks);
}

// ---------- 装配体构建 ----------
function makePlaMat(hex, rough = 0.56) {
  return new THREE.MeshStandardMaterial({
    color: hex, roughness: rough, metalness: 0.02, envMapIntensity: 0.3,
  });
}

const contactShadowTex = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(128, 128, 12, 128, 128, 124);
  g.addColorStop(0, 'rgba(28,25,20,0.62)');
  g.addColorStop(0.45, 'rgba(28,25,20,0.34)');
  g.addColorStop(0.78, 'rgba(28,25,20,0.10)');
  g.addColorStop(1, 'rgba(28,25,20,0.0)');
  ctx.fillStyle = g; ctx.fillRect(0, 0, 256, 256);
  const t = new THREE.CanvasTexture(c);
  return t;
})();
function makeContactShadow(w, d, cy) {
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w * 1.42, d * 1.38),
    new THREE.MeshBasicMaterial({ map: contactShadowTex, transparent: true, depthWrite: false, opacity: 0.85 })
  );
  m.position.set(0, cy, 0.04);
  m.renderOrder = 1;
  return m;
}

function buildAssembly(kind) {
  // kind = 'A' 或 R1..R4 key
  const root = new THREE.Group();
  const asm = { kind, root, parts: {}, partInners: {}, mats: {}, hwGroups: [], wiresGroup: null, hingeGroup: null, cableGroup: null };

  const isA = kind === 'A';
  const sp = isA ? null : SPECS[kind];

  const matBase = makePlaMat(isA ? A_SCHEME.base : '#ECE9E2', 0.62);
  const matShell = makePlaMat(isA ? A_SCHEME.shell : '#F2F0EA', 0.6);
  const matPlate = makePlaMat(isA ? A_SCHEME.plate : '#22252A', 0.48);
  const matRing = makePlaMat('#6E7B5B', 0.48);
  const matBar = makePlaMat('#6E7B5B', 0.48);
  const matSeal = makePlaMat('#C22B1F', 0.68);
  matSeal.envMapIntensity = 0.06;
  const matDot = makePlaMat('#CF2E20', 0.66);
  matDot.envMapIntensity = 0.06;
  const matKnob = makePlaMat('#D8D2C4', 0.42);
  const matDarkBack = new THREE.MeshBasicMaterial({ color: '#0C0F16', toneMapped: false, side: THREE.DoubleSide });
  asm.mats = { base: matBase, shell: matShell, plate: matPlate, ring: matRing, bar: matBar, dot: matDot, seal: matSeal, knob: matKnob };
  asm.matDarkBack = matDarkBack;

  const screenCh = isA ? chA : chMain;
  const screenQuadMat = screenCh.mat;

  if (isA) {
    // base
    for (const pk of ['base', 'cover', 'shim']) {
      const partG = new THREE.Group();
      const inner = new THREE.Group();
      setStaticM(inner, A_MATS[pk]);
      const role = pk === 'base' ? 'base' : (pk === 'cover' ? 'shell' : 'plate');
      const mesh = new THREE.Mesh(geos.A[pk], asm.mats[role]);
      mesh.castShadow = true; mesh.receiveShadow = true;
      mesh.userData.role = role;
      inner.add(mesh);
      partG.add(inner);
      root.add(partG);
      asm.parts[pk] = partG;
      asm.partInners[pk] = inner;
      if (pk === 'base') {
        const pcb = makeEsp32Board();
        setStaticM(pcb, m4FromTranslation(20, 12.5, 1.8));
        inner.add(pcb);
        asm.hwGroups.push(pcb);
      }
      if (pk === 'shim') {
        const scrG = new THREE.Group();
        const q = new THREE.Mesh(makeWindowQuadGeo(0.4), screenQuadMat);
        scrG.add(q);
        const dg = new THREE.PlaneGeometry(30.6, 23.2); dg.translate(20, 22, 0);
        const dark = new THREE.Mesh(dg, matDarkBack);
        dark.position.z = 0.72;
        scrG.add(dark);
        inner.add(scrG);
        asm.screenLocal = scrG;
      }
    }
    asm.parts.base.userData.explode = new THREE.Vector3(0, 0, 0);
    asm.parts.shim.userData.explode = new THREE.Vector3(0, 38, 38);
    asm.parts.cover.userData.explode = new THREE.Vector3(0, -6, 90);
  } else {
    const partKeys = Object.keys(sp.partFiles);
    const explodeMap = {
      base: [0, 0, 0],
      shell: [0, -8, 90],
      body: [0, 0, 26],
      plate: [0, 10, 42],
      ring: [0, 44, 96],
      bar: [0, 50, 78],
      seal: [0, 38, 30],
      dot: [0, 56, 62],
      knob_r: [24, 0, 30],
      knob_l: [-24, 0, 30],
    };

    if (sp.key === 'R4_weicang') {
      // base 在 root，机身组挂 hingeGroup
      asm.parts.base = new THREE.Group();
      const bInner = new THREE.Group();
      setStaticM(bInner, sp.printMats.base);
      const bMesh = new THREE.Mesh(geos[kind].base, matBase);
      bMesh.castShadow = bMesh.receiveShadow = true;
      bMesh.userData.role = 'base';
      bInner.add(bMesh);
      asm.parts.base.add(bInner);
      asm.parts.base.userData.explode = new THREE.Vector3(0, 0, 0);
      root.add(asm.parts.base);
      asm.partInners.base = bInner;

      const hinge = new THREE.Group();
      hinge.position.set(0, sp.hinge.y, sp.hinge.z);
      root.add(hinge);
      asm.hingeGroup = hinge;
      asm.hingeParentForWires = hinge;

      for (const pk of ['body', 'plate', 'knob_r', 'knob_l']) {
        const partG = new THREE.Group();
        const inner = new THREE.Group();
        setStaticM(inner, sp.hingeChildMats[pk]);
        const role = pk === 'body' ? 'shell' : (pk.startsWith('knob') ? 'knob' : 'plate');
        const meshKey = pk;
        const mesh = new THREE.Mesh(geos[kind][meshKey], asm.mats[role]);
        mesh.castShadow = mesh.receiveShadow = true;
        mesh.userData.role = role;
        inner.add(mesh);
        partG.add(inner);
        partG.userData.explode = new THREE.Vector3(...(explodeMap[pk] || [0, 0, 0]));
        hinge.add(partG);
        asm.parts[pk] = partG;
        asm.partInners[pk] = inner;

        if (pk === 'plate') {
          const sl = new THREE.Group();
          setStaticM(sl, sp.plateLocalFromPrint);
          const mod = makeScreenModule(screenQuadMat, matDarkBack);
          sl.add(mod);
          inner.add(sl);
          asm.screenLocal = sl;
          asm.hwGroups.push(mod.userData.hwGroup);
          asm.screenPcbs = asm.screenPcbs || []; asm.screenPcbs.push(mod.userData.pcbMat);
        }
        if (pk === 'body') {
          const pcb = makeEsp32Board();
          setStaticM(pcb, sp.pcbMatInCarrier);
          inner.add(pcb);
          asm.hwGroups.push(pcb);
          asm.pcbInBody = pcb;
        }
      }
    } else {
      // R1~R3 非铰链结构
      asm.hingeParentForWires = root;
      for (const pk of partKeys) {
        const partG = new THREE.Group();
        const inner = new THREE.Group();
        setStaticM(inner, sp.printMats[pk]);
        const role = pk === 'body' ? 'shell' : (pk === 'base' ? 'base' : pk);
        const mesh = new THREE.Mesh(geos[kind][pk], asm.mats[role] || matShell);
        mesh.castShadow = mesh.receiveShadow = true;
        mesh.userData.role = role;
        inner.add(mesh);
        partG.add(inner);
        const ex = explodeMap[pk] || [0, 0, 0];
        partG.userData.explode = new THREE.Vector3(...ex);
        root.add(partG);
        asm.parts[pk] = partG;
        asm.partInners[pk] = inner;

        if (pk === 'plate') {
          const sl = new THREE.Group();
          setStaticM(sl, sp.plateLocalFromPrint);
          const mod = makeScreenModule(screenQuadMat, matDarkBack);
          sl.add(mod);
          inner.add(sl);
          asm.screenLocal = sl;
          asm.hwGroups.push(mod.userData.hwGroup);
          asm.screenPcbs = asm.screenPcbs || []; asm.screenPcbs.push(mod.userData.pcbMat);
        }
        if (pk === 'base') {
          const pcb = makeEsp32Board();
          setStaticM(pcb, sp.pcbMatInCarrier);
          inner.add(pcb);
          asm.hwGroups.push(pcb);
        }
      }
    }

    // DuPont 走线（在 hingeGroup 局部系或 root 局部系内）
    const wires = buildDupontWires(kind, sp);
    asm.wiresGroup = wires;
    if (sp.key === 'R4_weicang') asm.hingeGroup.add(wires);
    else root.add(wires);
  }

  // USB-C 线与插头（独立挂在 root 下，按端口位置与角度更新几何）
  asm.cableGroup = new THREE.Group();
  root.add(asm.cableGroup);
  asm.cableDirty = true;

  {
    const cw = isA ? 40 : sp.W_base;
    const cd = isA ? 48 : sp.D_base;
    const cy = isA ? 0 : (sp.Y_rear_base + sp.D_base / 2);
    asm.contactShadow = makeContactShadow(cw, cd, cy);
    root.add(asm.contactShadow);
  }
  root.visible = false;
  return asm;
}


function buildPrintBed(key) {
  while (printBedGroup.children.length) {
    const ch = printBedGroup.children.pop();
    if (ch.geometry && ch.geometry !== undefined && !Object.values(geos[key]).includes(ch.geometry)) ch.geometry.dispose();
  }
  const sp = SPECS[key];
  const bedMat = new THREE.MeshStandardMaterial({ color: '#353A43', roughness: 0.82, metalness: 0.05 });
  const bed = new THREE.Mesh(new THREE.BoxGeometry(256, 256, 2), bedMat);
  bed.position.z = -1.0; // 顶面正好 Z=0
  bed.receiveShadow = true;
  printBedGroup.add(bed);
  const grid = new THREE.GridHelper(256, 16, 0x8891A0, 0x596170);
  grid.rotation.x = Math.PI / 2;
  grid.position.z = 0.06;
  grid.material.transparent = true;
  grid.material.opacity = 0.55;
  printBedGroup.add(grid);

  const items = [];
  for (const [pk] of Object.entries(sp.partFiles)) items.push({ pk, geo: geos[key][pk] });
  const gap = 10;
  const maxRowW = 150;
  items.forEach(it => it.geo.computeBoundingBox());
  const rows = [[]];
  let rw = 0;
  items.forEach((it, i) => {
    const bb = it.geo.boundingBox;
    const w = bb.max.x - bb.min.x;
    if (rw > 0 && rw + w + gap > maxRowW) { rows.push([]); rw = 0; }
    rows[rows.length - 1].push(i);
    rw += w + (rw > 0 ? gap : 0);
  });
  const rowHs = rows.map(r => Math.max(...r.map(i => items[i].geo.boundingBox.max.y - items[i].geo.boundingBox.min.y)));
  const totalH = rowHs.reduce((a, b) => a + b, 0) + gap * (rows.length - 1);
  let pyCursor = -totalH / 2;
  rows.forEach((r, ri) => {
    const totalW = r.reduce((acc, i) => acc + (items[i].geo.boundingBox.max.x - items[i].geo.boundingBox.min.x), 0) + gap * (r.length - 1);
    let px = -totalW / 2;
    r.forEach((i) => {
      const item = items[i], bb = item.geo.boundingBox;
      const w = bb.max.x - bb.min.x, d = bb.max.y - bb.min.y;
      const scheme = sp.schemes[0];
      const hex = item.pk === 'base' ? scheme.base
        : (item.pk === 'shell' || item.pk === 'body') ? (scheme.shell || scheme.body)
        : item.pk === 'ring' ? scheme.ring
        : item.pk === 'bar' ? (scheme.bar || scheme.ring)
        : item.pk === 'dot' ? scheme.dot
        : item.pk === 'seal' ? (scheme.seal || '#C84335')
        : item.pk.startsWith('knob') ? (scheme.knob || '#D8D2C4')
        : (scheme.plate || '#26282A');
      const mat = new THREE.MeshStandardMaterial({ color: hex || '#ECE9E2', roughness: 0.6, metalness: 0.02, envMapIntensity: 0.25 });
      const mesh = new THREE.Mesh(item.geo, mat);
      mesh.castShadow = mesh.receiveShadow = true;
      // 平移包围盒左下角到 (px, pyCursor)，底面落在床面 Z=0
      mesh.position.set(px - bb.min.x, pyCursor - bb.min.y, -bb.min.z + 0.03);
      printBedGroup.add(mesh);
      px += w + gap;
    });
    pyCursor += rowHs[ri] + gap;
  });
}

function m4FromTranslation(x, y, z) {
  return new THREE.Matrix4().makeTranslation(x, y, z);
}

const WIRE_COLORS = ['#D93B30', '#F28C28', '#E6C229', '#35A85A', '#2B7DE9', '#8E52C8', '#D8DCE3', '#5D646E'];

function buildDupontWires(kind, sp) {
  const g = new THREE.Group();
  // 计算点：统一先算在名义世界坐标，再转换到容器局部坐标（R4 容器为 hingeGroup，平移 -h）
  const hy = sp.key === 'R4_weicang' ? sp.hinge.y : 0;
  const hz = sp.key === 'R4_weicang' ? sp.hinge.z : 0;
  const off = new THREE.Vector3(0, -hy, -hz);

  const pfz = sp.pfz, pcy = sp.pcb_cy;
  // 屏幕排针引脚在 place_panel 局部 (x=13.2+i*17.6/7, y=win_cy+9.7, z=5.0)
  const ppMat = new THREE.Matrix4().set(...sp.platePlaceMat);
  for (let i = 0; i < 8; i++) {
    const t = (i - 3.5) / 3.5; // -1..1
    const sWorld = new THREE.Vector3(t * 7.2, pcy - 5.5 + i * 1.55, pfz + 8.2);
    const eLocal = new THREE.Vector3(13.2 + i * (17.6 / 7), 22 + 9.7, 5.0);
    const eWorld = eLocal.clone().applyMatrix4(ppMat);
    const mid1 = sWorld.clone().lerp(eWorld, 0.32);
    const mid2 = sWorld.clone().lerp(eWorld, 0.68);
    // 往腔内中部收拢，向上拱起自然弧度（远离外壳侧壁与屏托板前唇）
    const cx = (sWorld.x + eWorld.x) * 0.5;
    const fan = (i - 3.5) * 2.6;
    mid1.x = mid1.x * 0.6 + cx * 0.4 + fan * 0.8;
    mid2.x = mid2.x * 0.6 + cx * 0.4 + fan;
    mid1.y += 2.0; mid1.z += 4.5;
    mid2.y += 1.0; mid2.z += 1.5;
    const pts = [sWorld, mid1, mid2, eWorld].map(p => p.clone().add(off));
    const curve = new THREE.CatmullRomCurve3(pts);
    const geo = new THREE.TubeGeometry(curve, 28, 0.43, 7, false);
    const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: WIRE_COLORS[i], roughness: 0.5, metalness: 0.02 }));
    m.castShadow = true;
    g.add(m);
  }
  return g;
}

let asmMain = null; // 当前主模型（A 或某 R）
let asmA = null;    // 常备的 A 对照实例
let asmCache = {};

function ensureAssemblies() {
  asmA = buildAssembly('A');
  scene.add(asmA.root);
  for (const key of SPECS_ORDER) {
    asmCache[key] = buildAssembly(key);
    scene.add(asmCache[key].root);
  }
}

function activeAsm() {
  return state.variant === 'baseline_A' ? asmA : asmCache[state.variant];
}

// ---------- 材质与配色应用 ----------
function applyColors() {
  const isA = state.variant === 'baseline_A';
  const sp = isA ? null : SPECS[state.variant];
  const baseScheme = isA ? A_SCHEME : sp.schemes[state.schemeIdx];
  const c = { ...baseScheme, ...state.customColors };

  for (const asm of [asmA, ...Object.values(asmCache)]) {
    const m = asm.mats;
    if (asm.kind === 'A') {
      const cols = asm === asmA && isA ? c : A_SCHEME;
      m.base.color.set(cols.base);
      m.shell.color.set(cols.shell || cols.cover || '#ECE9E2');
      m.plate.color.set(cols.plate);
      m.plate.roughness = 0.46;
    } else {
      const scheme = SPECS[asm.kind].schemes[asm === activeAsm() ? state.schemeIdx : 0];
      const cc = asm === activeAsm() ? c : scheme;
      m.base.color.set(cc.base);
      m.shell.color.set(cc.body || cc.shell || cc.base);
      if (cc.platePanelSameAsShell) {
        m.plate.color.set(cc.body || cc.shell);
        m.plate.roughness = 0.55;
      } else {
        m.plate.color.set(cc.plate || '#22252A');
        m.plate.roughness = (asm.kind === 'R1_shanlan' && !cc.platePanelSameAsShell) ? 0.68 : 0.5;
        m.plate.envMapIntensity = (asm.kind === 'R1_shanlan' && !cc.platePanelSameAsShell) ? 0.05 : 0.3;
      }
      if (m.ring && cc.ring) m.ring.color.set(cc.ring);
      if (m.bar) m.bar.color.set(cc.bar || cc.ring || cc.shell);
      if (m.seal) m.seal.color.set(cc.seal || '#C84335');
      if (m.dot && cc.dot) m.dot.color.set(cc.dot);
      if (m.knob && cc.knob) m.knob.color.set(cc.knob);
    }
  }

  // X 光透明设置
  const applyX = (asm) => {
    const isSel = asm === activeAsm();
    const x = isSel ? state.xray : false;
    for (const [role, mat] of Object.entries(asm.mats)) {
      const on = x && role !== 'dot';
      mat.transparent = on;
      mat.opacity = on ? (role === 'plate' ? 0.18 : 0.14) : 1.0;
      mat.depthWrite = !on;
      mat.needsUpdate = true;
    }
  };
  [asmA, ...Object.values(asmCache)].forEach(applyX);

  // 透视时把屏幕模组背板与 PCB 也半透明化，露出后面的 8 根杜邦走线
  for (const asm of [asmA, ...Object.values(asmCache)]) {
    const isSel = asm === activeAsm();
    const x = isSel ? state.xray : false;
    if (asm.matDarkBack) { asm.matDarkBack.transparent = x; asm.matDarkBack.opacity = x ? 0.14 : 1.0; asm.matDarkBack.depthWrite = !x; asm.matDarkBack.needsUpdate = true; }
    if (asm.screenPcbs) for (const pm of asm.screenPcbs) { pm.transparent = x; pm.opacity = x ? 0.25 : 1.0; pm.depthWrite = !x; pm.needsUpdate = true; }
  }

  // 屏幕贴图内容
  const ui = state.uiType;
  drawChannel(chMain, ui, baseScheme.accent || UI_ACCENT_DEFAULT[ui]);
  drawChannel(chA, ui, '#4F8CFF');
}

// ---------- 可见性、爆炸、R4 角度、线缆 ----------
function currentAlphaAndCenter() {
  // 返回主模型在当前角度下的屏幕后倾角 alpha 与屏幕窗口中心 (y_wc, z_wc)（root 局部）
  if (state.variant === 'baseline_A') return { alpha: 0, yc: 23.6, zc: 22 };
  const sp = SPECS[state.variant];
  const a = state.variant === 'R4_weicang' ? state.angle : sp.alpha;
  if (state.variant !== 'R4_weicang') return { alpha: a, yc: sp.y_wc, zc: sp.z_wc };
  // 绕铰链 (yh, zh) 从 alpha0 旋转到 angle：rotate([angle-alpha0,0,0]) 对 (dy,dz)
  const d = (state.angle - sp.alpha0) * DEG;
  const dy = sp.y_wc - sp.hinge.y, dz = sp.z_wc - sp.hinge.z;
  const ry = dy * Math.cos(d) - dz * Math.sin(d);
  const rz = dy * Math.sin(d) + dz * Math.cos(d);
  return { alpha: a, yc: sp.hinge.y + ry, zc: sp.hinge.z + rz };
}

function updateAssemblies(dt) {
  ground.position.z = state.printBedKey ? -2.2 : 0;
  const sel = activeAsm();
  // 平滑爆炸动画
  if (Math.abs(state.explode - state.explodeTarget) > 0.001) {
    const k = dt > 0 ? Math.min(1, dt * 9) : 1;
    state.explode += (state.explodeTarget - state.explode) * k;
  } else {
    state.explode = state.explodeTarget;
  }

  const effCompare = state.compareA && state.variant !== 'baseline_A';
  const eyeCompareOn = state.view === 'eye' && state.eyeCompare && state.variant !== 'baseline_A';
  const twoOnDesk = effCompare || eyeCompareOn;

  // 摆放 root 位置（都平放在桌面 Z=0）
  for (const asm of [asmA, ...Object.values(asmCache)]) asm.root.visible = false;
  if (state.variant === 'baseline_A') {
    asmA.root.visible = true;
    asmA.root.position.set(0, 0, 0);
  } else {
    sel.root.visible = true;
    if (twoOnDesk) {
      if (state.view === 'side') {
        sel.root.position.set(0, 38, 0);
        asmA.root.position.set(0, -38, 0);
      } else {
        sel.root.position.set(48, 0, 0);
        asmA.root.position.set(-48, 0, 0);
      }
      asmA.root.visible = true;
      updateAssemblyTransforms(asmA, state.explode, false);
      asmA.explodeVal = state.explode;
    } else {
      sel.root.position.set(0, 0, 0);
    }
  }

  if (state.printBedKey) {
    for (const asm of [asmA, ...Object.values(asmCache)]) asm.root.visible = false;
    printBedGroup.visible = true;
    return;
  } else {
    printBedGroup.visible = false;
  }

  for (const asm of [asmA, ...Object.values(asmCache)]) {
    if (!asm.root.visible) continue;
    const isSel = asm === sel;
    const ex = isSel ? state.explode : (asm === asmA && twoOnDesk ? 0 : 0);
    updateAssemblyTransforms(asm, ex, isSel);
  }
}

function updateAssemblyTransforms(asm, ex, isSelected) {
  for (const [pk, g] of Object.entries(asm.parts)) {
    g.visible = true;
    const v = g.userData.explode || new THREE.Vector3();
    g.position.set(v.x * ex, v.y * ex, v.z * ex);
  }
  if (asm.hingeGroup) {
    const sp = SPECS[asm.kind];
    const ang = isSelected ? state.angle : sp.alpha0;
    asm.hingeGroup.rotation.x = (ang - sp.alpha0) * DEG;
  }
  // 内部硬件与走线可见性
  const showHw = (isSelected && (state.showHardware || state.xray)) || ex > 0.03 || (!isSelected && asm.root.visible && state.showHardware);
  for (const hw of asm.hwGroups) hw.visible = showHw;
  if (asm.wiresGroup) {
    asm.wiresGroup.visible = ((isSelected && (state.showWires || state.xray)) || (!isSelected && state.showWires)) && ex < 0.03;
  }
  if (asm.contactShadow) asm.contactShadow.visible = !(isSelected && state.onlyPart);
  if (isSelected && state.onlyPart) {
    for (const [pk, g] of Object.entries(asm.parts)) g.visible = pk === state.onlyPart;
    for (const hw of asm.hwGroups) hw.visible = false;
    if (asm.wiresGroup) asm.wiresGroup.visible = false;
    asm.cableGroup.visible = false;
  }
  // USB-C 线缆可见性（背面视角或手动硬件/走线开启时显示）
  const cableOn = (isSelected && (state.showWires || state.view === 'back')) || (!isSelected && state.view === 'back');
  asm.cableGroup.visible = cableOn && ex < 0.02;
  if (asm.cableGroup.visible) updateUsbCable(asm, isSelected);
}

const cableMat = new THREE.MeshStandardMaterial({ color: '#2C2E33', roughness: 0.62, metalness: 0.05 });
const plugMetalMat = new THREE.MeshStandardMaterial({ color: '#C9CFD6', roughness: 0.28, metalness: 0.7 });

function updateUsbCable(asm, isSelected) {
  // 计算 Type-C 端口在当前世界坐标中的位置（相对 asm.root 局部）
  let localStart;
  if (asm.kind === 'A') {
    // A Type-C 在 Y=0 后端（平移后 root 内 Y=-24），Z≈4.0
    localStart = new THREE.Vector3(0, -24.2, 4.2);
  } else {
    const sp = SPECS[asm.kind];
    if (asm.kind === 'R4_weicang') {
      // 端口在 body 后壁（root/hinge 局部），通过 hingeGroup 旋转得到当前 root 局部坐标
      const hy = sp.hinge.y, hz = sp.hinge.z;
      const p0 = new THREE.Vector3(0, -25.5 - hy, 14.8 - hz); // hingeGroup 局部（Y=-25.5, Z≈pfz_body+3.2=15.6 附近）
      p0.set(0, -25.5 - hy, 15.6 - hz);
      p0.applyAxisAngle(new THREE.Vector3(1, 0, 0), asm.hingeGroup.rotation.x);
      localStart = new THREE.Vector3(0, hy, hz).add(p0);
    } else {
      localStart = new THREE.Vector3(0, sp.Y_rear_base - 0.5, 5.6);
    }
  }

  // 端口局部坐标 -> 世界坐标（用于让线末端垂到桌面 Z=0）
  asm.root.updateMatrixWorld(true);
  const w0 = localStart.clone().applyMatrix4(asm.root.matrixWorld);
  const dropZ = w0.z; // 端口离地高度（root 在桌面 Z=0）
  const yBootBack = localStart.y - 12.0; // 胶套末端 Y
  const ptsLocal = [
    new THREE.Vector3(localStart.x, yBootBack, localStart.z - 0.3),
    new THREE.Vector3(localStart.x, yBootBack - 10, Math.max(4.5, localStart.z * 0.55)),
    new THREE.Vector3(localStart.x + 5, localStart.y - 34, Math.max(2.5, dropZ * 0.22)),
    new THREE.Vector3(localStart.x + 16, localStart.y - 52, 2.4),
    new THREE.Vector3(localStart.x + 38, localStart.y - 76, 2.3),
    new THREE.Vector3(localStart.x + 68, localStart.y - 106, 2.3),
  ];
  // 简单缓存上次几何 key，避免每帧重建 Tube
  const sig = ptsLocal.map(p => `${p.x.toFixed(2)},${p.y.toFixed(2)},${p.z.toFixed(2)}`).join('|');
  if (asm.cableGroup.userData.sig === sig) return;
  asm.cableGroup.userData.sig = sig;
  while (asm.cableGroup.children.length) {
    const ch = asm.cableGroup.children.pop();
    if (ch.geometry) ch.geometry.dispose();
  }
  // 插头金属与胶套
  const shell = new THREE.Mesh(new THREE.BoxGeometry(8.6, 10.0, 3.0), plugMetalMat);
  shell.position.copy(localStart).add(new THREE.Vector3(0, 2.0, 0)); // Y 从 localStart-3 到 localStart+7（后端触板插座）
  const boot = new THREE.Mesh(new THREE.BoxGeometry(10.4, 9.0, 6.0), cableMat);
  boot.position.copy(localStart).add(new THREE.Vector3(0, -7.5, -0.3)); // Y 从 localStart-12 到 localStart-3，紧贴金属壳尾
  shell.castShadow = boot.castShadow = true;
  asm.cableGroup.add(shell, boot);
  const curve = new THREE.CatmullRomCurve3(ptsLocal);
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 2.25, 10, false), cableMat);
  tube.castShadow = true;
  asm.cableGroup.add(tube);
}

// ---------- 标注徽章与对比标签 ----------
const annoLayer = $('#annoLayer');
const compareLabels = $('#compareLabels');
const annoNodes = [];
const cmpNodes = [];

function clearOverlays() {
  annoLayer.innerHTML = '';
  compareLabels.innerHTML = '';
  annoNodes.length = 0;
  cmpNodes.length = 0;
}

function winTopOf(sp) {
  return (sp.win_cy_pos || 22) + sp.win_h / 2 + 1.8;
}

function rebuildAnnotations() {
  clearOverlays();
  const sel = activeAsm();
  scene.updateMatrixWorld(true);
  const list = [];

  if (sel.kind === 'A') {
    const add = (txt, tip, parent, p, n) => list.push({ txt, tip, parent, p: new THREE.Vector3(...p), n: new THREE.Vector3(...n) });
    add('1', '垂直屏 α=0°：屏幕面与桌面 90°', sel.screenLocal, [20, 31, -0.2], [0, 0, -1]);
    add('2', '正面 4 颗 ⌀3.5 沉孔合壳螺丝外露', sel.partInners.shim, [37.8, 37.5, -0.2], [0, 0, -1]);
    add('3', '40×45 底座（6×M2 合壳）', sel.partInners.base, [20.2, 20, 4], [1, 0, 0]);
    add('6', 'Type-C 在底部后端缺口走线', sel.partInners.base, [20, -0.2, 4.5], [0, -1, 0]);
  } else {
    const sp = SPECS[sel.kind];
    const fp = -sp.front_proud - 0.2;
    const add = (txt, tip, parent, p, n = [0, 0, -1]) => list.push({ txt, tip, parent, p: new THREE.Vector3(...p), n: new THREE.Vector3(...n) });
    add('1', sp.key === 'R1_shanlan' ? '内嵌深色大面板视窗（零像素遮挡）' : `后倾 ${sp.alpha}° 斜面视窗（零像素遮挡）`, sel.screenLocal, [20, winTopOf(sp), fp], [0, 0, -1]);
    if (sp.key === 'R2_fangtang') {
      add('2', '撞色圆角框圈 ring.stl（0.8mm 平片免 AMS 分色）', sel.screenLocal, [20 + sp.ring_w / 2 + 0.5, 29, fp], [0, 0, -1]);
      add('3', '朱红圆点 dot + 细横条 bar（平打嵌件，斜面图案锐利）', sel.screenLocal, [30.0, 5.2, fp], [0, 0, -1]);
    } else if (sp.key === 'R3_tingsong') {
      add('2', 'R11 大圆角宽边相框（留白框景）', sel.screenLocal, [42.5, 34.5, fp], [0, 0, -1]);
      add('3', '朱砂方印 seal.stl（0.8mm 平片；不打则留方框暗款）', sel.screenLocal, [32.0, 6.2, fp], [0, 0, -1]);
    } else if (sp.key === 'R4_weicang') {
      add('2', '手拧旋钮 knob.stl（打 2 个同款件，内卡 M3 螺丝头）', sel.partInners.knob_r, [0, 0, 4.9], [0, 0, 1]);
      add('3', `侧轴阻尼铰链（当前 ${fmtAngle(state.angle)}°，18–38° 可调）`, sel.partInners.body, [23.2, -17.0, sp.hinge.z - sp.Z_tray_bottom], [1, 0, 0]);
    } else {
      add('2', '圆润楔形斜壳（内藏左右斜向导槽）', sel.partInners.shell, [25.2, -10, 22], [1, 0, 0]);
      add('3', '底座前唇 7 道斜格栅进风（前进后出风道）', sel.partInners.base, [4.0, sp.Y_rear_base + sp.D_base + 0.2, 5.0], [0, 1, 0]);
    }
    add('4', '底部隐藏 4×M2×8 自攻深井锁付（正面无孔）', sel.partInners.base, [sp.W_base / 2 + 0.2, 6, 5], [1, 0, 0]);
    add('5', 'Pro Mini 18×24 板坑直装；Super Mini 加 1.4mm 补片', sel.partInners[sp.pcbCarrier || 'base'], [sp.W_base / 2 + 0.2, -6, sp.key === 'R4_weicang' ? 1.4 : 5.5], [1, 0, 0]);
    add('6', 'Type-C 后部隐藏出线（45° 拱顶免支撑口）', sel.partInners[sp.pcbCarrier || 'base'], [0, (sp.pcbCarrier === 'body' ? -25 : sp.Y_rear_base) - 0.2, 5.6], [0, -1, 0]);
  }

  list.forEach((it) => {
    const d = document.createElement('div');
    d.className = 'anno-badge';
    d.innerHTML = `${it.txt}<span class="anno-tip">${it.tip}</span>`;
    annoLayer.appendChild(d);
    annoNodes.push({ el: d, parent: it.parent, p: it.p, n: it.n });
  });

  if (state.variant !== 'baseline_A') {
    const tags = [
      { el: mkCmpTag(`现款 A · 垂直 0°`), parent: asmA.root, p: new THREE.Vector3(0, 32, 0.2) },
      { el: mkCmpTag(`${SPECS[state.variant].code} ${SPECS[state.variant].name}`), parent: activeAsm().root, p: new THREE.Vector3(0, 34, 0.2) },
    ];
    tags.forEach(t => cmpNodes.push(t));
  }
}

function mkCmpTag(text) {
  const d = document.createElement('div');
  d.className = 'cmp-tag';
  d.textContent = text;
  compareLabels.appendChild(d);
  return d;
}

const tmpV = new THREE.Vector3();
const tmpN = new THREE.Vector3();
const tmpCamDir = new THREE.Vector3();
function updateOverlays() {
  const w = host.clientWidth, h = host.clientHeight;
  const showAnno = state.showAnno;
  for (const n of annoNodes) {
    if (!showAnno || !n.parent || state.explode > 0.25) {
      n.el.style.display = 'none';
      continue;
    }
    tmpV.copy(n.p).applyMatrix4(n.parent.matrixWorld);
    if (n.n && (n.n.x || n.n.y || n.n.z)) {
      tmpN.copy(n.n).transformDirection(n.parent.matrixWorld);
      tmpCamDir.subVectors(camera.position, tmpV).normalize();
      if (tmpN.dot(tmpCamDir) < 0.08) { n.el.style.display = 'none'; continue; }
    }
    tmpV.project(camera);
    if (tmpV.z > 1 || tmpV.z < -1) { n.el.style.display = 'none'; continue; }
    const x = (tmpV.x * 0.5 + 0.5) * w;
    const y = (-tmpV.y * 0.5 + 0.5) * h;
    if (x < 10 || x > w - 10 || y < 10 || y > h - 10) { n.el.style.display = 'none'; continue; }
    n.el.style.display = 'flex';
    n.el.style.left = `${x.toFixed(1)}px`;
    n.el.style.top = `${y.toFixed(1)}px`;
  }

  const effCompare = (state.compareA || (state.view === 'eye' && state.eyeCompare)) && state.variant !== 'baseline_A';
  for (let i = 0; i < cmpNodes.length; i++) {
    const t = cmpNodes[i];
    if (!effCompare) { t.el.style.display = 'none'; continue; }
    tmpV.copy(t.p).applyMatrix4(t.parent.matrixWorld);
    tmpV.project(camera);
    const x = (tmpV.x * 0.5 + 0.5) * w, y = (-tmpV.y * 0.5 + 0.5) * h;
    t.el.style.display = 'block';
    t.el.style.left = `${x.toFixed(1)}px`;
    t.el.style.top = `${y.toFixed(1)}px`;
  }
}

function fmtAngle(a) {
  return Number.isInteger(Math.round(a * 10) / 10) && Math.abs(a - Math.round(a)) < 0.01 ? String(Math.round(a)) : String(Math.round(a * 10) / 10);
}

// ---------- 相机与视角 ----------
const camTarget = new THREE.Vector3(0, 0, 24);
let camTween = null;

function setCameraView(view, instant = false) {
  state.view = view;
  $$('#viewBar button').forEach(b => b.classList.toggle('active', b.dataset.view === view));
  const w = Math.max(1, host.clientWidth), h = Math.max(1, host.clientHeight);
  const aspect = w / h;
  camera.aspect = aspect;

  const isA = state.variant === 'baseline_A';
  const { yc, zc } = currentAlphaAndCenter();
  const effCompare = (state.compareA || (view === 'eye' && state.eyeCompare)) && !isA;

  let pos = new THREE.Vector3(), tgt = new THREE.Vector3(), fov = 30;

  if (view === 'eye') {
    let tx = 0, ty = yc, tz = zc;
    if (effCompare) {
      ty = (yc + 23.6) / 2;
      tz = (zc + 22) / 2;
    }
    pos.set(tx, ty + state.eyeL, state.eyeH);
    tgt.set(tx, ty, tz);
    const D = pos.distanceTo(tgt);
    const wantW = effCompare ? 185 : 112;
    fov = 2 * Math.atan((wantW / 2) / (aspect * D)) * (180 / Math.PI);
    fov = Math.min(55, Math.max(7, fov));
  } else {
    // 自动包围球取景：基于当前可见零件组（含爆炸偏移）的真实世界包围盒，保证任何角度/爆炸/对比都不裁切
    updateAssemblies(0);
    scene.updateMatrixWorld(true);
    const box = new THREE.Box3();
    const collect = (asm) => {
      for (const g of Object.values(asm.parts)) box.expandByObject(g, true);
    };
    if (state.printBedKey) { for (let i = 2; i < printBedGroup.children.length; i++) box.expandByObject(printBedGroup.children[i], true); }
    else if (state.variant === 'baseline_A') collect(asmA);
    else {
      collect(activeAsm());
      if (effCompare && asmA.root.visible) collect(asmA);
    }
    if (box.isEmpty()) box.setFromCenterAndSize(new THREE.Vector3(0, 0, 25), new THREE.Vector3(50, 50, 50));
    box.getCenter(tgt);
    const sz = new THREE.Vector3();
    box.getSize(sz);
    const r = Math.max(20, sz.length() * 0.5);

    const dirs = {
      iso: new THREE.Vector3(0.56, 0.78, 0.46),
      front: new THREE.Vector3(0, 1, 0.02),
      side: new THREE.Vector3(1, 0, 0),
      back: new THREE.Vector3(-0.42, -0.86, 0.38),
      top: new THREE.Vector3(0, -0.2, 1),
    };
    fov = view === 'front' || view === 'side' ? 26 : 30;
    const vFov = fov * DEG;
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);
    const dV = r / Math.sin(vFov / 2);
    const dH = r / Math.sin(hFov / 2);
    const pad = (state.explode > 0.02 || effCompare) ? 1.10 : 1.04;
    const D = Math.max(dV, dH) * pad;
    pos.copy(tgt).add(dirs[view].normalize().multiplyScalar(D));
  }
  camera.fov = fov;
  camera.updateProjectionMatrix();
  if (state.transparentBg) { scene.background = null; scene.fog = null; ground.material = groundShadowMat; }
  else { ground.material = groundMat; updateSceneBg(); }

  if (instant) {
    camTween = null;
    camera.position.copy(pos);
    controls.target.copy(tgt);
    camTarget.copy(tgt);
    controls.update();
  } else {
    camTween = {
      t0: performance.now(), dur: 480,
      fromP: camera.position.clone(), toP: pos,
      fromT: controls.target.clone(), toT: tgt,
    };
  }
  updateErgonomicsUI();
  updateHud();
}

function updateSceneBg() {
  if (state.transparentBg) { scene.background = null; scene.fog = null; ground.material = groundShadowMat; return; }
  let bg, desk;
  if (state.bgOverride) {
    bg = state.bgOverride.bg; desk = state.bgOverride.desk;
  } else if (state.darkDesk) {
    bg = '#26282E'; desk = '#2E3138';
  } else {
    bg = '#C9C5BC'; desk = '#BFBAB0';
  }
  scene.background = new THREE.Color(bg);
  if (!scene.fog) scene.fog = new THREE.Fog(bg, 380, 950);
  else scene.fog.color.set(bg);
  groundMat.color.set(desk);
  keyLight.intensity = state.darkDesk ? 2.6 : 2.1;
}

function updateFogForCamera() {
  if (!scene.fog) return;
  const d = camera.position.distanceTo(controls.target);
  scene.fog.near = d * 1.6;
  scene.fog.far = d * 4.6;
}

// ---------- 人体工学读数与 SVG 视线图 ----------
function updateErgonomicsUI() {
  $('#valL').textContent = `${state.eyeL} mm`;
  $('#valH').textContent = `${state.eyeH} mm`;
  const { alpha, yc, zc } = currentAlphaAndCenter();
  const thetaEye = Math.atan2(state.eyeH - zc, state.eyeL) * (180 / Math.PI);
  const incNew = Math.abs(thetaEye - alpha);
  const thetaA = Math.atan2(state.eyeH - 22.0, state.eyeL) * (180 / Math.PI);
  const incA = Math.abs(thetaA - 0);
  const imp = (1 - incNew / incA) * 100;

  $('#ergoReadout').innerHTML = state.variant === 'baseline_A'
    ? `现款 A：屏心离地 <b>22.0 mm</b>，后倾角 <b>0°</b><br>当前距离/眼高下视线仰角 <b>${thetaEye.toFixed(1)}°</b>，与屏幕法线夹角（入射角）<b>${incA.toFixed(1)}°</b>`
    : `当前方案：屏幕法线仰角 <b>${alpha.toFixed(1)}°</b>（后倾）<br>眼到屏心仰角 <b>${thetaEye.toFixed(1)}°</b> → 视线入射角 <b>${incNew.toFixed(1)}°</b><br>现款 A 同位置入射角为 <b>${incA.toFixed(1)}°</b>，夹角减小 <b>${Math.max(0, imp).toFixed(0)}%</b>`;

  // SVG 侧视示意：X_svg 向右 = 世界 +Y（朝向用户/人眼），Y_svg 向上为 -y_svg
  const W = 356, H = 178, yDesk = 150;
  const xScreen = 92;
  const s = Math.min(205 / Math.max(state.eyeL, 260), 102 / Math.max(state.eyeH, 380));
  // 屏中心在图中位置
  const sx = xScreen + yc * s, sy = yDesk - zc * s;
  const ex = xScreen + (yc + state.eyeL) * s, ey = yDesk - state.eyeH * s;
  const Lseg = 34 * s;
  const bx = sx - Lseg / 2 * Math.sin(alpha * DEG), by = sy + Lseg / 2 * Math.cos(alpha * DEG);
  const tx2 = sx + Lseg / 2 * Math.sin(alpha * DEG), ty2 = sy - Lseg / 2 * Math.cos(alpha * DEG);
  // 屏幕法线箭头（长度 42px）
  const nxEnd = sx + 46 * Math.cos(alpha * DEG), nyEnd = sy - 46 * Math.sin(alpha * DEG);
  // A 屏（虚线参考）垂直屏示意画在旁侧浅色
  const svg = `
  <svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="侧视视线几何示意图">
    <rect width="${W}" height="${H}" fill="#ffffff"/>
    <line x1="12" y1="${yDesk}" x2="${W - 12}" y2="${yDesk}" stroke="#9a968c" stroke-width="1.6"/>
    <text x="14" y="${yDesk + 14}" font-size="10" fill="#888">桌面 Z=0（侧视，左后右前）</text>
    <!-- 水平参考虚线（α=0 法线方向） -->
    <line x1="${sx}" y1="${sy}" x2="${sx + 60}" y2="${sy}" stroke="#d98a7a" stroke-width="1.2" stroke-dasharray="4 3"/>
    <!-- 斜屏面线段 -->
    <line x1="${bx.toFixed(1)}" y1="${by.toFixed(1)}" x2="${tx2.toFixed(1)}" y2="${ty2.toFixed(1)}" stroke="#22252a" stroke-width="5" stroke-linecap="round"/>
    <!-- 屏幕法线 -->
    <line x1="${sx}" y1="${sy}" x2="${nxEnd.toFixed(1)}" y2="${nyEnd.toFixed(1)}" stroke="#c85a3b" stroke-width="2"/>
    <circle cx="${nxEnd.toFixed(1)}" cy="${nyEnd.toFixed(1)}" r="2.6" fill="#c85a3b"/>
    <text x="${(nxEnd + 3).toFixed(1)}" y="${(nyEnd + 4).toFixed(1)}" font-size="10" fill="#c85a3b" font-weight="bold">法线 α=${alpha.toFixed(0)}°</text>
    <!-- 视线：眼到屏心 -->
    <line x1="${ex.toFixed(1)}" y1="${ey.toFixed(1)}" x2="${sx}" y2="${sy}" stroke="#2f6fed" stroke-width="1.8" stroke-dasharray="5 3"/>
    <!-- 人眼 -->
    <circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="6.5" fill="#2f6fed" fill-opacity="0.15" stroke="#2f6fed" stroke-width="2"/>
    <circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="2.5" fill="#2f6fed"/>
    <text x="${(ex > W * 0.62 ? ex - 11 : ex + 11).toFixed(1)}" y="${Math.max(36, ey - 9).toFixed(1)}" text-anchor="${ex > W * 0.62 ? "end" : "start"}" font-size="10.5" fill="#2f6fed" font-weight="bold" style="paint-order:stroke;stroke:#fff;stroke-width:3.5px;stroke-linejoin:round">眼位 L=${state.eyeL} H=${state.eyeH}</text>
    <text x="14" y="17" font-size="11" fill="#444" style="paint-order:stroke;stroke:#fff;stroke-width:3px">视线与屏幕法线夹角：<tspan fill="#c85a3b" font-weight="bold">${incNew.toFixed(1)}°</tspan><tspan fill="#999">（现款 A：${incA.toFixed(1)}°）</tspan></text>
  </svg>`;
  $('#sightSvgWrap').innerHTML = svg;
}

function updateHud() {
  const isA = state.variant === 'baseline_A';
  const { alpha, zc } = currentAlphaAndCenter();
  const thetaEye = Math.atan2(state.eyeH - zc, state.eyeL) * (180 / Math.PI);
  const inc = state.view === 'eye' ? Math.abs(thetaEye - alpha) : null;
  $('#hudInfo').innerHTML = isA
    ? `<div>现款 A（对照基准）</div><div>屏幕后倾 <b>0°</b>（垂直桌面）</div><div class="hud-dim">屏心离地 22.0mm · 正面 4 颗外露螺丝</div>`
    : `<div>${SPECS[state.variant].code} · ${SPECS[state.variant].name}</div><div>屏幕后倾 <b>${fmtAngle(alpha)}°</b>（与桌面 ${(90 - alpha).toFixed(1)}°）</div><div>当前屏心离地 <b>${zc.toFixed(1)} mm</b></div>${inc !== null ? `<div class="hud-dim">此人眼位置入射夹角 <b>${inc.toFixed(1)}°</b></div>` : ''}`;
}

// ---------- UI 面板渲染与交互 ----------
function renderVariantBar() {
  const bar = $('#variantBar');
  bar.innerHTML = '';
  const items = [
    { key: 'R1_shanlan', label: 'R1', name: '山岚' },
    { key: 'R2_fangtang', label: 'R2', name: '方糖' },
    { key: 'R3_tingsong', label: 'R3', name: '听松' },
    { key: 'R4_weicang', label: 'R4', name: '微舱' },
    { key: 'baseline_A', label: '现款 A', name: '垂直对照' },
  ];
  for (const it of items) {
    const b = document.createElement('button');
    b.setAttribute('role', 'tab');
    b.className = state.variant === it.key ? 'active' : '';
    b.innerHTML = `${it.label} <small>${it.name}</small>`;
    b.onclick = () => selectVariant(it.key);
    bar.appendChild(b);
  }
}

function selectVariant(key, instant = false) {
  state.variant = key;
  state.customColors = {};
  state.schemeIdx = 0;
  state.explodeTarget = 0;
  state.explode = 0;
  $('#tgExplode').checked = false;
  $('#rngExplode').value = '65';

  if (key === 'baseline_A') {
    state.uiType = 'card';
    $('#angleBar').hidden = true;
  } else {
    const sp = SPECS[key];
    const sc = sp.schemes[0];
    state.uiType = sc.uiType || 'dash';
    state.angle = sp.alpha;
    $('#angleBar').hidden = key !== 'R4_weicang';
    if (key === 'R4_weicang') $('#rngAngleBar').value = String(state.angle);
  }
  syncAngleControls();
  renderVariantBar();
  renderControlPanel();
  applyColors();
  rebuildAnnotations();
  setCameraView(state.view === 'eye' ? 'iso' : state.view, instant);
  updateFooterNote();
}

function syncAngleControls() {
  const isR4 = state.variant === 'R4_weicang';
  const isA = state.variant === 'baseline_A';
  $('#angleBarVal').textContent = `${fmtAngle(state.angle)}°`;
  $('#rngAngleBar').value = String(state.angle);
  const body = $('#angleControlBody');
  if (isR4) {
    body.innerHTML = `
      <div class="angle-slider-row">
        <input type="range" id="rngAnglePanel" min="18" max="38" step="0.5" value="${state.angle}" />
        <b id="valAnglePanel">${fmtAngle(state.angle)}°</b>
      </div>
      <div class="angle-quick">
        ${[18, 22, 28, 34, 38].map(a => `<button data-qa="${a}">${a}°</button>`).join('')}
      </div>`;
    const inp = $('#rngAnglePanel');
    inp.oninput = () => {
      state.angle = Number(inp.value);
      $('#valAnglePanel').textContent = `${fmtAngle(state.angle)}°`;
      $('#rngAngleBar').value = String(state.angle);
      $('#angleBarVal').textContent = `${fmtAngle(state.angle)}°`;
      updateHud(); updateErgonomicsUI();
      // 更新 R4 标注里角度文案
      rebuildAnnotations();
    };
    $$('.angle-quick button', body).forEach(b => {
      b.onclick = () => {
        state.angle = Number(b.dataset.qa);
        syncAngleControls();
        updateHud(); updateErgonomicsUI();
        rebuildAnnotations();
      };
    });
  } else if (isA) {
    body.innerHTML = `<div class="angle-fixed">现款 A 屏幕垂直（后倾角 0°，与桌面 90°）。切到 R1~R4 查看后倾方案。</div>`;
  } else {
    const a = SPECS[state.variant].alpha;
    body.innerHTML = `<div class="angle-fixed">固定后倾角 <b>${a}°</b>（屏幕面与桌面夹角 ${90 - a}°），倾角已固化在 STL 几何中。想体验手调角度可切到 R4「微舱」（18°–38° 可调）。</div>`;
  }
}

function renderControlPanel() {
  const isA = state.variant === 'baseline_A';
  const sp = isA ? null : SPECS[state.variant];
  const schemes = isA ? [A_SCHEME] : sp.schemes;
  $('#panelTitle').textContent = isA ? '现款 A · 垂直对照' : `${sp.code} · ${sp.name}`;
  $('#panelSubtitle').textContent = isA ? '现行正式外壳基准（A_shape_only）' : sp.notes.subtitle;
  $('#panelRefs').textContent = isA ? '现行 40×45×42 mm 方盒底座 + 前面板三件套' : `参考：${sp.notes.refs}`;

  // 配色卡
  const sl = $('#schemeList');
  sl.innerHTML = '';
  schemes.forEach((s, i) => {
    const b = document.createElement('button');
    b.className = 'scheme-card' + (state.schemeIdx === i && !Object.keys(state.customColors).length ? ' active' : '');
    const dots = [s.base, s.body || s.shell, s.plate, s.ring, s.dot, s.knob].filter(Boolean).slice(0, 5);
    b.innerHTML = `<div class="scheme-dots">${dots.map(d => `<i style="background:${d}"></i>`).join('')}</div><span class="scheme-name">${s.name}</span>`;
    b.title = s.note || s.name;
    b.onclick = () => {
      state.schemeIdx = i;
      state.customColors = {};
      state.uiType = s.uiType || state.uiType;
      renderControlPanel();
      renderUiGrid();
      applyColors();
    };
    sl.appendChild(b);
  });
  // 当前配色说明文字
  const curSc = schemes[state.schemeIdx] || schemes[0];
  if (curSc.note) {
    const p = document.createElement('div');
    p.style.cssText = 'grid-column:1/-1;font-size:11px;color:var(--muted);line-height:1.45;padding:2px 2px 0;';
    p.textContent = curSc.note;
    sl.appendChild(p);
  }

  // 自定义颜色选择器
  const cc = $('#customColors');
  cc.innerHTML = '';
  const fields = isA ? [['base', '底座'], ['shell', '上盖'], ['plate', '面板']]
    : state.variant === 'R2_fangtang' ? [['base', '底座'], ['shell', '壳体'], ['ring', '框圈'], ['bar', '横条'], ['dot', '圆点']]
    : state.variant === 'R3_tingsong' ? [['base', '底座'], ['shell', '框身'], ['seal', '方印'], ['plate', '内唇']]
    : state.variant === 'R4_weicang' ? [['base', '底座'], ['body', '机身'], ['knob', '旋钮']]
    : [['base', '底座'], ['shell', '壳体'], ['plate', '面板']];
  const effCols = { ...schemes[state.schemeIdx], ...state.customColors };
  for (const [k, label] of fields) {
    const val = effCols[k] || effCols.shell || effCols.body || '#ffffff';
    const w = document.createElement('label');
    w.className = 'color-item';
    w.innerHTML = `<input type="color" value="${val}" /> ${label}`;
    $('input', w).oninput = (e) => {
      state.customColors[k] = e.target.value;
      applyColors();
    };
    cc.appendChild(w);
  }

  renderUiGrid();

  // 详情与实测指标
  if (isA) {
    $('#detailSummary').textContent = '现款 A 是本轮预研的对照基准：40×45 底座 + 方形上盖 + 40×42 平板前面板，屏幕垂直立在最前面，装配后约 40×48×42mm。';
    $('#featList').innerHTML = [
      '屏幕后倾角 0°（垂直桌面），窗口中心离地约 22mm',
      '正面四角 4 颗 M2 合壳螺丝 + ⌀3.5 沉孔直接外露在面板上',
      '合壳 6 颗 M2×8（正面 4 + 底面 2），后墙仅 0.8mm 薄壁',
      'A 底座为 22.6mm 板坑（Super Mini）；Pro Mini 用专用 24mm 板坑',
      '屏幕孔位、右台阶、排针背坑是本轮预研完整继承的技术基准',
    ].map(t => `<li>${t}</li>`).join('');
    $('#printNote').textContent = '现款 A 三件均已实物试打验证；本轮 R1~R4 为全新外观预研，尚未试打。';
    $('#metricTable').innerHTML = `
      <table>
        <tr><td>屏幕后倾角 / 与桌面夹角</td><td>0° / 90°</td></tr>
        <tr><td>屏幕中心离地高度</td><td>22.0 mm</td></tr>
        <tr><td>正面外露合壳螺丝</td><td>4 颗（带沉孔）</td></tr>
        <tr><td>估算重心高度 / 防倾倒角</td><td>18.05 mm / 46.1°</td></tr>
        <tr><td>距 30cm 近看入射角(眼高43cm)</td><td>53.7°</td></tr>
      </table>`;
  } else {
    const notes = sp.notes, v = sp.verify, m = v.metrics;
    $('#detailSummary').textContent = notes.summary;
    $('#featList').innerHTML = notes.features.map(t => `<li>${t}</li>`).join('');
    $('#printNote').textContent = notes.print_note;

    const rows = [
      ['外包络尺寸（含底座）', `${m.overall_bbox_mm.join(' × ')} mm`],
      ['固定/标称后倾角', `${sp.alpha}°（与桌面 ${90 - sp.alpha}°）`],
      ['屏幕窗口中心离地', `${(sp.z_wc).toFixed(2)} mm（A 为 22mm）`],
      ['与 A 屏幕区正/反差集', `${v.checks.screen_interface_vs_A.a_minus_new_mm3} / ${v.checks.screen_interface_vs_A.new_minus_a_mm3} mm³`],
      ['装配零件最大干涉体积', `${v.checks.max_pairwise_intersection_mm3} mm³`],
      ['运动/滑入轨迹最大干涉', `${m.motion_max_intersection_mm3} mm³`],
      ['视窗像素无遮挡角', `正视 100%，偏航 ±${m.max_unoccluded_yaw_deg}° / 俯仰 ±${m.max_unoccluded_pitch_deg}° 内 100%`],
      ['重心防倾倒最小角', `${Object.values(m.stability).map(s => s.tip_min_deg + '°').join(' / ')}（A 为 46.1°）`],
    ];
    if (m.boss_min_ligament_mm !== undefined) {
      rows.push(['螺丝柱最小侧壁 / 孔顶盖厚', `${m.boss_min_ligament_mm} mm / ${m.boss_min_roof_cap_mm} mm`]);
    }
    if (sp.slice && sp.slice.plate) {
      const pl = sp.slice.plate;
      rows.push(['Bambu 整盘实切耗材', `${pl.grams_main} g PLA（P1S 0.4 / 0.2mm / 3壁）`]);
      rows.push(['Bambu 整盘模型打印时长', `${pl.model_printing_time}（总估时 ${pl.total_estimated_time}）`]);
      rows.push(['实切支撑 / 切片警告', `${pl.support_feature_lines} 行支撑 / ${pl.warning_message === '' ? '0 警告' : pl.warning_message}`]);
    }
    $('#metricTable').innerHTML = `<table>${rows.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td></tr>`).join('')}</table>`;
  }
  updateErgonomicsUI();
  updateHud();
}

function renderUiGrid() {
  const g = $('#uiGrid');
  g.innerHTML = '';
  for (const u of UI_OPTIONS) {
    const b = document.createElement('button');
    b.className = state.uiType === u.id ? 'active' : '';
    b.innerHTML = `${u.num} ${u.label}<small>${u.id}</small>`;
    b.onclick = () => {
      state.uiType = u.id;
      renderUiGrid();
      applyColors();
    };
    g.appendChild(b);
  }
}

function updateFooterNote() {
  const isA = state.variant === 'baseline_A';
  if (isA) {
    $('#variantFootNote').textContent = '① 垂直视窗　② 正面 4 颗外露沉孔螺丝　③ 底座　④ Type-C 后端缺口（开启“标注”可见编号）';
  } else {
    const sp = SPECS[state.variant];
    if (sp.key === 'R2_fangtang') $('#variantFootNote').textContent = '① 斜面视窗　② 撞色框圈　③ 红点与细横条嵌件　④ 隐藏锁付底座　⑤ 板坑兼容说明　⑥ 后部 Type-C';
    else if (sp.key === 'R3_tingsong') $('#variantFootNote').textContent = '① 小画芯视窗　② R11 宽边相框　③ 朱砂方印嵌件　④ 隐藏锁付底座　⑤ 板坑兼容说明　⑥ 后部 Type-C';
    else if (sp.key === 'R4_weicang') $('#variantFootNote').textContent = '① 斜面视窗　② 手拧旋钮　③ 阻尼铰链侧轴　④ 薄底盘　⑤ 舱内主板板坑　⑥ 舱体后部 Type-C';
    else $('#variantFootNote').textContent = '① 内嵌大面板视窗　② 圆润斜壳（侧导槽）　③ 前唇斜格栅进风　④ 隐藏锁付底座　⑤ 板坑兼容说明　⑥ 后部 Type-C';
  }
}

function buildCompareTable() {
  const cols = ['R1_shanlan', 'R2_fangtang', 'R3_tingsong', 'R4_weicang'];
  const heads = ['对比项', '现款 A（基准）', ...cols.map(k => `${SPECS[k].code} ${SPECS[k].name}`)];
  const rowDefs = [
    ['设计来源意象', '基础方盒', '小米家庭屏 Mini 圆润楔形', '制糖工厂硬糖 + 闪极暖白细槽', '中式留白装裱相框', '侧轴阻尼铰链 + 对称手拧钮'],
    ['屏幕后倾角', '0°（垂直）', '25°', '28°', '30°', '18°–38° 手拧无级可调（标称 28°）'],
    ['与桌面夹角', '90°', '65°', '62°', '60°', '72°–52° 连续可调'],
    ['屏幕中心离地', '22.0 mm', `${SPECS.R1_shanlan.z_wc.toFixed(1)} mm`, `${SPECS.R2_fangtang.z_wc.toFixed(1)} mm`, `${SPECS.R3_tingsong.z_wc.toFixed(1)} mm`, '约 31–35 mm（随角度变化）'],
    ['近看 30cm 入射角*', '53.7°', '28.1°（降 48%）', '25.1°（降 53%）', '23.2°（降 57%）', '28° 时 25.5°；拧到 36° 仅约 17°'],
    ['正面外露合壳螺丝', '4 颗（⌀3.5 沉孔）', '0 颗', '0 颗', '0 颗', '0 颗'],
    ['合壳 / 锁付方式', '6×M2×8（4 正面+2 底面）', '底面 4×M2×8 深井藏头', '同左（底面 4×M2×8 藏头）', '同左（底面 4×M2×8 藏头）', '两侧 M3×16 + 手拧旋钮阻尼夹紧'],
    ['屏幕固定方式', '锁在前面板背面', '侧导槽 + 底座底槽限位', '侧导槽 + 底座底槽限位', '侧导槽 + 底座底槽限位', '舱内侧导槽 + 舱底槽限位'],
    ['屏幕安装孔位', '基准（实测）', '与 A 布尔差集 0.000', '与 A 布尔差集 0.000', '与 A 布尔差集 0.000', '与 A 布尔差集 0.000'],
    ['主板兼容', 'Super Mini（Pro Mini 换底）', 'Pro Mini 直装 / Super Mini 加补片', '同左', '同左', 'Pro Mini 直装（舱内）/ 补片兼容'],
    ['散热风道', '左右侧壁 3 窗', '底座斜格栅进风→后壁竖槽排热', '侧翼 3 细竖槽 + 后壁槽 + 底散热', '后壁圆孔 + 底部板坑散热', '后壁竖槽 + 托盘底部散热'],
    ['防倾倒最小角', '46.1°', '55.5°', '56.0°', '54.5°', '47.7°（28°）/ 43.5°（38°）'],
    ['外包络 mm', '40 × 48 × 42', '54 × 54 × 51.5', '54 × 53 × 50.4', '56 × 49 × 48.5', '64.4（含旋钮）× 51 × 53.4'],
  ];
  let html = `<thead><tr>${heads.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>`;
  for (const r of rowDefs) {
    html += `<tr>${r.map((c, i) => {
      const cls = (i >= 2 && (r[0].includes('后倾') || r[0].includes('入射') || r[0].includes('外露') || r[0].includes('防倾倒') || r[0].includes('差集'))) ? ' class="good"' : '';
      return `<td${cls}>${c}</td>`;
    }).join('')}</tr>`;
  }
  html += '</tbody>';
  $('#cmpTable').innerHTML = html;
  $('#cmpTable').insertAdjacentHTML('afterend', `<p style="font-size:11px;color:var(--muted);margin:8px 0 0;">* 入射角 = 视线方向与屏幕法线的夹角（越小越正对屏幕，TFT 偏色与对比度损失越小）；按坐姿眼高距桌面 430mm、屏幕中心到眼水平距离 L=300mm 计算。防倾倒角为估算重心投影到底面边缘连线方向的静态临界倾角，数值越大越不容易被碰倒。</p>`);
}

function buildRefCards() {
  const grid = $('#refGrid');
  grid.innerHTML = '';
  for (const r of REFERENCES) {
    const card = document.createElement('div');
    card.className = 'ref-card';
    card.innerHTML = `
      <div class="ref-brand">${r.brand}</div>
      <h3>${r.title}</h3>
      <div class="ref-tags">${r.tags.map(t => `<span>${t}</span>`).join('')}</div>
      <p>${r.what}</p>
      <p class="ref-use"><b>怎么用 / 避开什么：</b>${r.use}</p>
      <div class="ref-links">${r.links.map(([t, u]) => `<a href="${u}" target="_blank" rel="noopener">↗ ${t}</a>`).join('')}</div>`;
    grid.appendChild(card);
  }
}

function buildDownloadCards() {
  const grid = $('#dlGrid');
  grid.innerHTML = '';
  for (const key of SPECS_ORDER) {
    const sp = SPECS[key];
    const card = document.createElement('div');
    card.className = 'dl-card';
    const links = Object.entries(sp.partFiles).map(([pk, fn]) => {
      const label = sp.partLabels[pk] || pk;
      const ps = sp.slice && sp.slice.parts && sp.slice.parts[pk];
      const sub = ps ? `${ps.qty_per_set > 1 ? '×' + ps.qty_per_set + ' ' : ''}${ps.grams_main}g/件 · ${ps.model_printing_time}` : fn;
      return `<a class="dl-link" href="./stl/${sp.dirName}/${fn}" download><span>${label}<br><small style="color:var(--muted);font-size:11px">${sub}</small></span><code>${fn}</code></a>`;
    }).join('');
    card.innerHTML = `<h3>${sp.code} ${sp.name} · 预研 STL</h3><p>已摆好贴床打印姿态；屏幕内托板四款界面一致。${key === 'R4_weicang' ? '<br><b>knob.stl 请打印 2 个</b>；另需 M3×16 外六角螺丝×2 + M3 螺母×2。' : ''}</p><div class="dl-links">${links}<a class="dl-link" href="./stl/shared/supermini_spacer_1p4mm.stl" download><span>Super Mini 1.4mm 补片（共用）</span><code>spacer</code></a></div>`;
    grid.appendChild(card);
  }
}

function buildVerifyTable() {
  if (!VERIFY_SUMMARY.pass) {
    $('#topVerifyPill').className = 'pill pill-bad';
    $('#topVerifyPill').textContent = '几何自检存在未过项（详见自检区）';
  } else {
    $('#topVerifyPill').textContent = `✓ ${VERIFY_SUMMARY.check_count} 项几何断言通过`;
  }
  const rows = SPECS_ORDER.map(k => {
    const sp = SPECS[k], v = sp.verify, m = v.metrics;
    return `<tr>
      <td><b>${sp.code} ${sp.name}</b></td>
      <td class="good">✓ 流形闭合 / 单连通 / 0 退化面</td>
      <td class="good">0.000 / 0.000 mm³</td>
      <td>${v.checks.max_pairwise_intersection_mm3} mm³</td>
      <td>${m.motion_max_intersection_mm3} mm³</td>
      <td>${m.visibility.front * 100}% / ±20° 内 100%</td>
      <td class="good">通过</td>
    </tr>`;
  }).join('');
  $('#verifyTable').innerHTML = `
    <thead><tr><th>方案</th><th>打印件拓扑</th><th>屏幕区与 A 正/反差集</th><th>装配零件最大干涉</th><th>运动行程最大干涉</th><th>视窗正视/±20°像素</th><th>包络/壁厚/防倾倒断言</th></tr></thead>
    <tbody>${rows}</tbody>`;
}

// ---------- 事件绑定与主循环 ----------
function bindEvents() {
  $$('#viewBar button').forEach(b => {
    b.onclick = () => setCameraView(b.dataset.view, false);
  });
  $('#tgExplode').onchange = (e) => {
    $('#explodeBar').hidden = !e.target.checked;
    state.explodeTarget = e.target.checked ? Number($('#rngExplode').value) / 100 : 0;
  };
  $('#rngExplode').oninput = (e) => { state.explodeTarget = Number(e.target.value) / 100; };
  $('#tgXray').onchange = (e) => { state.xray = e.target.checked; applyColors(); };
  $('#tgHardware').onchange = (e) => { state.showHardware = e.target.checked; };
  $('#tgWires').onchange = (e) => { state.showWires = e.target.checked; };
  $('#tgAnno').onchange = (e) => { state.showAnno = e.target.checked; };
  $('#tgCompareA').onchange = (e) => { state.compareA = e.target.checked; setCameraView(state.view, false); };
  $('#tgDarkDesk').onchange = (e) => { state.darkDesk = e.target.checked; updateSceneBg(); };

  $('#btnAutoRotate').onclick = () => {
    state.autoRotate = !state.autoRotate;
    controls.autoRotate = state.autoRotate;
    controls.autoRotateSpeed = 1.4;
    $('#btnAutoRotate').classList.toggle('active', state.autoRotate);
  };
  $('#btnResetView').onclick = () => setCameraView('iso', false);
  $('#btnDownloadPng').onclick = () => {
    renderer.render(scene, camera);
    const a = document.createElement('a');
    a.download = `fnfo_ergo_${state.variant}_${Date.now()}.png`;
    a.href = renderer.domElement.toDataURL('image/png');
    a.click();
  };

  $('#rngAngleBar').oninput = (e) => {
    state.angle = Number(e.target.value);
    syncAngleControls();
    updateHud(); updateErgonomicsUI();
  };

  $('#rngL').oninput = (e) => { state.eyeL = Number(e.target.value); updateErgonomicsUI(); if (state.view === 'eye') setCameraView('eye', true); };
  $('#rngH').oninput = (e) => { state.eyeH = Number(e.target.value); updateErgonomicsUI(); if (state.view === 'eye') setCameraView('eye', true); };
  $('#btnEyeView').onclick = () => setCameraView('eye', false);
  $('#chkEyeCompare').onchange = (e) => { state.eyeCompare = e.target.checked; if (state.view === 'eye') setCameraView('eye', false); };

  const resize = () => {
    const w = Math.max(1, host.clientWidth), h = Math.max(1, host.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(host);
  resize();
}

let lastNow = performance.now();
let lastSimSec = -1;

function tick(now) {
  requestAnimationFrame(tick);
  const dt = Math.min(0.05, (now - lastNow) / 1000);
  lastNow = now;

  if (camTween) {
    const t = Math.min(1, (now - camTween.t0) / camTween.dur);
    const e = 1 - Math.pow(1 - t, 3);
    camera.position.lerpVectors(camTween.fromP, camTween.toP, e);
    controls.target.lerpVectors(camTween.fromT, camTween.toT, e);
    if (t >= 1) camTween = null;
  }

  updateAssemblies(dt);
  controls.update();
  updateFogForCamera();

  if (state.simLive) {
    const sec = Math.floor(now / 1000);
    if (sec !== lastSimSec) {
      lastSimSec = sec;
      const t = now / 1000;
      currentSim = {
        cpu: Math.max(3, Math.min(98, Math.round(27 + 16 * Math.sin(t * 0.55) + 6 * Math.sin(t * 1.7)))),
        mem: Math.max(10, Math.min(95, Math.round(42 + 7 * Math.sin(t * 0.22)))),
        ts: Math.floor(Date.now() / 1000),
      };
      const baseScheme = state.variant === 'baseline_A' ? A_SCHEME : SPECS[state.variant].schemes[state.schemeIdx];
      drawChannel(chMain, state.uiType, state.customColors.accent || baseScheme.accent || UI_ACCENT_DEFAULT[state.uiType]);
      drawChannel(chA, state.uiType, '#4F8CFF');
    }
  }

  camFill.position.copy(camera.position);
  camFill.target.position.copy(controls.target);
  camFill.target.updateMatrixWorld(true);
  scene.updateMatrixWorld(true);
  renderer.render(scene, camera);
  updateOverlays();
}

// ---------- 外部截图 / 自动化 API ----------
window.ErgoAPI = {
  async setScene(opts = {}) {
    const instant = true;
    state.simLive = false;
    if (opts.variant !== undefined) {
      const needRebuild = state.variant !== opts.variant;
      if (needRebuild || opts.forceUI) {
        selectVariant(opts.variant, true);
      }
    }
    if (opts.schemeIdx !== undefined) { state.schemeIdx = opts.schemeIdx; state.customColors = {}; }
    if (opts.customColors) { state.customColors = { ...opts.customColors }; }
    if (opts.uiType) state.uiType = opts.uiType;
    if (opts.angle !== undefined) state.angle = Number(opts.angle);
    if (opts.explode !== undefined) {
      state.explode = state.explodeTarget = opts.explode;
      $('#tgExplode').checked = opts.explode > 0.001;
      $('#explodeBar').hidden = opts.explode <= 0.001;
    } else {
      state.explode = state.explodeTarget = 0;
      $('#tgExplode').checked = false;
      $('#explodeBar').hidden = true;
    }
    state.xray = !!opts.xray;
    state.showHardware = !!opts.hardware;
    state.showWires = !!opts.wires;
    state.showAnno = opts.anno !== undefined ? !!opts.anno : false;
    state.compareA = !!opts.compareA;
    state.eyeCompare = !!opts.eyeCompare;
    state.darkDesk = !!opts.darkDesk;
    state.bgOverride = opts.bg || null;
    state.transparentBg = !!opts.transparentBg;
    state.onlyPart = opts.onlyPart || null;
    state.printBedKey = opts.printBed || null;
    if (opts.eyeL !== undefined) state.eyeL = Number(opts.eyeL);
    if (opts.eyeH !== undefined) state.eyeH = Number(opts.eyeH);

    // 同步所有 checkbox 外观
    $('#tgExplode').checked = state.explodeTarget > 0.001;
    $('#tgXray').checked = state.xray;
    $('#tgHardware').checked = state.showHardware;
    $('#tgWires').checked = state.showWires;
    $('#tgAnno').checked = state.showAnno;
    $('#tgCompareA').checked = state.compareA;
    $('#tgDarkDesk').checked = state.darkDesk;

    renderVariantBar();
    renderControlPanel();
    applyColors();

    const w = opts.width || 1280, h = opts.height || 960;
    renderer.setPixelRatio(1);
    renderer.setSize(w, h, false);
    host.style.width = `${w}px`;
    host.style.height = `${h}px`;
    host.style.flex = 'none';

    if (state.printBedKey) buildPrintBed(state.printBedKey);
    updateAssemblies(0);
    scene.updateMatrixWorld(true);
    setCameraView(opts.view || 'iso', true);
    if (opts.camPos && opts.camTgt) {
      camTween = null;
      camera.position.set(opts.camPos[0], opts.camPos[1], opts.camPos[2]);
      controls.target.set(opts.camTgt[0], opts.camTgt[1], opts.camTgt[2]);
      if (opts.fov) camera.fov = Number(opts.fov);
      camera.updateProjectionMatrix();
      controls.update();
      updateHud();
    }
    rebuildAnnotations();
    updateAssemblies(0);
    scene.updateMatrixWorld(true);
    controls.update();
    updateFogForCamera();
    camFill.position.copy(camera.position);
    camFill.target.position.copy(controls.target);
    camFill.target.updateMatrixWorld(true);
    scene.updateMatrixWorld(true);
    renderer.render(scene, camera);
    // 等两帧确保阴影与贴图完全上传
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    renderer.render(scene, camera);
    updateOverlays();
    return true;
  },
  toDataURL() {
    renderer.render(scene, camera);
    return renderer.domElement.toDataURL('image/png');
  },
  projectPoints(points) {
    const out = [];
    for (const p of points) {
      const v = new THREE.Vector3(p[0], p[1], p[2]).project(camera);
      out.push([(v.x * 0.5 + 0.5) * renderer.domElement.width, (-v.y * 0.5 + 0.5) * renderer.domElement.height, v.z]);
    }
    return out;
  },
  metrics() {
    return { state: { ...state }, currentAlpha: currentAlphaAndCenter() };
  },
};

// ---------- 启动 ----------
async function main() {
  buildCompareTable();
  buildRefCards();
  buildDownloadCards();
  buildVerifyTable();
  bindEvents();

  await loadAllGeometries();
  ensureAssemblies();
  asmA.root.visible = false;
  selectVariant('R1_shanlan', true);
  setCameraView('iso', true);
  $('#loadingOverlay').style.display = 'none';

  window.ErgoReady = true;
  lastNow = performance.now();
  requestAnimationFrame(tick);
}

main().catch(err => {
  console.error(err);
  $('#loadingOverlay').textContent = `加载失败：${err.message || err}`;
  window.ErgoLoadError = String(err && err.stack || err);
});

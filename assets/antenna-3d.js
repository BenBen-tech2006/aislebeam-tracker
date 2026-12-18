// Xem 3D thiết kế anten thực tế (mục "Anten thiết kế thực tế" trong tab Anten).
// Đơn phần tử ↔ mảng 2×8; xoay / zoom / pan bằng chuột và cảm ứng (OrbitControls); bật tắt và tách lớp
// (bức xạ, substrate, feed, ground); đường kích thước có nhãn.
// Hình học lấy từ result.json → "geometry": đường dẫn tới geometry.json xuất từ .aedt (tools/hfss/aedt_geometry.py),
// hoặc đối tượng kích thước đủ mọi trường (xem tools/hfss/README.md). Không có hoặc thiếu trường thì KHÔNG dựng
// mô hình giả: hiện chỗ trống "chờ dữ liệu từ HFSS". Chỉ đọc dữ liệu, không ghi gì.
import * as THREE from "three";
import { OrbitControls } from "./vendor/three/OrbitControls.js";
import { tok, esc } from "./chart.js";

const C0 = 299.792458; // mm·GHz
const LAYERS = [
  { id: "radiator", color: "scene-copper" },
  { id: "substrate", color: "scene-substrate" },
  { id: "feed", color: "scene-feed" },
  { id: "ground", color: "scene-ground" },
];
const LAYER_NAME = { radiator: { crossed_dipole: "Dipole chéo", patch: "Patch" }, substrate: "Substrate", feed: "Feed", ground: "Ground" };
const TYPE_NAME = { crossed_dipole: "Crossed dipole khe H (±45°)", patch: "Patch treo trên khe khí, probe ±45°" };

// Trường bắt buộc khi "geometry" là đối tượng kích thước (mm). Mọi số phải lấy từ HFSS; thiếu một trường là không dựng.
const REQ = {
  crossed_dipole: ["ground.x", "ground.y", "ground.t", "substrate.x", "substrate.y", "substrate.h", "height",
    "dipole.arm_len", "dipole.arm_w", "dipole.r0", "dipole.slot_len", "dipole.slot_w", "dipole.slot_sep",
    "feed.balun_w", "feed.board_t", "feed.line_w", "feed.sma_d"],
  patch: ["ground.x", "ground.y", "ground.t", "substrate.x", "substrate.y", "substrate.h", "height",
    "patch.x", "patch.y", "patch.probe_offset", "patch.probe_d", "feed.sma_d"],
  array: ["array.nx", "array.ny", "array.dx", "array.dy", "array.ground_x", "array.ground_y"],
};

const V = { kind: "element", explode: 0, dims: true, airbox: false, hide: {}, view: null, geomCache: {}, arrayDef: null };

async function loadArrayDefaults() {
  if (V.arrayDef) return V.arrayDef;
  try {
    const a = (await (await fetch(`data/antenna/antenna.json?t=${Date.now()}`)).json())?.design?.array;
    if (a && Number.isFinite(a.nx) && Number.isFinite(a.ny) && Number.isFinite(a.dx_mm) && Number.isFinite(a.dy_mm)) {
      return (V.arrayDef = { nx: a.nx, ny: a.ny, dx: a.dx_mm, dy: a.dy_mm, source: "antenna.json" });
    }
  } catch (_) {}
  return (V.arrayDef = { nx: 8, ny: 2, dx: 37.5, dy: 42, source: "mặc định" });
}

async function loadGeomFile(url) {
  if (!url || typeof url !== "string") return null;
  if (V.geomCache[url]) return V.geomCache[url];
  try {
    const g = await (await fetch(`${url}?t=${Date.now()}`)).json();
    if (g && g.schema === "aislebeam-antenna-geometry/1") { V.geomCache[url] = g; return g; }
  } catch (_) {}
  return null;
}

// Dựng THREE.ShapeGeometry trong mặt phẳng bất kỳ từ mảng điểm 3D + lỗ 3D
function polyGeo3D(pts, holes) {
  const p0 = new THREE.Vector3(...pts[0]);
  const u = new THREE.Vector3(...pts[1]).sub(p0).normalize();
  const n = new THREE.Vector3();
  for (let i = 2; i < pts.length; i++) {
    const w = new THREE.Vector3(...pts[i]).sub(p0);
    n.crossVectors(u, w);
    if (n.lengthSq() > 1e-10) break;
  }
  n.normalize();
  const v = new THREE.Vector3().crossVectors(n, u).normalize();
  const proj = (p) => { const d = new THREE.Vector3(...p).sub(p0); return [d.dot(u), d.dot(v)]; };
  const s = new THREE.Shape();
  const p2 = pts.map(proj);
  s.moveTo(p2[0][0], p2[0][1]);
  for (let i = 1; i < p2.length; i++) s.lineTo(p2[i][0], p2[i][1]);
  s.closePath();
  if (holes && holes.length) {
    for (const h of holes) {
      const h2 = h.map(proj), hp = new THREE.Path();
      hp.moveTo(h2[0][0], h2[0][1]);
      for (let i = 1; i < h2.length; i++) hp.lineTo(h2[i][0], h2[i][1]);
      hp.closePath();
      s.holes.push(hp);
    }
  }
  const geo = new THREE.ShapeGeometry(s);
  const m = new THREE.Matrix4().makeBasis(u, v, n).setPosition(p0);
  geo.applyMatrix4(m);
  return geo;
}

function buildExactScene(geom, st, tiling = null) {
  const polyOff = { polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 };
  const M = {
    copper: new THREE.MeshStandardMaterial({ color: tok("scene-copper"), metalness: 0.9, roughness: 0.3, side: THREE.DoubleSide, ...polyOff }),
    ground: new THREE.MeshStandardMaterial({ color: tok("scene-ground"), metalness: 0.65, roughness: 0.4, side: THREE.DoubleSide, ...polyOff }),
    sub: new THREE.MeshStandardMaterial({ color: tok("scene-substrate"), transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide, roughness: 0.6 }),
    feed: new THREE.MeshStandardMaterial({ color: tok("scene-feed"), metalness: 0.75, roughness: 0.35, side: THREE.DoubleSide, ...polyOff }),
    port: new THREE.MeshStandardMaterial({ color: tok("scene-probe"), metalness: 0.25, roughness: 0.45, side: THREE.DoubleSide, ...polyOff }),
    air: new THREE.LineBasicMaterial({ color: tok("scene-rack-edge"), transparent: true, opacity: 0.45 }),
  };
  const root = new THREE.Group();
  const L = Object.fromEntries(LAYERS.map((l) => [l.id, new THREE.Group()]));
  const airGroup = new THREE.Group();
  Object.values(L).forEach((x) => root.add(x));
  root.add(airGroup);

  const offsets = [];
  if (tiling) {
    for (let j = 0; j < tiling.ny; j++) {
      for (let i = 0; i < tiling.nx; i++) {
        offsets.push([(i - (tiling.nx - 1) / 2) * tiling.dx, (j - (tiling.ny - 1) / 2) * tiling.dy]);
      }
    }
  } else {
    offsets.push([0, 0]);
  }

  let airPart = null;
  for (const p of geom.parts) {
    if (p.role === "airbox") {
      if (p.kind === "box") airPart = p;
      continue;
    }
    const nl = p.name.toLowerCase();
    let layer = "radiator", mat = M.copper, rOrder = 0;
    if (p.role === "substrate") { layer = "substrate"; mat = M.sub; rOrder = 2; }
    else if (p.role === "port") { layer = "feed"; mat = M.port; rOrder = 1; }
    else if (nl.startsWith("ground_")) { layer = "ground"; mat = M.ground; }
    else if (nl.startsWith("feed") || nl.startsWith("gamma") || nl.startsWith("bal") || nl.startsWith("jmp") || nl.startsWith("shortpin") || nl.startsWith("decpin")) { layer = "feed"; mat = M.feed; }

    let geo = null, basePos = [0, 0, 0];
    if (p.kind === "box") {
      const [ox, oy, oz] = p.origin, [sx, sy, sz] = p.size;
      if (p.holes && p.holes.length) {
        const s = new THREE.Shape();
        s.moveTo(ox, oy); s.lineTo(ox + sx, oy); s.lineTo(ox + sx, oy + sy); s.lineTo(ox, oy + sy); s.closePath();
        for (const h of p.holes) {
          if (h.kind === "cylinder") {
            const hp = new THREE.Path();
            hp.absarc(h.cx, h.cy, h.radius, 0, Math.PI * 2, true);
            s.holes.push(hp);
          }
        }
        geo = new THREE.ExtrudeGeometry(s, { depth: sz, bevelEnabled: false, curveSegments: 24 });
        basePos = [0, 0, oz];
      } else {
        geo = new THREE.BoxGeometry(sx, sy, sz);
        basePos = [ox + sx / 2, oy + sy / 2, oz + sz / 2];
      }
    } else if (p.kind === "cylinder") {
      const [cx, cy, cz] = p.center;
      geo = new THREE.CylinderGeometry(p.radius, p.radius, p.height, 24);
      if ((p.axis || "Z") === "Z") geo.rotateX(Math.PI / 2);
      basePos = [cx, cy, cz + p.height / 2];
    } else if (p.kind === "polygon") {
      geo = polyGeo3D(p.points, p.holes);
      // Chống z-fighting cho mặt phẳng đồng trùng với mặt substrate
      const zs = p.points.map((q) => q[2]);
      const isHoriz = Math.max(...zs) - Math.min(...zs) < 1e-4;
      if (isHoriz) {
        basePos[2] += zs[0] > 0 ? 0.02 : -0.02;
      } else if (nl.includes("rim")) {
        const cx = p.points.reduce((a, q) => a + q[0], 0) / p.points.length;
        const cy = p.points.reduce((a, q) => a + q[1], 0) / p.points.length;
        const len = Math.hypot(cx, cy);
        if (len > 0.1) { basePos[0] += (0.02 * cx) / len; basePos[1] += (0.02 * cy) / len; }
      }
    }
    if (!geo) continue;
    for (const [ox, oy] of offsets) {
      const mesh = new THREE.Mesh(geo, mat);
      mesh.renderOrder = rOrder;
      mesh.position.set(basePos[0] + ox, basePos[1] + oy, basePos[2]);
      L[layer].add(mesh);
    }
  }

  const [ebmin, ebmax] = [geom.bbox.min, geom.bbox.max];
  const minOx = offsets[0][0], maxOx = offsets[offsets.length - 1][0];
  const minOy = offsets[0][1], maxOy = offsets[offsets.length - 1][1];
  const bmin = [ebmin[0] + minOx, ebmin[1] + minOy, ebmin[2]];
  const bmax = [ebmax[0] + maxOx, ebmax[1] + maxOy, ebmax[2]];
  const dx = bmax[0] - bmin[0], dy = bmax[1] - bmin[1], dz = bmax[2] - bmin[2];

  if (airPart) {
    const [aox, aoy, aoz] = airPart.origin, [asx, asy, asz] = airPart.size;
    const padX = asx - (ebmax[0] - ebmin[0]), padY = asy - (ebmax[1] - ebmin[1]), padZ = asz - (ebmax[2] - ebmin[2]);
    const sx = tiling ? dx + padX : asx, sy = tiling ? dy + padY : asy, sz = asz;
    const cx = tiling ? (bmin[0] + bmax[0]) / 2 : aox + asx / 2;
    const cy = tiling ? (bmin[1] + bmax[1]) / 2 : aoy + asy / 2;
    const cz = tiling ? (bmin[2] + bmax[2]) / 2 + (aoz + asz / 2 - (ebmin[2] + ebmax[2]) / 2) : aoz + asz / 2;
    const wf = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(sx, sy, sz)), M.air);
    wf.position.set(cx, cy, cz);
    airGroup.add(wf);
  }

  const D = st.dims, s = tiling ? Math.max(dx, dy) / 60 : 1;
  D.items.forEach((d) => d.el.remove()); D.items = [];
  dimLine(L.ground, [bmin[0], bmin[1] - 5 * s, 0], [bmax[0], bmin[1] - 5 * s, 0], [0, 1.8 * s, 0], mm(dx), D);
  dimLine(L.ground, [bmax[0] + 5 * s, bmin[1], 0], [bmax[0] + 5 * s, bmax[1], 0], [1.8 * s, 0, 0], mm(dy), D);
  dimLine(L.feed, [bmin[0] - 5 * s, bmax[1], bmin[2]], [bmin[0] - 5 * s, bmax[1], bmax[2]], [1.8 * s, 0, 0], `z ${mm(dz)}`, D);
  if (tiling) {
    const topZ = bmax[2];
    if (tiling.nx > 1) {
      const [ax, ay] = offsets[offsets.length - tiling.nx], [bx] = offsets[offsets.length - tiling.nx + 1];
      dimLine(L.substrate, [ax, ay + (ebmax[1] - ebmin[1]) / 2 + 5 * s, topZ], [bx, ay + (ebmax[1] - ebmin[1]) / 2 + 5 * s, topZ], [0, 2 * s, 0], `dx ${mm(tiling.dx)}`, D);
    }
    if (tiling.ny > 1) {
      const [cx, cy] = offsets[0], [, ny_y] = offsets[tiling.nx];
      dimLine(L.substrate, [cx - (ebmax[0] - ebmin[0]) / 2 - 5 * s, cy, topZ], [cx - (ebmax[0] - ebmin[0]) / 2 - 5 * s, ny_y, topZ], [2 * s, 0, 0], `dy ${mm(tiling.dy)}`, D);
    }
  }
  return { root, L, airGroup, size: Math.max(dx, dy, dz), H: dz, center: [(bmin[0] + bmax[0]) / 2, (bmin[1] + bmax[1]) / 2, (bmin[2] + bmax[2]) / 2] };
}

function exactPartDimText(p) {
  if (p.kind === "box") return `${mm(p.size[0])} × ${mm(p.size[1])} × ${mm(p.size[2])} (z=${mm(p.origin[2])})${p.holes ? `, ${p.holes.length} lỗ` : ""}`;
  if (p.kind === "cylinder") return `Ø ${mm(2 * p.radius)} × ${mm(p.height)} tại (${+p.center[0].toFixed(2)}, ${+p.center[1].toFixed(2)}, ${+p.center[2].toFixed(2)})`;
  const xs = p.points.map((q) => q[0]), ys = p.points.map((q) => q[1]), zs = p.points.map((q) => q[2]);
  const dx = Math.max(...xs) - Math.min(...xs), dy = Math.max(...ys) - Math.min(...ys), dz = Math.max(...zs) - Math.min(...zs);
  return `${mm(dx)} × ${mm(dy)}${dz > 0.01 ? ` × ${mm(dz)}` : ` (z=${mm(zs[0])})`}${p.holes ? `, ${p.holes.length} lỗ` : ""}`;
}

function exactCardHtml(kind, geom, res, tiling = null) {
  const [ebmin, ebmax] = [geom.bbox.min, geom.bbox.max];
  const spanX = tiling ? (tiling.nx - 1) * tiling.dx + (ebmax[0] - ebmin[0]) : ebmax[0] - ebmin[0];
  const spanY = tiling ? (tiling.ny - 1) * tiling.dy + (ebmax[1] - ebmin[1]) : ebmax[1] - ebmin[1];
  const bboxTxt = `${mm(spanX)} × ${mm(spanY)} × ${mm(ebmax[2] - ebmin[2])}`;
  const hasAir = geom.parts.some((p) => p.role === "airbox");
  const arrRows = tiling ? `<tr><td>Số phần tử</td><td>Thiết kế (${esc(tiling.source)})</td><td>${tiling.ny} × ${tiling.nx} (${tiling.nx * tiling.ny} phần tử)</td></tr>
    <tr><td>Bước cột dx</td><td>Thiết kế (${esc(tiling.source)})</td><td>${mm(tiling.dx)}</td></tr>
    <tr><td>Bước hàng dy</td><td>Thiết kế (${esc(tiling.source)})</td><td>${mm(tiling.dy)}</td></tr>` : "";
  const rows = arrRows + geom.parts.map((p) => `<tr><td>${esc(p.name)}</td><td>${esc(p.material)}</td><td>${esc(exactPartDimText(p))}</td></tr>`).join("");
  const badge = tiling
    ? `<span class="pill medium">Phần tử thật từ HFSS · bố trí mảng theo thiết kế</span>`
    : `<span class="pill ok">Hình học thật từ HFSS</span>`;
  const srcHint = tiling
    ? `Mảng ${tiling.ny}×${tiling.nx} dựng từ phần tử ${esc(geom.source)} (${esc(geom.design)}) xếp theo dx/dy trong ${esc(tiling.source)} — chưa phải mô hình mảng đã giải HFSS.`
    : `Nguồn: ${esc(geom.source)} · ${esc(geom.design)} (${geom.parts.length} phần, đơn vị ${esc(geom.units)})${res ? ` · "${esc(res.title)}"` : ""}`;
  return `<div class="a3-head"><h2>Mô hình 3D</h2>${kindSeg(kind)}</div>
    <div class="a3-src">${badge}<span class="hint">${srcHint}</span></div>
    <div class="a3-stage"><div class="a3-canvas" role="img" aria-label="Mô hình 3D HFSS ${esc(geom.design)}"></div><div class="a3-labels" aria-hidden="true"></div>
      <div class="a3-views" role="group" aria-label="Góc nhìn">${[["iso", "3D"], ["top", "Trên"], ["side", "Ngang"]].map(([k, l]) => `<button type="button" data-a3view="${k}">${l}</button>`).join("")}</div></div>
    <div class="a3-tools">
      <div class="a3-layers" role="group" aria-label="Lớp hiển thị">${LAYERS.map((l) => `<button type="button" class="a3-chip" data-a3layer="${l.id}" aria-pressed="${!V.hide[l.id]}"><i style="background:var(--ab-${l.color})"></i>${esc(typeof LAYER_NAME[l.id] === "string" ? LAYER_NAME[l.id] : LAYER_NAME[l.id].crossed_dipole)}</button>`).join("")}</div>
      <label class="a3-explode">Tách lớp <input type="range" min="0" max="1" step="0.01" value="${V.explode}" aria-label="Tách lớp"></label>
      <button type="button" class="a3-chip a3-dimbtn" aria-pressed="${V.dims}">Kích thước</button>
      ${hasAir ? `<label class="a3-explode"><input type="checkbox" class="a3-airbox" ${V.airbox ? "checked" : ""}> Hiện hộp bức xạ (khung dây)</label>` : ""}
    </div>
    <details class="a3-table"><summary>Bảng phần tử &amp; kích thước (BBox: ${esc(bboxTxt)})</summary><div style="overflow-x:auto"><table class="spec a3-kv"><thead><tr><th>Phần</th><th>Vật liệu</th><th>Kích thước (mm)</th></tr></thead><tbody>${rows}</tbody></table></div></details>
    <p class="hint">Kéo để xoay, cuộn để zoom, chuột phải để dịch. Nguồn: ${esc(geom.source)} · ${esc(geom.design)}.</p>`;
}

// ---------------------------------------------------------------- hình học dạng tham số (đủ trường mới dựng)
const isObj = (o) => o && typeof o === "object" && !Array.isArray(o);
const at = (o, path) => path.split(".").reduce((x, k) => (isObj(x) ? x[k] : undefined), o);
// Gom hình học tham số cho một loại xem. Mảng: phần tử lấy theo geometry của kết quả mảng, nếu không ghi loại
// thì theo geometry của kết quả đơn phần tử đại diện (cũng phải là số HFSS). Trả { g } khi đủ, { missing } khi thiếu.
function paramGeometry(kind, src) {
  const own = kind === "array" ? src.array : src.element;
  let gd = own && isObj(own.geometry) ? own.geometry : null;
  if (!gd) return null;
  if (kind === "array" && !REQ[gd.type] && src.element && isObj(src.element.geometry)) gd = { ...src.element.geometry, array: gd.array };
  if (!REQ[gd.type]) return { missing: ["type"] };
  const keys = [...REQ[gd.type], ...(kind === "array" ? REQ.array : [])];
  const missing = keys.filter((k) => !Number.isFinite(at(gd, k)));
  if (missing.length) return { missing };
  const g = JSON.parse(JSON.stringify(gd));
  g.substrate.name = g.substrate.name || "";
  g.res = own;
  return { g };
}

// ---------------------------------------------------------------- dựng cảnh
function mats() {
  const m = (c, o = {}) => new THREE.MeshStandardMaterial({ color: tok(c), metalness: 0.15, roughness: 0.6, ...o });
  return {
    copper: m("scene-copper", { metalness: 0.65, roughness: 0.32 }),
    ground: m("scene-ground", { metalness: 0.5, roughness: 0.45 }),
    sub: m("scene-substrate", { transparent: true, opacity: 0.72 }),
    board: m("scene-substrate", { transparent: true, opacity: 0.85 }),
    feed: m("scene-feed", { metalness: 0.5, roughness: 0.4 }),
    sma: m("scene-probe", { metalness: 0.6, roughness: 0.35 }),
  };
}
function box(x, y, z, mat) { return new THREE.Mesh(new THREE.BoxGeometry(x, y, z), mat); }
function cyl(r, h, mat) { const g = new THREE.CylinderGeometry(r, r, h, 20); g.rotateX(Math.PI / 2); return new THREE.Mesh(g, mat); }

function dipoleArmGeo(d) {
  const { r0, arm_len: L, arm_w: W } = d, s = new THREE.Shape();
  s.moveTo(r0, -W / 2); s.lineTo(r0 + L, -W / 2); s.lineTo(r0 + L, W / 2); s.lineTo(r0, W / 2); s.lineTo(r0, -W / 2);
  const c = r0 + L * 0.55, h = d.slot_sep / 2, w = d.slot_w / 2, l = Math.min(d.slot_len, W - 1) / 2;
  if (d.slot_len > 0 && d.slot_w > 0 && h > w) {
    const p = [[c - h - w, -l], [c - h + w, -l], [c - h + w, -w], [c + h - w, -w], [c + h - w, -l], [c + h + w, -l], [c + h + w, l], [c + h - w, l], [c + h - w, w], [c - h + w, w], [c - h + w, l], [c - h - w, l]];
    const hole = new THREE.Path(); hole.moveTo(...p[0]); p.slice(1).forEach((q) => hole.lineTo(...q)); hole.lineTo(...p[0]);
    s.holes.push(hole);
  }
  return new THREE.ExtrudeGeometry(s, { depth: 0.12, bevelEnabled: false, curveSegments: 4 });
}

// Một phần tử: trả các group theo lớp (toạ độ mm, mặt trên ground ở z = 0, trục z vuông góc mặt anten).
function buildElement(g, M, cache, L, at) {
  const [px, py] = at, H = g.height, sh = g.substrate.h;
  const add = (layer, mesh, x, y, z, rz = 0) => { mesh.position.set(px + x, py + y, z); mesh.rotation.z = rz; L[layer].add(mesh); return mesh; };
  add("substrate", box(g.substrate.x, g.substrate.y, sh, M.sub), 0, 0, H + sh / 2);
  if (g.type === "crossed_dipole") {
    const arm = cache.arm || (cache.arm = dipoleArmGeo(g.dipole));
    [45, 135, 225, 315].forEach((a) => add("radiator", new THREE.Mesh(arm, M.copper), 0, 0, H + sh, (a * Math.PI) / 180));
    const f = g.feed, bw = f.balun_w, bh = H, u = bw / 2 - 1.6;
    [45, -45].forEach((a, k) => {
      const r = (a * Math.PI) / 180, ca = Math.cos(r), sa = Math.sin(r);
      add("feed", box(bw, f.board_t, bh, M.board), 0, 0, bh / 2, r);
      // đường feed hình Γ trên một mặt board (balun), cổng SMA dưới ground
      const n = (f.board_t / 2 + 0.08) * (k ? 1 : -1), nx = -sa * n, ny = ca * n;
      add("feed", box(f.line_w, 0.1, bh - 2, M.feed), -u * ca + nx, -u * sa + ny, (bh - 2) / 2, r);
      add("feed", box(2 * u, 0.1, f.line_w, M.feed), nx, ny, bh - 2 - f.line_w / 2, r);
      add("feed", cyl(f.sma_d / 2, 8, M.sma), -u * ca, -u * sa, -g.ground.t - 4);
    });
  } else {
    const p = g.patch;
    add("radiator", box(p.x, p.y, 0.12, M.copper), 0, 0, H + sh + 0.06);
    const o = p.probe_offset / Math.SQRT2;
    [[o, o], [-o, o]].forEach(([x, y]) => {
      add("feed", cyl(p.probe_d / 2, H + sh, M.feed), x, y, (H + sh) / 2);
      add("feed", cyl(g.feed.sma_d / 2, 8, M.sma), x, y, -g.ground.t - 4);
    });
  }
}

// Đường kích thước: thân + 2 vạch đầu, nhãn HTML chiếu theo camera.
function dimLine(layer, a, b, tick, text, D) {
  const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), T = new THREE.Vector3(...tick);
  const pts = [A, B, A.clone().add(T), A.clone().sub(T), B.clone().add(T), B.clone().sub(T)];
  const geo = new THREE.BufferGeometry().setFromPoints(pts);
  const line = new THREE.LineSegments(geo, D.mat); line.renderOrder = 10; layer.add(line);
  const el = document.createElement("span"); el.className = "a3-dim"; el.textContent = text; D.host.appendChild(el);
  D.items.push({ line, el, mid: A.clone().add(B).multiplyScalar(0.5), layer });
}
const mm = (v) => `${+(+v).toFixed(2)} mm`;

function buildScene(kind, g, st) {
  const M = mats(), cache = {}, root = new THREE.Group();
  const L = Object.fromEntries(LAYERS.map((l) => [l.id, new THREE.Group()]));
  Object.values(L).forEach((x) => root.add(x));
  const ar = g.array, pos = [];
  if (kind === "array") for (let j = 0; j < ar.ny; j++) for (let i = 0; i < ar.nx; i++) pos.push([(i - (ar.nx - 1) / 2) * ar.dx, (j - (ar.ny - 1) / 2) * ar.dy]);
  else pos.push([0, 0]);
  const gx = kind === "array" ? ar.ground_x : g.ground.x, gy = kind === "array" ? ar.ground_y : g.ground.y;
  const gnd = box(gx, gy, g.ground.t, M.ground); gnd.position.z = -g.ground.t / 2; L.ground.add(gnd);
  pos.forEach((p) => buildElement(g, M, cache, L, p));

  // kích thước
  const D = st.dims, H = g.height, top = H + g.substrate.h, s = Math.max(gx, gy) / 60;
  D.items.forEach((d) => d.el.remove()); D.items = [];
  if (kind === "array") {
    const x0 = -gx / 2, y0 = -gy / 2;
    dimLine(L.ground, [x0, y0 - 8 * s, 0], [-x0, y0 - 8 * s, 0], [0, 2.5 * s, 0], `Ground ${mm(gx)}`, D);
    dimLine(L.ground, [-x0 + 8 * s, y0, 0], [-x0 + 8 * s, -y0, 0], [2.5 * s, 0, 0], mm(gy), D);
    const [ax, ay] = pos[pos.length - ar.nx], [bx] = pos[pos.length - ar.nx + 1];
    dimLine(L.substrate, [ax, ay + g.substrate.y / 2 + 5 * s, top], [bx, ay + g.substrate.y / 2 + 5 * s, top], [0, 2 * s, 0], `dx ${mm(ar.dx)}`, D);
    if (ar.ny > 1) { const [cx, cy] = pos[0], [, dy] = pos[ar.nx]; dimLine(L.substrate, [cx - g.substrate.x / 2 - 5 * s, cy, top], [cx - g.substrate.x / 2 - 5 * s, dy, top], [2 * s, 0, 0], `dy ${mm(ar.dy)}`, D); }
    dimLine(L.feed, [-gx / 2 - 4 * s, gy / 2, 0], [-gx / 2 - 4 * s, gy / 2, H], [1.5 * s, 0, 0], `h ${mm(H)}`, D);
  } else {
    dimLine(L.ground, [-gx / 2, -gy / 2 - 6, 0], [gx / 2, -gy / 2 - 6, 0], [0, 2, 0], `Ground ${mm(gx)}`, D);
    dimLine(L.ground, [gx / 2 + 6, -gy / 2, 0], [gx / 2 + 6, gy / 2, 0], [2, 0, 0], mm(gy), D);
    dimLine(L.feed, [-gx / 2 - 6, gy / 2, 0], [-gx / 2 - 6, gy / 2, H], [2, 0, 0], `h ${mm(H)}`, D);
    dimLine(L.substrate, [-g.substrate.x / 2, g.substrate.y / 2 + 5, top], [g.substrate.x / 2, g.substrate.y / 2 + 5, top], [0, 2, 0], `Substrate ${mm(g.substrate.x)}`, D);
    if (g.type === "crossed_dipole") {
      const r = g.dipole.r0 + g.dipole.arm_len, q = r / Math.SQRT2, z = top + 0.3;
      dimLine(L.radiator, [-q, -q, z], [q, q, z], [1.4, -1.4, 0], `Dipole ${mm(2 * r)}`, D);
    } else {
      const p = g.patch, z = top + 0.3;
      dimLine(L.radiator, [-p.x / 2, -p.y / 2 - 3, z], [p.x / 2, -p.y / 2 - 3, z], [0, 1.5, 0], `Patch ${mm(p.x)}`, D);
    }
  }
  return { root, L, size: Math.max(gx, gy), H };
}

// ---------------------------------------------------------------- viewer
let cur = null;
function dispose() {
  if (!cur) return;
  cur.ro.disconnect(); cur.ctl.dispose();
  cur.scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
  cur.ren.dispose(); cur.ren.forceContextLoss();
  cur = null;
}

function dimRows(g, kind) {
  const lam = C0 / ((g.res && g.res.band && g.res.band.f0_ghz) || 3.8);
  const rows = [];
  const r = (name, val) => rows.push(`<tr><td>${esc(name)}</td><td>${val}</td></tr>`);
  if (kind === "array") {
    const a = g.array;
    r("Số phần tử", `${a.ny} × ${a.nx}`);
    r("Bước cột dx", `${mm(a.dx)} (${(a.dx / lam).toFixed(2)} λ₀)`);
    r("Bước hàng dy", `${mm(a.dy)} (${(a.dy / lam).toFixed(2)} λ₀)`);
    r("Ground mảng", `${mm(a.ground_x)} × ${mm(a.ground_y)}`);
  } else {
    r("Ground", `${mm(g.ground.x)} × ${mm(g.ground.y)} × ${mm(g.ground.t)}`);
  }
  r("Độ cao bức xạ h", `${mm(g.height)} (${(g.height / lam).toFixed(3)} λ₀)`);
  r("Substrate", `${mm(g.substrate.x)} × ${mm(g.substrate.y)} × ${mm(g.substrate.h)}${g.substrate.name ? `, ${esc(g.substrate.name)}` : ""}${Number.isFinite(g.substrate.er) ? ` εr ${g.substrate.er}` : ""}`);
  if (g.type === "crossed_dipole") {
    const d = g.dipole;
    r("Dipole (đầu–đầu)", `${mm(2 * (d.r0 + d.arm_len))} (${((2 * (d.r0 + d.arm_len)) / lam).toFixed(2)} λ₀)`);
    r("Tay dipole", `dài ${mm(d.arm_len)}, rộng ${mm(d.arm_w)}, cách tâm ${mm(d.r0)}`);
    r("Khe H", `chân ${mm(d.slot_len)} × ${mm(d.slot_w)}, cách nhau ${mm(d.slot_sep)}`);
    r("Balun / feed", `2 board ${mm(g.feed.balun_w)} × ${mm(g.height)} × ${mm(g.feed.board_t)}, đường Γ rộng ${mm(g.feed.line_w)}`);
  } else {
    const p = g.patch;
    r("Patch", `${mm(p.x)} × ${mm(p.y)}`);
    r("Probe", `lệch tâm ${mm(p.probe_offset)} trên đường chéo ±45°, Ø ${mm(p.probe_d)}`);
  }
  return rows.join("");
}

const kindSeg = (kind) => `<div class="seg" role="tablist" aria-label="Xem 3D">${[["element", "Đơn phần tử"], ["array", "Mảng 2×8"]].map(([k, l]) => `<button role="tab" data-a3kind="${k}" class="${kind === k ? "on" : ""}" aria-selected="${kind === k}">${l}</button>`).join("")}</div>`;

function cardHtml(kind, g) {
  return `<div class="a3-head"><h2>Mô hình 3D</h2>${kindSeg(kind)}</div>
    <div class="a3-src"><span class="pill ok">Kích thước từ dữ liệu</span><span class="hint">${esc(TYPE_NAME[g.type])} · kích thước ghi trong result.json${g.res ? ` của "${esc(g.res.title)}"` : ""}.</span></div>
    <div class="a3-stage"><div class="a3-canvas" role="img" aria-label="Mô hình 3D ${kind === "array" ? "mảng 2×8" : "đơn phần tử"}: ${esc(TYPE_NAME[g.type])}"></div><div class="a3-labels" aria-hidden="true"></div>
      <div class="a3-views" role="group" aria-label="Góc nhìn">${[["iso", "3D"], ["top", "Trên"], ["side", "Ngang"]].map(([k, l]) => `<button type="button" data-a3view="${k}">${l}</button>`).join("")}</div></div>
    <div class="a3-tools">
      <div class="a3-layers" role="group" aria-label="Lớp hiển thị">${LAYERS.map((l) => `<button type="button" class="a3-chip" data-a3layer="${l.id}" aria-pressed="${!V.hide[l.id]}"><i style="background:var(--ab-${l.color})"></i>${esc(typeof LAYER_NAME[l.id] === "string" ? LAYER_NAME[l.id] : LAYER_NAME[l.id][g.type])}</button>`).join("")}</div>
      <label class="a3-explode">Tách lớp <input type="range" min="0" max="1" step="0.01" value="${V.explode}" aria-label="Tách lớp"></label>
      <button type="button" class="a3-chip a3-dimbtn" aria-pressed="${V.dims}">Kích thước</button>
    </div>
    <details class="a3-table"><summary>Bảng kích thước</summary><div style="overflow-x:auto"><table class="kv a3-kv"><tbody>${dimRows(g, kind)}</tbody></table></div></details>
    <p class="hint">Kéo để xoay, cuộn hoặc chụm hai ngón để zoom, chuột phải hoặc kéo hai ngón để dịch. Trục x là mặt phẳng quét (8 cột), z vuông góc mặt anten.</p>`;
}

// Chưa có hình học thật: chỉ hiện chỗ trống, không dựng mô hình giả.
function waitHtml(kind, own, missing) {
  const what = kind === "array" ? "mảng 2×8" : "đơn phần tử";
  const msg = !own
    ? `Chưa có kết quả ${what} từ HFSS nên chưa có mô hình 3D. Khi Côsin đưa kết quả ${what} kèm file hình học lên, mô hình tự dựng ở đây.`
    : missing && missing.length
      ? `Kích thước trong result.json của "${esc(own.title || own.id)}" còn thiếu: ${missing.map((k) => `<code>${esc(k)}</code>`).join(", ")}. Mô hình chỉ dựng khi đủ số từ HFSS.`
      : own.geometry === null
        ? `Kết quả "${esc(own.title || own.id)}" chưa có hình học: file .aedt của mảng dùng lệnh nhân bản thân (DuplicateBodyAlongLine) mà <code>aedt_geometry.py</code> chưa đọc được, và kích thước khác phần tử đang có nên không mượn mô hình của phần tử.`
        : `Kết quả "${esc(own.title || own.id)}" chưa có file hình học. Mô hình tự dựng khi result.json có <code>geometry</code>.`;
  return `<div class="a3-head"><h2>Mô hình 3D</h2>${kindSeg(kind)}</div>
    <div class="a3-src"><span class="pill a3-demo">Chờ dữ liệu từ HFSS</span></div>
    <div class="empty a3-wait">${msg}<br>Xuất hình học từ file .aedt: <code>py tools/hfss/aedt_geometry.py --aedt work.aedt --out data/antenna/real/&lt;id&gt;/geometry.json</code>, rồi ghi đường dẫn đó vào trường <code>geometry</code> của result.json và index.json.</div>`;
}

export async function mountAntenna3D(card, src) {
  dispose();
  if (!card) return;
  if (src.kind) V.kind = src.kind;
  const kind = V.kind;
  const own = kind === "array" ? src.array : src.element;
  let exactGeom = own && typeof own.geometry === "string" ? await loadGeomFile(own.geometry) : null;
  let tiling = null;
  if (!exactGeom && kind === "array" && src.element && typeof src.element.geometry === "string" && !(own && own.geometry === null)) { // geometry: null = mảng này khác phần tử đại diện, không mượn hình học của phần tử
    exactGeom = await loadGeomFile(src.element.geometry);
    if (exactGeom) tiling = await loadArrayDefaults();
  }
  const pg = exactGeom ? null : paramGeometry(kind, src);
  const g = pg && pg.g;
  const wireKind = () => card.querySelectorAll("[data-a3kind]").forEach((b) => b.addEventListener("click", () => { if (b.dataset.a3kind !== V.kind) mountAntenna3D(card, { ...src, kind: b.dataset.a3kind }); }));
  if (!exactGeom && !g) { card.innerHTML = waitHtml(kind, own, pg && pg.missing); wireKind(); return; }
  card.innerHTML = exactGeom ? exactCardHtml(kind, exactGeom, own || src.element, tiling) : cardHtml(kind, g);
  const host = card.querySelector(".a3-canvas"), lab = card.querySelector(".a3-labels");
  const hH = () => host.clientHeight || 360;
  const W = host.clientWidth || 600;
  const scene = new THREE.Scene(); scene.background = new THREE.Color(tok("scene-background"));
  const cam = new THREE.PerspectiveCamera(36, W / hH(), 0.5, 20000); cam.up.set(0, 0, 1);
  const ren = new THREE.WebGLRenderer({ antialias: true }); ren.setPixelRatio(Math.min(devicePixelRatio, 2)); ren.setSize(W, hH()); host.appendChild(ren.domElement);
  const ctl = new OrbitControls(cam, ren.domElement); ctl.enableDamping = false; ctl.screenSpacePanning = true;
  scene.add(new THREE.HemisphereLight(tok("scene-sky"), tok("scene-ground-light"), 1.7));
  const dl = new THREE.DirectionalLight(tok("scene-sky"), 1.5); dl.position.set(200, -300, 500); scene.add(dl);
  const st = { dims: { host: lab, items: [], mat: new THREE.LineBasicMaterial({ color: tok("scene-dim"), depthTest: false, transparent: true }) } };
  const S = exactGeom ? buildExactScene(exactGeom, st, tiling) : buildScene(kind, g, st); scene.add(S.root);
  cam.near = Math.max(0.05, S.size / 500); cam.far = S.size * 200; cam.updateProjectionMatrix();
  const E = Math.max(14, S.H * 1.2) * (kind === "array" ? 1.3 : 1);
  const OFF = { ground: -0.5, feed: 0, substrate: 0.7, radiator: 1.4 };
  const baseZ = S.center ? S.center[2] : S.H / 2;
  const midZ = () => baseZ + ((OFF.radiator + OFF.ground) / 2) * E * V.explode; // giữ khối ở giữa khung khi tách lớp
  let lastMid = null;

  let pending = false;
  const v = new THREE.Vector3();
  const draw = () => {
    pending = false;
    ren.render(scene, cam);
    const w = host.clientWidth, h = hH();
    st.dims.items.forEach((d) => {
      const on = V.dims && d.layer.visible; d.line.visible = on;
      if (!on) { d.el.hidden = true; return; }
      v.copy(d.mid); d.layer.localToWorld(v); v.project(cam);
      d.el.hidden = v.z > 1 || v.z < -1;
      d.el.style.transform = `translate(${((v.x + 1) / 2) * w}px, ${((1 - v.y) / 2) * h}px) translate(-50%, -50%)`;
    });
  };
  const req = () => { if (!pending) { pending = true; requestAnimationFrame(draw); } };
  const apply = () => {
    Object.entries(S.L).forEach(([id, grp]) => { grp.visible = !V.hide[id]; grp.position.z = OFF[id] * E * V.explode; });
    if (S.airGroup) S.airGroup.visible = V.airbox;
    const m = midZ();
    if (lastMid !== null && m !== lastMid) { ctl.target.z += m - lastMid; cam.position.z += m - lastMid; ctl.update(); }
    lastMid = m;
    req();
  };
  const setView = (k) => {
    V.view = k;
    const R = S.size * (kind === "array" ? 1.15 : 1.8) * (host.clientWidth < 500 ? 1.35 : 1), zc = midZ();
    const cx = S.center ? S.center[0] : 0, cy = S.center ? S.center[1] : 0;
    ctl.target.set(cx, cy, zc);
    if (k === "top") cam.position.set(cx, cy - 0.001, zc + R * 1.25);
    else if (k === "side") cam.position.set(cx, cy - R * 1.25, zc + R * 0.05);
    else cam.position.set(cx + R * 0.55, cy - R * 0.85, zc + R * 0.7);
    cam.lookAt(ctl.target); ctl.update(); req();
  };
  ctl.addEventListener("change", req);
  const ro = new ResizeObserver(() => { const w = host.clientWidth, h = hH(); if (!w) return; ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); req(); });
  ro.observe(host);
  cur = { ren, ctl, scene, ro };
  apply(); setView(V.view || "iso");

  wireKind();
  card.querySelectorAll("[data-a3view]").forEach((b) => b.addEventListener("click", () => setView(b.dataset.a3view)));
  card.querySelectorAll("[data-a3layer]").forEach((b) => b.addEventListener("click", () => {
    const id = b.dataset.a3layer; V.hide[id] = !V.hide[id]; b.setAttribute("aria-pressed", !V.hide[id]); apply();
  }));
  card.querySelector(".a3-explode input[type=range]").addEventListener("input", (ev) => { V.explode = +ev.target.value; apply(); });
  const airCb = card.querySelector(".a3-airbox");
  if (airCb) airCb.addEventListener("change", (ev) => { V.airbox = ev.target.checked; apply(); });
  card.querySelector(".a3-dimbtn").addEventListener("click", (ev) => { V.dims = !V.dims; ev.currentTarget.setAttribute("aria-pressed", V.dims); req(); });
}

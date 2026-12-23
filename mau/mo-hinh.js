// Trình xem 3D: tách rời, ẩn/hiện chi tiết, xuyên thấu vỏ, điều khiển dáng đi bằng phím (mô phỏng gần đúng).
// Dùng chung cho mọi sản phẩm. Dáng đi chỉ bật khi GLB có các nút theo quy ước chân robot nhện
// (ga_hong_N, servo_dui_N, ma_dui_N, dui_N, servo_goi_N, ma_cang_N, cang_chan_N, dem_chan_N, servo_xoay_N).
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const khung = document.getElementById("xem3d");
const TEN = JSON.parse(document.getElementById("ten3d").textContent);
const VO = ["than", "nap_vom"];                      // vỏ ngoài cho chế độ xuyên thấu
const CHAN = { hong: ["ga_hong", "servo_dui", "coi_xoay"], dui: ["ma_dui", "dui", "servo_goi", "coi_dui", "kep_day_dui", "vit_m3_dui"], cang: ["ma_cang", "cang_chan", "dem_chan", "coi_goi", "vit_m3_goi"] };

const canvas = khung.querySelector("canvas");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
const scene = new THREE.Scene();
scene.background = new THREE.Color(getComputedStyle(document.body).getPropertyValue("--nen").trim() || "#f6f8fa");
const cam = new THREE.PerspectiveCamera(40, 1, 1, 5000);
cam.position.set(260, 220, 300);
const ctl = new OrbitControls(cam, canvas);
ctl.enableDamping = true;
scene.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 2.2));
const den = new THREE.DirectionalLight(0xffffff, 2); den.position.set(200, 400, 150); scene.add(den);
const san = new THREE.GridHelper(2000, 80, 0x9aa4b0, 0xd0d7de); scene.add(san);

const goc = new THREE.Group(); scene.add(goc);        // thân robot (di chuyển khi đi)
const phan = [];                                       // { obj, ten, nhom, viTriGoc, huong }
let tamMoHinh = new THREE.Vector3(), chan = [];

const thongTin = khung.querySelector(".tt3d");
const dsPhan = document.getElementById("ds-phan");
const thanhTach = document.getElementById("tach");
const nutXuyen = document.getElementById("xuyen");
const nutDi = document.getElementById("che-do-di");

new GLTFLoader().load(khung.dataset.src, (gltf) => {
  const root = gltf.scene;
  root.updateMatrixWorld(true);
  const hop = new THREE.Box3().setFromObject(root);
  tamMoHinh = hop.getCenter(new THREE.Vector3());
  san.position.y = hop.min.y;
  ctl.target.copy(tamMoHinh); ctl.update();
  [...root.children].forEach((o) => {
    goc.attach(o);
    const nhom = o.name.replace(/_\d+$/, "");
    const c = new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3());
    const huong = c.clone().sub(tamMoHinh);
    o.traverse((m) => { if (m.isMesh) { m.material = m.material.clone(); m.userData.phan = o; } });
    phan.push({ obj: o, ten: TEN[o.name] || o.name, nhom, viTriGoc: o.position.clone(), huong });
  });
  taoDanhSach();
  dungChan();
  khung.classList.add("san-sang");
}, undefined, () => { thongTin.textContent = "Không tải được mô hình 3D."; });

// ---------- danh sách chi tiết ----------
function taoDanhSach() {
  const nhoms = {};
  phan.forEach((p) => (nhoms[p.nhom] ||= []).push(p));
  dsPhan.innerHTML = "";
  Object.entries(nhoms).sort((a, b) => a[1][0].ten.localeCompare(b[1][0].ten, "vi")).forEach(([n, ps]) => {
    const l = document.createElement("label");
    const ten = (TEN[n] || ps[0].ten.replace(/ \d+$/, "")) + (ps.length > 1 ? ` (×${ps.length})` : "");
    l.innerHTML = `<input type="checkbox" checked> <span></span>`;
    l.querySelector("span").textContent = ten;
    l.querySelector("input").onchange = (ev) => ps.forEach((p) => (p.obj.visible = ev.target.checked));
    l.onmouseenter = () => toSang(ps.map((p) => p.obj));
    l.onmouseleave = () => toSang([]);
    dsPhan.append(l);
  });
}
document.getElementById("hien-het").onclick = () => { phan.forEach((p) => (p.obj.visible = true)); dsPhan.querySelectorAll("input").forEach((i) => (i.checked = true)); };
document.getElementById("an-vo").onclick = () => { phan.forEach((p) => { if (VO.includes(p.nhom)) p.obj.visible = false; }); dongBoO(); };
function dongBoO() {
  const theoTen = {};
  phan.forEach((p) => (theoTen[p.nhom] = p.obj.visible));
  const nhomTheoThuTu = [...dsPhan.querySelectorAll("label")];
  const nhoms = {};
  phan.forEach((p) => (nhoms[p.nhom] ||= p));
  Object.entries(nhoms).sort((a, b) => a[1].ten.localeCompare(b[1].ten, "vi")).forEach(([n], i) => (nhomTheoThuTu[i].querySelector("input").checked = theoTen[n]));
}

let dangSang = [];
function toSang(objs) {
  dangSang.forEach((o) => o.traverse((m) => m.isMesh && m.material.emissive?.setHex(0x000000)));
  dangSang = objs;
  objs.forEach((o) => o.traverse((m) => m.isMesh && m.material.emissive?.setHex(0x1f6feb)));
}

// ---------- chọn chi tiết bằng chuột ----------
const tia = new THREE.Raycaster(), chuot = new THREE.Vector2();
let batDau = null;
canvas.addEventListener("pointerdown", (e) => (batDau = [e.clientX, e.clientY]));
canvas.addEventListener("pointerup", (e) => {
  if (!batDau || Math.hypot(e.clientX - batDau[0], e.clientY - batDau[1]) > 4) return;
  const r = canvas.getBoundingClientRect();
  chuot.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  tia.setFromCamera(chuot, cam);
  const trung = tia.intersectObjects(goc.children, true).find((h) => h.object.visible && h.object.material.opacity > 0.3);
  if (!trung) { toSang([]); thongTin.textContent = "Bấm vào một chi tiết để xem tên."; return; }
  const p = phan.find((x) => x.obj === trung.object.userData.phan);
  toSang([p.obj]);
  thongTin.innerHTML = `<b></b> <button type="button">Ẩn chi tiết này</button>`;
  thongTin.querySelector("b").textContent = p.ten;
  thongTin.querySelector("button").onclick = () => { p.obj.visible = false; toSang([]); thongTin.textContent = "Đã ẩn. Bấm “Hiện tất cả” để hiện lại."; };
});

// ---------- tách rời & xuyên thấu ----------
function apTach() {
  const k = +thanhTach.value / 100;
  if (k > 0 && dangDi) batTatDi(false);
  phan.forEach((p) => {
    const huong = p.huong.clone();
    huong.y *= 2.2;                                   // tách theo chiều cao nhiều hơn để thấy các tầng
    p.obj.position.copy(p.viTriGoc).addScaledVector(huong, k * 0.9);
  });
}
thanhTach.oninput = apTach;
nutXuyen.onchange = () => phan.forEach((p) => {
  if (!VO.includes(p.nhom)) return;
  p.obj.traverse((m) => { if (m.isMesh) { m.material.transparent = nutXuyen.checked; m.material.opacity = nutXuyen.checked ? 0.18 : 1; m.material.depthWrite = !nutXuyen.checked; m.material.needsUpdate = true; } });
});

// ---------- chân & dáng đi ----------
function lay(ten) { return phan.find((p) => p.obj.name === ten)?.obj; }
function tam(o) { return new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()); }
function dungChan() {
  goc.updateMatrixWorld(true);
  for (let i = 1; i <= 8; i++) {
    const xoay = lay(`servo_xoay_${i}`), dui = lay(`dui_${i}`), maDui = lay(`ma_dui_${i}`), maCang = lay(`ma_cang_${i}`);
    if (!xoay || !dui || !maDui || !maCang) break;
    const pXoay = tam(xoay), pMaDui = tam(maDui), pMaCang = tam(maCang);
    const huongRa = new THREE.Vector3(pMaCang.x, 0, pMaCang.z).normalize();
    const trucNang = huongRa.clone().cross(new THREE.Vector3(0, 1, 0));   // xoay dương → đầu chân đi lên
    const mk = (p, cha) => { const g = new THREE.Group(); g.position.copy(cha.worldToLocal(p.clone())); cha.add(g); g.updateMatrixWorld(true); return g; };
    const khopHong = mk(new THREE.Vector3(pXoay.x, pMaDui.y, pXoay.z), goc);
    const khopDui = mk(pMaDui, khopHong);
    const khopGoi = mk(pMaCang, khopDui);
    CHAN.hong.forEach((n) => { const o = lay(`${n}_${i}`); if (o) khopHong.attach(o); });
    CHAN.dui.forEach((n) => { const o = lay(`${n}_${i}`); if (o) khopDui.attach(o); });
    CHAN.cang.forEach((n) => { const o = lay(`${n}_${i}`); if (o) khopGoi.attach(o); });
    chan.push({ khopHong, khopDui, khopGoi, truc: trucNang, p: new THREE.Vector2(pMaCang.x, pMaCang.z), nhom: (i === 1 || i === 3) ? 0 : 1 });
  }
  // vị trí gốc dùng cho tách rời phải là vị trí trong khớp cha mới
  phan.forEach((p) => { p.viTriGoc = p.obj.position.clone(); });
  if (chan.length < 4) { nutDi.disabled = true; nutDi.parentElement.title = "Mô hình này không có khớp chân để mô phỏng đi."; }
}

let dangDi = false;
const phim = {};
function batTatDi(bat) {
  dangDi = bat; nutDi.checked = bat;
  khung.classList.toggle("dang-di", bat);
  if (bat) { thanhTach.value = 0; apTach(); canvas.focus(); }
  else { goc.position.set(0, 0, 0); goc.rotation.set(0, 0, 0); chan.forEach((c) => { c.khopHong.rotation.set(0, 0, 0); c.khopDui.quaternion.identity(); c.khopGoi.quaternion.identity(); }); }
}
nutDi.onchange = () => batTatDi(nutDi.checked);
document.getElementById("ve-cho").onclick = () => { const di = dangDi; batTatDi(false); ctl.target.copy(tamMoHinh); cam.position.set(260, 220, 300); if (di) batTatDi(true); };
canvas.tabIndex = 0;
const PHIM = ["w", "a", "s", "d", "q", "e", "arrowup", "arrowdown", "arrowleft", "arrowright", " "];
addEventListener("keydown", (e) => {
  if (!PHIM.includes(e.key.toLowerCase()) || /^(text|search|number)$/.test(document.activeElement.type)) return;
  if (!dangDi) { if (!chuotTrong || khung.offsetParent === null) return; batTatDi(true); }
  e.preventDefault(); phim[e.key.toLowerCase()] = true;
});
let chuotTrong = false;
khung.addEventListener("pointerenter", () => (chuotTrong = true));
khung.addEventListener("pointerleave", () => (chuotTrong = false));
addEventListener("keyup", (e) => (phim[e.key.toLowerCase()] = false));
khung.querySelectorAll("[data-phim]").forEach((b) => {
  const k = b.dataset.phim;
  const on = (v) => (ev) => { ev.preventDefault(); if (v && !dangDi) batTatDi(true); phim[k] = v; };
  b.addEventListener("pointerdown", on(true)); b.addEventListener("pointerup", on(false)); b.addEventListener("pointerleave", on(false));
});

let pha = 0, vTien = 0, vNgang = 0, vXoay = 0;
const TOC = 60, TOC_XOAY = 0.7, BUOC = 0.32, NANG = 0.5, GAP = 0.35;
const tr = new THREE.Quaternion();
function capNhatDi(dt) {
  const muonTien = (phim.w || phim.arrowup ? 1 : 0) - (phim.s || phim.arrowdown ? 1 : 0);
  const muonNgang = (phim.e ? 1 : 0) - (phim.q ? 1 : 0);
  const muonXoay = (phim.a || phim.arrowleft ? 1 : 0) - (phim.d || phim.arrowright ? 1 : 0);
  const muot = 1 - Math.exp(-dt * 6);
  vTien += (muonTien - vTien) * muot; vNgang += (muonNgang - vNgang) * muot; vXoay += (muonXoay - vXoay) * muot;
  const dong = Math.min(1, Math.hypot(vTien, vNgang) + Math.abs(vXoay));
  if (dong > 0.02) pha = (pha + dt * 2.2) % 1;
  // thân di chuyển: đầu robot hướng +x
  goc.rotation.y += vXoay * TOC_XOAY * dt;
  const toc = new THREE.Vector3(vTien, 0, vNgang).applyAxisAngle(new THREE.Vector3(0, 1, 0), goc.rotation.y);
  goc.position.addScaledVector(toc, TOC * dt);
  goc.position.y = dong * 1.5 * Math.abs(Math.sin(pha * Math.PI * 2));
  chan.forEach((c) => {
    const ph = (pha + c.nhom * 0.5) % 1;
    const dangBuoc = ph < 0.5;                         // nửa chu kỳ nhấc chân, nửa còn lại chống đất
    const s = dangBuoc ? -Math.cos(ph * 2 * Math.PI) : Math.cos((ph - 0.5) * 2 * Math.PI); // -1 → 1 khi bước, 1 → -1 khi chống
    // vận tốc mong muốn của bàn chân (theo thân): tiến + ngang + xoay quanh tâm
    const vx = vTien + vXoay * c.p.y / 100, vz = vNgang - vXoay * c.p.x / 100;
    const goc_ = (vx * c.p.y - vz * c.p.x) / c.p.lengthSq() * 100;   // góc khớp hông để đầu chân đi theo (vx, vz)
    c.khopHong.rotation.y = goc_ * BUOC * s;
    const nang = dangBuoc ? Math.sin(ph * 2 * Math.PI) * dong : 0;
    c.khopDui.quaternion.setFromAxisAngle(c.truc, nang * NANG);
    tr.setFromAxisAngle(c.truc, -nang * GAP);
    c.khopGoi.quaternion.copy(tr);
  });
  if (dangDi) { // camera đứng yên, chỉ quay nhìn theo; robot đi xa quá 250 mm thì camera mới đi theo phần vượt
    const tamRobot = goc.position.clone().add(tamMoHinh);
    ctl.target.lerp(tamRobot, 1 - Math.exp(-dt * 3));
    const xa = new THREE.Vector3(tamRobot.x - cam.position.x, 0, tamRobot.z - cam.position.z);
    const d = xa.length();
    if (d > 450) cam.position.addScaledVector(xa.normalize(), d - 450);
  }
}

// ---------- vòng vẽ ----------
const dongHo = new THREE.Clock();
function coKhung() {
  const w = khung.querySelector(".vung3d").clientWidth, h = khung.querySelector(".vung3d").clientHeight;
  if (canvas.width !== Math.floor(w * renderer.getPixelRatio())) { renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); }
}
renderer.setAnimationLoop(() => {
  const dt = Math.min(dongHo.getDelta(), 0.05);
  if (khung.offsetParent === null) return;           // tab đang ẩn
  coKhung();
  if (dangDi) capNhatDi(dt);
  ctl.update();
  renderer.render(scene, cam);
});

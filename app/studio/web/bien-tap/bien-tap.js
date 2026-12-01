/* © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN. Phần mềm có bản quyền.
   1.3.0 — TRÌNH CHỈNH SỬA. Một nguồn sự thật: du-an.json. Mọi sửa = THAO TÁC (op) gửi máy theo HÀNG ĐỢI (tự lưu từng thay đổi,
   không mất khi đóng), ghi nhật ký «người» để AI không phá lại. Lớp phủ xem trước do CHÍNH engine dựng vẽ (cái thấy = cái xuất). */
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const qs = new URLSearchParams(location.search);
const NHUNG = !!qs.get("nhung");
const S = { viec: qs.get("viec"), duong: qs.get("duong"), da: null, tu: [], dur: 0, khung: [1080, 1920], chon: null, t: 0, px: 60, phat: false,
            nguoiSua: new Set(), dungHen: null, chonTu: null, khoiMoi: new Map(), coThe: {}, cho: 0, hang: Promise.resolve(), tabTT: {},
            namCham: true, ui: {}, khoa: new Set(), daiAnh: null, songAm: null };
const ANCHOR = { tl: [0, 0], tc: [.5, 0], tr: [1, 0], ml: [0, .5], mc: [.5, .5], mr: [1, .5], bl: [0, 1], bc: [.5, 1], br: [1, 1] };
const TEN_RANH = { video: "Video chính", chu: "Chữ", do_hoa: "Đồ hoạ", hinh: "Hình / B-roll", web: "Lớp tự do", am: "Âm thanh", phu_de: "Phụ đề" };
const MAU_RANH = { video: "--r-video", chu: "--r-chu", do_hoa: "--r-do", hinh: "--r-hinh", web: "--r-web", am: "--r-am" };
const HEAD = 136;
const ICO = (k) => `<svg class="ic"><use href="#i-${k}"/></svg>`;   // bộ biểu tượng nét (sprite trong index.html)
const KIEU_VAO = [["", "Theo kênh", "≈"], ["fade", "Mờ dần", "◐"], ["pop", "Bật", "◎"], ["slide", "Trượt", "⇢"], ["blur", "Nhoè", "◌"], ["wipe", "Quét", "▥"],
                  ["typewriter", "Gõ chữ", "Aa"], ["flip", "Lật", "⇋"], ["tilt", "Ngả", "⟋"], ["none", "Không", "—"]];
const IC = {
  mat: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  matTat: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3.2 3.9M6.6 6.6A17 17 0 0 0 2 12s4 7 10 7a9.700 9.700 0 0 0 4-.9"/></svg>',
  loa: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5 6 9H2v6h4l5 4V5z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/></svg>',
  loaTat: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 5 6 9H2v6h4l5 4V5z"/><path d="m23 9-6 6M17 9l6 6"/></svg>',
  khoa: '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
  mo: '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/></svg>',
};
const CAN = [  // 6 nút căn: [khoá, tiêu đề, đường svg]
  ["trai", "Căn trái", '<path d="M4 3v18"/><rect x="7" y="6" width="12" height="4" rx="1"/><rect x="7" y="14" width="8" height="4" rx="1"/>'],
  ["giua_ngang", "Giữa theo chiều ngang", '<path d="M12 3v18"/><rect x="5" y="6" width="14" height="4" rx="1"/><rect x="7" y="14" width="10" height="4" rx="1"/>'],
  ["phai", "Căn phải", '<path d="M20 3v18"/><rect x="5" y="6" width="12" height="4" rx="1"/><rect x="9" y="14" width="8" height="4" rx="1"/>'],
  ["tren", "Căn trên (dưới mép trên an toàn)", '<path d="M3 4h18"/><rect x="6" y="7" width="4" height="12" rx="1"/><rect x="14" y="7" width="4" height="8" rx="1"/>'],
  ["giua_doc", "Giữa theo chiều dọc", '<path d="M3 12h18"/><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="7" width="4" height="10" rx="1"/>'],
  ["duoi", "Căn dưới (trên vùng giao diện TikTok)", '<path d="M3 20h18"/><rect x="6" y="5" width="4" height="12" rx="1"/><rect x="14" y="9" width="4" height="8" rx="1"/>'],
];

/* ───────── tiện ích ───────── */
const sao = (o) => JSON.parse(JSON.stringify(o));
const r3 = (x) => Math.round(x * 1000) / 1000;
const kep = (x, a, b) => Math.min(b, Math.max(a, x));
const gio = (t) => { t = Math.max(0, t || 0); const m = Math.floor(t / 60); return `${String(m).padStart(2, "0")}:${(t - m * 60).toFixed(1).padStart(4, "0")}`; };
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
async function api(p, b) {
  try {
    const r = await fetch(p, b === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });
    const j = await r.json().catch(() => ({ loi: `máy trả ${r.status}` }));
    if (!r.ok && typeof j.loi !== "string") j.loi = `máy trả ${r.status}`;
    return j;
  } catch (e) { return { loi: "mất kết nối với Studio — kiểm tra Studio còn chạy không" }; }
}
function bao(chu, loi = false, giay = 4) {
  const b = $("#bao"); b.textContent = chu; b.className = "bt-bao" + (loi ? " loi" : ""); b.hidden = false;
  clearTimeout(bao._h); if (giay) bao._h = setTimeout(() => (b.hidden = true), giay * 1000);
}
function moiDoan(da = S.da) { const ds = []; for (const r of da.ranh || []) for (const d of r.doan || []) ds.push([r, d]); return ds; }
function timDoanTrong(da, id) { for (const r of da.ranh || []) for (const d of r.doan || []) if (d.id === id) return [r, d]; return [null, null]; }
const timDoan = (id) => timDoanTrong(S.da, id);
function ranhVideo(da = S.da) { return (da.ranh || []).find((r) => r.loai === "video"); }
function idMoi(tien = "d") { return tien + "_" + Math.random().toString(36).slice(2, 8); }
function mauNhan() {                                     // màu HÀNH ĐỘNG của Studio (cố định, cùng Studio chính)
  try { const v = getComputedStyle(parent.document.documentElement).getPropertyValue("--nhan").trim(); if (v) return v; } catch (_) { }
  return getComputedStyle(document.documentElement).getPropertyValue("--nhan").trim() || "#f0b84a";
}
function mauKenh() {                                     // màu NHẬN DIỆN của kênh đang chọn (cho mẫu chữ) — kênh chưa có màu → màu Studio
  try { const v = getComputedStyle(parent.document.documentElement).getPropertyValue("--kenh").trim(); if (v) return v; } catch (_) { }
  return mauNhan();
}
function hex6(x, mac = "#ffffff") { x = String(x || "").trim(); if (/^#[0-9a-f]{6}/i.test(x)) return x.slice(0, 7); if (/^#[0-9a-f]{3}$/i.test(x)) return "#" + [...x.slice(1)].map((c) => c + c).join(""); return mac; }

/* ───────── nhớ trạng thái giao diện theo dự án (đầu phát, phóng, tab, lớp đang chọn, chiều cao dòng thời gian) ───────── */
const KHOA_UI = "bt-ui:" + (S.duong || "");
function napUI() { try { S.ui = JSON.parse(localStorage.getItem(KHOA_UI) || "{}") || {}; } catch (_) { S.ui = {}; } S.khoa = new Set(S.ui.khoa || []); if (S.ui.namCham === false) S.namCham = false; }
function luuUI() {
  clearTimeout(luuUI._h);
  luuUI._h = setTimeout(() => {
    S.ui = { ...S.ui, t: r3(S.t), px: S.px, thu: S.thu, chon: S.chon, cao: S.cao, cuon: $("#tg").scrollLeft, khoa: [...S.khoa], namCham: S.namCham, tabTT: S.tabTT };
    try { localStorage.setItem(KHOA_UI, JSON.stringify(S.ui)); } catch (_) { }
  }, 300);
}

/* ───────── TỰ LƯU: mỗi thay đổi = một lô thao tác, gửi tuần tự (không đua nhau), hiện trạng thái trên đầu trang ───────── */
function khac(a, b) { return JSON.stringify(a) !== JSON.stringify(b); }
function opsTuKhac(cu, moi) {
  const ops = [], cuMap = new Map(), moiMap = new Map();
  for (const r of cu.ranh) for (const d of r.doan) cuMap.set(d.id, [r.id, d]);
  for (const r of moi.ranh) {
    if (!cu.ranh.find((x) => x.id === r.id)) ops.push({ op: "them_ranh", ranh: { ...r, doan: [] } });
    for (const d of r.doan) moiMap.set(d.id, [r.id, d]);
  }
  for (const [id] of cuMap) if (!moiMap.has(id)) ops.push({ op: "xoa_doan", id });
  for (const [id, [rid, d]] of moiMap) {
    const c = cuMap.get(id);
    if (!c) { ops.push({ op: "them_doan", ranh: rid, doan: d }); continue; }
    const dat = {}, khoa = new Set([...Object.keys(c[1]), ...Object.keys(d)]);
    for (const k of khoa) if (khac(c[1][k], d[k])) dat[k] = d[k] === undefined ? null : d[k];
    if (Object.keys(dat).length) ops.push({ op: "sua_doan", id, dat });
  }
  const dat = {};
  for (const k of ["phu_de", "camera", "chuyen_canh", "y_do", "bia", "nen_moi", "phong_cach", "am_chung", "mau_video"]) if (khac(cu[k], moi[k])) dat[k] = moi[k] === undefined ? null : moi[k];
  if (Object.keys(dat).length) ops.push({ op: "dat", dat });
  return ops;
}
function chipLuu(tt, chu) {
  const c = $("#luuChip"); c.dataset.tt = tt; c.querySelector("span").textContent = chu;
  c.title = tt === "loi" ? "Bấm để tải lại bản đã lưu trên máy" : "Mọi thay đổi được lưu ngay vào dự án — đóng lúc nào cũng không mất";
}
function daLuu(luc) {
  const d = luc ? new Date(luc * 1000) : new Date();
  chipLuu("xong", `Đã tự lưu · ${d.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`);
}
function nutHoan() { $("#nutHoanTac").disabled = !S.coThe.hoan_tac || S.cho > 0; $("#nutLamLai").disabled = !S.coThe.lam_lai || S.cho > 0; }
function gui(moi, ghi_chu) {
  const ops = opsTuKhac(S.da, moi);
  if (!ops.length) return Promise.resolve();
  const rv = new Set((ranhVideo(S.da)?.doan || []).map((d) => d.id));
  const chamVideo = ops.some((o) => rv.has(o.id) || (o.ranh || "") === ranhVideo(S.da)?.id || o.op === "tach_doan");
  const chamNen = ops.some((o) => o.op === "dat" && Object.keys(o.dat || {}).some((k) => /^(am_chung|mau_video)/.test(k)));
  S.da = moi;                                                 // hiện ngay (lạc quan) — máy lưu phía sau
  for (const o of ops) if (o.id) S.nguoiSua.add(o.id);
  S.cho++; chipLuu("luu", "Đang lưu…"); nutHoan();
  veDongThoiGian(); if (!chamVideo) giuChon();
  const p = S.hang.then(() => api("/api/v4/thao-tac", { duong: S.duong, ops, ghi_chu })).then(async (j) => {
    S.cho--;
    if (!j.ok) {
      chipLuu("loi", "Chưa lưu được"); bao("Chưa lưu được: " + (j.loi || "lỗi"), true, 8);
      if (!S.cho) await taiLai(false);
      return j;
    }
    if (S.cho === 0) {
      S.da = j.du_an; S.coThe = j.co_the || S.coThe; daLuu(j.luu_luc);
      if (j.loi_chuan_hoa && j.loi_chuan_hoa.length) bao("Máy báo: " + j.loi_chuan_hoa.map((l) => `${l.lop || l.duong || ""} ${l.mo_ta || l.id}`).join(" · "), true, 10);
      if (j.bam_lang) bao(`Máy dời ${j.bam_lang} mép cắt vào chỗ lặng thật (không cắt vào giữa tiếng nói)`);
      if (chamVideo || j.bam_lang) await taiLai(false); else veDongThoiGian();
      phuMoi();
      if (chamVideo || j.bam_lang) napNen(true);
      else if (chamNen) { $("#chuKhung").textContent = "đang áp giọng / màu vào bản xem…"; napNen(true).then(() => ($("#chuKhung").textContent = "")); }
      $("#trangThai").textContent = "chưa xuất bản mới";
    }
    nutHoan();
    return j;
  });
  S.hang = p.catch(() => { });
  return p;
}
function choLuuXong() { return S.hang; }
addEventListener("beforeunload", (e) => { if (S.cho > 0) { e.preventDefault(); e.returnValue = ""; } });
async function hoanTac(laiLai = false) {
  await choLuuXong();
  const j = await api(laiLai ? "/api/v4/lam-lai" : "/api/v4/hoan-tac", { duong: S.duong });
  if (!j.ok) return bao(j.loi || "không còn gì", false, 2);
  S.da = j.du_an; S.coThe = j.co_the || {}; daLuu(j.luu_luc); nutHoan();
  bao(laiLai ? "Đã làm lại" : "Đã hoàn tác", false, 1.5);
  if (S.chon && S.chon !== "__phu_de" && !timDoan(S.chon)[1]) S.chon = null;
  await taiLai(false); veThuocTinh(); phuMoi(); napNen(true);
}

/* ───────── cắt một khoảng thời gian thành phẩm [t1, t2] — dời mọi thứ phía sau ───────── */
function catKhoang(da, t1, t2) {
  const d = t2 - t1; if (d <= 0.01) return da;
  const rv = ranhVideo(da); const ds = [];
  for (const x of rv.doan.sort((a, b) => a.t - b.t)) {
    const a = x.t, b = x.t + x.dai, tl = x.toc_do || 1;
    if (b <= t1 || a >= t2) { ds.push(x); continue; }
    if (a < t1) ds.push({ ...x, dai: r3(t1 - a) });
    if (b > t2) ds.push({ ...x, id: a < t1 ? idMoi("v") : x.id, vao: r3(x.vao + (t2 - a) * tl), t: r3(t2), dai: r3(b - t2) });
  }
  rv.doan = ds;
  for (const r of da.ranh) for (const x of r.doan) {
    if (r === rv) { if (x.t >= t2 - 1e-6) x.t = r3(x.t - d); continue; }
    const a = x.t, b = x.t + x.dai;
    if (a >= t2) x.t = r3(a - d);
    else if (b > t1) { const truoc = Math.max(0, t1 - a), sau = Math.max(0, b - t2); x.t = r3(a < t1 ? a : t1); x.dai = r3(Math.max(0.2, truoc + sau)); }
  }
  return da;
}
function doiSau(da, tu, d, boQua) { for (const r of da.ranh) for (const x of r.doan) if (x.id !== boQua && x.t >= tu - 1e-6) x.t = r3(x.t + d); }

/* ───────── XEM: proxy nền nhẹ (đã cắt, có tiếng) + lớp phủ do engine vẽ (đệm theo cửa sổ 5 s) ───────── */
const FPS_PHU = 12, CUA_SO = 5;
S.phu = { khung: new Map(), anh: new Map(), daLay: new Set(), phien: 0, dangLay: false };
function phuMoi() { S.phu.khung.clear(); S.phu.daLay.clear(); S.phu.phien++; napTruoc(); }
async function layCuaSo(tu, phien) {
  const k = Math.max(0, Math.floor(tu / CUA_SO) * CUA_SO);
  if (S.phu.daLay.has(k)) return;
  S.phu.daLay.add(k);
  const j = await api(`/api/v4/lop-phu?duong=${encodeURIComponent(S.duong)}&tu=${k}&den=${k + CUA_SO - 1 / FPS_PHU}&fps=${FPS_PHU}&rong=540`);
  if (phien !== S.phu.phien) return;
  if (typeof j.loi === "string") { S.phu.daLay.delete(k); S.phu.loi = j.loi; $("#chuKhung").textContent = "Chưa vẽ được lớp chữ / đồ hoạ để xem trước: " + j.loi + " — bấm «Xuất video» vẫn xuất đủ."; return; }   // 1.4.2 (L01-17)
  S.phu.loi = "";
  const doi = [];
  for (const [kk, b64] of Object.entries(j.anh || {})) {
    if (S.phu.anh.has(kk)) continue;
    const im = new Image(); im.src = "data:image/webp;base64," + b64; S.phu.anh.set(kk, im); doi.push(im.decode().catch(() => { }));
  }
  await Promise.all(doi);
  for (const [t, muc] of j.khung || []) S.phu.khung.set(Math.round(t * FPS_PHU), muc);
  if (!S.phat) veLop();
}
async function napTruoc() {
  const phien = S.phu.phien;
  if (S.phu.dangLay) return;
  S.phu.dangLay = true;
  try {
    const n = Math.ceil((S.dur || 0) / CUA_SO), dau = Math.floor(S.t / CUA_SO);
    for (const i of [...Array(n).keys()].map((i) => (dau + i) % Math.max(1, n))) {
      if (phien !== S.phu.phien) break;
      await layCuaSo(i * CUA_SO, phien);
      if (phien === S.phu.phien && !S.phu.loi) $("#chuKhung").textContent = S.phu.daLay.size < n ? `chuẩn bị lớp phủ ${Math.round(100 * S.phu.daLay.size / n)}%` : "";   // 1.4.2 (L01-17): không ghi đè câu lỗi
    }
  } finally { S.phu.dangLay = false; if (phien !== S.phu.phien) napTruoc(); }
}
function mucTai(t) {
  const i = Math.round(t * FPS_PHU);
  for (let j = i; j >= Math.max(0, i - FPS_PHU); j--) if (S.phu.khung.has(j)) return S.phu.khung.get(j);
  return null;
}
function anTheoRanh() {                                   // lớp thuộc rãnh đang ẩn → không vẽ (xem trước khớp xuất)
  const an = new Set(); for (const [, d] of moiDoan()) if (d.tat) an.add(d.id); return an;
}
function veLop() {
  const cv = $("#phu"), k = $("#khung").getBoundingClientRect();
  const W = Math.round(k.width * devicePixelRatio), H = Math.round(k.height * devicePixelRatio);
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  const c = cv.getContext("2d"); c.clearRect(0, 0, W, H);
  if (S.xemBan || !S.da) return;
  const muc = mucTai(S.t);
  if (!muc) { if (!S.phat) layCuaSo(S.t, S.phu.phien); return; }
  const an = anTheoRanh();
  for (const [kk, x, y, w, h, id] of muc) { if (an.has(id)) continue; const im = S.phu.anh.get(kk); if (im && im.complete) c.drawImage(im, x * W, y * H, w * W, h * H); }
  if (!S.phat) { S.khoiMoi = new Map(muc.filter((m) => m[5]).map((m) => [m[5], m[7]])); veHop(muc); }
}
function cameraTai(t) {
  const ks = (S.da.camera || []).slice().sort((a, b) => a.t - b.t);
  let z = 1, x = .5, y = .5;
  for (const k of ks) {
    if (k.t > t) break;
    const dai = k.dai || 0, u = dai ? Math.min(1, (t - k.t) / dai) : 1;
    z = z + ((k.z ?? z) - z) * u; x = x + ((k.x ?? x) - x) * u; y = y + ((k.y ?? y) - y) * u;
  }
  const b = .5 / z; x = kep(x, b, 1 - b); y = kep(y, b, 1 - b);
  return [z, x, y];
}
function veNen() {
  const v = $("#nen");
  if (S.xemBan) { v.style.transform = ""; return; }
  const [z, x, y] = cameraTai(S.t);
  v.style.transform = z > 1.001 ? `scale(${z}) translate(${(.5 - x) * 100}%, ${(.5 - y) * 100}%)` : "";
  const mv = S.da && typeof S.da.mau_video === "object" ? S.da.mau_video : null;   // màu: xem gần đúng (LUT áp ở bản xuất)
  if (mv) {
    const sg = +mv.sang || 0, tp = +mv.tuong_phan || 0, bh = +mv.bao_hoa || 0, al = +mv.am_lanh || 0;
    v.style.filter = `brightness(${1 + sg * 0.5}) contrast(${1 + tp * 0.6}) saturate(${Math.max(0, 1 + bh)})` + (al > 0 ? ` sepia(${al * 0.35})` : al < 0 ? ` hue-rotate(${al * 18}deg) saturate(${1 + al * 0.15})` : "");
  } else v.style.filter = "";
}
async function napNen(giuT = true, lamLai = false) {
  if (S.xemBan) return;
  const cho = $("#choNen"), chu = cho.querySelector("span");
  const j = await api(`/api/v4/nen-xem?duong=${encodeURIComponent(S.duong)}${lamLai ? "&lam_lai=1" : ""}`);
  if (typeof j.loi === "string") { $("#chuKhung").textContent = j.loi; chu.textContent = "Chưa tạo được bản xem: " + j.loi; cho.classList.add("loi"); return; }
  const src = `/api/v4/tep?duong=${encodeURIComponent(S.duong)}&ten=${encodeURIComponent(j.ten)}` + (lamLai ? `&v=${Date.now()}` : "");
  const v = $("#nen");
  if (v.dataset.src === src) return;
  v.dataset.src = src; v.src = src; v.muted = false;
  // 1.3.0: tệp xem trước hỏng / không đọc được → tự tạo lại MỘT lần, không để vòng «Đang chuẩn bị» quay mãi
  clearTimeout(S.henNen);
  const thuLai = () => {
    if (lamLai) { chu.textContent = "Không đọc được bản xem — đóng rồi mở lại trình chỉnh sửa"; cho.classList.add("loi"); return; }
    chu.textContent = "Đang tạo lại bản xem…"; napNen(true, true);
  };
  v.onerror = thuLai;
  S.henNen = setTimeout(() => { if (v.readyState < 2) thuLai(); }, 12000);
  v.onloadedmetadata = () => { if (giuT) v.currentTime = Math.min(S.t, (v.duration || 1) - 0.05); veNen(); veLop(); };
  v.onloadeddata = () => { clearTimeout(S.henNen); cho.classList.add("an"); cho.classList.remove("loi"); veDaiAnh(); };
  napDaiAnh();
}
async function napDaiAnh() {                              // dải ảnh khung + sóng âm cho rãnh video (cùng khoá với proxy nền)
  const [a, s] = await Promise.all([api(`/api/v4/dai-anh?duong=${encodeURIComponent(S.duong)}`), api(`/api/v4/song-am?duong=${encodeURIComponent(S.duong)}`)]);
  if (Array.isArray(s.dinh)) S.songAm = s;
  if (a.ten) {
    const im = new Image(); im.src = `/api/v4/tep?duong=${encodeURIComponent(S.duong)}&ten=${encodeURIComponent(a.ten)}`;
    await im.decode().catch(() => { });
    S.daiAnh = { im, so: a.so, buoc: a.buoc };
  }
  veDaiAnh(); requestAnimationFrame(veDaiAnh);
}

/* ───────── khung chọn trên hình: kéo dời (có nam châm căn giữa / mép an toàn), 4 góc phóng, nút xoay, nháy đúp sửa chữ ───────── */
function khoaCua(id) { const [r] = timDoan(id); return r && S.khoa.has(r.id); }
function veHop(muc) {
  const o = $("#lopHop"); o.innerHTML = "";
  if (S.phat || S.xemBan) return;
  let daPd = false; const an = anTheoRanh();
  for (const [, , , , , id, kieu, khoi, pd] of muc || []) {
    if (an.has(id)) continue;
    if (pd && daPd) continue;
    if (pd) daPd = true;
    const [x0, y0, x1, y1] = khoi, e = document.createElement("div");
    const ma = pd ? "__phu_de" : id, laChon = S.nhieu.size ? S.nhieu.has(ma) : S.chon === ma, khoa = !pd && khoaCua(id);
    e.className = "bt-hop" + (pd ? " phu-de" : "") + (laChon ? " chon" : "") + (khoa ? " khoa" : "");
    Object.assign(e.style, { left: x0 * 100 + "%", top: y0 * 100 + "%", width: (x1 - x0) * 100 + "%", height: (y1 - y0) * 100 + "%" });
    e.innerHTML = `<i>${pd ? "Phụ đề" : esc(nhanNgan(id))}</i>` + (laChon && !pd && !khoa ? `<b class="nam g1"></b><b class="nam g2"></b><b class="nam g3"></b><b class="nam g4"></b><b class="xoay" title="Kéo để xoay (giữ Shift: bước 15°)">↻</b>` : "");
    const h = { id, kieu, khoi, phu_de: !!pd };
    e.onpointerdown = (ev) => {
      if (ev.button !== 0) return;
      if (khoa) { chon(ma); return bao("Rãnh này đang khoá — mở khoá ở đầu rãnh để sửa", false, 2.5); }
      if (ev.target.classList.contains("nam")) return batPhong(ev, h, e);
      if (ev.target.classList.contains("xoay")) return batXoay(ev, h, e);
      batKeo(ev, h, e);
    };
    e.ondblclick = () => !khoa && suaChuTaiCho(h, e);
    o.appendChild(e);
  }
}
function nhanNgan(id) { const [r, d] = timDoan(id); return d ? nhanDoan(r, d).slice(0, 26) : id; }
function duong(ds) { $("#duongCan").innerHTML = ds.map(([k, v]) => `<i class="${k}" style="${k === "doc" ? "left" : "top"}:${v * 100}%"></i>`).join(""); }
function hutKhung(b, kw, kh) {                            // nam châm trên hình: giữa khung, mép an toàn 6% hai bên, trên 10%, dưới 80%
  const ng = 7 / kw, nd = 7 / kh, cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2;
  let dx = 0, dy = 0; const ds = [];
  const thu = (gt, dich, nguong) => Math.abs(gt - dich) < nguong ? dich - gt : null;
  for (const [gt, dich] of [[cx, .5], [b[0], .06], [b[2], .94]]) { const s = thu(gt, dich, ng); if (s !== null) { dx = s; ds.push(["doc", dich]); break; } }
  for (const [gt, dich] of [[cy, .5], [b[1], .10], [b[3], .80]]) { const s = thu(gt, dich, nd); if (s !== null) { dy = s; ds.push(["ngang", dich]); break; } }
  return [dx, dy, ds];
}
function batKeo(ev, h, e) {
  ev.preventDefault();
  const ma = h.phu_de ? "__phu_de" : h.id;
  if (ma !== S.chon) chon(ma, false);
  const k = $("#khung").getBoundingClientRect(), x0 = ev.clientX, y0 = ev.clientY;
  let dx = 0, dy = 0;
  const di = (m) => {
    dx = (m.clientX - x0) / k.width; dy = (m.clientY - y0) / k.height;
    if (!m.altKey) {
      const [sx, sy, ds] = hutKhung([h.khoi[0] + dx, h.khoi[1] + dy, h.khoi[2] + dx, h.khoi[3] + dy], k.width, k.height);
      dx += sx; dy += sy; duong(ds);
    } else duong([]);
    e.style.transform = `translate(${dx * k.width}px, ${dy * k.height}px)`;
  };
  const tha = () => {
    removeEventListener("pointermove", di); removeEventListener("pointerup", tha); duong([]);
    if (Math.abs(dx) < 0.003 && Math.abs(dy) < 0.003) { e.style.transform = ""; return; }
    const moi = sao(S.da);
    if (h.phu_de) {
      const pd = moi.phu_de = moi.phu_de || {}; const vt = pd.vi_tri = pd.vi_tri || {};
      const an = vt.anchor || "bc"; const [ax, ay] = ANCHOR[an] || [.5, 1];
      vt.so_voi = "khung"; vt.anchor = an;
      vt.x = r3(h.khoi[0] + ax * (h.khoi[2] - h.khoi[0]) + dx); vt.y = r3(h.khoi[1] + ay * (h.khoi[3] - h.khoi[1]) + dy);
      return gui(moi, "dời phụ đề");
    }
    const [, d] = timDoanTrong(moi, h.id); if (!d) return;
    datViTri(d, h.khoi, dx, dy);
    gui(moi, `dời lớp ${h.id}`);
  };
  addEventListener("pointermove", di); addEventListener("pointerup", tha);
}
function datViTri(d, khoi, dx, dy, an) {                  // người đặt tay → toạ độ khung tường minh, máy không né mặt thay họ
  const vt = d.vi_tri = d.vi_tri || {}; an = an || vt.anchor || "mc"; const [ax, ay] = ANCHOR[an] || [.5, .5];
  vt.anchor = an; vt.so_voi = "khung";
  vt.x = r3(khoi[0] + ax * (khoi[2] - khoi[0]) + dx); vt.y = r3(khoi[1] + ay * (khoi[3] - khoi[1]) + dy);
  d.ne_mat = false;
}
function phongLop(d, f) {
  const nhan = (x) => (x == null ? x : Math.max(8, Math.round(x * f)));
  if (d.kieu === "chu") { d.kieu_dang = d.kieu_dang || {}; d.kieu_dang.co = nhan(d.kieu_dang.co || 80); }
  else if (d.kieu === "the") { d.kieu_dang = d.kieu_dang || {}; d.kieu_dang.chu = d.kieu_dang.chu || {}; d.kieu_dang.chu.co = nhan(d.kieu_dang.chu.co || 48); }
  else if (d.kieu === "khoi") (d.noi_dung.dong || []).forEach((l) => (l.co = nhan(l.co || 80)));
  else { const vt = d.vi_tri = d.vi_tri || {}; for (const k of ["w", "h"]) if (typeof vt[k] === "number") vt[k] = vt[k] <= 1 ? r3(Math.min(1, vt[k] * f)) : Math.round(vt[k] * f); }
}
function batPhong(ev, h, e) {
  ev.preventDefault(); ev.stopPropagation();
  const r = e.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const d0 = Math.hypot(ev.clientX - cx, ev.clientY - cy) || 1; let f = 1;
  e.style.transformOrigin = "50% 50%";
  const di = (m) => { f = Math.max(0.15, Math.hypot(m.clientX - cx, m.clientY - cy) / d0); e.style.transform = `scale(${f})`; };
  const tha = () => {
    removeEventListener("pointermove", di); removeEventListener("pointerup", tha);
    if (Math.abs(f - 1) < 0.02) { e.style.transform = ""; return; }
    const moi = sao(S.da); const [, d] = timDoanTrong(moi, h.id); if (!d) return;
    phongLop(d, f); gui(moi, `phóng lớp ${h.id} ×${f.toFixed(2)}`);
  };
  addEventListener("pointermove", di); addEventListener("pointerup", tha);
}
function gocXoay(d) { const k = ((d.anim || {}).keyframes || []).find((x) => x.t === 0 && x.dai === 0 && "rot" in x); return k ? k.rot : 0; }
function datXoay(d, goc) {
  d.anim = d.anim || {}; const ks = (d.anim.keyframes || []).filter((x) => !(x.t === 0 && x.dai === 0 && "rot" in x && Object.keys(x).length <= 4));
  if (goc) ks.unshift({ t: 0, rot: goc, dai: 0, ease: "linear" });
  d.anim.keyframes = ks;
}
function batXoay(ev, h, e) {
  ev.preventDefault(); ev.stopPropagation();
  const r = e.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const [, d0] = timDoan(h.id); const goc0 = gocXoay(d0 || {});
  const a0 = Math.atan2(ev.clientY - cy, ev.clientX - cx); let goc = goc0;
  const di = (m) => { goc = Math.round(goc0 + (Math.atan2(m.clientY - cy, m.clientX - cx) - a0) * 180 / Math.PI); if (m.shiftKey) goc = Math.round(goc / 15) * 15; e.style.transform = `rotate(${goc - goc0}deg)`; };
  const tha = () => {
    removeEventListener("pointermove", di); removeEventListener("pointerup", tha);
    if (goc === goc0) { e.style.transform = ""; return; }
    const moi = sao(S.da); const [, d] = timDoanTrong(moi, h.id); if (!d) return;
    datXoay(d, goc); gui(moi, `xoay lớp ${h.id} ${goc}°`);
  };
  addEventListener("pointermove", di); addEventListener("pointerup", tha);
}
function suaChuTaiCho(h, e) {
  if (h.phu_de) return;
  const [, d] = timDoan(h.id); if (!d || !["chu", "the", "khoi"].includes(d.kieu)) return;
  const cu = d.kieu === "khoi" ? (d.noi_dung.dong || []).map((x) => x.text).join("\n") : (d.noi_dung || {}).text || "";
  const o = document.createElement("textarea"); o.className = "bt-sua-cho"; o.value = cu;
  Object.assign(o.style, { left: e.style.left, top: e.style.top, width: `max(${e.style.width}, 40%)` });
  $("#lopHop").appendChild(o); o.focus(); o.select();
  let xongRoi = false;
  const xong = (luu) => {
    if (xongRoi) return; xongRoi = true; o.remove();
    if (!luu || o.value === cu) return;
    const moi = sao(S.da); const [, dd] = timDoanTrong(moi, h.id);
    datChu(dd, o.value); gui(moi, `sửa chữ ${h.id}`); veThuocTinh();
  };
  o.onkeydown = (ev) => { ev.stopPropagation(); if (ev.key === "Escape") xong(false); else if (ev.key === "Enter" && !ev.shiftKey && d.kieu !== "khoi") { ev.preventDefault(); xong(true); } };
  o.onblur = () => xong(true);
}
function datChu(dd, v) {
  if (dd.kieu === "khoi") { const ds = v.split("\n"); dd.noi_dung.dong = ds.map((t, i) => ({ ...(dd.noi_dung.dong[i] || dd.noi_dung.dong.at(-1) || {}), text: t })); }
  else { dd.noi_dung = dd.noi_dung || {}; dd.noi_dung.text = v; }
}

/* ───────── DÒNG THỜI GIAN ───────── */
function daiTg() { return Math.max(S.dur || 0, ...moiDoan().map(([, d]) => d.t + d.dai)) + 3; }
function xTg(t) { return t * S.px; }
function tTuX(clientX, lan) { return (clientX - lan.getBoundingClientRect().left) / S.px; }
function veThuoc(R) {
  const dai = daiTg(), hang = document.createElement("div");
  hang.className = "hang hang-thuoc";
  hang.innerHTML = `<div class="dau-hang goc"><span class="bt-mo">${S.px < 20 ? "" : ""}</span></div><div class="lan thuoc-do" id="thuocDo"></div>`;
  const td = hang.querySelector(".thuoc-do");
  const buoc = [0.5, 1, 2, 5, 10, 15, 30, 60].find((b) => b * S.px >= 70) || 60, nho = buoc / 5;
  let h = "";
  for (let t = 0; t <= dai; t = r3(t + buoc)) h += `<span style="left:${xTg(t)}px">${gio(t).replace(/\.0$/, "")}</span>`;
  if (nho * S.px >= 8) for (let t = 0; t <= dai; t = r3(t + nho)) if (Math.abs(t / buoc - Math.round(t / buoc)) > 1e-6) h += `<em style="left:${xTg(t)}px"></em>`;
  td.innerHTML = h;
  td.onpointerdown = (ev) => { ev.preventDefault(); keoDauPhat(ev, td); };
  R.appendChild(hang);
}
function keoDauPhat(ev, lan) {
  if (S.phat) dungPhat();
  const di = (m) => tua(tTuX(m.clientX, lan));
  di(ev);
  const tha = () => { removeEventListener("pointermove", di); removeEventListener("pointerup", tha); };
  addEventListener("pointermove", di); addEventListener("pointerup", tha);
}
function hangDau(r, tenHang, nut) {
  const h = document.createElement("div"); h.className = "dau-hang";
  h.innerHTML = `<b title="${esc(tenHang)}">${esc(tenHang)}</b>` + (nut || "");
  if (r && MAU_RANH[r.loai]) h.style.setProperty("--mau-ranh", `var(${MAU_RANH[r.loai]})`);
  return h;
}
const CAO_LAN = { lop: 40, am: 34 };
function xepLan(ds) {                                     // đoạn chồng thời gian → hàng phụ riêng (không đè lên nhau như CapCut)
  const cuoi = [], o = new Map();
  for (const d of [...ds].sort((a, b) => a.t - b.t || b.dai - a.dai)) {
    let i = cuoi.findIndex((c) => c <= d.t + 1e-3);
    if (i < 0) { i = cuoi.length; cuoi.push(0); }
    cuoi[i] = d.t + d.dai; o.set(d.id, i);
  }
  return [o, Math.max(1, cuoi.length)];
}
function datLan(h, ds, o, n, cao) {                       // chiều cao hàng theo số hàng phụ; mỗi đoạn vào đúng hàng phụ của nó
  h.style.height = n * cao + 6 + "px";
  for (const e of ds) { const i = o.get(e.dataset.id) || 0; e.style.top = 3 + i * cao + "px"; e.style.height = cao - 6 + "px"; e.style.bottom = "auto"; }
}
function veDongThoiGian() {
  if (!S.da) return;
  const R = $("#ranh"); R.innerHTML = "";
  const rong = HEAD + daiTg() * S.px;
  $("#tgCuon").style.width = rong + "px";
  veThuoc(R);
  // rãnh video chính + dải ảnh + sóng âm
  const rv = ranhVideo();
  if (rv) {
    const h = document.createElement("div"); h.className = "hang video"; h.dataset.ranh = rv.id;
    h.appendChild(hangDau(rv, "Video chính"));
    const lan = document.createElement("div"); lan.className = "lan";
    lan.innerHTML = `<canvas class="cv-video" id="cvVideo"></canvas>`;
    const ds_v = rv.doan.filter((d) => !d.tat).sort((a, b) => a.t - b.t);
    for (const d of ds_v) lan.appendChild(theDoan(rv, d));
    // mối nối giữa hai đoạn: nút ◆ (bấm → chọn chuyển cảnh) · chuyển cảnh đã có: dấu ◆ màu, bấm để sửa / xoá
    const cc = S.da.chuyen_canh || [];
    ds_v.slice(0, -1).forEach((d) => {
      const t = d.t + d.dai; if (cc.some((c) => Math.abs(c.t - t) < 0.06)) return;
      const b = document.createElement("button"); b.className = "noi"; b.style.left = xTg(t) + "px"; b.title = "Thêm chuyển cảnh ở mối nối này";
      b.onpointerdown = (ev) => ev.stopPropagation(); b.onclick = () => { S.ccT = t; moThu("cc"); veCC(); };
      lan.appendChild(b);
    });
    cc.forEach((c, i) => {
      const b = document.createElement("button"); b.className = "cc-dau" + (S.chon === "__cc_" + i ? " chon" : ""); b.style.left = xTg(c.t) + "px";
      b.title = `Chuyển cảnh: ${({ flash: "Nháy sáng", zoom: "Phóng vào", cut: "Cắt thẳng" })[c.kieu] || c.kieu} · ${gio(c.t)}`;
      b.onpointerdown = (ev) => ev.stopPropagation(); b.onclick = () => chon("__cc_" + i);
      lan.appendChild(b);
    });
    h.appendChild(lan); R.appendChild(h); ganTha(h, lan, rv);
  }
  // hàng lời nói — chọn chữ để cắt ngay trên dòng thời gian
  const hl = document.createElement("div"); hl.className = "hang loi";
  hl.appendChild(hangDau(null, "Lời nói"));
  const ll = document.createElement("div"); ll.className = "lan"; ll.id = "lanLoi";
  hl.appendChild(ll); R.appendChild(hl); veTuTg(ll);
  // các rãnh lớp + âm
  const thuTu = ["chu", "do_hoa", "hinh", "web", "am"];
  const ranh = S.da.ranh.filter((r) => r.loai !== "video").sort((a, b) => thuTu.indexOf(a.loai) - thuTu.indexOf(b.loai));
  for (const r of ranh) {
    const laAm = r.loai === "am", tatHet = r.doan.length && r.doan.every((d) => d.tat), khoa = S.khoa.has(r.id);
    const h = document.createElement("div"); h.className = `hang ${laAm ? "am" : "lop"}` + (tatHet ? " an" : ""); h.dataset.ranh = r.id;
    h.appendChild(hangDau(r, r.ten || TEN_RANH[r.loai] || r.loai,
      `<button data-an="${r.id}" class="${tatHet ? "bat" : ""}" title="${laAm ? (tatHet ? "Bật tiếng rãnh" : "Tắt tiếng cả rãnh") : (tatHet ? "Hiện rãnh" : "Ẩn cả rãnh (không xuất)")}">${laAm ? (tatHet ? IC.loaTat : IC.loa) : (tatHet ? IC.matTat : IC.mat)}</button>` +
      `<button data-khoa="${r.id}" class="${khoa ? "bat" : ""}" title="${khoa ? "Mở khoá rãnh" : "Khoá rãnh (không kéo nhầm)"}">${khoa ? IC.khoa : IC.mo}</button>`));
    const lan = document.createElement("div"); lan.className = "lan";
    const laNhac = (d) => d.loai === "nhac" || d.loai === "nhac_them";
    const cao = laAm ? CAO_LAN.am : CAO_LAN.lop;
    const dsChinh = r.doan.filter((d) => !laAm || !laNhac(d));
    const [oL, nL] = xepLan(dsChinh);
    const eL = dsChinh.map((d) => lan.appendChild(theDoan(r, d)));
    datLan(h, eL, oL, nL, cao);
    if (laAm && r.doan.some(laNhac)) {                       // hàng riêng cho nhạc, cùng rãnh dữ liệu
      const hn = document.createElement("div"); hn.className = "hang am nhac" + (tatHet ? " an" : ""); hn.dataset.ranh = r.id;
      hn.appendChild(hangDau(r, "Nhạc nền"));
      const ln = document.createElement("div"); ln.className = "lan";
      const dsN = r.doan.filter(laNhac), [oN, nN] = xepLan(dsN);
      const eN = dsN.map((d) => ln.appendChild(theDoan(r, d)));
      datLan(hn, eN, oN, nN, cao);
      hn.appendChild(ln); R.appendChild(hn); ganTha(hn, ln, r);
      h.querySelector(".dau-hang b").textContent = "Tiếng động";
    }
    h.appendChild(lan); R.appendChild(h); ganTha(h, lan, r);
  }
  // hàng trống cuối: thả để tạo rãnh mới
  const ht = document.createElement("div"); ht.className = "hang lop trong";
  ht.appendChild(hangDau(null, "")); const lt = document.createElement("div"); lt.className = "lan"; ht.appendChild(lt); R.appendChild(ht); ganTha(ht, lt, null);
  R.querySelectorAll("[data-an]").forEach((b) => (b.onclick = () => anRanh(b.dataset.an)));
  R.querySelectorAll("[data-khoa]").forEach((b) => (b.onclick = () => { const id = b.dataset.khoa; S.khoa.has(id) ? S.khoa.delete(id) : S.khoa.add(id); luuUI(); veDongThoiGian(); veLop(); }));
  R.querySelectorAll(".hang:not(.hang-thuoc) .lan").forEach((l) => l.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    if (ev.target === l || ev.target.classList.contains("cv-video")) { ev.preventDefault(); keoQuet(ev, l); }
  }));
  // bấm tên rãnh = chọn CẢ RÃNH (vd quét hết lớp chữ rồi phóng to / đổi font một lần)
  R.querySelectorAll(".hang[data-ranh] .dau-hang b").forEach((b) => {
    const rid = b.closest(".hang").dataset.ranh, r = S.da.ranh.find((x) => x.id === rid); if (!r || r.loai === "video") return;
    b.classList.add("bam-duoc"); b.title = "Bấm để chọn cả rãnh (sửa hàng loạt)";
    const laNhac = b.closest(".hang").classList.contains("nhac");
    b.onclick = () => chonNhieu(r.doan.filter((d) => r.loai !== "am" || laNhac === (d.loai === "nhac" || d.loai === "nhac_them")).map((d) => d.id), false);
  });
  veChonNhieu();
  veDauPhat(); veDaiAnh();
}
function theDoan(r, d) {
  const e = document.createElement("div");
  const khoa = S.khoa.has(r.id);
  e.className = `doan ${r.loai}` + (S.chon === d.id ? " chon" : "") + (S.nguoiSua.has(d.id) ? " nguoi" : "") + (d.tat ? " tat" : "") + (khoa ? " khoa" : "");
  e.style.left = xTg(d.t) + "px"; e.style.width = Math.max(4, d.dai * S.px) + "px";
  if (MAU_RANH[r.loai]) e.style.setProperty("--mau-ranh", `var(${MAU_RANH[r.loai]})`);
  e.dataset.id = d.id;
  const ten = nhanDoan(r, d);
  e.title = `${ten} · ${gio(d.t)} → ${gio(d.t + d.dai)}` + (S.nguoiSua.has(d.id) ? " · bạn đã sửa tay (AI giữ nguyên)" : "");
  e.innerHTML = (r.loai === "am" ? `<canvas class="song"></canvas>` : "") + `<span class="ten">${esc(ten)}</span><span class="mep mt"></span><span class="mep mp"></span>`;
  if (r.loai === "am") requestAnimationFrame(() => veSongDoan(e.querySelector("canvas.song"), d));
  if (d.dai * S.px < 46) e.classList.add("hep");
  e.onpointerdown = (ev) => { if (ev.button === 0) keoDoan(ev, r, d, e); };
  e.ondblclick = () => { if (["chu", "the", "khoi"].includes(d.kieu)) { moTabTT("chu"); setTimeout(() => $("#tab-thuoc textarea")?.focus(), 30); } };
  return e;
}
S.songTep = new Map();
function songTep(p) {                                    // sóng âm của một tệp (giải mã trong trình duyệt, nhớ theo đường tệp)
  if (S.songTep.has(p)) return S.songTep.get(p);
  const pr = (async () => {
    const r = await fetch(`/media?p=${encodeURIComponent(p)}`); if (!r.ok) return null;
    const buf = await r.arrayBuffer();
    const ac = S.ac || (S.ac = new (window.AudioContext || window.webkitAudioContext)());
    const ab = await ac.decodeAudioData(buf);
    const ch = ab.getChannelData(0), n = Math.max(1, Math.floor(ab.sampleRate * 0.03));
    const dinh = new Float32Array(Math.ceil(ch.length / n)); let mx = 0;
    for (let i = 0; i < dinh.length; i++) {
      let m = 0; for (let j = i * n, e = Math.min(ch.length, j + n); j < e; j += 3) { const v = Math.abs(ch[j]); if (v > m) m = v; }
      dinh[i] = m; if (m > mx) mx = m;
    }
    return { buoc: n / ab.sampleRate, dinh, mx: mx || 1, dur: ab.duration };
  })().catch(() => null);
  S.songTep.set(p, pr); return pr;
}
async function veSongDoan(cv, d) {                        // vẽ sóng âm trong đoạn âm (nhạc lặp theo độ dài đoạn)
  if (!cv) return;
  const am = d.am || {}, p = am.duong || (S.amDuong || {})[am.id] || (/^[a-z]:[\\/]/i.test(am.id || "") ? am.id : null);
  if (!p) { cv.classList.add("trong"); return; }
  const s = await songTep(p); if (!s || !cv.isConnected) return;
  const w = Math.max(2, Math.min(6000, Math.round(d.dai * S.px))), h = cv.clientHeight || 22;
  cv.width = w * devicePixelRatio; cv.height = h * devicePixelRatio; cv.style.width = w + "px";
  const c = cv.getContext("2d"); c.scale(devicePixelRatio, devicePixelRatio); c.fillStyle = "rgba(190, 220, 255, .75)";
  const off = Number(d.loai === "sfx" ? am.tu || 0 : am.bat_dau || 0), lap = d.loai !== "sfx" && d.loai !== "loi_doc";
  for (let x = 0; x < w; x += 2) {
    let tt = off + x / S.px; if (lap && s.dur > 0) tt %= s.dur;
    const i = Math.floor(tt / s.buoc), v = i < s.dinh.length ? Math.sqrt(s.dinh[i] / s.mx) : 0;
    const hh = Math.max(1, v * (h - 2)); c.fillRect(x, (h - hh) / 2, 1.3, hh);
  }
}
function nhanDoan(r, d) {
  if (r.loai === "video") return `${gio(d.vao)} – ${gio(d.vao + d.dai)}`;
  if (r.loai === "am") return `${({ nhac: "Nhạc ·", nhac_them: "Nhạc ·", sfx: "SFX ·", loi_doc: "Giọng ·" })[d.loai] || "Âm ·"} ${String((d.am && (d.am.ten || d.am.id || d.am.duong)) || "").split(/[\\/]/).pop().replace(/^(sfx|nhac)\./, "")}`;
  const nd = d.noi_dung || {};
  if (d.kieu === "mau") { const m = (S.mauDs || []).find((x) => x.id === nd.mau); return (m ? m.ten : (nd.mau || "").replace("mau.", "")).split(/[(—–]/)[0].trim(); }
  if (d.kieu === "hinh" || d.kieu === "video") return (d.kieu === "hinh" ? "Ảnh · " : "Video · ") + String(nd.duong || nd.id || "").split(/[\\/]/).pop();
  return nd.text || (nd.dong || []).map((x) => x.text).join(" / ") || (nd.mau || "").replace("mau.", "") || d.kieu || d.id;
}
function veDaiAnh() {                                     // vẽ đúng phần đang thấy của rãnh video (cuộn/phóng không tốn)
  const cv = $("#cvVideo"); if (!cv || !S.da) return;
  const tg = $("#tg"), s = tg.scrollLeft, vw = Math.max(50, tg.clientWidth - HEAD);
  const W = Math.round(vw * devicePixelRatio), H = Math.round(64 * devicePixelRatio);
  cv.style.left = s + "px"; cv.style.width = vw + "px";
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  const c = cv.getContext("2d"); c.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0); c.clearRect(0, 0, vw, 64);
  const rv = ranhVideo(); if (!rv) return;
  const da = S.daiAnh, sa = S.songAm;
  const tw = 40 * (S.khung[0] / S.khung[1]) || 22.5;
  for (const d of rv.doan) {
    if (d.tat) continue;
    const a = xTg(d.t) - s, b = xTg(d.t + d.dai) - s;
    if (b < 0 || a > vw) continue;
    c.save(); c.beginPath(); c.roundRect(a, 4, b - a, 56, 7); c.clip();
    c.fillStyle = "#16343a"; c.fillRect(a, 4, b - a, 56);
    if (da && da.im.complete && da.im.naturalWidth) {
      const sw = da.im.naturalWidth / da.so, sh = da.im.naturalHeight;
      for (let x = Math.max(a, a + Math.floor((0 - a) / tw) * tw); x < Math.min(b, vw); x += tw) {
        const tt = (x + s + tw / 2) / S.px, i = kep(Math.floor(tt / da.buoc), 0, da.so - 1);
        c.drawImage(da.im, i * sw, 0, sw, sh, x, 4, tw, 40);
      }
    }
    c.fillStyle = "rgba(6, 20, 24, .78)"; c.fillRect(a, 44, b - a, 16);
    if (sa) {
      c.fillStyle = "rgba(122, 222, 232, .85)";
      for (let x = Math.max(0, Math.floor(a)); x < Math.min(b, vw); x += 2) {
        const t0 = (x + s) / S.px, t1 = (x + s + 2) / S.px;
        let m = 0; for (let i = Math.floor(t0 / sa.buoc); i <= Math.floor(t1 / sa.buoc); i++) m = Math.max(m, sa.dinh[i] || 0);
        const hh = Math.max(1, m / 255 * 14); c.fillRect(x, 52 - hh / 2, 1.4, hh);
      }
    }
    c.restore();
  }
}
function veTuTg(ll) {
  let h = "";
  S.tu.forEach((w, i) => {
    if (w.t == null) return;
    const wpx = Math.max(2, (w.dai || 0.2) * S.px - 1);
    h += `<span class="tu-tg${S.chonTu && i >= S.chonTu[0] && i <= S.chonTu[1] ? " chon" : ""}" data-i="${i}" style="left:${xTg(w.t)}px;width:${wpx}px">${wpx > 16 ? esc((w.w || "").trim()) : ""}</span>`;
  });
  ll.innerHTML = h;
  let a = null, keo = false;
  ll.onpointerdown = (e) => {
    const i = +e.target.dataset?.i; if (!Number.isFinite(i)) return;
    e.preventDefault(); a = i; keo = false;
    const di = (m) => { const el = document.elementFromPoint(m.clientX, e.clientY); const j = +el?.dataset?.i; if (Number.isFinite(j) && j !== a) { keo = true; danhDauTu(a, j); } };
    const tha = () => { removeEventListener("pointermove", di); removeEventListener("pointerup", tha); if (!keo) { boChonTu(); tua(S.tu[a].t + 0.01); } a = null; };
    addEventListener("pointermove", di); addEventListener("pointerup", tha);
  };
  if (S.chonTu) hienNutCat();
}
function danhDauTu(a, b) {
  const [x, y] = a < b ? [a, b] : [b, a]; S.chonTu = [x, y];
  $$(".tu-tg").forEach((s) => s.classList.toggle("chon", +s.dataset.i >= x && +s.dataset.i <= y));
  $$("#bangLoi span").forEach((s) => s.classList.toggle("chon", +s.dataset.i >= x && +s.dataset.i <= y && S.tu[+s.dataset.i].t != null));
  $("#nutCatLoi").disabled = false; hienNutCat();
}
function boChonTu() { S.chonTu = null; $$(".tu-tg.chon, #bangLoi span.chon").forEach((s) => s.classList.remove("chon")); $("#nutCatLoi").disabled = true; $(".nut-cat-noi")?.remove(); }
function hienNutCat() {
  $(".nut-cat-noi")?.remove(); if (!S.chonTu) return;
  const ds = S.tu.slice(S.chonTu[0], S.chonTu[1] + 1).filter((w) => w.t != null); if (!ds.length) return;
  const b = document.createElement("button"); b.className = "nut-cat-noi"; b.innerHTML = `${ICO("cat")} Cắt ${ds.length} chữ`; b.title = "Cắt đoạn lời đã chọn (Delete)";
  const x1 = xTg(ds.at(-1).t + (ds.at(-1).dai || 0.2)) + 6, rongLan = xTg(daiTg());          // sát mép phải → đặt nút về bên trái đoạn chọn
  b.style.left = (x1 + 100 > rongLan ? Math.max(0, xTg(ds[0].t) - 100) : x1) + "px";
  b.onpointerdown = (e) => e.stopPropagation(); b.onclick = catLoi;
  $("#lanLoi")?.appendChild(b);
}
async function catLoi() {
  if (!S.chonTu) return;
  const ds = S.tu.slice(S.chonTu[0], S.chonTu[1] + 1).filter((w) => w.t != null);
  if (!ds.length) return;
  const t1 = ds[0].t, t2 = ds.at(-1).t + ds.at(-1).dai;
  boChonTu();
  await gui(catKhoang(sao(S.da), t1, t2), `cắt lời «${ds.map((w) => w.w).join(" ").trim().slice(0, 60)}»`);
}
async function anRanh(id) {
  const moi = sao(S.da); const r = moi.ranh.find((x) => x.id === id); if (!r) return;
  const tatHet = r.doan.every((d) => d.tat);
  for (const d of r.doan) { if (tatHet) delete d.tat; else d.tat = true; }
  await gui(moi, tatHet ? `hiện rãnh ${id}` : `ẩn rãnh ${id}`); veLop();
}
function moc(boQua) {                                     // mốc nam châm (giây): đầu phát, mép mọi đoạn, 0
  const ds = [0, S.t];
  for (const [, d] of moiDoan()) if (d.id !== boQua && !d.tat) ds.push(d.t, d.t + d.dai);
  return ds;
}
function hut(t, ds) {
  if (!S.namCham) return [t, null];
  const ng = 8 / S.px; let tot = null, kc = ng;
  for (const m of ds) { const k = Math.abs(m - t); if (k < kc) { kc = k; tot = m; } }
  return tot === null ? [t, null] : [tot, tot];
}
function hienHut(m) { const e = $("#duongHut"); if (m === null) { e.hidden = true; return; } e.hidden = false; e.style.left = HEAD + xTg(m) + "px"; }
S.nhieu = new Set();                                       // các lớp đang chọn cùng lúc (sửa hàng loạt)
function chonNhieu(ids, them = false) {
  if (!them) S.nhieu.clear();
  for (const id of ids) S.nhieu.add(id);
  if (S.nhieu.size === 1) { const [id] = S.nhieu; S.nhieu.clear(); return chon(id); }
  S.chon = S.nhieu.size ? [...S.nhieu][0] : null;
  veChonNhieu(); veLop(); veThuocTinh(); luuUI();
}
function veChonNhieu() {
  $$(".doan.chon").forEach((x) => x.classList.remove("chon"));
  for (const id of S.nhieu.size ? S.nhieu : [S.chon]) if (id) $(`.doan[data-id="${CSS.escape(id)}"]`)?.classList.add("chon");
}
function keoDoan(ev, r, d, e) {
  ev.preventDefault(); ev.stopPropagation();
  if (ev.ctrlKey || ev.metaKey) {                        // Ctrl / Cmd + bấm: thêm / bớt một lớp khỏi vùng chọn
    if (r.loai === "video") return;
    const set = new Set(S.nhieu.size ? S.nhieu : (S.chon && !String(S.chon).startsWith("__") && timDoan(S.chon)[0]?.loai !== "video" ? [S.chon] : []));
    set.has(d.id) ? set.delete(d.id) : set.add(d.id);
    return chonNhieu([...set]);
  }
  if (ev.shiftKey && S.chon && r.loai !== "video") {      // Shift + bấm: chọn dải liên tiếp trên cùng rãnh
    const [r0, d0] = timDoan(S.chon);
    if (r0 && r0.id === r.id) {
      const a = Math.min(d0.t, d.t), b = Math.max(d0.t, d.t);
      return chonNhieu(r.doan.filter((x) => x.t >= a - 1e-6 && x.t <= b + 1e-6).map((x) => x.id), true);
    }
  }
  const nhom = S.nhieu.size > 1 && S.nhieu.has(d.id);     // kéo một lớp trong vùng chọn = kéo cả nhóm
  if (!nhom && S.chon !== d.id) chon(d.id, true);
  if (S.khoa.has(r.id)) return bao("Rãnh này đang khoá", false, 2);
  const mep = ev.target.classList.contains("mt") ? "trai" : ev.target.classList.contains("mp") ? "phai" : null;
  if (r.loai === "video" && !mep) return;                // video chính: chỉ kéo mép để cắt (không đảo thứ tự lời)
  if (nhom && !mep) return keoNhom(ev, d);
  const x0 = ev.clientX, ds = moc(d.id); let dt = 0, daDi = false;
  const di = (m) => {
    let raw = (m.clientX - x0) / S.px;
    if (!daDi && Math.abs(m.clientX - x0) < 3) return; daDi = true;
    let mk = null;
    if (!mep) {
      const [a, m1] = hut(d.t + raw, ds), [b, m2] = hut(d.t + d.dai + raw, ds);
      if (m1 !== null) { raw = a - d.t; mk = m1; } else if (m2 !== null) { raw = b - d.t - d.dai; mk = m2; }
      raw = Math.max(-d.t, raw);
      e.style.transform = `translateX(${raw * S.px}px)`;
    } else if (mep === "trai") {
      const [a, m1] = hut(d.t + raw, ds); if (m1 !== null) { raw = a - d.t; mk = m1; }
      raw = Math.min(raw, d.dai - 0.1);
      if (r.loai !== "video") raw = Math.max(-d.t, raw);
      e.style.left = xTg(d.t + raw) + "px"; e.style.width = Math.max(4, (d.dai - raw) * S.px) + "px";
    } else {
      const [b, m2] = hut(d.t + d.dai + raw, ds); if (m2 !== null) { raw = b - d.t - d.dai; mk = m2; }
      raw = Math.max(raw, -(d.dai - 0.1));
      e.style.width = Math.max(4, (d.dai + raw) * S.px) + "px";
    }
    dt = r3(raw); hienHut(mk);
  };
  const tha = async () => {
    removeEventListener("pointermove", di); removeEventListener("pointerup", tha); hienHut(null);
    if (Math.abs(dt) < 0.02) { e.style.transform = ""; e.style.left = xTg(d.t) + "px"; e.style.width = Math.max(4, d.dai * S.px) + "px"; return; }
    let moi = sao(S.da); const [rr, dd] = timDoanTrong(moi, d.id);
    if (rr.loai === "video") {
      if (mep === "trai" && dt > 0) moi = catKhoang(moi, dd.t, dd.t + Math.min(dt, dd.dai - 0.1));
      else if (mep === "phai" && dt < 0) moi = catKhoang(moi, dd.t + dd.dai + Math.max(dt, -(dd.dai - 0.1)), dd.t + dd.dai);
      else if (mep === "phai" && dt > 0) { dd.dai = r3(dd.dai + dt); doiSau(moi, dd.t + dd.dai - dt, dt, dd.id); }
      else if (mep === "trai" && dt < 0) { const n = Math.min(-dt, dd.vao); dd.vao = r3(dd.vao - n); dd.dai = r3(dd.dai + n); doiSau(moi, dd.t, n, dd.id); }
    } else if (!mep) dd.t = r3(Math.max(0, dd.t + dt));
    else if (mep === "trai") { const n = Math.min(dt, dd.dai - 0.1); dd.t = r3(Math.max(0, dd.t + n)); dd.dai = r3(dd.dai - n); }
    else dd.dai = r3(Math.max(0.1, dd.dai + dt));
    await gui(moi, rr.loai === "video" ? "cắt video" : mep ? "đổi độ dài lớp" : "dời lớp");
  };
  addEventListener("pointermove", di); addEventListener("pointerup", tha);
}
function keoNhom(ev, d) {                                  // dời CẢ NHÓM lớp đã chọn (nam châm theo lớp đang nắm)
  const ids = [...S.nhieu].filter((id) => timDoan(id)[0]?.loai !== "video" && !S.khoa.has(timDoan(id)[0]?.id));
  const els = ids.map((id) => $(`.doan[data-id="${CSS.escape(id)}"]`)).filter(Boolean);
  const tMin = Math.min(...ids.map((id) => timDoan(id)[1].t)), x0 = ev.clientX, ds = moc(d.id).filter((m) => !ids.some((id) => { const x = timDoan(id)[1]; return Math.abs(x.t - m) < 1e-6 || Math.abs(x.t + x.dai - m) < 1e-6; }));
  let dt = 0;
  const di = (m) => {
    let raw = (m.clientX - x0) / S.px, mk = null;
    const [a, m1] = hut(d.t + raw, ds); if (m1 !== null) { raw = a - d.t; mk = m1; }
    raw = Math.max(-tMin, raw); dt = r3(raw); hienHut(mk);
    els.forEach((x) => (x.style.transform = `translateX(${raw * S.px}px)`));
  };
  const tha = async () => {
    removeEventListener("pointermove", di); removeEventListener("pointerup", tha); hienHut(null);
    if (Math.abs(dt) < 0.02) { els.forEach((x) => (x.style.transform = "")); return; }
    await apDungNhieu((x) => { x.t = r3(Math.max(0, x.t + dt)); }, `dời ${ids.length} lớp`, ids);
  };
  addEventListener("pointermove", di); addEventListener("pointerup", tha);
}
async function apDungNhieu(fn, ghi_chu, ids = [...S.nhieu]) {      // áp một thay đổi cho MỌI lớp đang chọn → một lần lưu, một bước hoàn tác
  const moi = sao(S.da); let n = 0;
  for (const id of ids) { const [r, d] = timDoanTrong(moi, id); if (d && r.loai !== "video" && !S.khoa.has(r.id)) { fn(d, r); n++; } }
  if (!n) return bao("Các lớp đang chọn bị khoá hoặc không sửa được kiểu này", false, 3);
  await gui(moi, ghi_chu); veChonNhieu(); if (!$("#tab-thuoc").contains(document.activeElement)) veThuocTinh();
}
function keoQuet(ev, lan) {                                // kéo trên vùng trống của dòng thời gian = quét chọn nhiều lớp (bấm không kéo = tua)
  const goc = $("#tgCuon").getBoundingClientRect(), x0 = ev.clientX, y0 = ev.clientY, them = ev.ctrlKey || ev.metaKey || ev.shiftKey;
  let khung = null, da = false;
  const di = (m) => {
    if (!da && Math.hypot(m.clientX - x0, m.clientY - y0) < 5) return;
    if (!da) { da = true; khung = document.createElement("div"); khung.className = "khung-quet"; $("#tgCuon").appendChild(khung); }
    const a = Math.min(x0, m.clientX), b = Math.max(x0, m.clientX), c = Math.min(y0, m.clientY), e = Math.max(y0, m.clientY);
    Object.assign(khung.style, { left: a - goc.left + "px", top: c - goc.top + "px", width: b - a + "px", height: e - c + "px" });
    const trung = $$(".hang:not(.video) .doan").filter((x) => { const q = x.getBoundingClientRect(); return q.right > a && q.left < b && q.bottom > c && q.top < e; });
    $$(".doan.quet").forEach((x) => x.classList.remove("quet")); trung.forEach((x) => x.classList.add("quet"));
  };
  const tha = (m) => {
    removeEventListener("pointermove", di); removeEventListener("pointerup", tha);
    if (!da) { tua(tTuX(m.clientX, lan)); if (S.chon || S.nhieu.size) { S.nhieu.clear(); chon(null, false); } return; }
    const ids = $$(".doan.quet").map((x) => x.dataset.id); $$(".doan.quet").forEach((x) => x.classList.remove("quet")); khung.remove();
    if (ids.length) chonNhieu(ids, them); else if (!them) { S.nhieu.clear(); chon(null); }
  };
  addEventListener("pointermove", di); addEventListener("pointerup", tha);
}
function veDauPhat() {
  const dp = $("#dauPhat"); dp.style.left = HEAD + xTg(S.t) + "px";
  dp.style.visibility = xTg(S.t) < $("#tg").scrollLeft - 1 ? "hidden" : "";   // không đè lên cột tên rãnh khi cuộn qua
  $("#dongHo").innerHTML = `<b>${gio(S.t)}</b> / ${gio(S.dur)}`;
  toTuDang();
}
function giuDauPhatTrongKhung() {
  const tg = $("#tg"), x = xTg(S.t), vw = tg.clientWidth - HEAD;
  if (x < tg.scrollLeft || x > tg.scrollLeft + vw - 30) tg.scrollLeft = Math.max(0, x - 40);
}
function tua(t) {
  S.t = kep(t, 0, Math.max(0, (S.dur || 0) - 0.04));
  const v = $("#nen"); if (!S.phat && v.readyState >= 1) v.currentTime = S.t;
  veDauPhat(); veNen(); veLop(); luuUI();
}
function datPhong(px, neo) {                              // đổi tỉ lệ dòng thời gian, giữ mốc dưới chuột/đầu phát đứng yên
  const tg = $("#tg"); const tNeo = neo ?? S.t; const xCu = xTg(tNeo) - tg.scrollLeft;
  S.px = kep(px, 6, 320); $("#phong").value = Math.round(100 * Math.log(S.px / 6) / Math.log(320 / 6));
  veDongThoiGian(); tg.scrollLeft = Math.max(0, xTg(tNeo) - xCu); veDaiAnh(); luuUI();
}
function vuaKhung() { const vw = $("#tg").clientWidth - HEAD - 30; datPhong(vw / Math.max(5, S.dur || 10), 0); $("#tg").scrollLeft = 0; }
function ganTha(hang, lan, r) {                          // thả mẫu chữ / âm thanh từ thư viện lên rãnh
  hang.addEventListener("dragover", (e) => { if (S.keoThu) { e.preventDefault(); hang.classList.add("tha"); } });
  hang.addEventListener("dragleave", () => hang.classList.remove("tha"));
  hang.addEventListener("drop", (e) => { e.preventDefault(); hang.classList.remove("tha"); if (S.keoThu) thaThuVien(S.keoThu, Math.max(0, tTuX(e.clientX, lan)), null, r?.id); S.keoThu = null; });
}

/* ───────── CHỌN + BẢNG THUỘC TÍNH (tab theo loại lớp; 100% nút / thanh kéo) ───────── */
function chon(id, tuDongTg = false) {
  S.chon = id; S.nhieu.clear();
  if (tuDongTg && id && id !== "__phu_de") {             // chọn trên dòng thời gian mà đầu phát ở ngoài đoạn → đưa đầu phát vào để thấy khung trên hình
    const [, d] = timDoan(id); if (d && (S.t < d.t || S.t > d.t + d.dai)) tua(d.t + Math.min(0.3, d.dai / 2));
  }
  $$(".doan.chon").forEach((x) => x.classList.remove("chon"));
  if (id) $(`.doan[data-id="${CSS.escape(id)}"]`)?.classList.add("chon");
  veLop(); veThuocTinh(); if (S.thu === "ai") veAI(); luuUI();
}
function giuChon() { if (S.chon) $(`.doan[data-id="${CSS.escape(S.chon)}"]`)?.classList.add("chon"); }
function loaiChon() {
  if (S.nhieu.size > 1) return "nhieu";
  if (S.chon === "__phu_de") return "phu_de";
  if (String(S.chon || "").startsWith("__cc_")) return (S.da.chuyen_canh || [])[+S.chon.slice(5)] ? "cc" : null;
  const [r, d] = timDoan(S.chon); if (!d) return null;
  if (r.loai === "video") return "video"; if (r.loai === "am") return "am";
  if (d.kieu === "mau") return "mau";
  if (d.kieu === "web" || d.kieu === "py") return "web";
  return ["chu", "the", "khoi"].includes(d.kieu) ? "chu" : "lop";
}
const TAB_THEO = { chu: [["chu", "Chữ"], ["vi_tri", "Vị trí"], ["hoat", "Hoạt ảnh"]], lop: [["vi_tri", "Vị trí"], ["hoat", "Hoạt ảnh"]], am: [["am", "Âm thanh"]],
                   mau: [["mau", "Nội dung"], ["vi_tri", "Vị trí"], ["hoat", "Hoạt ảnh"]], cc: [["cc", "Chuyển cảnh"]],
                   video: [["video", "Đoạn video"], ["giong", "Giọng nói"], ["mau_video", "Màu"]], phu_de: [["phu_de", "Phụ đề"]],
                   null: [["du_an", "Dự án"], ["am_tong", "Âm thanh"], ["mau_video", "Màu"]],
                   nhieu: [["nhieu", "Nhiều lớp"]], web: [["web", "Khối"], ["vi_tri", "Vị trí"], ["hoat", "Hoạt ảnh"]] };
function moTabTT(t) { S.tabTT[loaiChon()] = t; veThuocTinh(); luuUI(); }
async function dsFont() {
  if (S.font) return S.font;
  const j = { ds: await fontKho() };
  S.font = [["tieu_de", "Font tiêu đề của kênh"], ["phu_de", "Font phụ đề của kênh"], ["nhan", "Font nhấn của kênh"], ...(j.ds || []).map((x) => [x.id, x.ten])];
  return S.font;
}
// 1.4.2 (5.6): danh sách font kho tải MỘT lần (trước: hai chỗ tự tải riêng → mỗi trang gọi 2 lần)
function fontKho() {
  if (!S.fontKhoP) S.fontKhoP = (async () => { const ds = []; for (let tr = 0; tr < 20; tr++) { const x = await api(`/api/v4/kho?loai=font&trang=${tr}`); ds.push(...(x.ds || [])); if ((x.ds || []).length + (x.gop_trung || 0) < 60) break; } return ds; })().catch((e) => { S.fontKhoP = null; throw e; });
  return S.fontKhoP;
}
const dong = (nhan, html) => `<div class="dong-tt"><label>${nhan}</label><div class="hai">${html}</div></div>`;
const nhom = (ten, html, phai = "") => `<div class="nhom-tt"><h4>${ten}${phai}</h4>${html}</div>`;
S.fontNap = new Map();
function napFont(id, duong) {                               // nạp font của kho vào trình duyệt để xem trước (chỉ khi cần)
  if (!duong || S.fontNap.has(id)) return S.fontNap.get(id);
  const ten = "kf_" + id.replace(/[^a-z0-9]/gi, "_");
  const p = new FontFace(ten, `url("/media?p=${encodeURIComponent(duong)}")`).load().then((f) => { document.fonts.add(f); return ten; }).catch(() => null);
  S.fontNap.set(id, p); return p;
}
async function moChonFont(cb) {                              // bảng chọn font: mỗi font hiện bằng CHÍNH nó, có ô tìm
  let o = $("#chonFont"); if (o) o.remove();
  o = document.createElement("div"); o.id = "chonFont"; o.className = "chon-font";
  o.innerHTML = `<div class="cf-dau"><b>Chọn font</b><input placeholder="Tìm font…" class="o-tim"><button class="nut-o nho" title="Đóng">${ICO("dong")}</button></div>
    <div class="cf-vai">${[["tieu_de", "Font tiêu đề của kênh"], ["phu_de", "Font phụ đề của kênh"], ["nhan", "Font nhấn của kênh"]].map(([v, t]) => `<button data-f="${v}">${t}</button>`).join("")}</div><div class="cf-ds"></div>`;
  document.body.appendChild(o);
  o.querySelector(".nut-o").onclick = () => o.remove();
  o.querySelectorAll(".cf-vai button").forEach((b) => (b.onclick = () => { o.remove(); cb(b.dataset.f); }));
  if (!S.fontDs) S.fontDs = await fontKho();
  const ds_ = o.querySelector(".cf-ds"), mau = "Aa Chữ Việt — 2026";
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (!e.isIntersecting) return; io.unobserve(e.target); const x = S.fontDs[+e.target.dataset.i];
    napFont(x.id, x.duong)?.then((ten) => { if (ten) e.target.querySelector("span").style.fontFamily = `"${ten}"`; }); }), { root: ds_ });
  const ve = () => {
    const q = o.querySelector(".o-tim").value.trim().toLowerCase();
    ds_.replaceChildren(...S.fontDs.map((x, i) => [x, i]).filter(([x]) => !q || `${x.ten} ${(x.the || []).join(" ")}`.toLowerCase().includes(q)).slice(0, 600).map(([x, i]) => {
      const e = document.createElement("button"); e.className = "cf-muc"; e.dataset.i = i;
      e.innerHTML = `<span>${mau}</span><small>${esc(x.ten)}</small>`; e.onclick = () => { o.remove(); cb(x.id); }; io.observe(e); return e; }));
  };
  o.querySelector(".o-tim").oninput = () => { clearTimeout(ve._h); ve._h = setTimeout(ve, 150); };
  ve(); o.querySelector(".o-tim").focus();
}
function chonFont(k, gt) {
  const ds = S.font || []; const co = ds.some(([v]) => v === gt);
  return `<button class="nut-o nho" data-font-xem="${k}" title="Chọn font có xem trước">${ICO("chu")}</button><select data-k="${k}">${co || !gt ? "" : `<option selected value="${esc(gt)}">${esc(gt)}</option>`}` + ds.map(([v, t]) => `<option value="${esc(v)}" ${v === gt ? "selected" : ""}>${esc(t)}</option>`).join("") + `</select>`;
}
function keoSo(k, gt, min, max, buoc, donVi = "", heSo = 1) {   // thanh kéo + ô số liền nhau (heSo: hiển thị ×, vd 0..1 → 0..100 %)
  const v = gt == null ? null : Math.round(gt * heSo * 1000) / 1000;
  return `<input data-k="${k}" data-he="${heSo}" type="range" min="${min}" max="${max}" step="${buoc}" value="${v ?? min}"><input data-k="${k}" data-he="${heSo}" type="number" min="${min}" max="${max}" step="${buoc}" value="${v ?? ""}" placeholder="—"><span class="don-vi">${donVi}</span>`;
}
const congTac = (k, bat, tieuDe = "") => `<button type="button" class="cong-tac ${bat ? "bat" : ""}" data-bat="${k}" title="${tieuDe}" aria-pressed="${!!bat}"></button>`;
async function veThuocTinh() {
  const T = $("#tab-thuoc"), N = $("#theThuoc");
  if (!S.da) return;
  await dsFont();
  const loai = loaiChon(); const tabs = TAB_THEO[loai] || TAB_THEO.null;
  let tab = S.tabTT[loai]; if (!tabs.some(([k]) => k === tab)) tab = tabs[0][0];
  N.innerHTML = tabs.map(([k, t]) => `<button data-tt="${k}" class="${k === tab ? "dang" : ""}">${t}</button>`).join("");
  N.querySelectorAll("button").forEach((b) => (b.onclick = () => moTabTT(b.dataset.tt)));
  const [r, d] = timDoan(S.chon);
  let h = "";
  if (tab === "du_an") h = veDuAn();
  else if (tab === "phu_de") h = vePhuDe();
  else if (tab === "chu") h = veTabChu(d);
  else if (tab === "vi_tri") h = veTabViTri(r, d);
  else if (tab === "hoat") h = veTabHoat(d);
  else if (tab === "am") h = veTabAm(d);
  else if (tab === "video") h = veTabVideo(d);
  else if (tab === "mau") h = veTabMau(d);
  else if (tab === "cc") h = veTabCC();
  else if (tab === "giong") h = veTabGiong();
  else if (tab === "am_tong") h = veTabAmTong() + veTabGiong();
  else if (tab === "nhieu") h = veTabNhieu();
  else if (tab === "web") h = veTabWeb(d);
  else if (tab === "mau_video") h = await veTabMauVideo();
  T.innerHTML = h;
  ganTruong(T, tab === "phu_de" ? null : d?.id);
}
function veDuAn() {
  // 1.4.2 (V11-2): «Ý đồ của AI: false · …» — bỏ giá trị không phải chữ (true/false/số/rỗng), chỉ hiện câu chữ
  const yd = S.da.y_do ? (typeof S.da.y_do === "string" ? S.da.y_do : Object.values(S.da.y_do).filter((x) => typeof x === "string" && x.trim()).join(" · ")) : "";
  return `<div class="trong-tt"><div class="bieu">${ICO("chon")}</div><div>Bấm một lớp trên hình hoặc trên dòng thời gian để sửa.<br>Kéo mẫu chữ, tiếng động từ thư viện bên trái vào.</div></div>` +
    nhom("Phụ đề", `<div class="hang-nut"><button class="nut-vien" data-mo="__phu_de">Sửa phụ đề cả video</button></div>`) +
    (yd ? nhom("Ý đồ của AI", `<p class="bt-goi-y">${esc(yd)}</p>`) : "") +
    nhom("Phím tắt", `<div class="phim"><kbd>Space</kbd>Phát / dừng<kbd>Ctrl Z</kbd>Hoàn tác<kbd>Ctrl ⇧ Z</kbd>Làm lại<kbd>Ctrl B</kbd>Tách ở đầu phát<kbd>Ctrl D</kbd>Nhân bản<kbd>Delete</kbd>Xoá lớp / cắt lời đã chọn<kbd>← →</kbd>Từng khung (Shift: 1 giây)<kbd>Ctrl lăn</kbd>Phóng dòng thời gian<kbd>Alt kéo</kbd>Tắt nam châm trên hình</div>`);
}
function veTabChu(d) {
  const kd = d.kieu_dang || {}, nd = d.noi_dung || {};
  if (d.kieu === "khoi") {
    return (nd.dong || []).map((x, i) => nhom(`Dòng ${i + 1}`,
      dong("Chữ", `<input type="text" data-k="noi_dung.dong.${i}.text" data-go="1" value="${esc(x.text || "")}">`) +
      dong("Font", chonFont(`noi_dung.dong.${i}.font`, x.font)) +
      dong("Cỡ", keoSo(`noi_dung.dong.${i}.co`, x.co, 16, 260, 2, "px")) +
      dong("Màu", `<input data-k="noi_dung.dong.${i}.mau" type="color" value="${hex6(x.mau)}">`))).join("");
  }
  const p = d.kieu === "the" ? "kieu_dang.chu." : "kieu_dang.", kk = d.kieu === "the" ? (kd.chu || {}) : kd;
  let h = nhom("Nội dung", `<div class="dong-tt" style="grid-template-columns:1fr"><textarea data-k="noi_dung.text" data-go="1" rows="3">${esc(nd.text || "")}</textarea></div>`);
  h += nhom("Kiểu chữ",
    dong("Font", chonFont(`${p}font`, kk.font)) +
    dong("Cỡ chữ", keoSo(`${p}co`, kk.co, 16, 260, 2, "px")) +
    dong("Độ đậm", keoSo(`${p}dam`, kk.dam, 100, 900, 100)) +
    dong("Màu chữ", `<input data-k="${p}mau" type="color" value="${hex6(kk.mau)}">`) +
    (d.kieu === "chu" ? dong("Viết hoa", congTac("hoa", !!kd.hoa)) : dong("Màu thẻ", `<input data-k="kieu_dang.mau" type="color" value="${hex6(kd.mau, "#111111")}">`)));
  if (d.kieu === "chu") {
    const v = (kd.vien || [])[0], b = (kd.bong || [])[0];
    h += nhom("Viền", v ? dong("Dày", keoSo("kieu_dang.vien.0.w", v.w, 1, 24, 1, "px")) + dong("Màu", `<input data-k="kieu_dang.vien.0.mau" type="color" value="${hex6(v.mau, "#000000")}">`) : "", congTac("vien", !!v, "Bật / tắt viền"));
    h += nhom("Bóng đổ", b ? dong("Nhoè", keoSo("kieu_dang.bong.0.mo", b.mo, 0, 60, 1, "px")) + dong("Lệch dọc", keoSo("kieu_dang.bong.0.y", b.y, -30, 30, 1, "px")) : "", congTac("bong", !!b, "Bật / tắt bóng"));
    h += nhom("Nền chữ", kd.nen ? dong("Màu nền", `<input data-k="kieu_dang.nen.mau" type="color" value="${hex6(kd.nen.mau, "#000000")}">`) + dong("Bo góc", keoSo("kieu_dang.nen.bo", kd.nen.bo, 0, 60, 1, "px")) : "", congTac("nen", !!kd.nen, "Bật / tắt nền"));
  }
  return h;
}
function diemNeo(id, an) {
  const k = S.khoiMoi.get(id); if (!k) return null;
  const [ax, ay] = ANCHOR[an] || [.5, .5]; return [k[0] + ax * (k[2] - k[0]), k[1] + ay * (k[3] - k[1])];
}
function veTabViTri(r, d) {
  const vt = d.vi_tri || {}, kd = d.kieu_dang || {}, an = vt.anchor || "mc";
  const p = diemNeo(d.id, an) || (vt.so_voi === "khung" && typeof vt.x === "number" ? [vt.x, vt.y] : null);
  let h = nhom("Căn chỉnh", `<div class="luoi-can">${CAN.map(([k, t, svg]) => `<button data-can="${k}" title="${t}"><svg viewBox="0 0 24 24">${svg}</svg></button>`).join("")}</div>`);
  h += nhom("Vị trí",
    (p ? dong("Ngang X", keoSo("@x", p[0], 0, 100, 0.5, "%", 100)) + dong("Dọc Y", keoSo("@y", p[1], 0, 100, 0.5, "%", 100))
       : `<p class="bt-goi-y">Đưa đầu phát vào lúc lớp này đang hiện để chỉnh vị trí — hoặc kéo trực tiếp trên hình.</p>`) +
    dong("Xoay", keoSo("@xoay", gocXoay(d), -180, 180, 1, "°")) +
    dong("Thu phóng", `<button class="nut-o nho" data-phong="0.9" title="Nhỏ lại 10%">−</button><button class="nut-o nho" data-phong="1.1" title="To lên 10%">+</button><span class="bt-goi-y" style="margin:0">hoặc kéo góc trên hình</span>`) +
    ((typeof vt.w === "number" && vt.w <= 1) ? dong("Rộng", keoSo("vi_tri.w", vt.w, 5, 100, 1, "%", 100)) : "") +
    ((typeof vt.h === "number" && vt.h <= 1) ? dong("Cao", keoSo("vi_tri.h", vt.h, 5, 100, 1, "%", 100)) : ""));
  h += nhom("Hoà trộn", dong("Độ đục", keoSo("kieu_dang.do_trong", kd.do_trong ?? 1, 0, 100, 1, "%", 100)) +
    dong("Sau người", congTac("sau_nguoi", !!d.sau_nguoi, "Lớp nằm sau người nói (chữ sau đầu)")));
  h += nhom("Thời gian", dong("Bắt đầu", keoSo("t", d.t, 0, Math.max(1, Math.ceil(S.dur)), 0.05, "s")) + dong("Dài", keoSo("dai", d.dai, 0.1, Math.max(2, Math.ceil(S.dur)), 0.05, "s")));
  return h;
}
function veTabHoat(d) {
  const an = d.anim || {}, vao = an.vao || {}, ra = an.ra || {};
  const luoi = (k, gt) => `<div class="luoi-hoat">${KIEU_VAO.map(([v, t, bieu]) => `<button class="o-hoat ${v === (gt || "") ? "dang" : ""}" data-hoat="${k}" data-v="${v}"><b>${bieu}</b>${t}</button>`).join("")}</div>`;
  return nhom("Hiện vào", luoi("vao", vao.kieu) + `<div style="height:8px"></div>` + dong("Dài", keoSo("anim.vao.dai", vao.dai ?? 0.35, 0.1, 1.5, 0.05, "s"))) +
    nhom("Biến mất", luoi("ra", ra.kieu) + `<div style="height:8px"></div>` + dong("Dài", keoSo("anim.ra.dai", ra.dai ?? 0.3, 0.1, 1.5, 0.05, "s")));
}
function veTabAm(d) {
  const am = d.am || {};
  const ten = String(am.ten || am.id || am.duong || "").split(/[\\/]/).pop();
  const duongNghe = am.duong || (S.amDuong || {})[am.id];
  return nhom("Âm thanh", dong("Tệp", `<span class="bt-goi-y" style="margin:0;word-break:break-all">${esc(ten)}</span>`) +
    dong("Âm lượng", keoSo("am.db", am.db ?? -12, -40, 6, 1, "dB")) +
    dong("Nghe", duongNghe ? `<button class="nut-vien" data-nghe="${esc(duongNghe)}">${ICO("phat")} Nghe thử</button>` : `<span class="bt-goi-y" style="margin:0">Máy chọn tệp lúc dựng — xuất một lần là nghe được</span>`)) +
    nhom("Thời gian", dong("Bắt đầu", keoSo("t", d.t, 0, Math.max(1, Math.ceil(S.dur)), 0.05, "s")) + dong("Dài", keoSo("dai", d.dai, 0.1, Math.max(2, Math.ceil(S.dur)), 0.05, "s"))) +
    `<p class="bt-goi-y">Đổi nhạc / thêm tiếng động: kéo từ thư viện Âm thanh bên trái.</p>`;
}
function veTabVideo(d) {
  return nhom("Đoạn video", dong("Trong gốc", `<span class="dong-ho">${gio(d.vao)} → ${gio(d.vao + d.dai)}</span>`) + dong("Trên video", `<span class="dong-ho">${gio(d.t)} → ${gio(d.t + d.dai)}</span>`) +
    `<p class="bt-goi-y">Kéo mép trái / phải của đoạn để cắt bớt hoặc lấy thêm hình. Muốn cắt đúng câu nói: chọn chữ ở hàng <b>Lời nói</b> ngay dưới rồi bấm Cắt. Máy tự dời mép vào chỗ lặng.</p>` +
    `<div class="hang-nut"><button class="nut-vien" data-lam="tach">${ICO("cat")} Tách ở đầu phát</button><button class="nut-vien" data-lam="xoa">Cắt bỏ đoạn này</button></div>`);
}
const TEN_TS = { tong_mau: "Tông", bong_the: "Bóng thẻ", mau: "Màu nhấn", mau2: "Màu phụ", font: "Font", anh: "Ảnh", chu: "Chữ", khung: "Kiểu khung", zoom: "Phóng",
  lia: "Điểm lia", nghieng: "Nghiêng", tieu_de: "Tiêu đề", phu: "Dòng phụ", tam: "Ý trung tâm", nhanh: "Các nhánh", nhip: "Nhịp (giây)", dong: "Các dòng",
  tu: "Từ", den: "Đến", so: "Số", don_vi: "Đơn vị", gia: "Giá", ten: "Tên", mo_ta: "Mô tả", kieu: "Kiểu", huong: "Hướng", mau_nen: "Màu nền", mau_chu: "Màu chữ",
  muc: "Các mục", buoc: "Các bước", nhan: "Nhãn", gia_tri: "Giá trị", cot: "Các cột", hang: "Các hàng", icon: "Icon", dai: "Dài", toc_do: "Tốc độ" };
const TEN_GT = { toi: "Tối", sang: "Sáng", kinh: "Kính mờ", bo_goc: "Bo góc", polaroid: "Polaroid", dien_thoai: "Điện thoại", trinh_duyet: "Trình duyệt",
  trai: "Trái", phai: "Phải", tren: "Trên", duoi: "Dưới", giua: "Giữa", ngang: "Ngang", doc: "Dọc" };
function veTabMau(d) {                                    // tham số của mẫu đồ hoạ — ô nhập theo kiểu giá trị, không JSON
  const nd = d.noi_dung || {}, m = (S.mauDs || []).find((x) => x.id === nd.mau) || { tham_so: {} }, ts = nd.tham_so || {};
  let h = "";
  for (const [k, mo] of Object.entries(m.tham_so || {})) {
    const v = ts[k], nhan = esc(TEN_TS[k] || (k.charAt(0).toUpperCase() + k.slice(1)).replace(/_/g, " ")), dk = `noi_dung.tham_so.${k}`, tt = esc(String(mo || "").slice(0, 300));
    const lc = String(mo || "").match(/^\s*([\w-]+(?:\s*\|\s*[\w-]+)+)/);           // «a | b | c — …» → ô chọn
    if (lc && (v == null || typeof v === "string")) {
      const ds = lc[1].split("|").map((x) => x.trim());
      h += dong(nhan, `<select data-k="${dk}" title="${tt}">${v == null ? `<option value="" selected>(theo kênh)</option>` : ""}${ds.map((x) => `<option value="${esc(x)}" ${x === v ? "selected" : ""}>${esc(TEN_GT[x] || x)}</option>`).join("")}</select>`);
      continue;
    }
    if (k === "font" || k.startsWith("font_")) { h += dong(nhan, chonFont(dk, v)); continue; }
    if (typeof v === "number") h += dong(nhan, `<input type="number" step="any" data-k="${dk}" value="${v}" title="${tt}">`);
    else if (typeof v === "boolean") h += dong(nhan, `<select data-k="${dk}" data-bool="1" title="${tt}"><option value="true" ${v ? "selected" : ""}>Bật</option><option value="false" ${v ? "" : "selected"}>Tắt</option></select>`);
    else if (Array.isArray(v) && v.every((x) => typeof x === "string" || typeof x === "number"))
      h += `<div class="dong-tt" style="grid-template-columns:1fr"><label title="${tt}">${nhan} <span class="don-vi">· mỗi dòng một mục</span></label><textarea rows="${Math.min(6, v.length + 1)}" data-k="${dk}" data-ds="1" title="${tt}">${esc(v.join("\n"))}</textarea></div>`;
    else if (typeof v === "string" && /^#[0-9a-f]{6}/i.test(v)) h += dong(nhan, `<input type="color" data-k="${dk}" value="${hex6(v)}" title="${tt}">`);
    else if (typeof v === "string" || v == null) h += dong(nhan, `<input type="text" data-k="${dk}" data-go="1" value="${esc(v ?? "")}" placeholder="${v == null ? "(theo kênh)" : ""}" title="${tt}">`);
  }
  return nhom(esc(m.ten || nd.mau || "Mẫu"), (m.mo_ta ? `<p class="bt-goi-y">${esc(m.mo_ta)}</p>` : "") + (h || `<p class="bt-goi-y">Mẫu này không có chữ / số để sửa.</p>`)) +
    nhom("Thời gian", dong("Bắt đầu", keoSo("t", d.t, 0, Math.max(1, Math.ceil(S.dur)), 0.05, "s")) + dong("Dài", keoSo("dai", d.dai, 0.1, Math.max(2, Math.ceil(S.dur)), 0.05, "s")));
}
function veTabCC() {
  const i = +S.chon.slice(5), c = (S.da.chuyen_canh || [])[i] || {};
  return nhom("Chuyển cảnh ở " + gio(c.t),
    dong("Kiểu", `<select data-k="@da.chuyen_canh.${i}.kieu">${[["flash", "Nháy sáng"], ["zoom", "Phóng vào"], ["cut", "Cắt thẳng"]].map(([v, t]) => `<option value="${v}" ${v === c.kieu ? "selected" : ""}>${t}</option>`).join("")}</select>`) +
    dong("Dài", keoSo(`@da.chuyen_canh.${i}.dai`, c.dai ?? 0.3, 0.1, 2, 0.05, "s")) +
    (c.kieu === "zoom" ? dong("Độ phóng", keoSo(`@da.chuyen_canh.${i}.z`, c.z ?? 1.15, 1.01, 2, 0.01, "×")) : "") +
    `<div class="hang-nut"><button class="nut-vien" data-lam="xoa">${ICO("xoa")} Bỏ chuyển cảnh này</button></div>`);
}
function veTabNhieu() {
  const ds = [...S.nhieu].map((id) => timDoan(id)).filter(([, d]) => d);
  const chu = ds.filter(([, d]) => ["chu", "the", "khoi"].includes(d.kieu)), am = ds.filter(([r]) => r.loai === "am"), lop = ds.filter(([r]) => !["am", "video"].includes(r.loai));
  let h = `<div class="the-nho">Đang chọn <b>${ds.length}</b> lớp${chu.length ? ` · ${chu.length} chữ` : ""}${am.length ? ` · ${am.length} âm thanh` : ""}. Mọi thay đổi bên dưới áp cho TẤT CẢ (một lần Ctrl+Z là về).</div>`;
  if (chu.length) h += nhom(`Chữ (${chu.length})`,
    dong("Cỡ chữ", `<button class="nut-o nho" data-nh="co:0.9" title="Nhỏ lại 10%">−</button><button class="nut-o nho" data-nh="co:1.1" title="To lên 10%">+</button><button class="nut-vien" data-nh="co:1.25">To ×1,25</button><button class="nut-vien" data-nh="co:0.8">Nhỏ ×0,8</button>`) +
    dong("Font", `<button class="nut-vien rong-nut" data-nh="font">${ICO("chu")} Chọn font cho ${chu.length} lớp…</button>`) +
    dong("Màu chữ", `<input type="color" data-nh="mau" value="#ffffff">`) +
    dong("Viết hoa", `<button class="nut-vien" data-nh="hoa:1">HOA</button><button class="nut-vien" data-nh="hoa:0">thường</button>`));
  if (lop.length) h += nhom(`Vị trí & hiện (${lop.length})`,
    `<div class="luoi-can">${CAN.map(([k, t, svg]) => `<button data-nh="can:${k}" title="${t} — cả nhóm"><svg viewBox="0 0 24 24">${svg}</svg></button>`).join("")}</div><div style="height:10px"></div>` +
    dong("Độ đục", `<input type="range" min="0" max="100" step="5" value="100" data-nh="duc">`) +
    dong("Hiện vào", `<select data-nh="vao">${KIEU_VAO.map(([v, t]) => `<option value="${v}">${t}</option>`).join("")}</select>`) +
    dong("Biến mất", `<select data-nh="ra">${KIEU_VAO.map(([v, t]) => `<option value="${v}">${t}</option>`).join("")}</select>`));
  if (am.length) h += nhom(`Âm thanh (${am.length})`, dong("Âm lượng", `<button class="nut-vien" data-nh="db:-3">−3 dB</button><button class="nut-vien" data-nh="db:3">+3 dB</button>`) +
    dong("Đặt cùng mức", `<input type="range" min="-40" max="6" step="1" value="-12" data-nh="db_dat"><span class="don-vi" id="nhDb">−12 dB</span>`));
  h += nhom("Thời gian", dong("Dời", `<button class="nut-vien" data-nh="t:-0.5">← 0,5 s</button><button class="nut-vien" data-nh="t:0.5">0,5 s →</button>`) +
    dong("Độ dài", `<button class="nut-vien" data-nh="dai:-0.5">Ngắn 0,5 s</button><button class="nut-vien" data-nh="dai:0.5">Dài 0,5 s</button>`));
  h += `<div class="hang-nut"><button class="nut-vien" data-nh="an">${ICO("chon")} Ẩn / hiện</button><button class="nut-vien" data-nh="xoa">${ICO("xoa")} Xoá ${ds.length} lớp</button><button class="nut-vien" data-nh="bo">Bỏ chọn</button></div>`;
  return h;
}
function ganNhieu(T) {
  const lam = (fn, ghi) => apDungNhieu(fn, ghi);
  const coChu = (d) => ["chu", "the", "khoi"].includes(d.kieu);
  T.querySelectorAll("[data-nh]").forEach((el) => {
    const [k, v] = el.dataset.nh.split(":");
    const ev = el.tagName === "BUTTON" ? "click" : "change";
    el.addEventListener(ev, () => {
      if (k === "co") return lam((d) => { if (coChu(d)) phongLop(d, +v); else if (d.kieu === "mau" || d.kieu === "hinh" || d.kieu === "video" || d.kieu === "web") phongLop(d, +v); }, `cỡ ×${v}`);
      if (k === "font") return moChonFont((f) => lam((d) => { if (d.kieu === "khoi") (d.noi_dung.dong || []).forEach((l) => { l.kieu_dang = l.kieu_dang || {}; l.kieu_dang.font = f; }); else if (d.kieu === "the") datDuong(d, "kieu_dang.chu.font", f); else if (coChu(d)) datDuong(d, "kieu_dang.font", f); }, "đổi font hàng loạt"));
      if (k === "mau") return lam((d) => { if (d.kieu === "khoi") (d.noi_dung.dong || []).forEach((l) => { l.kieu_dang = l.kieu_dang || {}; l.kieu_dang.mau = el.value; }); else if (d.kieu === "the") datDuong(d, "kieu_dang.chu.mau", el.value); else if (coChu(d)) datDuong(d, "kieu_dang.mau", el.value); }, "đổi màu chữ hàng loạt");
      if (k === "hoa") return lam((d) => { if (d.kieu === "chu") { d.kieu_dang = d.kieu_dang || {}; d.kieu_dang.hoa = v === "1"; } }, "viết hoa hàng loạt");
      if (k === "can") return (async () => { for (const id of [...S.nhieu]) await canLop(id, v); })();
      if (k === "duc") return lam((d) => datDuong(d, "kieu_dang.do_trong", +el.value / 100), "độ đục hàng loạt");
      if (k === "vao" || k === "ra") return lam((d) => datDuong(d, `anim.${k}.kieu`, el.value || null), "hoạt ảnh hàng loạt");
      if (k === "db") return lam((d, r) => { if (r.loai === "am") { d.am = d.am || {}; d.am.db = kep((d.am.db ?? -12) + +v, -40, 6); } }, `âm lượng ${v} dB`);
      if (k === "db_dat") { $("#nhDb").textContent = el.value + " dB"; return lam((d, r) => { if (r.loai === "am") { d.am = d.am || {}; d.am.db = +el.value; } }, "âm lượng đặt chung"); }
      if (k === "t") return lam((d) => { d.t = r3(Math.max(0, d.t + +v)); }, `dời ${v} s`);
      if (k === "dai") return lam((d) => { d.dai = r3(Math.max(0.2, d.dai + +v)); }, `độ dài ${v} s`);
      if (k === "an") { const tat = [...S.nhieu].every((id) => timDoan(id)[1]?.tat); return lam((d) => { if (tat) delete d.tat; else d.tat = true; }, tat ? "hiện lớp" : "ẩn lớp"); }
      if (k === "xoa") return xoaChon();
      if (k === "bo") return chon(null);
    });
  });
  T.querySelectorAll("input[data-nh=db_dat]").forEach((el) => el.addEventListener("input", () => ($("#nhDb").textContent = el.value + " dB")));
}
function veTabAmTong() {                                   // âm lượng CẢ VIDEO: giọng, nhạc nền, tiếng động
  const ra = (S.da.ranh || []).filter((r) => r.loai === "am").flatMap((r) => r.doan);
  const nhac = ra.filter((d) => d.loai === "nhac" || d.loai === "nhac_them"), sfx = ra.filter((d) => d.loai === "sfx");
  const tb = (ds) => (ds.length ? Math.round(ds.reduce((s, d) => s + (d.am?.db ?? -12), 0) / ds.length) : -12);
  return nhom("Âm lượng toàn video",
    dong("Giọng nói", keoSo("@da.am_chung.giong_db", S.da.am_chung?.giong_db ?? 0, -6, 6, 0.5, "dB")) +
    (nhac.length ? dong(`Nhạc nền (${nhac.length})`, `<input type="range" min="-40" max="-4" step="1" value="${tb(nhac)}" data-tong="nhac"><span class="don-vi" data-tong-so="nhac">${tb(nhac)} dB</span>`) : "") +
    (sfx.length ? dong(`Tiếng động (${sfx.length})`, `<button class="nut-vien" data-tong="sfx:-3">−3 dB</button><button class="nut-vien" data-tong="sfx:3">+3 dB</button>`) : "") +
    (ra.length ? dong("Tắt / bật", `<button class="nut-vien" data-tong="tat:nhac">Nhạc nền</button><button class="nut-vien" data-tong="tat:sfx">Tiếng động</button>`) : "")) ;
}
function ganAmTong(T) {
  const lam = async (fn, ghi) => { const moi = sao(S.da); for (const r of moi.ranh) if (r.loai === "am") r.doan.forEach((d) => fn(d)); await gui(moi, ghi); veThuocTinh(); };
  const laNhac = (d) => d.loai === "nhac" || d.loai === "nhac_them";
  T.querySelectorAll("[data-tong]").forEach((el) => {
    const [k, v] = el.dataset.tong.split(":");
    if (el.type === "range") {
      el.addEventListener("input", () => (T.querySelector(`[data-tong-so=${k}]`).textContent = el.value + " dB"));
      el.addEventListener("change", () => lam((d) => { if (laNhac(d)) { d.am = d.am || {}; d.am.db = +el.value; } }, "âm lượng nhạc nền"));
    } else el.onclick = () => {
      if (k === "sfx") return lam((d) => { if (d.loai === "sfx") { d.am = d.am || {}; d.am.db = kep((d.am.db ?? -12) + +v, -40, 6); } }, `tiếng động ${v} dB`);
      if (k === "tat") { const chon_ = (d) => (v === "nhac" ? laNhac(d) : d.loai === "sfx"); const moiTat = !(S.da.ranh || []).filter((r) => r.loai === "am").flatMap((r) => r.doan).filter(chon_).every((d) => d.tat);
        return lam((d) => { if (chon_(d)) { if (moiTat) d.tat = true; else delete d.tat; } }, moiTat ? "tắt " + v : "bật " + v); }
    };
  });
}
// ═════ khối web / 3D: sửa chữ trong khối, ô lệnh cho AI sửa đúng khối, mã HTML (nâng cao) ═════
function chuTrongWeb(ma) {                                  // các đoạn chữ hiện ra trong HTML (bỏ style / script), theo thứ tự
  const ra = [], re = />([^<>]{1,200})</g; let m; const s = String(ma || "").replace(/<(style|script)[\s\S]*?<\/\1>/gi, (x) => " ".repeat(x.length));
  while ((m = re.exec(s))) { const t = m[1].trim(); if (t && !/^[\s{};:.#()\d,%-]+$/.test(t) && !ra.some((x) => x.t === t)) ra.push({ t, i: m.index + 1 + m[1].indexOf(t) }); }
  return ra.slice(0, 40);
}
function veTabWeb(d) {
  const ma = (d.noi_dung || {}).ma || "", ds = chuTrongWeb(ma);
  return nhom("Chữ trong khối", ds.length ? ds.map((x, k) => dong(`Chữ ${k + 1}`, `<input type="text" data-web="${k}" value="${esc(x.t)}">`)).join("") : `<p class="bt-goi-y">Khối này không có chữ để sửa trực tiếp — dùng ô Nhờ AI bên dưới.</p>`) +
    nhom("Nhờ AI sửa khối này", `<div class="loc-chip">${["Đổi màu theo màu kênh", "To và rõ hơn", "Thêm hiệu ứng xuất hiện", "Chậm lại", "Đổi số liệu theo lời nói"].map((t) => `<button data-goi-web="${esc(t)}">${t}</button>`).join("")}</div>` +
      `<textarea id="oWebAI" rows="3" placeholder="VD: đổi cột thứ 3 thành màu xanh, thêm chữ «Tăng 300%» ở trên"></textarea>` +
      `<button class="nut-nhan rong" id="nutWebAI" ${S.viec ? "" : "disabled"}>${ICO("ai")} Gửi AI sửa đúng khối này</button>` +
      (S.viec ? "" : `<p class="bt-goi-y">Mở trình chỉnh sửa từ thẻ video trong chat để nhờ AI.</p>`) + `<div id="tinWebAI" class="tin-ai"></div>`) +
    `<details class="chi-tiet-ma"><summary>Sửa mã HTML (nâng cao)</summary><textarea id="maWeb" rows="12" spellcheck="false">${esc(ma)}</textarea><button class="nut-vien" id="luuMaWeb">Lưu mã</button></details>`;
}
function ganWeb(T, id) {
  const [, d] = timDoan(id); if (!d) return;
  const ds = chuTrongWeb((d.noi_dung || {}).ma);
  T.querySelectorAll("[data-web]").forEach((el) => el.addEventListener("change", () => {
    const x = ds[+el.dataset.web]; if (!x || el.value === x.t) return;
    const moi = sao(S.da), [, dd] = timDoanTrong(moi, id), ma = dd.noi_dung.ma;
    if (ma.substr(x.i, x.t.length) !== x.t) return bao("Khối vừa đổi — mở lại lớp rồi sửa", true, 3);
    dd.noi_dung.ma = ma.slice(0, x.i) + esc(el.value).replace(/&quot;/g, '"') + ma.slice(x.i + x.t.length);
    gui(moi, "sửa chữ trong khối").then(veThuocTinh);
  }));
  T.querySelectorAll("[data-goi-web]").forEach((b) => (b.onclick = () => { const o = $("#oWebAI"); o.value = (o.value ? o.value + ". " : "") + b.dataset.goiWeb; o.focus(); }));
  const n = $("#nutWebAI"); if (n) n.onclick = async () => {
    const noi = $("#oWebAI").value.trim(); if (!noi || !S.viec) return;
    await choLuuXong(); n.disabled = true;
    const ngucanh = `[Trình chỉnh sửa] Dự án: ${S.duong}. Người dùng chọn KHỐI WEB/3D \`${id}\` (rãnh lớp, ${d.t}–${r3(d.t + d.dai)} s, mã HTML ở noi_dung.ma). ` +
      "CHỈ sửa mã HTML của đúng khối này theo lời bên dưới (giữ kích thước khối, nền trong suốt, nhịp theo lời nói), không đụng lớp khác; tiep_du_an nếu chưa mở, dựng lại rồi giao.\n\n" + noi;
    const j = await api(`/api/viec/${encodeURIComponent(S.viec)}/gui`, { noi_dung: ngucanh, ma_tin: "bt-web-" + Date.now() });
    if (j.loi) { bao(j.loi, true); n.disabled = false; return; }
    $("#oWebAI").value = ""; $("#tinWebAI").innerHTML = `<div class="cong">Đã gửi — AI đang sửa khối (xem tiến độ ở ngăn Nhờ AI). Khi xong trình chỉnh sửa tự nạp lại.</div>`; theoDoiAI();
  };
  const lm = $("#luuMaWeb"); if (lm) lm.onclick = () => { const moi = sao(S.da), [, dd] = timDoanTrong(moi, id); dd.noi_dung.ma = $("#maWeb").value; gui(moi, "sửa mã khối").then(() => bao("Đã lưu mã khối", false, 2)); };
}
const GIONG_MAU = { phong_on: { loc_on: 0.6, cat_thap_hz: 90 }, am: { tram_db: 3, cao_db: -1, cat_thap_hz: 70 }, ro: { cat_thap_hz: 100, cao_db: 3, nen: 0.4 }, tat: {} };
function veTabGiong() {
  const ac = S.da.am_chung || {}, xl = ac.giong_xu_ly || {};
  return nhom("Mẫu nhanh", `<div class="hang-nut">${[["phong_on", "Lọc ồn phòng"], ["am", "Giọng ấm"], ["ro", "Giọng rõ"], ["tat", "Tắt xử lý"]].map(([k, t]) => `<button class="nut-vien" data-giong="${k}">${t}</button>`).join("")}</div>`) +
    nhom("Giọng nói (video chính)",
      dong("Âm lượng", keoSo("@da.am_chung.giong_db", ac.giong_db ?? 0, -6, 6, 0.5, "dB")) +
      dong("Lọc ồn", keoSo("@da.am_chung.giong_xu_ly.loc_on", xl.loc_on ?? 0, 0, 100, 5, "%", 100)) +
      dong("Cắt ù thấp", keoSo("@da.am_chung.giong_xu_ly.cat_thap_hz", xl.cat_thap_hz ?? 0, 0, 300, 10, "Hz")) +
      dong("Trầm", keoSo("@da.am_chung.giong_xu_ly.tram_db", xl.tram_db ?? 0, -12, 12, 0.5, "dB")) +
      dong("Bổng", keoSo("@da.am_chung.giong_xu_ly.cao_db", xl.cao_db ?? 0, -12, 12, 0.5, "dB")) +
      dong("Nén (đều giọng)", keoSo("@da.am_chung.giong_xu_ly.nen", xl.nen ?? 0, 0, 100, 5, "%", 100))) +
    `<p class="bt-goi-y">Lọc ồn khử tiếng quạt, xe, ù phòng; cắt ù thấp bỏ tiếng rung bàn, gió. Kết quả nghe ở «Xem bản đã dựng» sau khi Xuất (bản xem nhanh dùng tiếng gốc).</p>`;
}
async function veTabMauVideo() {
  if (!S.lutDs) { S.lutDs = []; for (let tr = 0; tr < 5; tr++) { const j = await api(`/api/v4/kho?loai=lut&trang=${tr}`); S.lutDs.push(...(j.ds || []).map((x) => [x.id, x.ten])); if ((j.ds || []).length + (+j.gop_trung || 0) < 60) break; } }
  let mv = S.da.mau_video || {}; if (typeof mv === "string") mv = { lut: mv };
  return nhom("LUT màu", dong("LUT", `<select data-k="@da.mau_video.lut"><option value="">Không dùng LUT</option>${S.lutDs.map(([v, t]) => `<option value="${esc(v)}" ${v === mv.lut ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`) +
      dong("Cường độ", keoSo("@da.mau_video.cuong_do", mv.cuong_do ?? 1, 0, 100, 5, "%", 100))) +
    nhom("Chỉnh màu", dong("Sáng", keoSo("@da.mau_video.sang", mv.sang ?? 0, -100, 100, 5, "", 100)) +
      dong("Tương phản", keoSo("@da.mau_video.tuong_phan", mv.tuong_phan ?? 0, -100, 100, 5, "", 100)) +
      dong("Bão hoà", keoSo("@da.mau_video.bao_hoa", mv.bao_hoa ?? 0, -100, 100, 5, "", 100)) +
      dong("Ấm / lạnh", keoSo("@da.mau_video.am_lanh", mv.am_lanh ?? 0, -100, 100, 5, "", 100)) +
      dong("Áp cả ảnh / video chèn", `<select data-k="@da.mau_video.ap_lop_video" data-bool="1"><option value="false" ${mv.ap_lop_video ? "" : "selected"}>Chỉ video chính</option><option value="true" ${mv.ap_lop_video ? "selected" : ""}>Cả video chèn (B-roll)</option></select>`) +
      `<div class="hang-nut"><button class="nut-vien" data-lam="mau_lai">Về màu gốc</button></div>`) +
    nhom("Làm đẹp mặt", dong("Mịn da", keoSo("@da.mau_video.lam_dep.muot", (mv.lam_dep || {}).muot ?? 0, 0, 100, 5, "%", 100)) +
      dong("Sáng da", keoSo("@da.mau_video.lam_dep.sang_da", (mv.lam_dep || {}).sang_da ?? 0, 0, 100, 5, "%", 100)) +
      dong("Môi hồng", keoSo("@da.mau_video.lam_dep.moi", (mv.lam_dep || {}).moi ?? 0, 0, 100, 5, "%", 100)) +
      dong("Thon mặt", keoSo("@da.mau_video.lam_dep.thon", (mv.lam_dep || {}).thon ?? 0, 0, 100, 5, "%", 100)) +
      `<div class="hang-nut"><button class="nut-vien" data-lam="so_sanh">${ICO("xem")} Xem trước và sau (hai màn hình)</button></div>` +
      `<p class="bt-goi-y">Làm đẹp mặc định TẮT — kéo thanh để bật cho video này. Máy làm theo khuôn mặt (chỉ vùng da / môi / đường hàm, nền không đổi). Xem thử lấy đúng khung ở đầu phát từ video gốc, nét như bản xuất.</p>`) +
    `<p class="bt-goi-y">LUT và làm đẹp được áp luôn vào bản xem (vài giây sau khi chỉnh); sáng / tương phản / bão hoà / ấm lạnh xem ngay.</p>`;
}
async function soSanhLamDep() {                            // ảnh trước | sau làm đẹp ở đầu phát — GenOS: hai màn hình cạnh nhau (genos.css)
  const mv = typeof S.da.mau_video === "object" && S.da.mau_video ? S.da.mau_video : {}, ld = mv.lam_dep || {};
  const q = (ban) => `/api/v4/lam-dep-thu?duong=${encodeURIComponent(S.duong)}&t=${S.t.toFixed(2)}&muot=${ld.muot || 0}&sang_da=${ld.sang_da || 0}&moi=${ld.moi || 0}&thon=${ld.thon || 0}&ban=${ban}`;
  dungPhat();
  let o = $("#soSanh");
  if (!o) {
    o = document.createElement("div"); o.id = "soSanh"; o.className = "so-sanh";
    o.innerHTML = `<img class="truoc" alt=""><div class="sau-hop"><img class="sau" alt=""></div><i class="vach-ss"></i><b class="nhan-ss t">Trước</b><b class="nhan-ss s">Sau</b><button class="dong-ss" title="Đóng so sánh">${ICO("dong")}</button><span class="cho-ss">Đang lấy khung từ video gốc…</span>`;
    $("#khung").appendChild(o);
    o.querySelector(".dong-ss").onclick = () => o.remove();
    const datVach = (x) => { const b = o.getBoundingClientRect(), u = kep((x - b.left) / b.width, 0, 1); o.style.setProperty("--vach", u * 100 + "%"); };
    o.addEventListener("pointerdown", (e) => { if (e.target.closest(".dong-ss")) return; e.preventDefault(); datVach(e.clientX);
      const di = (m) => datVach(m.clientX), tha = () => { removeEventListener("pointermove", di); removeEventListener("pointerup", tha); };
      addEventListener("pointermove", di); addEventListener("pointerup", tha); });
  }
  o.style.setProperty("--vach", "50%"); o.classList.add("cho");
  const [a, b] = [o.querySelector("img.truoc"), o.querySelector("img.sau")];
  a.src = q("truoc"); b.src = q("sau");
  await Promise.all([a.decode().catch(() => { }), b.decode().catch(() => { })]);
  o.classList.remove("cho");
  if (!a.naturalWidth) { o.remove(); bao("Đưa đầu phát vào lúc có người nói (video chính) rồi xem thử", true, 4); }
}
function vePhuDe() {
  const pd = S.da.phu_de || {}, kd = pd.kieu_dang || {};
  return nhom("Phụ đề cả video",
    dong("Kiểu", `<select data-k="che_do">${[["cum", "Theo cụm"], ["tu", "Từng từ"], ["tat", "Tắt phụ đề"]].map(([v, t]) => `<option value="${v}" ${v === (pd.che_do || "cum") ? "selected" : ""}>${t}</option>`).join("")}</select>`) +
    dong("Font", chonFont("kieu_dang.font", kd.font)) +
    dong("Cỡ chữ", keoSo("kieu_dang.co", kd.co, 20, 140, 2, "px")) +
    dong("Màu", `<input data-k="kieu_dang.mau" type="color" value="${hex6(kd.mau)}">`) +
    dong("Từ đang nói", `<input data-k="kieu_dang.mau_noi" type="color" value="${hex6(kd.mau_noi, "#ffd200")}">`) +
    dong("Chữ mỗi cụm", keoSo("toi_da_chu", pd.toi_da_chu, 8, 60, 1))) +
    `<p class="bt-goi-y">Kéo khung phụ đề trên hình để dời lên / xuống.</p>`;
}
function giaTri(el) {
  if (el.dataset.ds) return el.value.split("\n").map((x) => x.trim()).filter(Boolean).map((x) => (/^-?\d+(\.\d+)?$/.test(x) ? Number(x) : x));
  if (el.dataset.bool) return el.value === "true";
  if (el.type === "number" || el.type === "range") { if (el.value === "") return null; const he = +(el.dataset.he || 1); return Math.round(Number(el.value) / he * 10000) / 10000; }
  return el.value;
}
function datDuong(o, duong, v) {
  const ks = duong.split("."); let x = o;
  for (let i = 0; i < ks.length - 1; i++) {
    const k = /^\d+$/.test(ks[i]) ? +ks[i] : ks[i], sau = ks[i + 1];
    if (x[k] === undefined || x[k] === null || typeof x[k] !== "object") x[k] = /^\d+$/.test(sau) ? [] : {};
    x = x[k];
  }
  const k = ks.at(-1);
  if (v === null || v === "") delete x[/^\d+$/.test(k) ? +k : k]; else x[/^\d+$/.test(k) ? +k : k] = v;
}
function ganTruong(T, id) {
  T.querySelectorAll("input[type=range]").forEach((el) => el.addEventListener("input", () => { const so = el.parentElement.querySelector(`input[type=number][data-k="${el.dataset.k}"]`); if (so) so.value = el.value; }));
  T.querySelectorAll("input[type=number]").forEach((el) => el.addEventListener("input", () => { const k = el.parentElement.querySelector(`input[type=range][data-k="${el.dataset.k}"]`); if (k) k.value = el.value; }));
  T.querySelectorAll("[data-k]").forEach((el) => {
    if (el.dataset.go) {                                   // gõ chữ: tự lưu sau 0,6 s ngừng gõ (không cần bấm gì)
      el.addEventListener("input", () => { clearTimeout(el._h); el._h = setTimeout(() => datTruong(id, el.dataset.k, el.value), 600); });
      el.addEventListener("blur", () => { clearTimeout(el._h); datTruong(id, el.dataset.k, el.value); });
      el.addEventListener("keydown", (e) => e.stopPropagation());
    } else el.addEventListener("change", () => datTruong(id, el.dataset.k, giaTri(el)));
  });
  T.querySelectorAll("[data-bat]").forEach((el) => (el.onclick = () => batTat(id, el.dataset.bat)));
  T.querySelectorAll("[data-can]").forEach((el) => (el.onclick = () => canLop(id, el.dataset.can)));
  T.querySelectorAll("[data-phong]").forEach((el) => (el.onclick = () => { const moi = sao(S.da); const [, d] = timDoanTrong(moi, id); if (d) { phongLop(d, +el.dataset.phong); gui(moi, "thu phóng lớp").then(veThuocTinh); } }));
  T.querySelectorAll("[data-hoat]").forEach((el) => (el.onclick = () => { const moi = sao(S.da); const [, d] = timDoanTrong(moi, id); if (!d) return;
    datDuong(d, `anim.${el.dataset.hoat}.kieu`, el.dataset.v || null); gui(moi, `hoạt ảnh ${el.dataset.hoat}`); T.querySelectorAll(`[data-hoat="${el.dataset.hoat}"]`).forEach((x) => x.classList.toggle("dang", x === el)); }));
  T.querySelectorAll("[data-mo]").forEach((el) => (el.onclick = () => chon(el.dataset.mo)));
  T.querySelectorAll("[data-lam]").forEach((el) => (el.onclick = () => (el.dataset.lam === "tach" ? tachChon() : el.dataset.lam === "mau_lai" ? datTruong(null, "@da.mau_video", null) : el.dataset.lam === "so_sanh" ? soSanhLamDep() : xoaChon())));
  if (T.querySelector("[data-nh]")) ganNhieu(T);
  if (T.querySelector("[data-tong]")) ganAmTong(T);
  if (T.querySelector("[data-web]") || T.querySelector("#nutWebAI")) ganWeb(T, id);
  T.querySelectorAll("[data-font-xem]").forEach((el) => (el.onclick = () => { const k = el.dataset.fontXem; moChonFont((f) => datTruong(id, k, f).then(veThuocTinh)); }));
  T.querySelectorAll("[data-giong]").forEach((el) => (el.onclick = async () => {
    const moi = sao(S.da); moi.am_chung = moi.am_chung || {}; moi.am_chung.giong_xu_ly = { ...GIONG_MAU[el.dataset.giong] };
    if (!Object.keys(moi.am_chung.giong_xu_ly).length) delete moi.am_chung.giong_xu_ly;
    await gui(moi, "xử lý giọng: " + el.textContent); veThuocTinh();
  }));
  T.querySelectorAll("[data-nghe]").forEach((el) => (el.onclick = () => ngheThu(el.dataset.nghe, el)));
}
async function datTruong(id, duongK, v) {
  if (String(duongK).startsWith("@da")) {                // trường của cả dự án (chuyển cảnh, giọng nói, màu)
    const moi = sao(S.da), pth = duongK.replace(/^@da\.?/, "");
    if (pth.startsWith("mau_video") && typeof moi.mau_video === "string") moi.mau_video = { lut: moi.mau_video };
    if (!pth) return;
    datDuong(moi, pth, v);
    if (pth.startsWith("mau_video.lam_dep.") && moi.mau_video?.lam_dep) {          // 1.4.2: khách tự kéo = khách bật làm đẹp (không phải AI tự thêm)
      const ld = moi.mau_video.lam_dep; ld.boi = "khach";
      if (!["muot", "sang_da", "moi", "thon"].some((k) => +ld[k] > 0)) delete moi.mau_video.lam_dep;
    }
    for (const c of moi.chuyen_canh || []) if (c.kieu === "flash" && c.len == null) c.len = 0.4;   // nháy sáng cần tỉ lệ sáng lên (len)
    if (moi.mau_video && typeof moi.mau_video === "object" && !Object.keys(moi.mau_video).length) delete moi.mau_video;
    await gui(moi, "sửa " + pth); veNen(); if (pth.startsWith("chuyen_canh")) veDongThoiGian();
    return;
  }
  if (id == null) { const moi = sao(S.da); moi.phu_de = moi.phu_de || {}; datDuong(moi.phu_de, duongK, v); return gui(moi, "sửa phụ đề"); }
  const moi = sao(S.da); const [, d] = timDoanTrong(moi, id); if (!d) return;
  if (duongK === "@x" || duongK === "@y") {
    const v0 = d.vi_tri || {}, an = v0.anchor || "mc";
    const p = v0.so_voi === "khung" && typeof v0.x === "number" && typeof v0.y === "number" ? [v0.x, v0.y] : (diemNeo(id, an) || [v0.x ?? .5, v0.y ?? .5]);
    const vt = d.vi_tri = d.vi_tri || {}; vt.anchor = an; vt.so_voi = "khung"; vt.x = r3(p[0]); vt.y = r3(p[1]);
    vt[duongK === "@x" ? "x" : "y"] = r3(v ?? .5); d.ne_mat = false;
    return gui(moi, `đặt vị trí ${id}`);
  }
  if (duongK === "@xoay") { datXoay(d, Math.round(v || 0)); return gui(moi, `xoay ${id}`); }
  if (duongK === "noi_dung.text") { datChu(d, v); return gui(moi, `sửa chữ ${id}`); }
  datDuong(d, duongK, v);
  if (duongK === "t" || duongK === "dai") { d.t = Math.max(0, d.t); d.dai = Math.max(0.05, d.dai); }
  return gui(moi, `sửa ${duongK}`);
}
async function batTat(id, k) {
  const moi = sao(S.da); const [, d] = timDoanTrong(moi, id); if (!d) return;
  const kd = d.kieu_dang = d.kieu_dang || {};
  if (k === "vien") kd.vien = (kd.vien || []).length ? null : [{ w: 6, mau: "#000000" }];
  else if (k === "bong") kd.bong = (kd.bong || []).length ? null : [{ x: 0, y: 6, mo: 14, mau: "#000000AA" }];
  else if (k === "nen") kd.nen = kd.nen ? null : { mau: "#000000CC", dem: [26, 14], bo: 14 };
  else if (k === "hoa") kd.hoa = !kd.hoa;
  else if (k === "sau_nguoi") { d.sau_nguoi = !d.sau_nguoi; if (d.sau_nguoi) d.ne_mat = false; }
  for (const x of ["vien", "bong", "nen"]) if (kd[x] === null) delete kd[x];
  await gui(moi, `bật/tắt ${k}`); veThuocTinh();
}
async function canLop(id, can) {
  const moi = sao(S.da); const [, d] = timDoanTrong(moi, id); if (!d) return;
  const k = S.khoiMoi.get(id); const vt = d.vi_tri = d.vi_tri || {};
  let an = vt.anchor || "mc"; const p = diemNeo(id, an) || [vt.x ?? .5, vt.y ?? .3];
  const coSo = vt.so_voi === "khung" && typeof vt.x === "number" && typeof vt.y === "number";   // đã có toạ độ khung → giữ nguyên trục không căn
  let [x, y] = coSo ? [vt.x, vt.y] : p;
  if (["trai", "giua_ngang", "phai"].includes(can)) { an = an[0] + { trai: "l", giua_ngang: "c", phai: "r" }[can]; x = { trai: .06, giua_ngang: .5, phai: .94 }[can]; if (k && !coSo) y = k[1] + (ANCHOR[an][1]) * (k[3] - k[1]); }
  else { an = { tren: "t", giua_doc: "m", duoi: "b" }[can] + an[1]; y = { tren: .10, giua_doc: .5, duoi: .80 }[can]; if (k && !coSo) x = k[0] + (ANCHOR[an][0]) * (k[2] - k[0]); }
  vt.anchor = an; vt.so_voi = "khung"; vt.x = r3(x); vt.y = r3(y); d.ne_mat = false;
  await gui(moi, `căn ${can}`);
}

/* ───────── tách / xoá / nhân bản / thêm ───────── */
async function tachChon() {
  const [r, d] = timDoan(S.chon);
  if (!d) return bao("Chọn một đoạn trước", false, 2);
  if (!(S.t > d.t + 0.05 && S.t < d.t + d.dai - 0.05)) return bao("Đưa đầu phát vào giữa đoạn đang chọn rồi tách", false, 3);
  await choLuuXong();
  S.cho++; chipLuu("luu", "Đang lưu…");
  const j = await api("/api/v4/thao-tac", { duong: S.duong, ops: [{ op: "tach_doan", id: d.id, t: r3(S.t) }], ghi_chu: "tách đoạn" });
  S.cho--;
  if (!j.ok) { chipLuu("loi", "Chưa lưu được"); return bao(j.loi, true); }
  S.da = j.du_an; S.coThe = j.co_the || S.coThe; daLuu(j.luu_luc); nutHoan(); S.nguoiSua.add(d.id);
  await taiLai(false); phuMoi(); if (r.loai === "video") napNen(true);
}
async function xoaChon() {
  if (S.chonTu) return catLoi();
  if (S.nhieu.size > 1) {
    const ids = new Set([...S.nhieu].filter((id) => { const [r] = timDoan(id); return r && r.loai !== "video" && !S.khoa.has(r.id); }));
    const moi = sao(S.da); for (const r of moi.ranh) r.doan = r.doan.filter((x) => !ids.has(x.id));
    S.nhieu.clear(); S.chon = null; veThuocTinh(); return gui(moi, `xoá ${ids.size} lớp`);
  }
  if (String(S.chon || "").startsWith("__cc_")) {
    const moi = sao(S.da), i = +S.chon.slice(5); moi.chuyen_canh = (moi.chuyen_canh || []).filter((_, k) => k !== i);
    if (!moi.chuyen_canh.length) delete moi.chuyen_canh;
    S.chon = null; veThuocTinh(); return gui(moi, "bỏ chuyển cảnh");
  }
  const [r, d] = timDoan(S.chon); if (!d) return bao("Chọn một đoạn trước", false, 2);
  if (S.khoa.has(r.id)) return bao("Rãnh này đang khoá", false, 2);
  let moi = sao(S.da);
  if (r.loai === "video") moi = catKhoang(moi, d.t, d.t + d.dai);
  else { const [rr] = timDoanTrong(moi, d.id); rr.doan = rr.doan.filter((x) => x.id !== d.id); }
  S.chon = null; veThuocTinh(); await gui(moi, r.loai === "video" ? "xoá đoạn video" : "xoá lớp");
}
async function nhanBan(id = S.chon) {
  const moi = sao(S.da); const [r, d] = timDoanTrong(moi, id); if (!d) return bao("Chọn một lớp trước", false, 2);
  if (r.loai === "video") return bao("Đoạn video chính không nhân bản được", false, 2);
  const x = sao(d); x.id = idMoi("c"); x.t = r3(d.t + d.dai); delete x._thu_tu;
  r.doan.push(x); S.chon = x.id; await gui(moi, "nhân bản lớp"); chon(x.id);
}
function ranhCho(moi, loai, ten) {
  let r = moi.ranh.find((x) => x.loai === loai);
  if (!r) { r = { id: "r_" + loai + (moi.ranh.some((x) => x.id === "r_" + loai) ? "_" + idMoi("") : ""), loai, ten, doan: [] }; moi.ranh.push(r); }
  return r;
}
const NHAN = () => mauKenh();
const MAU_CHU = [
  { ten: "Tiêu đề", css: "font:800 25px var(--f-hien);text-transform:uppercase;-webkit-text-stroke:1px #000;color:#fff", chu: "TIÊU ĐỀ",
    kd: () => ({ font: "tieu_de", co: 112, dam: 800, mau: "#FFFFFF", hoa: true, vien: [{ w: 6, mau: "#000000" }] }) },
  { ten: "Chữ nhấn", css: "font:800 25px var(--f-hien);text-transform:uppercase;color:var(--kenh-xem);text-shadow:0 3px 8px #000", chu: "NHẤN",
    kd: () => ({ font: "nhan", co: 124, dam: 900, mau: hex6(NHAN(), "#FFD200"), hoa: true, bong: [{ x: 0, y: 6, mo: 14, mau: "#000000AA" }] }) },
  { ten: "Nền khối", css: "font:700 17px var(--f-than);color:var(--kenh-xem-chu);background:var(--kenh-xem);padding:6px 10px;border-radius:6px", chu: "Nền khối",
    kd: () => { const k = hex6(NHAN(), "#F0B84A"), L = (0.2126 * parseInt(k.slice(1, 3), 16) + 0.7152 * parseInt(k.slice(3, 5), 16) + 0.0722 * parseInt(k.slice(5, 7), 16)) / 255;
      return { font: "tieu_de", co: 72, dam: 700, mau: L > 0.55 ? "#111111" : "#FFFFFF", nen: { mau: k + "FF", dem: [26, 14], bo: 14 } }; } },
  { ten: "Viền đậm", css: "font:800 19px var(--f-than);color:#fff;-webkit-text-stroke:1.4px #000", chu: "Viền đậm",
    kd: () => ({ font: "tieu_de", co: 96, dam: 800, mau: "#FFFFFF", vien: [{ w: 10, mau: "#000000" }] }) },
  { ten: "Chữ thường", css: "font:600 17px var(--f-than);color:#fff;text-shadow:0 2px 6px #000", chu: "Chữ thường",
    kd: () => ({ font: "phu_de", co: 64, dam: 600, mau: "#FFFFFF", bong: [{ x: 0, y: 4, mo: 12, mau: "#000000AA" }] }) },
  { ten: "Ghi chú", css: "font:500 13px var(--f-than);color:#fff;background:rgba(0,0,0,.7);padding:5px 9px;border-radius:5px", chu: "ghi chú nhỏ",
    kd: () => ({ font: "phu_de", co: 44, dam: 500, mau: "#FFFFFF", nen: { mau: "#000000B3", dem: [18, 10], bo: 10 } }) },
];
async function themChu(mau = MAU_CHU[0], t = S.t, viTri = null, ranhId = null) {
  const moi = sao(S.da);
  const r = (ranhId && moi.ranh.find((x) => x.id === ranhId && !["am", "video"].includes(x.loai))) || ranhCho(moi, "chu", "Chữ");
  const id = idMoi("c");
  r.doan.push({ id, kieu: "chu", t: r3(t), dai: 2.5, noi_dung: { text: mau.chu },
    kieu_dang: mau.kd(), vi_tri: viTri || { anchor: "mc", x: 0.5, y: 0.32, so_voi: "khung" }, ne_mat: false });
  S.chon = id;
  tua(t + 0.6);                                           // đứng sau lúc chữ hiện vào xong → thấy ngay chữ vừa thêm
  await gui(moi, `thêm chữ «${mau.ten}»`); chon(id); moTabTT("chu");
  setTimeout(() => { const o = $("#tab-thuoc textarea"); if (o) { o.focus(); o.select(); } }, 60);
}
async function themAm(loai, x, t = S.t) {
  const moi = sao(S.da), ma = x.id || x.duong; const r = ranhCho(moi, "am", "Âm thanh");
  let id;
  if (x.duong) (S.amDuong ||= {})[ma] = x.duong;
  if (loai === "sfx") { id = idMoi("a"); r.doan.push({ id, loai: "sfx", am: { id: ma, ten: x.ten }, t: r3(t), dai: 1 }); }
  else {
    const cu = r.doan.find((y) => y.loai === "nhac");
    if (cu) { cu.am = { ...(cu.am || {}), id: ma, ten: x.ten }; id = cu.id; }
    else { id = "a_nhac"; r.doan.push({ id, loai: "nhac", am: { id: ma, ten: x.ten }, t: 0, dai: Math.max(1, S.dur), ca_video: true }); }
  }
  await gui(moi, loai === "sfx" ? "thêm tiếng động" : "đổi nhạc nền"); chon(id);
}
function thaThuVien(k, t, viTri, ranhId) {
  if (k.loai === "chu") return themChu(MAU_CHU[k.i], t, viTri, ranhId);
  if (k.loai === "mau") return themMau(k.m, t, viTri, null, ranhId);
  if (k.loai === "cc") return themCC(k.kieu, t);
  if (k.loai === "cc_mau") return themCCMau(k.m, t);
  if (k.loai === "tep") return themTep(k.x, t, viTri);
  if (k.loai === "kieu_chu") return themKieuChu(k.x, t, viTri);
  return themAm(k.loai, k.x, t);
}
async function napMauDs() { if (!S.mauDs) { const j = await api("/api/v4/mau-ds"); S.mauDs = j.ds || []; } return S.mauDs; }
const TEN_NHOM = { the: "Thẻ", do_hoa: "Đồ hoạ", canh: "Cảnh", giao_dien: "Giao diện", chen: "Chèn ảnh", khung: "Khung", chu: "Chữ hiệu ứng", chuyen_canh: "Chuyển cảnh" };
async function themMau(m, t = S.t, viTri = null, dai = null, ranhId = null) {
  const moi = sao(S.da);
  const r = (ranhId && moi.ranh.find((x) => x.id === ranhId && !["am", "video"].includes(x.loai))) || ranhCho(moi, "do_hoa", "Đồ hoạ");
  const id = idMoi("m"), tk = m.toan_khung;
  const vt = tk ? { anchor: "tl", x: 0, y: 0, w: 1, h: 1, so_voi: "khung" }
    : { anchor: "mc", x: 0.5, y: 0.45, ...(m.hop || {}), so_voi: "khung", ...(viTri ? { x: viTri.x, y: viTri.y } : {}) };
  if (!tk) { if (vt.w == null) vt.w = 0.82; if (vt.h == null) vt.h = 0.42; }
  dai = dai ?? (m.nhom === "chuyen_canh" ? 0.6 : 3);
  r.doan.push({ id, kieu: "mau", t: r3(Math.max(0, t)), dai, noi_dung: { mau: m.id, tham_so: sao(m.mac_dinh || {}) }, vi_tri: vt, ne_mat: false });
  S.chon = id; tua(Math.max(0, t) + Math.min(1, dai / 2));
  await gui(moi, `thêm mẫu «${m.ten}»`); chon(id); moTabTT("mau");
}
function moiNoi(t) {                                       // mối nối video gần nhất (≤ 1,5 s) — chuyển cảnh hút vào đó
  const ds = (ranhVideo()?.doan || []).filter((d) => !d.tat).map((d) => d.t + d.dai).sort((a, b) => a - b); ds.pop();
  let tot = null, kc = 1.5; for (const x of ds) { const k = Math.abs(x - t); if (k < kc) { kc = k; tot = x; } }
  return tot;
}
async function themCC(kieu, t = S.ccT ?? S.t) {
  const t2 = moiNoi(t) ?? t, moi = sao(S.da);
  moi.chuyen_canh = [...(moi.chuyen_canh || []).filter((c) => Math.abs(c.t - t2) > 0.05),
    { t: r3(t2), kieu, dai: kieu === "zoom" ? 0.5 : 0.3, ...(kieu === "zoom" ? { z: 1.15 } : kieu === "flash" ? { len: 0.4 } : {}) }].sort((a, b) => a.t - b.t);
  S.ccT = null; tua(Math.max(0, t2 - 0.4));
  await gui(moi, "thêm chuyển cảnh"); chon("__cc_" + moi.chuyen_canh.findIndex((c) => Math.abs(c.t - t2) < 1e-3)); veCC();
}
async function themCCMau(m, t = S.ccT ?? S.t) { const t2 = moiNoi(t) ?? t; S.ccT = null; veCC(); return themMau(m, Math.max(0, t2 - 0.3), null, 0.6); }
async function themTep(x, t = S.t, viTri = null) {
  const moi = sao(S.da); let id = idMoi("h");
  if (x.loai === "am") {
    const r = ranhCho(moi, "am", "Âm thanh"); (S.amDuong ||= {})[x.duong] = x.duong;
    r.doan.push({ id, loai: "nhac_them", am: { id: x.duong, ten: x.ten }, t: r3(t), dai: 10 });
  } else {
    const r = ranhCho(moi, "hinh", "Hình / B-roll");
    const vt = viTri ? { anchor: "mc", x: viTri.x, y: viTri.y, w: 0.6, h: 0.6, so_voi: "khung" } : { anchor: "mc", x: 0.5, y: 0.5, w: 1, h: 1, so_voi: "khung" };
    r.doan.push({ id, kieu: x.loai === "video" ? "video" : "hinh", t: r3(t), dai: x.loai === "video" ? 4 : 3,
      noi_dung: x.loai === "video" ? { duong: x.duong, a: 0 } : { duong: x.duong }, kieu_dang: { fit: viTri ? "contain" : "cover", bo: viTri ? 24 : 0 }, vi_tri: vt, ne_mat: false });
  }
  S.chon = id; tua(t + 0.3);
  await gui(moi, `thêm ${x.loai === "am" ? "âm thanh" : x.loai === "video" ? "video" : "ảnh"} «${x.ten}»`); chon(id);
}
function oMau(m, loaiKeo) {
  const e = document.createElement("div"); e.className = "o-anh"; e.draggable = true;
  e.title = `${m.ten}${m.mo_ta ? "\n" + m.mo_ta : ""}\nBấm: thêm ở đầu phát · kéo thả lên hình / dòng thời gian`;
  e.innerHTML = `<img loading="lazy" src="/api/v4/mau-anh?id=${encodeURIComponent(m.id)}" alt=""><span>${esc(String(m.ten).split(/[(—–]/)[0].trim())}</span><b class="cong">+</b>`;
  e.onclick = () => (loaiKeo === "cc_mau" ? themCCMau(m) : themMau(m));
  e.ondragstart = (ev) => { S.keoThu = { loai: loaiKeo, m }; ev.dataTransfer.setData("text/plain", "bt"); ev.dataTransfer.effectAllowed = "copy"; };
  e.ondragend = () => { S.keoThu = null; $("#khung").classList.remove("tha"); };
  return e;
}
S.locHieu = "";
async function veHieu() {
  const ds = (await napMauDs()).filter((m) => !["chu", "chuyen_canh"].includes(m.nhom));
  const nhomDs = [...new Set(ds.map((m) => m.nhom))];
  $("#locHieu").innerHTML = [["", "Tất cả"], ...nhomDs.map((n) => [n, TEN_NHOM[n] || n])].map(([v, t]) => `<button data-v="${v}" class="${S.locHieu === v ? "dang" : ""}">${t}</button>`).join("");
  $$("#locHieu button").forEach((b) => (b.onclick = () => { S.locHieu = b.dataset.v; veHieu(); }));
  const q = $("#timHieu").value.trim().toLowerCase();
  $("#dsHieu").replaceChildren(...ds.filter((m) => (!S.locHieu || m.nhom === S.locHieu) && (!q || `${m.ten} ${m.mo_ta}`.toLowerCase().includes(q))).map((m) => oMau(m, "mau")));
}
const KHO_LOAI = [["nhac", "Nhạc"], ["sfx", "Tiếng động"], ["kieu_chu", "Kiểu chữ"], ["mau", "Mẫu đồ hoạ"], ["font", "Font"], ["lut", "LUT màu"],
  ["anh", "Ảnh"], ["nen", "Nền"], ["icon", "Icon"], ["video", "Video"]];
S.khoTab = "nhac"; S.khoTrang = 0;
async function veKho(moi = false) {                          // MỌI loại tài nguyên của kho, cuộn xuống tự tải thêm
  if (!S.khoDem) { const j = await api("/api/v4/kho-dem"); S.khoDem = j.dem || {}; }
  const dem = { ...S.khoDem, mau: (await napMauDs()).length, kieu_chu: (S.kcDs || []).length || 104 };
  $("#khoTab").innerHTML = KHO_LOAI.map(([k, t]) => `<button data-k="${k}" class="${S.khoTab === k ? "dang" : ""}">${t}<em>${dem[k] ?? ""}</em></button>`).join("");
  $$("#khoTab button").forEach((b) => (b.onclick = () => { S.khoTab = b.dataset.k; veKho(true); }));
  const bo = Object.entries(S.khoDem).filter(([k]) => !KHO_LOAI.some(([x]) => x === k));
  $("#khoKhac").textContent = bo.length ? `Không dùng trực tiếp trong video: ${bo.map(([k, n]) => `${({ khac: "tệp khác (PDF, DNG…)", preset_capcut: "dự án CapCut" })[k] || k} ${n}`).join(" · ")}` : "";
  if (moi) { S.khoTrang = 0; $("#khoNoi").replaceChildren(); }
  await taiTrangKho();
}
async function taiTrangKho() {
  if (S.khoDangTai) return; S.khoDangTai = true;
  try {
    const k = S.khoTab, q = $("#khoTimTat").value.trim(), n = $("#khoNoi"), trang = S.khoTrang;
    let ds = [];
    if (k === "mau") ds = trang ? [] : (await napMauDs()).filter((m) => !q || `${m.ten} ${m.mo_ta}`.toLowerCase().includes(q.toLowerCase()));
    else if (k === "kieu_chu") { if (!S.kcDs) S.kcDs = (await api("/api/v4/kieu-chu-ds")).ds || []; ds = trang ? [] : S.kcDs.filter((x) => !q || `${x.ten} ${x.goc}`.toLowerCase().includes(q.toLowerCase())); }
    else { const j = await api(`/api/v4/kho?loai=${k}&q=${encodeURIComponent(q)}&trang=${trang}`); ds = j.ds || []; S.khoGop = +j.gop_trung || 0; if (j.tong != null) S.khoTong = j.tong; }
    n.className = "kho-noi " + (["nhac", "sfx", "lut", "font"].includes(k) ? "dong" : "luoi");
    for (const x of ds) n.appendChild(oKho(k, x));
    if (!ds.length && !trang) n.innerHTML = `<p class="bt-goi-y">Không có mục nào khớp.</p>`;
    S.khoTrang++; S.khoHet = ds.length + (S.khoGop || 0) < 60 || k === "mau" || k === "kieu_chu";   // 1.4.2: trang đã gộp bản trùng vẫn đủ 60 mục gốc
    if (!S.khoHet && n.scrollHeight <= n.closest(".thu-than").clientHeight + 200) setTimeout(taiTrangKho, 50);   // chưa đầy khung → tải tiếp
  } finally { S.khoDangTai = false; }
}
function oKho(k, x) {
  if (k === "mau") return oMau(x, x.nhom === "chuyen_canh" ? "cc_mau" : "mau");
  if (k === "anh" || k === "nen" || k === "icon" || k === "video")
    return oTep({ loai: k === "video" ? "video" : "anh", duong: x.duong, ten: x.ten || x.id, anh: k === "video" ? `/api/thumb?p=${encodeURIComponent(x.duong)}` : `/media?p=${encodeURIComponent(x.duong)}` });
  if (k === "kieu_chu") {
    const e = document.createElement("div"); e.className = "o-kc"; e.draggable = true; e.title = `${x.ten} — ${x.goc}\nBấm: thêm ở đầu phát · kéo lên hình / dòng thời gian`;
    e.innerHTML = `<div class="kc-xem">${(x.lop.noi_dung.dong || []).slice(0, 3).map((l) => { const kd = l.kieu_dang || {}, v = (kd.vien || [])[0];
      return `<span style="color:${esc(kd.mau || "#fff")};font-size:${Math.max(10, Math.min(22, (kd.co || 80) / 6))}px;${v ? `-webkit-text-stroke:${Math.min(2, v.w / 3)}px ${esc(v.mau)};` : ""}${(kd.bong || [])[0] ? `text-shadow:0 0 6px ${esc(kd.bong[0].mau)};` : ""}">${esc(l.text)}</span>`; }).join("")}</div><small>${esc(x.ten)}</small><b class="cong">+</b>`;
    e.onclick = () => themKieuChu(x);
    e.ondragstart = (ev) => { S.keoThu = { loai: "kieu_chu", x }; ev.dataTransfer.setData("text/plain", "bt"); };
    e.ondragend = () => (S.keoThu = null);
    return e;
  }
  const e = document.createElement("div"); e.className = "muc-kho"; e.draggable = k !== "lut";
  if (k === "font") {
    e.innerHTML = `<i class="f-xem" style="font-size:18px">Aa</i><div><b class="f-ten">${esc(x.ten)}</b><small>${esc((x.the || []).slice(0, 3).join(" · "))}</small></div><button class="them" title="Áp cho lớp chữ đang chọn">+</button>`;
    napFont(x.id, x.duong)?.then((ten) => { if (ten) { e.querySelector(".f-xem").style.fontFamily = `"${ten}"`; e.querySelector(".f-ten").style.fontFamily = `"${ten}"`; } });
    e.querySelector(".them").onclick = () => apFontChon(x.id);
    return e;
  }
  if (k === "lut") {
    e.innerHTML = `<i class="f-xem">${ICO("mau")}</i><div><b>${esc(x.ten)}</b><small>${esc(x.nhom || "")}</small></div><button class="them" title="Áp LUT này cho cả video">+</button>`;
    e.querySelector(".them").onclick = () => datTruong(null, "@da.mau_video.lut", x.id).then(() => bao(`Đã áp LUT «${x.ten}» cho cả video (vài giây sau bản xem đổi màu)`, false, 4));
    return e;
  }
  e.innerHTML = `<button class="nghe" title="Nghe thử">${ICO("phat")}</button><div><b>${esc(x.ten || x.id)}</b><small>${esc(x.nhom || "")}</small></div><button class="them" title="${k === "sfx" ? "Thêm ở đầu phát" : "Đặt làm nhạc nền"}">+</button>`;
  e.querySelector(".nghe").onclick = (ev) => ngheThu(x.duong, ev.currentTarget);
  e.querySelector(".them").onclick = () => themAm(k, x);
  e.ondragstart = (ev) => { S.keoThu = { loai: k, x }; ev.dataTransfer.setData("text/plain", "bt"); };
  e.ondragend = () => (S.keoThu = null);
  return e;
}
function apFontChon(fid) {                                   // áp font cho lớp chữ đang chọn (một hay nhiều)
  const ids = S.nhieu.size ? [...S.nhieu] : S.chon ? [S.chon] : [];
  if (!ids.length) return bao("Chọn lớp chữ trước (bấm một chữ, hoặc bấm tên rãnh Chữ để chọn cả rãnh) rồi bấm font", false, 4);
  apDungNhieu((d) => { if (d.kieu === "khoi") (d.noi_dung.dong || []).forEach((l) => { l.kieu_dang = l.kieu_dang || {}; l.kieu_dang.font = fid; }); else if (d.kieu === "the") datDuong(d, "kieu_dang.chu.font", fid); else if (d.kieu === "chu") datDuong(d, "kieu_dang.font", fid); }, "đổi font", ids);
}
async function themKieuChu(x, t = S.t, viTri = null) {
  const moi = sao(S.da), r = ranhCho(moi, "chu", "Chữ"), id = idMoi("k");
  r.doan.push({ id, ...sao(x.lop), t: r3(t), dai: 2.5, vi_tri: viTri ? { anchor: "mc", x: viTri.x, y: viTri.y, so_voi: "khung" } : { anchor: "mc", x: 0.5, y: 0.35, so_voi: "khung" }, ne_mat: false });
  S.chon = id; tua(t + 0.6);
  await gui(moi, `thêm kiểu chữ «${x.ten}»`); chon(id); moTabTT("chu");
}
async function veChuHieu() { $("#mauChuHieu").replaceChildren(...(await napMauDs()).filter((m) => m.nhom === "chu").map((m) => oMau(m, "mau"))); }
async function veCC() {
  const dich = $("#ccDich"); dich.hidden = S.ccT == null; if (S.ccT != null) dich.textContent = `Đặt vào mối nối ở ${gio(S.ccT)} — bấm một kiểu bên dưới`;
  $("#ccNhanh").innerHTML = [["flash", "Nháy sáng", "nhay"], ["zoom", "Phóng vào", "phong"]].map(([k, t, c]) => `<div class="o-cc ${c}" draggable="true" data-kieu="${k}"><i></i><span>${t}</span></div>`).join("");
  $$("#ccNhanh .o-cc").forEach((e) => {
    e.onclick = () => themCC(e.dataset.kieu);
    e.ondragstart = (ev) => { S.keoThu = { loai: "cc", kieu: e.dataset.kieu }; ev.dataTransfer.setData("text/plain", "bt"); };
    e.ondragend = () => (S.keoThu = null);
  });
  $("#ccMau").replaceChildren(...(await napMauDs()).filter((m) => m.nhom === "chuyen_canh").map((m) => oMau(m, "cc_mau")));
}
S.khoMedia = "anh";
function oTep(x) {                                        // ô ảnh / video / âm (của bạn hoặc kho)
  const e = document.createElement("div"); e.className = "o-anh tep" + (x.loai === "am" ? " am" : ""); e.draggable = true;
  e.title = `${x.ten}\nBấm: thêm ở đầu phát · kéo lên dòng thời gian (cả khung) hoặc lên hình (ảnh nhỏ)`;
  const anh = x.anh ? `<img loading="lazy" src="${x.anh}" alt="">` : `<i class="bieu-tep">${ICO(x.loai === "am" ? "am" : "anh")}</i>`;
  e.innerHTML = `${anh}${x.loai === "video" ? `<em>${ICO("phat")}</em>` : ""}<span>${esc(x.ten)}</span><b class="cong">+</b>`;
  e.onclick = () => themTep(x);
  e.ondragstart = (ev) => { S.keoThu = { loai: "tep", x }; ev.dataTransfer.setData("text/plain", "bt"); };
  e.ondragend = () => { S.keoThu = null; $("#khung").classList.remove("tha"); };
  return e;
}
async function dsTuLieu() {
  const j = await api(`/api/v4/tu-lieu?duong=${encodeURIComponent(S.duong)}`);
  return (j.ds || []).map((x) => ({ ...x, anh: x.loai === "anh" ? `/api/v4/tep?duong=${encodeURIComponent(S.duong)}&ten=${encodeURIComponent(x.tep)}` : x.loai === "video" ? `/api/v4/anh-video?duong=${encodeURIComponent(S.duong)}&ten=${encodeURIComponent(x.ten)}` : null }));
}
async function veMedia() {
  const tl = (await dsTuLieu()).filter((x) => x.loai !== "am");
  $("#dsTuLieu").replaceChildren(...(tl.length ? tl.map(oTep) : [Object.assign(document.createElement("p"), { className: "bt-goi-y", textContent: "Chưa có — bấm «Thêm ảnh / video từ máy» hoặc kéo tệp vào." })]));
  const j = await api(`/api/kho?loai=${S.khoMedia}&n=120`);
  const ds = (j.ds || []).map((x) => ({ loai: S.khoMedia === "video" ? "video" : "anh", duong: x.duong, ten: x.ten || x.id,
    anh: S.khoMedia === "video" ? `/api/thumb?p=${encodeURIComponent(x.duong)}` : `/media?p=${encodeURIComponent(x.duong)}` }));
  $("#dsKhoMedia").replaceChildren(...(ds.length ? ds.map(oTep) : [Object.assign(document.createElement("p"), { className: "bt-goi-y", textContent: "Kho chưa có mục loại này." })]));
}
async function nhapTep(ds) {                               // đường tệp thật → vào dự án (tu-lieu/) → làm mới thư viện
  if (!ds.length) return [];
  const j = await api("/api/v4/nhap-tep", { duong: S.duong, tep: ds });
  if (!j.ok) { bao(j.loi || "Không thêm được tệp", true); return []; }
  bao(`Đã thêm ${ds.length} tệp vào video`, false, 2.5);
  if (S.thu === "media") veMedia(); if (S.thu === "am" && S.khoLoai === "cua_ban") timKho();
  const ten = new Set(ds.map((x) => String(x).split(/[\\/]/).pop()));
  return (j.ds || []).filter((x) => ten.has(x.ten));
}
async function chonTepMay() {
  const n = $("#nutNhapTep"); n.disabled = true;
  try {
    const j = await api("/api/chon-tep", { loai: "tu-lieu" });
    if (typeof j.loi === "string") return bao(j.loi, true, 6);
    await nhapTep(j.tep || []);
  } finally { n.disabled = false; }
}
function taiLenMot(f) {                                    // kéo tệp từ máy vào → tải lên Studio (đường thật nếu trình duyệt cho biết)
  return new Promise((ok, hong) => {
    const x = new XMLHttpRequest(), nguon = typeof f.path === "string" && f.path.length > 3 ? f.path : "";
    x.open("POST", "/api/tai-len?ten=" + encodeURIComponent(f.name) + (nguon ? "&nguon=" + encodeURIComponent(nguon) : ""));
    x.setRequestHeader("Content-Type", "application/octet-stream");
    x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (_) { } if (x.status >= 300 || !j.duong_dan) hong(new Error(j.loi || `${f.name}: tải lên lỗi`)); else ok(j.duong_dan); };
    x.onerror = () => hong(new Error(`${f.name}: mất kết nối Studio`));
    x.send(nguon ? null : f);
  });
}

/* ───────── THƯ VIỆN ───────── */
const hep = () => matchMedia("(max-width: 1100px)").matches;
function moThu(t, tuRay = false) {
  const tv = $(".thu-vien");
  if (tuRay && hep()) { const mo = !(tv.classList.contains("mo") && S.thu === t); tv.classList.toggle("mo", mo); if (!mo) return; }
  S.thu = t; $$("#ray button").forEach((b) => b.classList.toggle("dang", b.dataset.thu === t));
  for (const k of ["chu", "hieu", "cc", "media", "am", "kho", "loi", "ai", "do"]) $("#thu-" + k).hidden = k !== t;
  if (t === "kho") veKho(true);
  if (t === "am" && !S.khoDaTai) timKho(); if (t === "loi") { veLoi(); toTuDang(true); } if (t === "ai") veAI();
  if (t === "chu") veChuHieu(); if (t === "hieu") veHieu(); if (t === "cc") veCC(); if (t === "media") veMedia();
  luuUI();
}
function veMauChu() {
  $("#mauChu").innerHTML = MAU_CHU.map((m, i) => `<div class="mau-chu" draggable="true" data-i="${i}" title="Bấm để thêm · kéo thả lên hình hoặc dòng thời gian"><span style="${m.css}">${esc(m.chu)}</span><small>${m.ten}</small><b class="cong">+</b></div>`).join("");
  $$("#mauChu .mau-chu").forEach((e) => {
    e.onclick = () => themChu(MAU_CHU[+e.dataset.i]);
    e.ondragstart = (ev) => { S.keoThu = { loai: "chu", i: +e.dataset.i }; ev.dataTransfer.setData("text/plain", "bt"); ev.dataTransfer.effectAllowed = "copy"; };
    e.ondragend = () => { S.keoThu = null; $("#khung").classList.remove("tha"); };
  });
}
S.khoLoai = "sfx";
async function timKho() {
  S.khoDaTai = true;
  const loai = S.khoLoai, q = $("#khoTim").value.trim();
  if (loai === "cua_ban") {
    const ds = (await dsTuLieu()).filter((x) => x.loai === "am" && (!q || x.ten.toLowerCase().includes(q.toLowerCase())));
    $("#khoDs").replaceChildren(...(ds.length ? ds.map((x) => {
      const e = document.createElement("div"); e.className = "muc-kho"; e.draggable = true;
      e.innerHTML = `<button class="nghe" title="Nghe thử">${ICO("phat")}</button><div><b>${esc(x.ten)}</b><small>của bạn</small></div><button class="them" title="Thêm ở đầu phát">+</button>`;
      e.querySelector(".nghe").onclick = (ev) => ngheThu(x.duong, ev.currentTarget);
      e.querySelector(".them").onclick = () => themTep(x);
      e.ondragstart = (ev) => { S.keoThu = { loai: "tep", x }; ev.dataTransfer.setData("text/plain", "bt"); };
      e.ondragend = () => (S.keoThu = null);
      return e;
    }) : [Object.assign(document.createElement("p"), { className: "bt-goi-y", textContent: "Chưa có âm thanh của bạn — thêm ở ngăn Ảnh, video (chọn tệp .mp3/.wav) hoặc kéo tệp vào." })]));
    return;
  }
  const j = await api(`/api/kho?loai=${loai}&q=${encodeURIComponent(q)}&n=60`);
  const ds = j.ds || [];
  $("#khoDs").replaceChildren(...(ds.length ? ds.map((x) => {
    const e = document.createElement("div"); e.className = "muc-kho"; e.draggable = true;
    e.innerHTML = `<button class="nghe" title="Nghe thử">${ICO("phat")}</button><div><b>${esc(x.ten || x.id)}</b><small>${esc(x.nhom || "")}</small></div><button class="them" title="${loai === "sfx" ? "Thêm ở đầu phát" : "Đặt làm nhạc nền"}">+</button>`;
    e.querySelector(".nghe").onclick = (ev) => ngheThu(x.duong, ev.currentTarget);
    e.querySelector(".them").onclick = () => themAm(loai, x);
    e.ondragstart = (ev) => { S.keoThu = { loai, x }; ev.dataTransfer.setData("text/plain", "bt"); };
    e.ondragend = () => (S.keoThu = null);
    return e;
  }) : [Object.assign(document.createElement("p"), { className: "bt-goi-y", textContent: "Không có mục nào khớp — thử từ khác." })]));
}
function ngheThu(duongTep, nut) {
  const a = S.am || (S.am = new Audio());
  $$(".nghe.dang").forEach((x) => { x.classList.remove("dang"); x.innerHTML = ICO("phat"); });
  if (S.amDang === duongTep && !a.paused) { a.pause(); S.amDang = null; return; }
  if (!duongTep) return;
  a.src = `/media?p=${encodeURIComponent(duongTep)}`; a.currentTime = 0; a.play().catch(() => bao("Không phát được tệp này", true, 3));
  S.amDang = duongTep; if (nut) { nut.classList.add("dang"); nut.innerHTML = ICO("dung"); }
  a.onended = () => { nut?.classList.remove("dang"); if (nut) nut.innerHTML = ICO("phat"); S.amDang = null; };
}
function veLoi() {
  const B = $("#bangLoi"); B.innerHTML = "";
  S.tu.forEach((w, i) => {
    const s = document.createElement("span"); s.textContent = (w.w || "").trim() + " "; s.dataset.i = i;
    if (w.t === null || w.t === undefined) s.className = "da-cat";
    B.appendChild(s);
  });
  let a = null, keo = false;
  B.onpointerdown = (e) => { const i = +e.target.dataset?.i; if (Number.isFinite(i) && S.tu[i].t != null) { a = i; keo = false; } };
  B.onpointermove = (e) => { const i = +e.target.dataset?.i; if (a !== null && Number.isFinite(i) && i !== a) { keo = true; danhDauTu(a, i); } };
  B.onpointerup = (e) => { if (a !== null && !keo) { boChonTu(); tua(S.tu[a].t + 0.01); } a = null; };
}
let tuDangCu = -1;
function toTuDang(cuon = false) {
  const i = S.tu.findIndex((w) => w.t != null && S.t >= w.t && S.t < w.t + (w.dai || 0.2));
  if (i === tuDangCu && !cuon) return; tuDangCu = i;
  $$(".tu-tg.dang, #bangLoi span.dang").forEach((s) => s.classList.remove("dang"));
  if (i < 0) return;
  $(`.tu-tg[data-i="${i}"]`)?.classList.add("dang");
  const s = $(`#bangLoi span[data-i="${i}"]`); if (s) { s.classList.add("dang"); if (cuon && !$("#thu-loi").hidden) s.scrollIntoView({ block: "center" }); }
}
// 1.4.2 (L01-20 / V10): tên số đo + lớp + mô tả bằng tiếng người
const TEN_DO = { de_mat: "Chữ đè lên mặt", chong_lop: "Chữ chồng lên nhau", doc_khong_kip: "Phụ đề đổi quá nhanh, khó đọc kịp", ngoai_vung_an_toan: "Chữ ra sát mép (dễ bị nút ứng dụng che)",
  chu_tran_khung: "Chữ tràn ra ngoài khung", cat_giua_loi: "Mối cắt rơi giữa lời nói", mep_con_tieng: "Mối cắt còn dính tiếng", mep_co_tieng: "Mối cắt còn dính tiếng", mat_chu: "Có thể mất chữ ở mối cắt",
  lot_chu: "Có thể lọt nửa chữ ở mối cắt", chu_bi_cut: "Chữ bị mối cắt cắt ngang", so_do_camera: "Số đo nhịp camera", am_qua_to: "Âm thanh quá to", am_qua_nho: "Âm thanh hơi nhỏ",
  font_mat: "Không thấy tệp font đã chọn", font_thieu_dau: "Font thiếu dấu tiếng Việt", dong_bang: "Hình đứng yên", khung_den: "Đoạn hình đen", che_sau_nguoi: "Chữ sau người bị người che" };
const tenLop = (l) => { const s = String(l || ""); const m = s.match(/^pd0*(\d+)$/); return m ? `phụ đề (cụm ${+m[1] + 1})` : s === "phu_de" ? "phụ đề" : s === "am" ? "âm thanh" : s === "camera" ? "camera" : s ? `lớp «${s}»` : ""; };
const doiMoTa = (s) => String(s || "")
  .replace(/`?ne_mat\s*:\s*false`?/g, "tắt «tránh mặt» của lớp")
  .replace(/`?toi_da_chu(_hien)?`?/g, "số chữ tối đa mỗi cụm")
  .replace(/\bvi_tri\b/g, "vị trí").replace(/\bthu\s+w,\s*h\b/g, "thu nhỏ khung chữ").replace(/\bw,\s*h\b/g, "rộng/cao")
  .replace(/\bkieu_dang\b/g, "kiểu chữ").replace(/\banchor\b/g, "điểm neo").replace(/`/g, "");
function veDo(j) {
  const ds = [...(j.do_luong || []), ...(j.canh_bao || [])];
  $("#tab-do").innerHTML = `<p class="bt-goi-y">Máy chỉ ĐO, không tự sửa. Bạn hoặc AI quyết giữ hay sửa.</p>` +
    (ds.length ? ds.map((x) => `<div class="bt-do"><b>${esc(TEN_DO[x.id] || "Số đo khác")}</b> ${esc(tenLop(x.lop))}${x.t != null ? " · lúc " + (+x.t).toFixed(1) + " giây" : ""}<br>${esc(doiMoTa(x.mo_ta))}</div>`).join("") : `<p class="bt-goi-y">Không có số đo cần xem.</p>`);
}

/* ───────── phát · bản đã dựng · xuất ───────── */
function batPhat() {
  const v = $("#nen");
  if (v.paused) {
    if (S.t >= (S.dur || 0) - 0.05) tua(0);
    S.phat = true; $("#lopHop").innerHTML = ""; $("#nutPhat").innerHTML = ICO("dung");
    v.play().catch((e) => { S.phat = false; $("#nutPhat").innerHTML = ICO("phat"); bao("Chưa phát được: " + e.message, true); });
    const buoc = () => {
      if (!S.phat) return;
      S.t = v.currentTime; veNen(); veLop(); veDauPhat(); giuDauPhatTrongKhung();
      if (!v.paused && !v.ended) requestAnimationFrame(buoc); else dungPhat();
    };
    requestAnimationFrame(buoc);
  } else { v.pause(); dungPhat(); }
}
function dungPhat() { S.phat = false; $("#nutPhat").innerHTML = ICO("phat"); const v = $("#nen"); if (!v.paused) v.pause(); S.t = v.currentTime || S.t; veDauPhat(); veLop(); luuUI(); }
async function xemBan() {
  const v = $("#nen");
  if (!S.xemBan) {
    $("#chuXemBan").textContent = "Đang chuẩn bị…";
    const j = await api(`/api/v4/ban-xem?duong=${encodeURIComponent(S.duong)}`);
    if (typeof j.loi === "string") { $("#chuXemBan").textContent = "Xem bản đã dựng"; return bao(j.loi, true); }
    dungPhat(); S.xemBan = true; v.dataset.src = ""; v.src = `/api/v4/tep?duong=${encodeURIComponent(S.duong)}&ten=${encodeURIComponent(j.ten)}`;
    v.onloadedmetadata = () => { v.currentTime = Math.min(S.t, (v.duration || 1) - 0.05); veNen(); veLop(); };
    $("#chuXemBan").textContent = "Về bản đang sửa"; $("#khung").classList.add("xem-ban"); $("#chuKhung").textContent = "đang xem bản đã dựng (chỉ xem)";
  } else {
    dungPhat(); S.xemBan = false; $("#chuXemBan").textContent = "Xem bản đã dựng"; $("#khung").classList.remove("xem-ban"); $("#chuKhung").textContent = "";
    await napNen(true);
  }
}
async function dungGiao() {
  await choLuuXong();
  const j = await api("/api/v4/dung", { duong: S.duong, giao: true, bia: null, viec: S.viec || "" });   // máy giữ bìa chính của lần giao trước
  if (!j.ok) return bao(j.loi, true);
  theoDoiDung();
}
function theoDoiDung() {
  $("#nutDung").disabled = true; $("#trangThai").textContent = "máy đang xuất…";
  clearInterval(S.dungHen);
  S.dungHen = setInterval(async () => {
    const x = await api(`/api/v4/dung?duong=${encodeURIComponent(S.duong)}`);
    if (x.dang) { $("#trangThai").textContent = `máy đang ${x.buoc === "giao" ? "giao" : "xuất"}… ${Math.round(Date.now() / 1000 - x.bat_dau)} s`; return; }
    clearInterval(S.dungHen); S.dungHen = null; $("#nutDung").disabled = false;
    if (x.ma === 0) { $("#trangThai").textContent = "đã xuất & giao bản mới"; bao("Đã xuất và giao bản mới ra thư mục giao", false, 6); }
    else { $("#trangThai").textContent = "xuất chưa xong — xem Số đo"; bao("Máy chưa xuất được: " + (x.log || "").split("\n").filter((l) => /DỪNG|LỖI|⛔/.test(l)).slice(0, 4).join(" · "), true, 15); }
    taiLai(false);
  }, 3000);
}

/* ───────── nhờ AI (cùng phiên chat của video này) ───────── */
function veAI() {
  const [r, d] = timDoan(S.chon);
  $("#chonAI").textContent = d ? `Đang chọn: ${TEN_RANH[r.loai] || r.loai} · «${nhanDoan(r, d).slice(0, 40)}» (${gio(d.t)}–${gio(d.t + d.dai)})` : (S.chon === "__phu_de" ? "Đang chọn: phụ đề" : "Không chọn lớp — AI sửa cả video");
  if (!S.viec) { $("#nutAI").disabled = true; $("#chonAI").textContent += " · (mở trình chỉnh sửa từ thẻ video trong chat để nhờ AI)"; }
}
async function guiAI() {
  const noi = $("#oAI").value.trim(); if (!noi || !S.viec) return;
  await choLuuXong();
  const [r, d] = timDoan(S.chon);
  const ngucanh = `[Trình chỉnh sửa] Dự án: ${S.duong}. Đầu phát: ${S.t.toFixed(2)} s. ` +
    (d ? `Người dùng đang CHỌN lớp \`${d.id}\` (rãnh ${r.loai}, ${d.t}–${r3(d.t + d.dai)} s) — chỉ sửa lớp này trừ khi lời bên dưới nói khác. ` : S.chon === "__phu_de" ? "Người dùng đang chọn PHỤ ĐỀ. " : "") +
    "Làm tiếp dự án này (tiep_du_an nếu chưa mở), giữ nguyên chỗ người dùng đã sửa tay, dựng lại rồi giao.\n\n" + noi;
  $("#nutAI").disabled = true;
  const j = await api(`/api/viec/${encodeURIComponent(S.viec)}/gui`, { noi_dung: ngucanh, ma_tin: "bt-" + Date.now() });
  if (j.loi) { bao(j.loi, true); $("#nutAI").disabled = false; return; }
  $("#oAI").value = ""; theoDoiAI();
}
function theoDoiAI() {
  clearInterval(S.aiHen);
  S.aiHen = setInterval(async () => {
    const v = await api(`/api/viec/${encodeURIComponent(S.viec)}`);
    const tin = (v.tin || []).slice(-8);
    $("#tinAI").replaceChildren(...tin.map((t) => { const e = document.createElement("div"); e.className = t.vai === "nguoi_dung" ? "nguoi" : t.vai === "claude" ? "" : "cong";
      e.textContent = String(t.noi_dung || "").replace(/^\[Trình chỉnh sửa\][\s\S]*?\n\n/, "").slice(0, 600); return e; }));
    if (v.dang_lam) $("#trangThai").textContent = "AI đang sửa…";
    else { clearInterval(S.aiHen); $("#nutAI").disabled = false; $("#trangThai").textContent = ""; await taiLai(false); phuMoi(); napNen(true); }
  }, 3000);
}

/* ───────── đóng (chờ lưu xong rồi mới đóng) · thanh chia · phím ───────── */
async function dongTrinh() {
  if (S.cho > 0) { chipLuu("luu", "Đang lưu nốt…"); await choLuuXong(); }
  dungPhat(); luuUI();
  if (NHUNG) parent.postMessage({ loai: "dong-bien-tap" }, location.origin); else location.href = "/";
}
function ganChia() {
  const c = $("#chia");
  c.onpointerdown = (ev) => {
    ev.preventDefault(); c.classList.add("keo");
    const y0 = ev.clientY, h0 = S.cao || 300;
    const di = (m) => { S.cao = kep(h0 - (m.clientY - y0), 170, innerHeight - 330); document.body.style.setProperty("--cao-tg", S.cao + "px"); veLop(); };
    const tha = () => { c.classList.remove("keo"); removeEventListener("pointermove", di); removeEventListener("pointerup", tha); veDaiAnh(); luuUI(); };
    addEventListener("pointermove", di); addEventListener("pointerup", tha);
  };
}
function ganTha_Khung() {
  const k = $("#khung");
  k.addEventListener("dragover", (e) => { if (S.keoThu && ["chu", "mau", "tep", "kieu_chu"].includes(S.keoThu.loai)) { e.preventDefault(); k.classList.add("tha"); } });
  k.addEventListener("dragleave", () => k.classList.remove("tha"));
  k.addEventListener("drop", (e) => {
    e.preventDefault(); k.classList.remove("tha"); if (!S.keoThu) return;
    const b = k.getBoundingClientRect();
    const vt = { anchor: "mc", x: r3(kep((e.clientX - b.left) / b.width, .05, .95)), y: r3(kep((e.clientY - b.top) / b.height, .05, .95)), so_voi: "khung" };
    if (S.keoThu.loai === "chu") themChu(MAU_CHU[S.keoThu.i], S.t, vt);
    else if (S.keoThu.loai === "mau" || S.keoThu.loai === "kieu_chu" || (S.keoThu.loai === "tep" && S.keoThu.x.loai !== "am")) thaThuVien(S.keoThu, S.t, vt);
    else thaThuVien(S.keoThu, S.t);
    S.keoThu = null;
  });
}
addEventListener("keydown", (e) => {
  const tag = document.activeElement?.tagName || "";
  const ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
  const dangGo = tag === "TEXTAREA" || (tag === "INPUT" && !/^(range|color|checkbox|radio|button)$/i.test(document.activeElement.type || "")) || document.activeElement?.isContentEditable;
  if (!dangGo && ctrl && k === "z") { e.preventDefault(); return hoanTac(e.shiftKey); }
  if (!dangGo && ctrl && k === "y") { e.preventDefault(); return hoanTac(true); }
  if (/INPUT|TEXTAREA|SELECT/.test(tag)) { if (e.key === "Escape") document.activeElement.blur(); return; }
  if (e.key === " ") { e.preventDefault(); batPhat(); }
  else if (ctrl && k === "b") { e.preventDefault(); tachChon(); }
  else if (ctrl && k === "d") { e.preventDefault(); nhanBan(); }
  else if (ctrl && k === "a") { e.preventDefault(); chonNhieu(moiDoan().filter(([r]) => r.loai !== "video").map(([, d]) => d.id)); }
  else if (k === "s" && !ctrl) tachChon();
  else if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); xoaChon(); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); tua(S.t - (e.shiftKey ? 1 : 1 / 30)); giuDauPhatTrongKhung(); }
  else if (e.key === "ArrowRight") { e.preventDefault(); tua(S.t + (e.shiftKey ? 1 : 1 / 30)); giuDauPhatTrongKhung(); }
  else if (e.key === "Home") tua(0); else if (e.key === "End") tua(S.dur);
  else if (e.key === "+" || e.key === "=") datPhong(S.px * 1.25);
  else if (e.key === "-") datPhong(S.px / 1.25);
  else if (e.key === "Escape") { if (S.chonTu) boChonTu(); else if (S.chon || S.nhieu.size) chon(null); else dongTrinh(); }
});

/* ───────── nạp ───────── */
async function taiLai(dauTien = true) {
  const j = await api(`/api/v4/du-an?duong=${encodeURIComponent(S.duong)}${dauTien ? "&che=1" : ""}`);
  if (typeof j.loi === "string") { chipLuu("loi", "Không mở được"); bao(j.loi, true, 0); return false; }
  if (S.cho > 0) return true;                             // đang có thay đổi chờ lưu → giữ bản trên màn hình, lần lưu sau sẽ đồng bộ
  S.da = j.du_an; S.tu = j.tu || []; S.dur = j.dur || 0; S.khung = j.khung || S.khung; S.coThe = j.co_the || S.coThe;
  S.amDuong = { ...(j.am_duong || {}), ...(S.amDuong || {}) };
  for (const [id] of j.nguoi_da_sua || []) S.nguoiSua.add(id);
  if (S.khung) { $("#khung").style.aspectRatio = `${S.khung[0]} / ${S.khung[1]}`; $("#tiLe").textContent = S.khung[0] < S.khung[1] ? "9:16" : S.khung[0] === S.khung[1] ? "1:1" : "16:9"; }
  $("#tenDuAn").textContent = S.da.ten || "Dự án"; document.title = `${S.da.ten || "Dự án"} — Trình chỉnh sửa`;
  $("#nutXemBan").disabled = !j.thanh_pham;
  if (S.chon && S.chon !== "__phu_de" && !timDoan(S.chon)[1]) S.chon = null;
  if (j.dung && j.dung.dang && !S.dungHen) theoDoiDung();
  nutHoan();
  if (dauTien) { daLuu(j.luu_luc); veDo(j); }
  else if ((j.do_luong || []).length) veDo(j);
  veDongThoiGian();
  const dangGo = $("#tab-thuoc").contains(document.activeElement);
  if (!dangGo) veThuocTinh();
  if (!$("#thu-loi").hidden) veLoi();
  return true;
}
async function batDau() {
  if (!S.duong) { chipLuu("loi", "Thiếu dự án"); return bao("Thiếu đường dự án (mở từ nút «Trình chỉnh sửa» trong Studio)", true, 0); }
  document.documentElement.style.setProperty("--nhan", mauNhan());
  { const k = hex6(mauKenh(), "#f0b84a"), r = parseInt(k.slice(1, 3), 16), g = parseInt(k.slice(3, 5), 16), b = parseInt(k.slice(5, 7), 16);
    document.documentElement.style.setProperty("--kenh-xem", k);
    document.documentElement.style.setProperty("--kenh-xem-chu", (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 > 0.55 ? "#111111" : "#ffffff"); }
  napUI();
  if (S.ui.cao) { S.cao = S.ui.cao; document.body.style.setProperty("--cao-tg", S.cao + "px"); }
  if (S.ui.tabTT) S.tabTT = S.ui.tabTT;
  $("#nutNamCham").classList.toggle("bat", S.namCham);
  veMauChu(); ganChia(); ganTha_Khung();
  if (!(await taiLai(true))) return;
  if (S.ui.px) datPhong(S.ui.px, 0); else vuaKhung();
  if (S.ui.t) S.t = kep(S.ui.t, 0, Math.max(0, S.dur - 0.05));
  if (S.ui.chon && (S.ui.chon === "__phu_de" || timDoan(S.ui.chon)[1])) S.chon = S.ui.chon;
  if (S.ui.cuon) $("#tg").scrollLeft = S.ui.cuon;
  moThu(S.ui.thu || "chu");
  veDongThoiGian(); veThuocTinh(); veDauPhat();
  await napNen(true); napTruoc();
  if (NHUNG) parent.postMessage({ loai: "bien-tap-san-sang" }, location.origin);
}

/* ───────── gắn nút ───────── */
$("#nutDong").onclick = dongTrinh;
$("#luuChip").onclick = () => { if ($("#luuChip").dataset.tt === "loi") taiLai(false).then(() => { phuMoi(); daLuu(); }); };
$("#nutHoanTac").onclick = () => hoanTac(false); $("#nutLamLai").onclick = () => hoanTac(true);
$("#nutTach").onclick = tachChon; $("#nutXoa").onclick = xoaChon; $("#nutNhanBan").onclick = () => nhanBan(); $("#nutThemChu").onclick = () => themChu();
$("#nutPhat").onclick = batPhat; $("#nutXemBan").onclick = xemBan; $("#nutDung").onclick = dungGiao; $("#nutCatLoi").onclick = catLoi;
$("#nutLui").onclick = () => tua(S.t - 1 / 30); $("#nutToi").onclick = () => tua(S.t + 1 / 30);
$("#nutVungAT").onclick = () => { const v = $("#vungAT"); v.hidden = !v.hidden; $("#nutVungAT").classList.toggle("bat", !v.hidden); };
$("#nutNamCham").onclick = () => { S.namCham = !S.namCham; $("#nutNamCham").classList.toggle("bat", S.namCham); luuUI(); };
$("#nutThuNho").onclick = () => datPhong(S.px / 1.25); $("#nutPhongTo").onclick = () => datPhong(S.px * 1.25); $("#nutVua").onclick = vuaKhung;
$("#phong").oninput = (e) => datPhong(6 * Math.pow(320 / 6, +e.target.value / 100));
$("#nutAI").onclick = guiAI;
$$("#ray button").forEach((b) => (b.onclick = () => moThu(b.dataset.thu, true)));
addEventListener("pointerdown", (e) => { const tv = $(".thu-vien"); if (tv.classList.contains("mo") && !tv.contains(e.target)) tv.classList.remove("mo"); });
$("#nutNhapTep").onclick = chonTepMay;
$("#khoTimTat").addEventListener("input", () => { clearTimeout(veKho._h); veKho._h = setTimeout(() => veKho(true), 250); });
$("#thu-kho").closest(".thu-than").addEventListener("scroll", (e) => { const el = e.currentTarget; if (S.thu === "kho" && !S.khoHet && el.scrollTop + el.clientHeight > el.scrollHeight - 300) taiTrangKho(); });
$("#timHieu").addEventListener("input", () => { clearTimeout(veHieu._h); veHieu._h = setTimeout(veHieu, 200); });
$$("#khoMedia button").forEach((b) => (b.onclick = () => { S.khoMedia = b.dataset.v; $$("#khoMedia button").forEach((x) => x.classList.toggle("dang", x === b)); veMedia(); }));
{                                                          // kéo ảnh / video / âm thanh TỪ MÁY thả vào trình chỉnh sửa
  let dem = 0; const coTep = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  addEventListener("dragenter", (e) => { if (coTep(e)) { dem++; $("#thaTep").hidden = false; } });
  addEventListener("dragleave", (e) => { if (coTep(e) && --dem <= 0) { dem = 0; $("#thaTep").hidden = true; } });
  addEventListener("dragover", (e) => { if (coTep(e)) e.preventDefault(); });
  addEventListener("drop", async (e) => {
    if (!coTep(e)) return;
    e.preventDefault(); dem = 0; $("#thaTep").hidden = true;
    const ds = [...e.dataTransfer.files]; if (!ds.length) return;
    const lan = e.target.closest?.(".hang:not(.hang-thuoc) .lan"), kh = e.target.closest?.("#khung");
    const t = lan ? Math.max(0, tTuX(e.clientX, lan)) : S.t;
    let vt = null;
    if (kh) { const b = $("#khung").getBoundingClientRect(); vt = { x: r3(kep((e.clientX - b.left) / b.width, .05, .95)), y: r3(kep((e.clientY - b.top) / b.height, .05, .95)) }; }
    chipLuu("luu", `Đang thêm ${ds.length} tệp…`);
    const duong = [];
    for (const f of ds) { try { duong.push(await taiLenMot(f)); } catch (x) { bao(x.message, true, 5); } }
    const moi = await nhapTep(duong); daLuu();
    if (moi[0] && (lan || kh)) themTep(moi[0], t, vt);
  });
}
$$("#khoLoai button").forEach((b) => (b.onclick = () => { S.khoLoai = b.dataset.v; $$("#khoLoai button").forEach((x) => x.classList.toggle("dang", x === b)); timKho(); }));
$("#khoTim").addEventListener("input", () => { clearTimeout(timKho._h); timKho._h = setTimeout(timKho, 300); });
$("#tg").addEventListener("scroll", () => { veDaiAnh(); veDauPhat(); luuUI(); }, { passive: true });
$("#tg").addEventListener("wheel", (e) => {
  if (!(e.ctrlKey || e.metaKey)) return;
  e.preventDefault();
  const lan = $(".hang.video .lan") || $(".lan"); const t = lan ? tTuX(e.clientX, lan) : S.t;
  datPhong(S.px * (e.deltaY < 0 ? 1.15 : 1 / 1.15), Math.max(0, t));
}, { passive: false });
$("#dauPhat i").addEventListener("pointerdown", (ev) => { ev.preventDefault(); ev.stopPropagation(); keoDauPhat(ev, $(".hang.video .lan") || $(".thuoc-do")); });
$("#nen").addEventListener("seeked", () => { if (!S.phat) veLop(); });
$("#khung").addEventListener("pointerdown", (e) => { if (e.target.id === "lopHop" && S.chon) chon(null); });
addEventListener("resize", () => { veLop(); veDaiAnh(); });
batDau();

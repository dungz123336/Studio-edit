/* Studio — DIỄN HOẠ 3D (chế độ trình diễn quá trình AI dựng video), theo bản demo GenOS đã duyệt 27/11/2026.
   Hai cách chạy:
   · VIỆC ĐANG DỰNG: trang cha (genos.js) gửi trạng thái thật qua postMessage mỗi ~0,8 s (phần Đọc/Tư duy/Dựng, % tiến độ, dòng thao tác,
     video, ảnh). Cảnh 3D lặp hoạt cảnh của ĐÚNG phần đang chạy; vòng % và nhật ký là số thật.
   · TRÌNH DIỄN: không có việc đang chạy → hoạt cảnh chạy trọn vòng Đọc → Tư duy → Dựng → Xong để quay giới thiệu.
   Có dự án đã dựng xong (video đã giao) thì dòng thời gian, chữ nhấn, tư liệu chèn, nhịp zoom, nhạc vẽ theo DỰ ÁN THẬT (/api/v4/du-an).
   Chỉ đọc, không ghi gì. Không gọi /api/v4/du-an khi việc đang chạy và chưa có video giao (tránh đụng dự án đang dựng). */
(() => {
"use strict";
const $ = (s) => document.querySelector(s);
const LOGO = "/genos-logo.png";
const vd = $("#vd"), vb = $("#vb");
const kep = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), muot = (a, b, x) => { const t = kep((x - a) / (b - a)); return t * t * (3 - 2 * t); }, tron = (a, b, f) => a + (b - a) * f;
const dat = (e, k, v) => e && e.style.setProperty(k, v);
const sach = (x) => String(x ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const mmss = (g) => String(Math.floor(g / 60)).padStart(2, "0") + ":" + String(Math.floor(g % 60)).padStart(2, "0");
const T = { doc: 5.4, cat: 10.8, mau: 17.8, am: 20.2, xuat: 22.6, xong: 27, het: 30.6 };

// sóng âm vẽ sẵn làm nền rãnh tiếng
{ const c = document.createElement("canvas"); c.width = 600; c.height = 60; const x = c.getContext("2d"); x.fillStyle = "#38E1FF";
  for (let i = 0; i < 200; i++) { const h = 4 + Math.abs(Math.sin(i * .83) * Math.sin(i * .21 + 1) * Math.cos(i * .057)) * 52; x.fillRect(i * 3, 30 - h / 2, 2, h); }
  document.documentElement.style.setProperty("--song", `url(${c.toDataURL()})`); }

/* ───── dữ liệu cảnh (mặc định = cảnh trình diễn chung; có dự án thật thì thay) ───── */
const MAC_DINH = {
  TL: [["Video chính", "—", "50% 20%", ""], ["Cảnh chèn 1", "—", "50% 45%", "saturate(1.1)"], ["Cảnh chèn 2", "—", "50% 80%", "hue-rotate(38deg) saturate(1.25)"],
       ["Cảnh chèn 3", "—", "30% 60%", "hue-rotate(-28deg)"], ["Ảnh minh hoạ", "ảnh", "70% 35%", "hue-rotate(80deg) saturate(.9)"], ["Logo kênh", "ảnh", "50% 95%", "sepia(.4)"]],
  LOI: [["Nghe từng câu nói", ""], ["ừm… à… (tiếng đệm)", "bo"], ["Giữ lần nói đúng sau cùng", ""], ["Câu đắt nhất → chữ nhấn", "nhan"], ["Câu nói lặp lại", "bo"], ["Ý chính → tư liệu chèn", "nhan"]],
  LOI_TEN: "Lời thoại", LOI_NGUON: "whisper",
  DOAN: [[14], [3, 1], [13], [2.5, 1], [15], [3, 1], [12], [2, 1], [16]],
  BR: [[9, 10, "Cảnh chèn 1", 1], [37, 9, "Cảnh chèn 2", 2], [66, 11, "Cảnh chèn 3", 3]],
  CH: [[21, 9, "CHỮ NHẤN"], [49, 8, "Ý CHÍNH"], [79, 9, "KÊU GỌI"]],
  CHU: ["CÂU MỞ ĐẦU|THẬT CUỐN", "Ý CHÍNH|CỦA VIDEO", "ĐIỀU|ĐẶC BIỆT", "NHỚ|THEO DÕI"],
  KF: [8, 17, 27, 36, 45, 55, 63, 72, 80, 87, 93, 97],
  NHAC: "♪ Nhạc nền", DAI: 199, TEN: "video", THAT: false,
};
// 1.4.2 (L01-6b, L09-7/10/11, V12): đã chọn MỘT VIỆC THẬT mà chưa có dữ liệu dự án → cảnh rỗng: không làn «Cảnh chèn 1/2/3»,
// không «Logo kênh / Ảnh minh hoạ», không chữ mẫu, không độ dài 03:19 — ô nào không có số thật thì «—». Cảnh mẫu chỉ dùng khi KHÔNG có việc.
const RONG = { TL: [["Video chính", "—", "50% 30%", ""]], LOI: [], LOI_TEN: "Lời thoại", LOI_NGUON: "—", DOAN: [[1]], BR: [], CH: [], CHU: [], KF: [],
  NHAC: "", DAI: 0, TEN: "video", THAT: false, RONG: true };
const canhGoc = () => (DL.viec ? RONG : MAC_DINH);
let C = MAC_DINH, boV = [], boA = [], CAT = [], KEO = [];
const NHAT_DEMO = [[.5, "nạp tệp · video chính + tư liệu"], [1.8, "proxy   960p · đọc từng khung"], [3.2, "whisper · nghe lời nói"], [5.6, "phân tích: tiếng đệm · câu lặp"],
  [6.3, "cắt + dồn đoạn"], [8.8, "chữ nhấn theo câu đắt"], [11.0, "tư liệu khớp với câu nói"], [11.6, "màu   cân da · độ tươi"],
  [13.3, "âm    nhạc nền tự hạ khi có lời"], [14.8, "camera nhịp zoom theo ý"], [22.7, "xuất  1080p · tự kiểm chất lượng"]];
const VIEC = ["", "Đang nghe lời nói và xem từng cảnh", "Đang phân tích và lên kịch bản dựng", "Đang dựng: cắt, chèn hình, chữ, màu, âm", "Hoàn tất"];
const PD = [["Nghe từng", "câu nói"], ["giữ lần nói", "đúng nhất"], ["cắt chỗ", "thừa"], ["chữ hiện", "đúng nhịp"]];
// khung hình thay thế khi chưa có ảnh / video thật: nền gradient + quầng sáng (không dùng hình người thật nào)
const ANH_NEN = (() => { const k = document.createElement("canvas"); k.width = 432; k.height = 768; const x = k.getContext("2d");
  const g = x.createLinearGradient(0, 0, 0, 768); g.addColorStop(0, "#0B1F4A"); g.addColorStop(.55, "#071229"); g.addColorStop(1, "#03060F"); x.fillStyle = g; x.fillRect(0, 0, 432, 768);
  for (const [cx, cy, r, m] of [[120, 220, 260, "rgba(56,225,255,.38)"], [330, 470, 240, "rgba(91,224,138,.30)"], [220, 650, 200, "rgba(47,107,255,.40)"], [60, 560, 150, "rgba(181,140,255,.28)"]]) {
    const q = x.createRadialGradient(cx, cy, 0, cx, cy, r); q.addColorStop(0, m); q.addColorStop(1, "transparent"); x.fillStyle = q; x.fillRect(0, 0, 432, 768); }
  x.strokeStyle = "rgba(255,255,255,.06)"; for (let i = 0; i <= 432; i += 36) { x.beginPath(); x.moveTo(i, 0); x.lineTo(i, 768); x.stroke(); } for (let i = 0; i <= 768; i += 36) { x.beginPath(); x.moveTo(0, i); x.lineTo(432, i); x.stroke(); }
  return k.toDataURL("image/jpeg", .86); })();
let ANH = ANH_NEN, anhMuon = null;

function datAnh(a) {                                          // 1.4.2 (L09-4): ảnh bìa đã xoá / dời → về nền dự phòng, khung không đen
  anhMuon = a || "";
  const gan = (x) => {
    ANH = x || ANH_NEN;
    document.documentElement.style.setProperty("--anh", `url("${ANH.replace(/"/g, "%22")}")`);
    document.querySelectorAll(".tl-anh img:not([data-rieng])").forEach((i) => { i.src = ANH; });
    $("#ma img").src = ANH; vb.poster = ANH;
  };
  if (!a) return gan(ANH_NEN);
  const im = new Image();
  im.onload = () => { if (anhMuon === a) gan(a); };
  im.onerror = () => { if (anhMuon === a) gan(ANH_NEN); };
  im.src = a;
}
/* ───── PHÁT LẠI QUÁ TRÌNH THẬT (1.4.3): việc đã dựng xong → /api/dien-hoa trả kịch bản thật của chính video đó ───── */
let KB = null, kbViec = "", SU = [], GOC = null, MAY = null, kbDang = false, kbLoi = false, kbLoiLuc = 0, vdLoi = false;
const so1 = (x) => String(Math.round((+x || 0) * 10) / 10).replace(".", ",");
const phut = (g) => { g = Math.round(+g || 0); return g >= 3600 ? Math.floor(g / 3600) + ":" + String(Math.floor(g % 3600 / 60)).padStart(2, "0") + ":" + String(g % 60).padStart(2, "0") : mmss(g); };
const loiGio = (g) => { g = Math.round(+g || 0); const h = Math.floor(g / 3600), m = Math.floor(g % 3600 / 60), s = g % 60; return h ? `${h} giờ ${m} phút` : m ? `${m} phút${s ? " " + s + " giây" : ""}` : `${s} giây`; };
const TP = () => (KB && KB.thanh_pham) || null;                // số đo THẬT của video đã giao (ffprobe ở máy chủ)
const videoMat = () => !!(KB && KB.video && KB.video_con === false) || vdLoi;
// chế độ: demo = không có việc (bản trình diễn) · chay = việc đang dựng · phat = phát lại việc ĐÃ GIAO có dự án · tinh = việc thật nhưng
// không có quá trình để phát lại (lỗi / chưa giao / dự án đã dọn / đang nạp) → đứng yên, nói rõ trạng thái, không chạy hoạt cảnh mẫu
const cheDo = () => (!DL.viec ? "demo" : DL.chay ? "chay" : KB && KB.co ? "phat" : "tinh");
function tronKB(c) {                                          // cảnh (từ dự án hoặc mặc định) + dữ liệu thật của kịch bản
  if (!KB || !KB.co) return c;
  const x = Object.assign({}, c);
  const ng = (KB.nguon || []).map((n) => [n.ten.replace(/\.[^.]+$/, ""), mmss(n.dai || 0), "50% 30%", ""]);
  const tl = ng.concat((c.TL || []).slice(1).filter((t) => t[1] === "chèn"));
  if (KB.bang_khung) tl.splice(Math.min(1, tl.length), 0, ["Khung AI đã xem", "bảng", "50% 50%", "", `/media?p=${encodeURIComponent(KB.bang_khung)}`]);
  if (KB.kho_video) tl.push(["Kho tư liệu đã soi", "bảng", "50% 50%", "", `/media?p=${encodeURIComponent(KB.kho_video)}`]);
  if (!tl.length) tl.push(RONG.TL[0]);                       // không độn ô mẫu («Cảnh chèn», «Logo kênh»…)
  x.TL = tl.slice(0, 6);
  if ((KB.loi || []).length) {
    const nhan = (c.CH || []).map((k) => String(k[2]).toLowerCase());
    x.LOI = KB.loi.slice(0, 6).map((l) => [l.t, l.bo ? "bo" : nhan.some((n) => n && l.t.toLowerCase().includes(n.split(" ")[0])) ? "nhan" : ""]);
    x.LOI_TEN = "Lời thoại"; x.LOI_NGUON = "whisper · thật";
    x.PD = KB.loi.filter((l) => !l.bo && l.t && !/^\(/.test(l.t)).slice(0, 8).map((l) => { const w = String(l.t).split(" ").slice(0, 8); const k = Math.ceil(w.length / 2); return [w.slice(0, k).join(" "), w.slice(k).join(" ")]; });
  }
  const tp = TP();
  if (!x.DAI && tp) x.DAI = tp.dai;                           // chưa nạp được dự án → độ dài lấy từ chính tệp đã giao
  if (tp && tp.fps) x.FPS = tp.fps;
  x.KB = true;
  return x;
}
function dungSuKien() {                                       // nhật ký phát lại theo giờ phát (rt): đúng các bước, đúng số giây máy đã chạy
  SU = []; if (!KB || !KB.co) return;
  const b1 = (KB.buoc || []).filter((b) => b.pha === 1), b2 = (KB.buoc || []).filter((b) => b.pha === 2), b3 = (KB.buoc || []).filter((b) => b.pha === 3);
  b1.forEach((b, i) => SU.push({ rt: .3 + i * (TG.doc - .5) / Math.max(1, b1.length), chu: `${b.ten} · ${so1(b.giay)} giây` }));
  const ct = KB.cat || {};
  // 1.4.2 (L09-12): đủ mọi loại chỗ thừa (cả câu lặp / đoạn quá ngắn) — số giây bỏ vốn đã tính chúng
  const loai = [["dem", "tiếng đệm"], ["lang", "khoảng lặng"], ["lap", "câu nói lặp"], ["ngan", "đoạn quá ngắn"], ["khac", "chỗ khác"]].filter(([k]) => +ct[k]).map(([k, t]) => `${ct[k]} ${t}`);
  SU.push({ rt: TG.doc + .1, chu: `Tìm chỗ thừa: ${loai.length ? loai.join(" · ") : "không thấy chỗ thừa"} · bỏ ${so1(ct.giay)} giây` });
  b2.filter((b) => !/thừa/.test(b.ten)).forEach((b, i) => SU.push({ rt: TG.doc + .9 + i * .5, chu: `${b.ten} · ${so1(b.giay)} giây` }));
  const sua = KB.sua || [], chon = [...Array(N)].map((_, i) => sua.length ? sua[Math.floor(i * sua.length / N)] : "");
  for (let i = 0; i < N; i++) {
    const t0 = TG.d0 + i * TG.doan;
    if (i === 0 && b3.length) SU.push({ rt: t0 + .2, chu: b3.slice(0, 2).map((b) => `${b.ten} ×${b.lan} · ${loiGio(b.giay)}`).join(" · ") });
    if (chon[i] && (i === 0 || chon[i] !== chon[i - 1])) SU.push({ rt: t0 + (i ? .3 : 1.6), chu: `AI tự sửa: ${chon[i]}` });
  }
  const g = KB.giao || {}, nl = KB.nghe || {};
  SU.push({ rt: TG.x0 + .2, chu: [nl.moi_cat ? `Nghe lại ${nl.moi_cat} mối cắt` : "Nghe lại thành phẩm", KB.so_soi ? `soi ${KB.so_soi} lần` : "soi thành phẩm"].join(" · ") });
  SU.push({ rt: TG.x0 + 1.4, chu: `Xuất bản cuối · LUFS ${g.lufs ?? "—"} · ${g.so_bia ?? "—"} bìa` });
  SU.sort((a, b) => a.rt - b.rt);
}
// 1.4.2 (L09-16): chỉ đánh dấu «đã nạp» khi nạp THÀNH CÔNG — lỗi mạng / máy chủ thì 5 giây sau thử lại (trước: hỏng một lần là thôi)
async function layKichBan() {
  if (!DL.viec || DL.chay || kbDang || kbViec === DL.viec) return;
  if (kbLoi && Date.now() - kbLoiLuc < 5000) return;
  const vc = DL.viec; kbDang = true;
  try {
    const r = await fetch(`/api/dien-hoa?viec=${encodeURIComponent(vc)}`);
    if (!r.ok) throw new Error("HTTP " + r.status);
    const k = await r.json();
    if (vc !== DL.viec || DL.chay) return;
    kbViec = vc; kbLoi = false;
    KB = k && typeof k === "object" ? k : null; if (KB && KB.may) MAY = KB.may;
    if (KB && KB.video_con === false) datVideo("");           // tệp đã giao không còn → không nạp trình phát hỏng
    baoKhongVideo();
    dungSuKien(); dungCanh(GOC && GOC.THAT ? GOC : canhGoc()); datLai(); capNhatNhan(); datNhanMay();
    duAnKhoa = ""; duAnLuc = 0; layDuAn();                      // phát lại: cảnh vẽ theo ĐÚNG dự án của video đã giao (KB.du_an)
  } catch { if (vc === DL.viec) { kbLoi = true; kbLoiLuc = Date.now(); tinhCu = ""; } } finally { kbDang = false; }
}
function dungCanh(c) {
  GOC = c; c = tronKB(c);
  C = c;
  $("#luoiKho").innerHTML = c.TL.slice(0, 6).map(([t, d, p, f, rieng], i) => `<div class="tl-anh" id="tl${i}"><img src="${sach(rieng || ANH)}" ${rieng ? 'data-rieng="1"' : ""} alt="" style="object-position:${p || "50% 50%"};filter:${f || "none"}"><small>${sach(t)} · ${sach(d)}</small></div>`).join("");
  $("#loi").innerHTML = c.LOI.slice(0, 6).map(([t, l], i) => `<span class="${l}" id="lo${i}">${String(i + 1).padStart(2, "0")}  ${sach(t)}</span>`).join("");
  $("#loiTen").textContent = c.LOI_TEN; $("#loiNguon").textContent = c.LOI_NGUON;
  const chuoi = (l) => c.DOAN.map(([w, bo]) => `<div class="d ${l}" data-bo="${bo ? 1 : ""}" style="--w:${w}"></div>`).join("");
  $("#rV1").innerHTML = chuoi("phim") + c.KF.map((x, i) => `<i class="kf" id="kf${i}" style="left:${x}%"></i>`).join("");
  $("#rA1").innerHTML = chuoi("song");
  $("#rV2").innerHTML = c.BR.map(([l, w, t], i) => `<div class="k br" id="br${i}" style="left:${l}%;width:${w}%">${sach(t)}</div>`).join("");
  $("#rT").innerHTML = c.CH.map(([l, w, t], i) => `<div class="k ch" id="ch${i}" style="left:${l}%;width:${w}%">T · ${sach(t)}</div>`).join("");
  // 1.4.2: không có nhạc thật trong dự án → không vẽ làn nhạc («♪ Nhạc nền» mẫu)
  $("#rA2").innerHTML = c.NHAC ? `<div class="k nh" id="nhac">${sach(c.NHAC)}<svg viewBox="0 0 1400 28" preserveAspectRatio="none"><polyline points="0,22 60,8 300,8 340,18 520,18 560,8 900,8 940,18 1150,18 1190,8 1340,8 1400,24"/></svg></div>` : "";
  boV = [...document.querySelectorAll('#rV1 .d[data-bo="1"]')]; boA = [...document.querySelectorAll('#rA1 .d[data-bo="1"]')];
  const nb = boV.length; CAT = nb ? boV.map((_, i) => 6.3 + (nb > 1 ? i * 3.6 / (nb - 1) : 1.8)) : [];
  const nk = c.BR.length; KEO = c.BR.map((_, i) => 11.4 + (nk > 1 ? i * 2.6 / (nk - 1) : 1.3));
  $("#tgTen").textContent = c.TEN; $("#tgDai").textContent = c.DAI ? mmss(c.DAI) : "—";
  const tp = TP();                                            // tổng khung: số thật của tệp đã giao; bản trình diễn mới dùng 30 fps mẫu
  $("#msTong").textContent = tp && tp.khung ? String(tp.khung) : c.THAT && c.DAI && c.FPS ? String(Math.round(c.DAI * c.FPS)) : !DL.viec ? String(Math.round(c.DAI * 30)) : "—";
  [...document.querySelectorAll(".thuoc span")].forEach((e, j) => { e.textContent = c.DAI ? mmss(c.DAI * j / 6) : ""; });
  doanCu = -1; dsHop();
}

/* dự án thật → cảnh: rãnh video chính (đoạn + chỗ đã cắt), chữ nhấn, tư liệu chèn, nhịp zoom, nhạc */
function canhTuDuAn(da, ten) {
  const ranh = Array.isArray(da?.ranh) ? da.ranh : [];
  const het = (d) => (+d.t || 0) + (+d.dai || 0);
  const DAI = Math.max(1, ...ranh.flatMap((r) => (r.doan || []).filter((d) => !d.ca_video).map(het)));
  const rv = ranh.find((r) => r.loai === "video" && r.vai === "chinh") || ranh.find((r) => r.loai === "video");
  const dv = (rv?.doan || []).slice().sort((a, b) => (a.t || 0) - (b.t || 0));
  if (!dv.length) return null;
  // 1.4.2 (L09-7): SỐ ĐẾM là tổng thật (mọi đoạn, mọi mối cắt, mọi tư liệu, mọi nhịp zoom); chỉ HÌNH VẼ mới giới hạn cho gọn
  const DOAN = []; let soCat = 0, veCat = 0;
  dv.forEach((d, i) => {
    const n = dv[i + 1], ho = n && n.nguon === d.nguon ? (+n.vao || 0) - ((+d.vao || 0) + (+d.dai || 0)) : 0;
    if (ho > .25) soCat++;
    if (i >= 60) return;                                        // vẽ tối đa 60 đoạn
    DOAN.push([Math.max(.6, +d.dai || 1)]);
    if (ho > .25 && veCat < 24) { veCat++; DOAN.push([Math.min(4, Math.max(1, ho * 2.5)), 1]); }
  });
  const pt = (d) => kep((+d.t || 0) / DAI * 100, 0, 97), rong = (d) => Math.max(3, Math.min(30, (+d.dai || 1) / DAI * 100));
  const nhan = (d) => String(d.id || d.kieu || "").replace(/^(broll|b_roll|br|web|anh)[_-]?/i, "").replace(/[_-]+/g, " ").trim() || "Tư liệu";
  const chuCua = (d) => { const nd = d.noi_dung || {}; const s = Array.isArray(nd.dong) ? nd.dong.map((x) => x.text).filter(Boolean).join(" ") : (nd.tham_so?.chu || nd.chu || nd.text || ""); return String(s).replace(/\s+/g, " ").trim(); };
  const lop = (loai) => ranh.filter((r) => loai.includes(r.loai) && r !== rv).flatMap((r) => r.doan || []).sort((a, b) => (a.t || 0) - (b.t || 0));
  const chen = lop(["web", "anh", "video", "hinh"]);
  const chuDs = lop(["chu", "do_hoa"]).map((d) => ({ d, s: chuCua(d) })).filter((x) => x.s);
  const BR = chen.slice(0, 12).map((d, i) => [pt(d), rong(d), nhan(d), Math.min(4, i + 1)]);
  const CH = chuDs.slice(0, 4).map(({ d, s }) => [pt(d), rong(d), s.length > 26 ? s.slice(0, 25) + "…" : s]);
  const CHU = chuDs.slice(0, 6).map(({ s }) => { const w = s.toUpperCase().split(" "); const k = Math.ceil(w.length / 2); return w.length > 1 ? w.slice(0, k).join(" ") + "|" + w.slice(k).join(" ") : s.toUpperCase(); });
  const camDs = (Array.isArray(da.camera) ? da.camera : []).map((c) => [+c.t || 0, +c.z || 1]).sort((a, b) => a[0] - b[0]);
  const cam = camDs.filter(([, z]) => z > 1.01).map(([t]) => kep(t / DAI * 100, 1, 99));
  const am = ranh.filter((r) => r.loai === "am").flatMap((r) => r.doan || []).find((d) => d.loai === "nhac");
  const TL = [["Video chính", mmss(dv.reduce((s, d) => s + (+d.dai || 0), 0)), "50% 30%", ""]].concat(BR.slice(0, 4).map(([, , t], i) => [t, "chèn", ["50% 45%", "50% 80%", "30% 60%", "70% 35%"][i], ["saturate(1.1)", "hue-rotate(38deg) saturate(1.25)", "hue-rotate(-28deg)", "hue-rotate(80deg)"][i]]));
  const LOI = chuDs.slice(0, 6).map(({ s }, i) => [s, i % 2 ? "" : "nhan"]);
  // không độn mẫu: không có tư liệu → không làn chèn; không chữ / zoom / nhạc → làn trống (1.4.2, kế hoạch 7.1)
  return { TL, LOI, LOI_TEN: chuDs.length ? "Chữ trên video" : "Lời thoại", LOI_NGUON: chuDs.length ? "dự án" : "—",
    DOAN, BR, CH, CHU, KF: cam.slice(0, 24), CAMZ: camDs, FPS: +da.khung?.fps || null,
    NHAC: am ? "♪ " + String(am.am?.id || "Nhạc nền").slice(0, 48) : "", DAI, TEN: ten || da.ten || "video", THAT: true,
    SO: { cat: soCat, zoom: cam.length, chen: chen.length, chu: chuDs.length,
      lop: 1 + ranh.filter((r) => r !== rv).reduce((s, r) => s + (r.doan || []).length, 0) } };
}

/* ───── trạng thái thật nhận từ Studio ───── */
const DL = { viec: "", ten: "", chay: false, so: 0, pt: 0, nhat: [], video: "", anh: "", co: false };
let videoHien = null, duAnLuc = 0, duAnKhoa = "", dangLay = false;
// 1.4.2 (L09-14): chỉ MỘT thẻ video giải mã video thành phẩm (vd). Lớp «b-roll» (vb) dùng ảnh bìa làm poster, không nạp video thứ hai.
// (L09-4): tệp đã xoá / dời → không gắn trình phát hỏng; khung hiện ảnh dự phòng + câu báo rõ ràng.
function datVideo(src) {
  if (KB && KB.video_con === false) src = "";
  if (src === videoHien) return; videoHien = src; vdLoi = false;
  if (src) { vd.src = src; vd.play().catch(() => {}); } else { vd.removeAttribute("src"); vd.load(); }
  baoKhongVideo();
}
function baoKhongVideo() {
  const mat = videoMat();
  $("#khongVideo").hidden = !!videoHien && !mat;
  const p = $("#khongVideoChu"); p.hidden = !mat; p.textContent = mat ? "Tệp video không còn ở chỗ cũ" : "";
  if (mat) vd.style.visibility = "hidden"; else vd.style.removeProperty("visibility");
}
vd.addEventListener("error", () => { if (!videoHien) return; vdLoi = true; baoKhongVideo(); tinhCu = ""; });
async function layDuAn() {
  if (dangLay || !DL.viec) return;
  if (DL.chay && !DL.video) return;                    // đang dựng, chưa giao → không đụng dự án
  if (!DL.chay && !(KB && KB.du_an)) return;           // phát lại: chỉ dự án của ĐÚNG video đã giao (L09-5), chờ kịch bản báo
  if (!DL.chay && duAnKhoa) return;                    // việc đã xong và đã nạp cảnh → không tải lại
  if (Date.now() - duAnLuc < 8000) return;
  dangLay = true; duAnLuc = Date.now(); const vc = DL.viec;
  try {
    let d = !DL.chay ? KB.du_an : "";
    if (!d) { const ds = (await (await fetch(`/api/v4/ds?viec=${encodeURIComponent(vc)}`)).json()).du_an || []; d = ds[ds.length - 1]; }
    if (!d) return;
    const da = (await (await fetch(`/api/v4/du-an?chi_doc=1&duong=${encodeURIComponent(d)}`)).json())?.du_an; if (!da) return;
    if (vc !== DL.viec) return;
    const c = canhTuDuAn(da, DL.ten); if (!c) return;
    const k = vc + "|" + d + "|" + JSON.stringify([c.DOAN.length, c.BR.length, c.CH.length, c.KF.length, Math.round(c.DAI)]);
    if (k !== duAnKhoa) { duAnKhoa = k; dungCanh(c); }
  } catch { /* giữ cảnh đang có */ } finally { dangLay = false; }
}
function capNhatNhan() {
  const cd = cheDo(), nt = $("#nhanThat");
  nt.textContent = cd === "chay" ? "● Đang theo việc thật" : cd === "phat" ? "▶ Phát lại quá trình thật" : cd === "demo" ? "▶ Phát lại bản trình diễn" : "Không có quá trình để phát lại";
  nt.classList.toggle("song", cd === "chay" || cd === "phat"); nt.disabled = cd === "chay" || cd === "tinh";
  $("#phuDeHieu").textContent = cd === "chay" ? "AI đang dựng video" : cd === "phat" ? "Phát lại đúng quá trình đã dựng" : cd === "demo" ? "Trình diễn quá trình dựng" : "Việc chưa có quá trình dựng để phát lại";
  $("#tieuTen").textContent = DL.ten || (cd === "demo" ? "Bản trình diễn" : "Việc chưa đặt tên");
  if (cd !== "phat") $("#msThatDong").hidden = true;
}
// số / nhãn tĩnh theo máy và tệp đã giao: khổ, fps, mã hoá; máy chạy CPU thì ẩn ô GPU / FPS (L01-6b)
function datNhanMay() {
  const cd = cheDo(), tp = cd === "phat" ? TP() : null;
  if (cd === "demo") { $("#khoKhung").textContent = "1080×1920 · 30 fps"; $("#msMa").textContent = "x264 · 1080p"; }
  else {
    $("#khoKhung").textContent = tp && tp.w ? `${tp.w}×${tp.h}${tp.fps ? " · " + String(Math.round(tp.fps * 100) / 100).replace(".", ",") + " fps" : ""}` : "—";
    $("#msMa").textContent = tp && tp.codec ? `${tp.codec.toUpperCase()} · ${tp.w}×${tp.h}` : "—";
  }
  const anGpu = cd !== "demo" && MAY && !MAY.gpu;
  $("#soGpu").parentElement.hidden = $("#soFps").parentElement.hidden = !!anGpu;
}
addEventListener("message", (e) => {
  if (e.origin !== location.origin) return;
  const m = e.data; if (!m || m.loai !== "gn-dh") return;
  const doiViec = m.viec !== DL.viec, doiPha = m.so !== DL.so || m.chay !== DL.chay, doiVideo = (m.video || "") !== DL.video;
  Object.assign(DL, { viec: m.viec || "", ten: m.ten || "", chay: !!m.chay, so: +m.so || 0, pt: kep(+m.pt || 0), nhat: Array.isArray(m.nhat) ? m.nhat.slice(-3) : [], video: m.video || "", anh: m.anh || "", co: true });
  if (doiViec) { duAnKhoa = ""; duAnLuc = 0; KB = null; kbViec = ""; kbLoi = false; SU = []; GOC = null; dungCanh(canhGoc()); }
  if (doiPha && m.chay) { KB = null; kbViec = ""; SU = []; dungCanh(GOC && GOC.THAT ? GOC : canhGoc()); }   // việc chạy lại → bỏ kịch bản phát lại cũ
  else if (doiPha && !m.chay) { duAnKhoa = ""; duAnLuc = 0; kbViec = ""; }   // việc vừa dựng xong → nạp lại kịch bản + cảnh từ dự án mới giao
  else if (doiVideo && !doiViec && !m.chay) { kbViec = ""; }             // thẻ video đổi (giao thêm / tìm lại chỗ mới) → hỏi lại
  if (doiViec || doiPha) { datLai(); datNhanMay(); }
  if ((m.anh || "") !== anhMuon) datAnh(m.anh);
  datVideo(DL.video);
  capNhatNhan();
  if (DL.chay && tua) tatTua();
  layDuAn(); layKichBan();
});

/* ───── nền hạt + phổ màu ───── */
const cv = $("#hat"), c = cv.getContext("2d"); let W = 0, H = 0;
const co = () => { const d = Math.min(2, devicePixelRatio || 1); W = innerWidth; H = innerHeight; cv.width = W * d; cv.height = H * d; c.setTransform(d, 0, 0, d, 0, 0); }; addEventListener("resize", co); co();
const HAT = [...Array(120)].map(() => ({ x: (Math.random() - .5) * 2800, y: (Math.random() - .5) * 1600, z: Math.random() * 1800, v: .2 + Math.random() * .7, r: .6 + Math.random() * 1.6 }));
let NO = [], VET = [];
// 1.4.2 (L09-14): màu chủ đề đọc MỘT lần (đổi giao diện mới đọc lại) — trước gọi getComputedStyle 2 lần mỗi khung
const MAU = { m1: "", m2: "" }; const docMau = () => { const s = getComputedStyle(document.body); MAU.m1 = s.getPropertyValue("--cyan").trim(); MAU.m2 = s.getPropertyValue("--ai").trim(); };
const pho = $("#pho").getContext("2d");
function vePho(g, tt) { pho.clearRect(0, 0, 302, 92); const M = ["#ff4d5e", "#5be08a", "#38a8ff"]; for (let k = 0; k < 3; k++) { pho.fillStyle = M[k]; for (let x = 0; x < 96; x++) { const giua = 46 + Math.sin(x * .11 + k * 1.3 + tt * .6) * 10 * (1 + g), rong = 10 + g * 22 + Math.sin(x * .37 + k) * 5; for (let j = 0; j < 5; j++) { const y = giua + (Math.sin(x * 1.7 + j * 2.1 + k + tt * 2) * rong); pho.globalAlpha = .35; pho.fillRect(4 + k * 100 + x, kep(y, 3, 88), 1.4, 1.6); } } } pho.globalAlpha = 1; }

/* ───── con trỏ AI ───── */
const tro = $("#tro"), ma = $("#ma"); let cx = innerWidth * .5, cy = innerHeight * .5;
// 1.4.2 (L09-14): khung chữ nhật của các phần tử được đọc GOM MỘT LẦN ở cuối mỗi khung (sau khi đã ghi hết style) rồi dùng cho khung
// sau — trước đọc xen giữa các lần ghi → trình duyệt phải dàn trang lại 6–17 lần / khung. Phần tử ngoài danh sách mới đọc lẻ.
let HOP = new Map(), DS_HOP = [];
const GIUA = { left: 0, top: 0, width: 0, height: 0, right: 0, bottom: 0 };
const hop = (el) => { if (!el) return Object.assign({}, GIUA, { left: innerWidth / 2, top: innerHeight / 2, right: innerWidth / 2, bottom: innerHeight / 2 }); let r = HOP.get(el); if (!r) { r = el.getBoundingClientRect(); HOP.set(el, r); } return r; };
function dsHop() { DS_HOP = [...document.querySelectorAll("#man,#tq,#khung,#dtg,.dau-phat,.chu-nhan,#phuDe,#loi,#loi span,#pho,#b0,#b1,#b2,#t0,#t1,#t2,#nhac,#rV1,#rA1,.tl-anh,#rV1 .d[data-bo='1'],#rV2 .k,#rT .k,#rV1 .kf")]; }
function docHop() { HOP = new Map(); for (const e of DS_HOP) HOP.set(e, e.getBoundingClientRect()); }
const tam = (e) => { if (!e) return [innerWidth / 2, innerHeight / 2]; const r = hop(e); return [r.left + r.width / 2, r.top + r.height / 2]; };
function diTro(x, y, nhan, dao) { const f = tua ? .55 : .36; cx += (x - cx) * f + loan(16); cy += (y - cy) * f + loan(16); tro.style.transform = `translate(${cx}px,${cy}px)`; tro.classList.toggle("dao", !!dao); tro.lastElementChild.textContent = "DỰNG · " + nhan; }
const PHU = [["CHỮ", $("#tro1")], ["MÀU", $("#tro2")], ["ÂM", $("#tro3")]].map(([ten, e]) => ({ ten, e, x: innerWidth * .5, y: innerHeight * .5 }));
// 1.4.1: thêm 5 con trỏ AI làm việc song song (tổng 9) — mỗi con một việc, có vệt sáng; khi phát lại thì nhãn mang số liệu thật
const THEM = [["CẮT", "#FF4D5E"], ["TƯ LIỆU", "#2EE6A6"], ["ZOOM", "#FF7A59"], ["SOI", "#38E1FF"], ["NGHE", "#9AA8FF"]].map(([ten, mau]) => {
  const e = document.createElement("div"); e.className = "tro"; e.style.setProperty("--mt", mau);
  e.innerHTML = '<svg viewBox="0 0 24 24"><path d="M4 2l15 9-7 2-2 7z" stroke="#04140D" stroke-width="1.2" stroke-linejoin="round"/></svg><span>AI</span>';
  document.body.append(e); return { ten, mau, e, x: innerWidth * .5, y: innerHeight * .5, vet: [] };
});
function diThem(i, d, nhan, an) { const k = THEM[i], f = tua ? .5 : .22; k.x += (d[0] - k.x) * f + loan(22); k.y += (d[1] - k.y) * f + loan(22); k.e.style.transform = `translate(${k.x}px,${k.y}px)`; k.e.style.opacity = an ? 0 : 1; k.e.lastElementChild.textContent = k.ten + " · " + nhan;
  k.vet.push([k.x, k.y]); if (k.vet.length > 12) k.vet.shift(); }
function diPhu(i, d, nhan, an) { const k = PHU[i], f = tua ? .5 : .3; k.x += (d[0] - k.x) * f + loan(18); k.y += (d[1] - k.y) * f + loan(18); k.e.style.transform = `translate(${k.x}px,${k.y}px)`; k.e.style.opacity = an ? 0 : 1; k.e.lastElementChild.textContent = k.ten + " · " + nhan; }

/* ───── vòng chính ───── */
const TUA = 3.2; let tua = false, chieuMo = false, daNo = new Set();
function tatTua() { tua = false; $("#tua").hidden = true; document.body.classList.remove("dien"); if (tocDo === TUA) { tocDo = 1; document.querySelectorAll("[data-td]").forEach((x) => x.classList.toggle("on", x.dataset.td === "1")); } }
const loan = (k) => (tua ? (Math.random() - .5) * k : 0);          // lúc tua: con trỏ rung giật, chạy loạn
function moChieu() {                                                // cuối lần tua: video thành phẩm bay ra giữa, phát luôn
  if (!DL.video || videoMat()) { tatTua(); rt = Math.min(rt, TG.x1 + .2); return; }   // không có / mất tệp video → KHÔNG mở màn chiếu
                                                                    // với trình phát hỏng (L09-4); màn «xong» giữ câu báo thêm một nhịp
  const v = $("#vChieu"); if (v.dataset.src !== DL.video) { v.dataset.src = DL.video; v.src = DL.video; }
  v.poster = ANH !== ANH_NEN ? ANH : ""; $("#chieuSo").innerHTML = $("#xongSo").innerHTML;
  $("#xong").classList.remove("hien"); $("#chieu").hidden = false; chieuMo = true;
  try { v.currentTime = 0; } catch { /* chưa nạp */ }
  v.muted = false; v.play().catch(() => { v.muted = true; v.play().catch(() => {}); });
}
function dongChieu() { if (!chieuMo) return; chieuMo = false; $("#chieu").hidden = true; $("#vChieu").pause(); tatTua(); datLai(); }
let rt = 0, truoc = performance.now(), dung = false, tocDo = 1, mx = 0, my = 0, mxM = 0, myM = 0, phaCu = 0, soNhat = 0, doanCu = -1, nhatCu = "";
const N = 8, PE = 16.3, TG = { doc: 2.4, nghi: 1.8, doan: 3.7, xuat: 3.4, xong: 3 }; TG.d0 = TG.doc + TG.nghi; TG.x0 = TG.d0 + N * TG.doan; TG.x1 = TG.x0 + TG.xuat; TG.het = TG.x1 + TG.xong;
function aoDemo(r) {                                          // trình diễn: giờ thật → giờ kịch bản (mỗi đoạn chạy lại kịch bản dựng)
  if (r < TG.doc) return { t: r / TG.doc * T.doc, doan: 0, hud: 1 };
  if (r < TG.d0) return { t: T.doc + (r - TG.doc) / TG.nghi * .5, doan: 0, hud: 2 };
  if (r < TG.x0) { const q = (r - TG.d0) / TG.doan, i = Math.floor(q); return { t: T.doc + .5 + (q - i) * (PE - T.doc - .5), doan: i, hud: 3 }; }
  if (r < TG.x1) return { t: T.xuat + (r - TG.x0) / TG.xuat * (T.xong - T.xuat), doan: N - 1, hud: 3 };
  return { t: T.xong + (r - TG.x1), doan: N - 1, hud: 4 };
}
function ao(r) {                                              // việc thật: lặp hoạt cảnh của ĐÚNG phần đang chạy
  if (!DL.chay) return aoDemo(r);
  if (DL.so <= 1) return { t: (r * .9) % T.doc, doan: 0, hud: 1 };
  if (DL.so === 2) return { t: T.doc + (r % (T.cat - T.doc)), doan: 0, hud: 2 };
  if (DL.pt >= .92) return { t: T.xuat + (r % (T.xong - T.xuat - .4)), doan: N - 1, hud: 3 };
  const q = r / TG.doan, i = Math.floor(q); return { t: T.cat + (q - i) * (T.xuat - T.cat), doan: i % N, hud: 3 };
}
const BD = [[14, 3, 13, 2.5, 15, 3, 12, 2, 16], [10, 2.5, 17, 3, 11, 2, 16, 3.5, 13], [16, 2, 11, 3.5, 14, 2.5, 13, 3, 12]];
function datDoan(i) {                                         // sang đoạn mới: cảnh trình diễn đổi nhịp; dự án thật giữ đúng số đo
  if (!C.THAT) {
    const w = BD[i % 3]; ["#rV1", "#rA1"].forEach((r) => [...document.querySelectorAll(r + " .d")].forEach((e, j) => { dat(e, "--w", w[j % w.length]); e.style.backgroundPositionX = (-i * 137 - j * 61) + "px"; }));
    C.BR.forEach((b, j) => { const e = $("#br" + j); if (!e) return; b[0] = [9, 37, 66, 80][j % 4] + ((i * 7 + j * 5) % 9) - 4; e.style.left = b[0] + "%"; });
    C.CH.forEach((k, j) => { const e = $("#ch" + j); if (!e) return; k[0] = [21, 49, 79, 88][j % 4] + ((i * 5 + j * 3) % 7) - 3; e.style.left = k[0] + "%"; });
  }
  const ch0 = $("#ch0"); if (ch0 && C.CHU.length) ch0.textContent = "T · " + C.CHU[i % C.CHU.length].replace("|", " ");
  $("#tgDoan").textContent = DL.viec ? "" : "ĐOẠN " + (i + 1) + " / " + N;
}
addEventListener("mousemove", (e) => { mxM = (e.clientX / innerWidth - .5) * 2; myM = (e.clientY / innerHeight - .5) * 2; });
function datLai() { rt = 0; soNhat = 0; phaCu = 0; doanCu = -1; nhatCu = ""; tinhCu = ""; daNo = new Set(); $("#nhat").innerHTML = ""; $("#xong").classList.remove("hien"); NO = []; document.querySelectorAll(".d").forEach((e) => e.classList.remove("dau", "xoa")); }
const ghi = (sel, s) => { const e = $(sel); s = String(s); if (e && e.textContent !== s) e.textContent = s; };
// 1.4.2 (L09-10): việc thật không có quá trình để phát lại → nói đúng trạng thái, KHÔNG chạy hoạt cảnh mẫu, KHÔNG «Đã dựng xong»
let tinhCu = "";
function trangThaiTinh() {
  if (!KB) return kbLoi ? ["Chưa đọc được quá trình dựng", "Studio chưa trả dữ liệu của việc này — đang thử lại…"] : ["Đang nạp quá trình dựng thật…", ""];
  if (KB.trang_thai === "loi") return ["Việc dừng vì lỗi — chưa giao video", (KB.loi_viec ? KB.loi_viec + " " : "") + "Không có quá trình dựng thật để phát lại."];
  if (KB.trang_thai === "chua_giao") return ["Việc chưa giao video", "Việc này chưa giao video nào nên chưa có quá trình dựng để phát lại."];
  if (KB.trang_thai === "du_an_da_don") return ["Video đã giao — dự án đã dọn", (videoMat() ? "Tệp video không còn ở chỗ cũ. " : "") + "Dữ liệu quá trình dựng của video này đã được dọn khỏi máy nên không phát lại được."];
  if (KB.trang_thai === "khong_co_viec") return ["Không tìm thấy việc", "Việc này không còn trong Studio."];
  return ["Không có quá trình để phát lại", ""];
}
function veTinh() {
  const [h, p] = trangThaiTinh(), k = h + "|" + p;
  if (k === tinhCu) return; tinhCu = k;
  $("#xongTieu").textContent = h; $("#xongSo").textContent = p; $("#xong").classList.add("hien");
  $("#viec").textContent = ""; [...$("#pha").children].forEach((e) => { e.className = ""; }); phaCu = -1;
  for (const e of [tro, ma, ...PHU.map((x) => x.e), ...THEM.map((x) => x.e)]) e.style.opacity = 0;
  THEM.forEach((x) => { x.vet = []; }); VET = []; NO = [];
  $("#nhat").innerHTML = ""; $("#pt").textContent = "—"; $("#chay").style.strokeDashoffset = 314;
  for (const s of ["#soZ", "#soCat", "#soLop", "#soLufs", "#soGpu", "#soFps", "#maGio", "#msBit", "#msKhung", "#tv0", "#tv1", "#tv2"]) $(s).textContent = "—";
  $("#tgDoan").textContent = ""; $("#chuGo").innerHTML = ""; $("#phuDe").innerHTML = "";
  for (const k2 of ["--pd", "--cn", "--go", "--hop", "--nz", "--broll", "--lau-mo", "--quet-mo", "--luoi-mo"]) dat($("#khung"), k2, 0);
  dat($("#khung"), "--zoom", 1);
}
let tlCu = "";
function ghiNhat(chu, moi) {
  const n = $("#nhat"); n.querySelectorAll(".moi").forEach((e) => e.classList.remove("moi"));
  const d = document.createElement("div"); if (moi) d.className = "moi"; d.textContent = chu; d.title = chu; n.append(d); while (n.children.length > 3) n.firstChild.remove();
}
function veHat(toc) {                                        // nền hạt + tia lửa (chạy cả khi đứng yên ở trạng thái tĩnh)
  c.clearRect(0, 0, W, H); const m1 = MAU.m1, m2 = MAU.m2;
  for (const h of HAT) { h.z -= h.v * (dung ? 0 : tocDo) * toc; if (h.z < 1) h.z = 1800; const k = 700 / (700 + h.z); c.globalAlpha = kep(k * 1.1) * .6; c.fillStyle = h.r > 1.5 ? m2 : m1; c.beginPath(); c.arc(W / 2 + (h.x - mx * 120) * k, H * .4 + (h.y - my * 60) * k, h.r * k * 1.5, 0, 7); c.fill(); }
  NO = NO.filter((n) => n.s > 0); for (const n of NO) { n.x += n.vx; n.y += n.vy; n.vy += .12; n.s -= .012; c.globalAlpha = kep(n.s); c.fillStyle = [m1, m2, "#FFB21E"][n.m]; c.beginPath(); c.arc(n.x, n.y, 3 * n.s + 1, 0, 7); c.fill(); }
  c.globalAlpha = 1;
}
let loiCu = "";
function nhip(now) {                                   // vỏ an toàn: lỗi bất ngờ ở một khung không làm chết vòng hoạt cảnh
  try { nhipThan(now); } catch (e) { const k = String(e && e.message); if (k !== loiCu) { loiCu = k; console.error("Diễn hoạ 3D:", e); } }
  requestAnimationFrame(nhip);
}
function nhipThan(now) {
  // máy chậm / khung hình thưa vẫn giữ đúng nhịp (dt tối đa 0,25 s)
  const dt = Math.max(0, Math.min(.25, (now - truoc) / 1000)); truoc = now;
  const CD = cheDo(), THAT = CD !== "demo";
  const tl = Math.min(innerWidth / 2260, innerHeight / 1215), tlS = String(Math.max(.5, Math.min(1.25, tl * 1.15)));
  if (tlS !== tlCu) { tlCu = tlS; document.documentElement.style.setProperty("--tl", tlS); }
  mx += (mxM - mx) * .06; my += (myM - my) * .06;
  if (CD === "tinh") {                                          // đứng yên + câu trạng thái; chỉ nền hạt còn chạy
    if (tua) tatTua();
    rt = 0; veTinh(); if (videoHien && !vd.paused) vd.pause();
    $("#theGioi").style.transform = `scale(${tl}) rotateX(${5 - my * 5}deg) rotateY(${mx * 11}deg)`;
    veHat(1); return;
  }
  if (!dung && !chieuMo) rt += dt * tocDo;
  if (!DL.chay && rt > TG.het && !tua) datLai();                 // tự chạy vòng lặp; lần TUA thì dừng ở màn chiếu video
  if (tua && rt > TG.het) rt = TG.het;
  const A = ao(rt), tt = A.t, doan = A.doan, tT = tt + 6, tM = tt + 6.5, tA = tt + 7, tZ = tt + 1.6;
  const nenDung = dung || chieuMo;                               // màn chiếu mở → dừng vd (không giải mã song song với vChieu)
  if (videoHien && !vdLoi && vd.paused !== nenDung) nenDung ? vd.pause() : vd.play().catch(() => {});
  vd.playbackRate = Math.max(.5, Math.min(2, tocDo));
  if (doan !== doanCu) { doanCu = doan; datDoan(doan); try {                    // video chưa nạp xong (duration NaN) → bỏ qua; gán NaN cho currentTime ném lỗi làm vòng hoạt cảnh chết hẳn
      if (isFinite(vd.duration) && vd.duration > 0) vd.currentTime = (doan * 1.37) % Math.max(1, vd.duration - 1);
    } catch { /* bỏ qua */ }
    if (A.hud === 3) { soNhat = Math.max(soNhat, 4); $(".ranh-ds").animate([{ transform: "translateX(80px)", opacity: .15 }, { transform: "none", opacity: 1 }], { duration: 240, easing: "ease-out" }); $("#khung").animate([{ filter: "brightness(2.2)" }, { filter: "none" }], { duration: 220 }); } }
  [...$("#tq").children].forEach((e, j) => { e.className = A.hud === 1 ? "" : A.hud === 2 ? (j <= ((DL.chay ? rt : rt - TG.doc) / TG.nghi * N) % (N + 1) ? "ngo" : "") : A.hud === 4 || (!DL.chay && rt >= TG.x0) ? "xong" : j < doan ? "xong" : j === doan ? "dang" : "ngo"; });
  const pha = tt < T.doc ? 1 : tt < T.cat ? 2 : tt < T.xong ? 3 : 4, kh = $("#khung"), dtg = $("#dtg");
  $("#theGioi").style.transform = `scale(${tl}) rotateX(${5 - my * 5}deg) rotateY(${mx * 11 + Math.sin(tt * .3) * 3.5}deg) translateZ(${muot(T.xuat, T.xong, tt) * 60}px)`;

  // 1 · ĐỌC: tư liệu vào kho, phim + sóng âm nạp dần, lời thoại hiện, vệt quét
  const nTL = document.querySelectorAll(".tl-anh").length, nLo = document.querySelectorAll("#loi span").length;
  for (let i = 0; i < nTL; i++) dat($("#tl" + i), "--hien", muot(.3 + i * .45, .8 + i * .45, tt));
  ghi("#soTL", Math.min(nTL, Math.floor(kep((tt - .3) / 2.7) * nTL + .01)) + " / " + nTL);
  for (let i = 0; i < nLo; i++) dat($("#lo" + i), "--hien", muot(2.6 + i * .4, 3 + i * .4, tt));
  const nap = muot(.9, 4.6, tt);
  $("#rV1").style.clipPath = `inset(-10px ${(1 - nap) * 100}% -10px 0)`; $("#rA1").style.clipPath = `inset(0 ${(1 - muot(1.6, 5, tt)) * 100}% 0 0)`;
  dat(kh, "--quet", pha === 1 ? (tt * .6) % 1 : 0); dat(kh, "--quet-mo", pha === 1 ? 1 : 0);

  // 2 · CẮT: dao đánh dấu, cắt, dồn đoạn
  let nCat = 0; CAT.forEach((tc, i) => { [boV[i], boA[i]].forEach((e) => { if (!e) return; e.classList.toggle("dau", tt > tc - .75 && tt <= tc + .05); e.classList.toggle("xoa", tt > tc + .05); }); if (tt > tc + .05) nCat++;
    if (tt > tc - .1 && tt < tc + .4 && !daNo.has(i) && boV[i]) {          // nhát cắt: bắn tia lửa ngay trên rãnh
      daNo.add(i); const r = hop(boV[i]), x = r.left + r.width / 2, y = r.top + r.height / 2;
      for (let j = 0; j < (tua ? 46 : 22); j++) { const a = Math.random() * 6.28, v = 2 + Math.random() * (tua ? 9 : 5); NO.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 1.5, s: .9, m: 2 }); } } });
  dat($("#rV1"), "--khe", tt > T.doc + .4 ? "3px" : "0px"); dat($("#rA1"), "--khe", tt > T.doc + .4 ? "3px" : "0px");
  // phát lại: số chỗ thừa máy đã bỏ (cat-de-xuat, tổng thật); dự án đang dựng: số mối cắt trên dòng thời gian; không có số → «—»
  const soCatThat = CD === "phat" && KB.cat ? (KB.cat.tong ?? 0) : C.THAT && C.SO ? C.SO.cat : null;
  ghi("#soCat", soCatThat != null ? (tt > T.cat ? soCatThat : Math.min(nCat, soCatThat)) : THAT ? "—" : doan * Math.max(1, CAT.length) + nCat);

  // 3 · DỰNG: kéo tư liệu chèn, gõ chữ, keyframe zoom, màu, âm, xuất
  C.BR.forEach((_, i) => dat($("#br" + i), "--hien", muot(KEO[i], KEO[i] + .35, tt)));
  C.CH.forEach((_, i) => dat($("#ch" + i), "--hien", muot(14.7 + i * .55, 15 + i * .55, tT)));
  const chu = C.CHU.length ? C.CHU[doan % C.CHU.length] : "", soKy = Math.floor(kep((tT - 14.8) / 1.5) * chu.length), go = chu.slice(0, soKy).split("|");
  $("#chuGo").innerHTML = sach(go[0] || "") + (go.length > 1 ? "<br><b>" + sach(go[1]) + "</b>" : "");
  for (let i = 0; i < C.KF.length; i++) dat($("#kf" + i), "--hien", muot(16.4 + i * .09, 16.6 + i * .09, tZ));
  const g = muot(T.mau + .2, T.mau + 1.9, tM);
  [[-8, 6], [5, -9], [11, -4]].forEach(([x, y], i) => { dat($("#b" + i), "--x", x * g); dat($("#b" + i), "--y", y * g); });
  [[50, 88, "+38"], [50, 66, "+16"], [50, 58, "+8"]].forEach(([a, b, nh], i) => { dat($("#t" + i), "--v", tron(a, b, g)); ghi("#tv" + i, THAT ? "—" : g > .02 ? (g > .98 ? nh : "+" + Math.round(parseInt(nh) * g)) : "0"); });   // màu: chưa có số đo thật → «—»
  dat(kh, "--lau", tM < T.mau ? 100 : tron(100, 0, muot(T.mau + .6, T.mau + 2.3, tM))); dat(kh, "--lau-mo", tM > T.mau + .5 && tM < T.mau + 2.4 ? 1 : 0);
  vePho(g, tt);
  dat($("#nhac"), "--hien", muot(T.am + .1, T.am + .8, tA)); dat($("#nhac"), "--ve", muot(T.am + .8, T.am + 2, tA));

  // đầu phát + khung xem trước ăn theo đầu phát
  const xuat = kep((tt - T.xuat) / (T.xong - T.xuat - .3));
  let p = tt < T.doc ? nap : tt < T.cat ? .5 + .5 * Math.sin(tt * 2.1) : tt < T.xuat ? [.14, .42, .72, .25, .5, .6][Math.floor((tt - T.cat) / 2) % 6] : xuat;
  dtg._p = (dtg._p ?? 0) + (p - (dtg._p ?? 0)) * (tt < T.xuat && tt >= T.cat ? .08 : .5); p = dtg._p; dat(dtg, "--p", p); dat(dtg, "--xuat", xuat);
  const trongBR = C.BR.some(([l, w], i) => tt > KEO[i] + .3 && p * 100 >= l && p * 100 <= l + w), trongCH = C.CH.some(([l, w]) => p * 100 >= l - 1 && p * 100 <= l + w + 1);
  const dangKeo = KEO.findIndex((k) => tt > k - 1 && tt < k + .9);
  dat(kh, "--broll", tt >= T.xuat ? (trongBR ? 1 : 0) : dangKeo >= 0 ? muot(KEO[dangKeo], KEO[dangKeo] + .3, tt) * (1 - muot(KEO[dangKeo] + .6, KEO[dangKeo] + .9, tt)) : 0);
  const gan = tt >= 16.4 && C.KF.length ? Math.max(...C.KF.map((x) => 1 - kep(Math.abs(p * 100 - x) / 2.2))) : 0;
  const zoomDemo = tZ >= 16.4 && tZ < 17.8 ? .5 + .5 * Math.sin((tZ - 16.4) * 5) : 0, z = tt >= T.xuat ? gan : zoomDemo;
  if (C.THAT && C.CAMZ && C.DAI) {                             // dự án thật: hệ số zoom THẬT của camera tại đầu phát
    const gio = p * C.DAI; let zz = 1; for (const [t0, z0] of C.CAMZ) { if (t0 <= gio) zz = z0; else break; }
    dat(kh, "--zoom", zz); dat(kh, "--nz", zz > 1.01 ? 1 : 0); ghi("#soZ", zz.toFixed(2) + "×"); ghi(".nhan-zoom", "ZOOM ×" + zz.toFixed(2));
  } else if (THAT) { dat(kh, "--zoom", 1); dat(kh, "--nz", 0); ghi("#soZ", "—"); }
  else { dat(kh, "--zoom", 1 + z * .3); dat(kh, "--nz", z > .35 ? 1 : 0); ghi("#soZ", (1 + z * .3).toFixed(2) + "×"); ghi(".nhan-zoom", "ZOOM ×1.30"); }
  const dangGo = tT > 14.6 && tT < 16.4;
  dat(kh, "--cn", tt >= T.xuat ? (trongCH ? 1 : 0) : tT > 14.7 && tT < 18.2 ? 1 : 0); dat(kh, "--go", dangGo ? 1 : 0); dat(kh, "--hop", dangGo ? 1 : 0); dat(kh, "--luoi-mo", dangGo || (tZ > 16.4 && tZ < 17.6) ? 1 : 0);
  dat(kh, "--cn-s", tt >= T.xuat && trongCH ? 1.06 : 1);
  const pdDs = C.PD && C.PD.length ? C.PD : THAT ? null : PD;     // phụ đề: lời thoại thật; việc thật không có lời → không hiện chữ mẫu
  if (pdDs) { const pd = pdDs[Math.floor(tt * .9) % pdDs.length], h = sach(pd[0]) + " <b>" + sach(pd[1]) + "</b>"; if ($("#phuDe").innerHTML !== h) $("#phuDe").innerHTML = h; }
  dat(kh, "--pd", pdDs && tT > 15.9 ? 1 : 0);
  ghi("#soLop", C.THAT && C.SO ? (tt >= T.xuat ? C.SO.lop : Math.round(C.SO.lop * muot(T.cat, T.xuat, tt))) : THAT ? "—"
    : 1 + C.BR.filter((_, i) => tt > KEO[i]).length + C.CH.filter((_, i) => tT > 14.7 + i * .55).length + (tA > T.am + .5 ? 1 : 0) + (tT > 15.9 ? 1 : 0));

  // số đo
  const hoat = pha === 4 ? 0 : .35 + .65 * Math.abs(Math.sin(tt * 7.3) * Math.sin(tt * 3.1));
  [...$("#doAm").children].forEach((e, i) => dat(e, "--h", pha === 4 ? 4 : 18 + hoat * 70 + Math.sin(tt * 11 + i) * 8));
  const giay = tt >= T.xuat ? xuat * C.DAI : (doan + p) / N * C.DAI;
  const maGio = (fps) => { const kg = Math.floor(giay * fps); return "00:" + String(Math.floor(giay / 60)).padStart(2, "0") + ":" + String(Math.floor(giay % 60)).padStart(2, "0") + ":" + String(kg % Math.max(1, Math.round(fps))).padStart(2, "0"); };
  if (!THAT) {                                                  // BẢN TRÌNH DIỄN (không có việc): số minh hoạ của hoạt cảnh
    ghi("#soLufs", "−" + tron(23.4, 15.7, muot(T.am + .5, T.am + 2, tA)).toFixed(1));
    ghi("#soGpu", (pha === 4 ? 3 : Math.round(48 + hoat * 40)) + "%"); ghi("#soFps", pha === 4 ? 0 : Math.round(tt >= T.xuat ? 96 + hoat * 6 : 58 + hoat * 30));
    ghi("#maGio", maGio(30));
    ghi("#msKhung", tt >= T.xuat ? Math.round(xuat * C.DAI * 30) : 0); ghi("#msBit", tt >= T.xuat && pha !== 4 ? (11 + hoat * 3).toFixed(1) : "0.0");
  } else {                                                      // VIỆC THẬT (L01-6b / L09-11): chỉ số đo thật, không có thì «—»
    const g = (KB && KB.giao) || {}, tp = CD === "phat" ? TP() : null, fps = (tp && tp.fps) || C.FPS || 0;
    ghi("#soLufs", CD === "phat" && g.lufs != null && tA > T.am + .5 ? (+g.lufs).toFixed(1).replace("-", "−") : "—");
    ghi("#soGpu", "—"); ghi("#soFps", "—");                     // Studio không đo % GPU / tốc độ khung khi dựng → không bịa
    ghi("#maGio", C.DAI && fps ? maGio(fps) : "—");
    ghi("#msKhung", tp && tp.khung ? (tt >= T.xuat ? Math.round(xuat * tp.khung) : 0) : "—");
    ghi("#msBit", tp && tp.mbps != null && tt >= T.xuat ? (+tp.mbps).toFixed(1) : "—");   // Mb/s trung bình thật của tệp đã giao
  }

  // con trỏ AI: đi tới đúng thứ nó đang thao tác
  let dich = tam($("#man")), nhan = "AI", dao = false; ma.style.opacity = 0;
  if (A.hud === 2) { document.querySelectorAll(".tl-anh").forEach((e) => e.classList.remove("dang")); dich = tam($("#tq")); dich[0] += Math.sin(rt * 9) * 70; nhan = "phân tích"; }
  else if (pha === 1) { const i = Math.min(nTL - 1, Math.floor(kep((tt - .3) / 2.7) * nTL)); dich = tam($("#tl" + i)); nhan = "đọc tư liệu"; document.querySelectorAll(".tl-anh").forEach((e, j) => e.classList.toggle("dang", j === i && tt < 3.2)); if (tt > 3.2 && nLo) { dich = tam($("#lo" + Math.min(nLo - 1, Math.floor((tt - 2.6) / .4)))); nhan = "nghe lời"; } }
  else if (pha === 2) { document.querySelectorAll(".tl-anh").forEach((e) => e.classList.remove("dang")); const i = CAT.findIndex((tc) => tt <= tc + .25), e = boV[i < 0 ? boV.length - 1 : i];
    if (i >= 0 && e) { const r = hop(e), tc = CAT[i], f = muot(tc - .6, tc - .1, tt); dich = [tron(r.left, r.right, f), r.top + r.height / 2]; nhan = "cắt"; dao = true; } else { dich = tam($("#rV1")); nhan = "dồn đoạn"; } }
  else if (pha === 3) {
    if (dangKeo >= 0) { const k = KEO[dangKeo], f = muot(k - .9, k, tt), a = tam($("#tl" + Math.min(nTL - 1, C.BR[dangKeo][3]))), b = tam($("#br" + dangKeo)); dich = [tron(a[0], b[0], f), tron(a[1], b[1], f) - Math.sin(f * 3.14) * 60]; nhan = "chèn tư liệu";
      if (tt < k + .1) { ma.style.opacity = f > 0.02 ? 1 - muot(k - .05, k + .1, tt) : 0; ma.style.transform = `translate(${cx - 48}px,${cy - 30}px) scale(${1 - .25 * f})`; } }
    else if (tZ >= 16.4 && tZ < 17.7 && C.KF.length) { dich = tam($("#kf" + Math.min(C.KF.length - 1, Math.floor((tZ - 16.4) / .09)))); nhan = "keyframe zoom"; }
    else if (tt < T.xuat) { dich = tam($(".dau-phat")); dich[1] += 30; nhan = "rà cảnh"; }
    else { const r = hop(dtg); dich = [tam($(".dau-phat"))[0], r.top + 20]; nhan = "xuất " + Math.round(xuat * 100) + "%"; } }
  diTro(dich[0], dich[1], nhan, dao); tro.style.opacity = pha === 4 ? 0 : 1;
  { const an = pha === 4, nhay = (ds, toc) => tam($(ds[Math.floor(rt * toc) % ds.length])); let d, n;
    const loDs = [...Array(nLo)].map((_, i) => "#lo" + i);
    if (tT > 14.6 && tT < 16.4) { d = tam($(".chu-nhan")); d[0] += 34 + Math.sin(rt * 22) * 5; n = "gõ chữ nhấn"; }
    else if (tT >= 16.4 && tT < 18.3 && C.CH.length) { d = tam($("#ch" + Math.min(C.CH.length - 1, Math.floor((tT - 16.4) / .6)))); n = "đặt chữ"; }
    else if (tT >= 18.3) { d = tam($("#phuDe")); d[0] += Math.sin(rt * 6) * 24; n = "phụ đề"; }
    else { d = loDs.length ? nhay(loDs, 3) : tam($("#loi")); n = pha === 1 ? "đọc lời thoại" : "chọn câu nhấn"; }
    diPhu(0, d, n, an);
    if (tM > T.mau && tM < T.am + .3) { d = tam($(["#b0", "#b1", "#b2", "#t0", "#t1", "#t2"][Math.min(5, Math.floor((tM - T.mau) / .42))])); n = "chỉnh màu"; }
    else { d = nhay(["#pho", "#b1", "#t2", "#b0", "#pho", "#b2"], 1.8); n = tM <= T.mau ? "đo màu" : "khớp màu da"; }
    diPhu(1, d, n, an);
    if (tA > T.am && tA < T.am + 2.2 && $("#nhac")) { const r = hop($("#nhac")); d = [r.left + r.width * (.1 + .8 * muot(T.am, T.am + 2.2, tA)), r.top + r.height / 2]; n = "trộn nhạc"; }
    else { const r = hop($("#rA1")); d = [r.left + r.width * (.5 + .44 * Math.sin(rt * 2.6)), r.top + r.height / 2]; n = tA <= T.am ? "lọc ồn" : "cân âm lượng"; }
    diPhu(2, d, n, an);
    // 5 con trỏ thêm: luôn bận cùng lúc, việc đổi theo phần đang chạy
    const ct = KB?.cat || {}, soCatKB = (ct.dem || 0) + (ct.lang || 0) + (ct.khac || 0);
    // CẮT: đọc → đánh dấu tiếng đệm trên rãnh tiếng; sau → nhảy qua từng chỗ thừa trên rãnh hình
    if (pha === 1) { const r = hop($("#rA1")); d = [r.left + r.width * ((rt * .45) % 1), r.top + r.height / 2]; n = "đánh dấu tiếng đệm"; }
    else if (boV.length) { const e = boV[Math.floor(rt * 1.6) % boV.length], r = hop(e); d = [r.left + r.width / 2, r.top + r.height / 2]; n = soCatKB ? `cắt ${soCatKB} chỗ thừa` : "cắt chỗ thừa"; }
    else { const r = hop($("#rV1")); d = [r.left + r.width * ((rt * .3) % 1), r.top + r.height / 2]; n = "dồn đoạn"; }
    diThem(0, d, n, an);
    // TƯ LIỆU: đọc từng ô kho → kéo xuống rãnh V2
    { const nB = C.BR.length, f = (rt * .7) % 1, i = Math.floor(rt * .7) % Math.max(1, nB), a = tam($("#tl" + Math.min(nTL - 1, (C.BR[i] || [0, 0, "", 1])[3] || 1)));
      if (pha === 1 || !nB) { d = tam($("#tl" + (Math.floor(rt * 1.4) % Math.max(1, nTL)))); n = "đọc tư liệu"; }
      else { const b = tam($("#br" + i)); d = [tron(a[0], b[0], muot(.15, .85, f)), tron(a[1], b[1], muot(.15, .85, f)) - Math.sin(f * 3.14) * 70]; n = C.THAT ? `chèn ${nB} tư liệu` : "kéo tư liệu"; } }
    diThem(1, d, n, an);
    // ZOOM: tìm mặt trong khung lúc đọc → nhảy qua từng nhịp zoom trên rãnh hình
    if (pha === 1 || !C.KF.length) { const r = hop($("#khung")); d = [r.left + r.width * (.5 + .25 * Math.sin(rt * 2.3)), r.top + r.height * (.33 + .1 * Math.cos(rt * 1.7))]; n = "tìm mặt người"; }
    else { d = tam($("#kf" + (Math.floor(rt * 2.4) % C.KF.length))); n = `zoom ${C.KF.length} nhịp`; }
    diThem(2, d, n, an);
    // SOI: quét khung xem trước từ trên xuống
    { const r = hop($("#khung")); d = [r.left + r.width * (.2 + .6 * (.5 + .5 * Math.sin(rt * 3.1))), r.top + r.height * ((rt * .55) % 1)]; n = pha === 1 ? "xem từng cảnh" : KB?.so_soi ? `soi ${KB.so_soi} lần` : "soi khung hình"; }
    diThem(3, d, n, an);
    // NGHE: rà sóng âm từ trái sang phải; đọc → nghe chữ ở lời thoại
    if (pha === 1 && nLo) { d = tam($("#lo" + (Math.floor(rt * 2) % nLo))); d[0] += 40; n = "nghe chữ"; }
    else { const r = hop($("#rA1")); d = [r.left + r.width * ((rt * .38 + .5) % 1), r.top + r.height * .3]; n = (KB?.nghe || {}).moi_cat ? `nghe lại ${KB.nghe.moi_cat} mối cắt` : "nghe lại mối cắt"; }
    diThem(4, d, n, an); }

  // bảng thông tin
  if (A.hud !== phaCu) { phaCu = A.hud; const ph = A.hud; [...$("#pha").children].forEach((e, i) => { e.className = i + 1 < ph ? "qua" : i + 1 === ph ? "dang" : ""; }); $("#viec").textContent = VIEC[ph];
    if (ph === 4 && tua) setTimeout(() => { if (tua && phaCu === 4) moChieu(); }, 1100);
    // «Đã dựng xong» CHỈ khi việc thật đã giao (phat) hoặc ở bản trình diễn không gắn việc (L09-10); đang dựng không bao giờ hiện
    if (ph === 4 && (CD === "phat" || CD === "demo")) { const s = C.SO;
      $("#xongTieu").textContent = "Đã dựng xong";
      if (CD === "phat") { const ct = KB.cat || {}, g = KB.giao || {};
        const tongCat = ct.tong ?? ["dem", "lang", "lap", "ngan", "khac"].reduce((x, k) => x + (+ct[k] || 0), 0);
        // L09-6: «AI tự sửa» là TỔNG thật (so_sua), không phải độ dài danh sách đã rút gọn; L09-8: thiếu may_giay → «—», không lấy giờ lượt AI
        $("#xongSo").innerHTML = sach(`${C.DAI ? mmss(C.DAI) : "—"} · máy bỏ ${tongCat} chỗ thừa (${so1(ct.giay)} giây) · AI tự sửa ${KB.so_sua ?? (KB.sua || []).length} lần · dựng thử ${KB.so_dung_xem ?? "—"} bản`) + "<br>" +
          sach(`${s ? s.zoom + " nhịp zoom · " + s.chen + " tư liệu chèn · " + s.chu + " chữ trên video · " : ""}LUFS ${g.lufs ?? "—"} · thời gian máy ${g.may_giay ? loiGio(g.may_giay) : "—"}`) +
          (videoMat() ? "<br><b>" + sach("Tệp video không còn ở chỗ cũ — không xem lại được ở đây.") + "</b>" : ""); }
      else $("#xongSo").textContent = "Video đã dựng xong và giao vào thư mục của kênh";
      $("#xong").classList.add("hien"); const [x, y] = tam($("#khung")); for (let i = 0; i < 120; i++) { const a = Math.random() * 6.28, v = 3 + Math.random() * 10; NO.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 2, s: 1, m: i % 3 }); } } }
  if (DL.chay) {                                            // nhật ký THẬT: dòng thao tác mới nhất của AI
    const k = DL.nhat.join("\n"); if (k !== nhatCu) { nhatCu = k; $("#nhat").innerHTML = ""; DL.nhat.forEach((x, i) => ghiNhat(String(x).slice(0, 90), i === DL.nhat.length - 1)); }
  } else if (CD === "phat") {                               // PHÁT LẠI: các bước thật, đúng thứ tự, theo giờ phát
    while (soNhat < SU.length && rt >= SU[soNhat].rt) { ghiNhat(SU[soNhat].chu.slice(0, 110), true); soNhat++; }
    if (pha === 4) $("#nhat").querySelectorAll(".moi").forEach((e) => e.classList.remove("moi"));
    const may = (KB.giao || {}).may_giay;                   // L09-8: chỉ thời gian MÁY đo thật; không có → «—» (không lấy tổng giờ lượt AI)
    $("#msThatDong").hidden = false; ghi("#msThat", may ? phut(kep(rt / TG.x1) * may) + " / " + phut(may) : "—");
  } else if (CD === "demo") {                               // nhật ký mẫu CHỈ ở bản trình diễn không gắn việc
    if (!$("#msThatDong").hidden) $("#msThatDong").hidden = true;
    while (soNhat < NHAT_DEMO.length && tt >= NHAT_DEMO[soNhat][0]) { ghiNhat((A.hud === 3 && rt < TG.x0 ? "[" + (doan + 1) + "/" + N + "] " : "") + NHAT_DEMO[soNhat][1], true); soNhat++; }
    if (pha === 4) $("#nhat").querySelectorAll(".moi").forEach((e) => e.classList.remove("moi"));
  }
  const pt = DL.chay ? DL.pt : kep(rt / TG.x1); $("#chay").style.strokeDashoffset = 314 * (1 - pt); $("#pt").textContent = Math.round(pt * 100) + "%";

  // hạt nền + pháo sáng
  docHop();                                                   // đọc gom khung chữ nhật SAU khi đã ghi hết (L09-14)
  veHat(tt >= T.xuat && pha !== 4 ? 7 : 2); const m1 = MAU.m1, m2 = MAU.m2;
  if (pha !== 4) { const a = hop($(".dau-phat")), b = hop($("#khung")), x1 = a.left, y1 = a.top, x2 = b.left + b.width / 2, y2 = b.bottom;
    const gr = c.createLinearGradient(x1, y1, x2, y2); gr.addColorStop(0, m1); gr.addColorStop(1, "transparent"); c.strokeStyle = gr; c.lineWidth = 1.2; c.globalAlpha = .55; c.beginPath(); c.moveTo(x1, y1); c.bezierCurveTo(x1, y1 - 70, x2, y2 + 90, x2, y2); c.stroke();
    for (let i = 0; i < 4; i++) { const f = ((tt * .9 + i * .25) % 1), u = 1 - f, bx = u * u * u * x1 + 3 * u * u * f * x1 + 3 * u * f * f * x2 + f * f * f * x2, by = u * u * u * y1 + 3 * u * u * f * (y1 - 70) + 3 * u * f * f * (y2 + 90) + f * f * f * y2; c.globalAlpha = .9 * (1 - f); c.fillStyle = m2; c.beginPath(); c.arc(bx, by, 2.4, 0, 7); c.fill(); } }
  VET.push([cx, cy]); if (VET.length > 16) VET.shift(); if (pha !== 4) VET.forEach(([x, y], i) => { c.globalAlpha = i / 16 * .35; c.fillStyle = m2; c.beginPath(); c.arc(x, y, i / 16 * 4, 0, 7); c.fill(); });
  if (pha !== 4) for (const k of THEM) k.vet.forEach(([x, y], i) => { c.globalAlpha = i / 12 * .4; c.fillStyle = k.mau; c.beginPath(); c.arc(x, y, i / 12 * 3.4, 0, 7); c.fill(); });
  c.globalAlpha = 1;
}

/* ───── khởi động + điều khiển ───── */
datAnh(""); dungCanh(MAC_DINH); datVideo("");
document.body.dataset.gd = document.documentElement.dataset.gd || "dem"; docMau(); datNhanMay();
document.querySelectorAll(".dk [data-gd]").forEach((x) => x.classList.toggle("on", x.dataset.gd === document.body.dataset.gd));
requestAnimationFrame(nhip);
const dong = () => { try { parent.postMessage({ loai: "gn-dh-dong" }, location.origin); } catch { /* mở riêng ngoài Studio */ } };
$("#nutPhat").onclick = (e) => { dung = !dung; e.target.textContent = dung ? "Phát tiếp" : "Tạm dừng"; };
$("#nutLai").onclick = datLai;
document.querySelectorAll("[data-td]").forEach((b) => { b.onclick = () => { tatTua(); tocDo = +b.dataset.td; document.querySelectorAll("[data-td]").forEach((x) => x.classList.toggle("on", x === b)); }; });
// nút «▶ Phát lại»: chạy lại từ đầu, TUA ×3,2 — 9 con trỏ chạy loạn, nhát cắt bắn tia lửa; hết quá trình → chiếu luôn video thành phẩm
$("#nhanThat").onclick = () => {
  const cd = cheDo(); if (cd === "chay" || cd === "tinh") return;   // không có quá trình thật → không chạy hoạt cảnh mẫu dưới tên việc
  if (chieuMo) { chieuMo = false; $("#chieu").hidden = true; $("#vChieu").pause(); }
  datLai(); tua = true; tocDo = TUA; dung = false; $("#nutPhat").textContent = "Tạm dừng"; document.body.classList.add("dien");
  document.querySelectorAll("[data-td]").forEach((x) => x.classList.remove("on")); $("#tua").hidden = false;
  $("#theGioi").animate([{ filter: "brightness(2.2) blur(3px)", transform: $("#theGioi").style.transform + " scale(.92)" }, { filter: "none" }], { duration: 520, easing: "cubic-bezier(.2,1.3,.3,1)" });
  const [x, y] = tam($("#khung")); for (let i = 0; i < 90; i++) { const a = Math.random() * 6.28, v = 4 + Math.random() * 12; NO.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, s: 1, m: i % 3 }); }
};
$("#chieuDong").onclick = dongChieu;
$("#chieuLai").onclick = () => $("#nhanThat").click();
document.querySelectorAll(".dk [data-gd]").forEach((b) => { b.onclick = () => { document.body.dataset.gd = b.dataset.gd; docMau(); document.querySelectorAll(".dk [data-gd]").forEach((x) => x.classList.toggle("on", x === b)); }; });
$("#nutSach").onclick = (e) => { e.target.classList.toggle("on", document.body.classList.toggle("sach")); };
$("#nutToan").onclick = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.());
$("#nutThoat").onclick = dong;
window.__datGio = (x) => { datLai(); rt = +x || 0; };          // nhảy tới một mốc của hoạt cảnh (soát / quay giới thiệu)
addEventListener("keydown", (e) => {
  if (e.key === "Escape" && chieuMo) { dongChieu(); return; }
  if (e.key === "Escape" && !document.fullscreenElement) dong();
  if (e.key === "h" || e.key === "H") $("#dk").classList.toggle("an");
  if (e.key === " ") { e.preventDefault(); $("#nutPhat").click(); }
  if (e.key === "r" || e.key === "R") datLai();
});
})();

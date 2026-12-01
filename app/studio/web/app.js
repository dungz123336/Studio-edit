// © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
// Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
// Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"use strict";
/* Studio — bàn làm việc. Não + quy trình nằm trong skill; Studio chỉ hiện, chuyển lời, cho người kéo tài nguyên. */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
/* 1.3.0: MỘT bộ biểu tượng nét (SVG, 2 px) thay emoji lẫn lộn (✓ ⛔ ⏳ …) — cùng độ dày, cùng màu chữ */
const IC = {
  xong: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  truot: '<path d="M7 7l10 10M17 7 7 17"/>',
  cho: '<path d="M7 3h10M7 21h10M8 3c0 5 8 5 8 9s-8 4-8 9M16 3c0 5-8 5-8 9"/>',
  chua: '<circle cx="12" cy="12" r="6"/>',
  sua: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
  thu_muc: '<path d="M3.5 7.5a2 2 0 0 1 2-2h4l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
};
function ic(ten, lop = "") { const t = document.createElementNS("http://www.w3.org/2000/svg", "svg"); t.setAttribute("viewBox", "0 0 24 24"); t.setAttribute("class", "bt-ic " + lop); t.setAttribute("aria-hidden", "true"); t.innerHTML = IC[ten] || ""; return t; }
function el(tag, at = {}, ...con) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(at)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "style") n.style.cssText = v;
    else if (k === "html") n.innerHTML = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const c of con.flat(Infinity)) if (c != null && c !== false) n.append(c.nodeType ? c : String(c));
  return n;
}
// 1.4.2 (L01-4/L01-5): replaceChildren/append(…, null) in chữ «null» ra màn — bỏ null/false/undefined ở MỌI chỗ gọi (cả genos.js, dao-dien.js)
if (typeof Element !== "undefined") for (const m of ["replaceChildren", "append", "prepend"]) {
  const goc = Element.prototype[m];
  if (typeof goc === "function") Element.prototype[m] = function (...a) { return goc.apply(this, a.filter((x) => x != null && x !== false)); };
}
const media = (p, v) => `/media?p=${encodeURIComponent(p)}${v ? "&v=1" : ""}`;
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pad = (n) => String(Math.floor(n)).padStart(2, "0");
const mmss = (s) => `${Math.floor(s / 60)}:${pad(s % 60)}`;
const tenFile = (p) => (p || "").split(/[\\/]/).pop();
/** 1.3.0: tên hiển thị gọn — bỏ đuôi, rút chuỗi số dài ở giữa (dji-20261026184308-0163-d → dji…0163-d); tên đầy đủ để ở title */
const tenGon = (p) => { const t = tenFile(p).replace(/\.[a-z0-9]{2,4}$/i, ""); return t.length <= 22 ? t : t.replace(/[-_ ]?\d{8,}[-_ ]?/, "…").replace(/^(.{14}).*(.{8})$/, "$1…$2"); };
function gio(ts) { const d = new Date(ts * 1000); return `${pad(d.getHours())}:${pad(d.getMinutes())} · ${d.getDate()}/${d.getMonth() + 1}`; }
function luc(ts) {
  const d = (Date.now() / 1000 - ts);
  if (d < 60) return "vừa xong";
  if (d < 3600) return `${Math.floor(d / 60)} phút`;
  if (d < 86400) return `${Math.floor(d / 3600)} giờ`;
  const t = new Date(ts * 1000); return `${t.getDate()}/${t.getMonth() + 1}`;
}
const nho = { lay: (k, m) => { try { return localStorage.getItem(k) ?? m; } catch { return m; } }, dat: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };

const MAT_KET_NOI = "Mất kết nối với Studio — Studio có thể vừa tắt hoặc đang mở lại. Đợi vài giây rồi thử lại; vẫn vậy thì mở lại Studio bằng lối tắt trên Desktop.";
/** tuy (tuỳ chọn, 1.2.23): { han: ms } — quá hạn thì huỷ yêu cầu và ném lỗi có e.cham = true (không chờ vô hạn);
 *  { signal } — người gọi tự huỷ (AbortController). Không truyền tuy = hành vi cũ. */
async function api(duong, body, tuy = {}) {
  const han = +tuy.han || 0;
  const ac = han && typeof AbortController === "function" ? new AbortController() : null;
  const signal = tuy.signal || ac?.signal;
  const lam = (async () => {
    let r;
    try { r = await fetch(duong, { ...(body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }), ...(signal ? { signal } : {}) }); }
    catch (e) {
      // 1.2.23 (T1-14): fetch ném TypeError khi không nối được Studio (Studio tắt / đang mở lại / server đóng kết nối) — trình duyệt
      // ghi "Failed to fetch" tiếng Anh; đổi thành câu tiếng Việt. Huỷ (AbortError: hết hạn / người gọi huỷ) giữ nguyên để người gọi phân biệt.
      if (e?.name === "AbortError") throw e;
      const m = new Error(MAT_KET_NOI); m.matKetNoi = true; m.goc = e; throw m;
    }
    const j0 = await r.json().catch(() => null), j = j0 && typeof j0 === "object" ? j0 : {};   // thân không phải JSON / "null" → {}
    // e.status / e.ma (1.2.23, T1-19): người gọi phân biệt được 409 "đang mở" / 504 "quá giờ" / mã máy đọc mà server gửi kèm
    if (!r.ok) { const e = new Error(j.loi || `Studio báo lỗi (mã ${r.status})`); e.status = r.status; if (j.ma) e.ma = j.ma; throw e; }
    return j0 ?? {};
  })();
  if (!han) return lam;
  let hen = 0;
  const qua = new Promise((_, tuChoi) => { hen = setTimeout(() => {
    try { ac?.abort(); } catch { /* trình duyệt cũ */ }
    const e = new Error(`Studio chưa trả lời sau ${Math.round(han / 1000)} giây (${duong.split("?")[0]})`); e.cham = true; tuChoi(e);
  }, han); });
  try { return await Promise.race([lam, qua]); }      // fetch không hỗ trợ huỷ vẫn không giữ người gọi quá hạn
  finally { clearTimeout(hen); lam.catch(() => {}); }   // kết quả muộn của yêu cầu đã bỏ: không thành lỗi "chưa bắt"
}
function chonTepTrinhDuyet(loai = "tat-ca", muc = "") {
  const input = document.createElement("input");
  input.type = "file";
  input.hidden = true;
  const chon = LOAI_CHON[loai] || LOAI_CHON["tat-ca"];
  input.accept = chon.accept || "";
  input.multiple = !!chon.nhieu;
  if (loai === "thu-muc") {
    if (!("webkitdirectory" in input)) { bao("Trình duyệt này chưa chọn được cả thư mục. Bấm Thêm tư liệu để chọn các tệp.", true); return; }
    input.webkitdirectory = true;
    input.multiple = true;
  }
  const dong = () => input.remove();
  input.addEventListener("cancel", dong, { once: true });
  input.addEventListener("change", () => {
    const truoc = S.dgTha;
    try {
      const files = [...(input.files || [])];
      if (!files.length) return;
      const nhan = ["video", "mau"].includes(loai) ? files.filter((f) => loaiTep(f.name) === "video") : files;
      if (!nhan.length) { bao("Ô này nhận tệp video. Chọn .mp4, .mov, .mkv hoặc định dạng video khác.", true); return; }
      if (["chinh", "phu", "mau"].includes(muc)) S.dgTha = muc;
      else if (loai === "mau") S.dgTha = "mau";
      taiLen(nhan, loai === "mau" ? "mau" : undefined);
    } finally {
      S.dgTha = truoc;
      dong();
    }
  }, { once: true });
  document.body.append(input);
  try { input.click(); } // Phải nằm trong lần bấm của người dùng, trước mọi await/fetch.
  catch (loi) { dong(); bao("Không mở được hộp chọn tệp: " + loi.message, true); }
  return input;
}
function bao(chu, loi = false) {
  const n = el("div", { class: loi ? "loi" : "" }, chu);
  $("#thongBao").append(n); setTimeout(() => n.remove(), 3200);
}
/** Màu NHẬN DIỆN của hồ sơ đang chọn → biến --kenh (chấm kênh, ô đại diện, đầu hồ sơ, mẫu «Chữ nhấn» trong trình chỉnh sửa).
 *  1.3.0: màu HÀNH ĐỘNG của giao diện (--nhan: nút chính, chọn, tiến độ) là màu cố định của Studio, KHÔNG đổi theo kênh nữa —
 *  kênh màu đỏ từng biến mọi nút chính thành màu «xoá / lỗi». Hồ sơ chưa có màu → gỡ --kenh (CSS dùng màu trung tính).
 *  Không bao giờ ghi gì vào hồ sơ. */
function datMau(hex) {
  const st = document.documentElement.style;
  if (!/^#[0-9a-f]{6}$/i.test(hex || "")) { st.setProperty("--kenh", ""); st.setProperty("--kenh-chu", ""); return; }   // "" = gỡ (CSSOM)
  const r = parseInt(hex.slice(1, 3), 16), g = parseInt(hex.slice(3, 5), 16), b = parseInt(hex.slice(5, 7), 16);
  const L = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  st.setProperty("--kenh", hex);
  st.setProperty("--kenh-chu", L > 0.55 ? "#141518" : "#ffffff");
}
const viTat = (s) => { const w = (s || "?").replace(/^kênh\s+/i, "").trim().split(/\s+/); return ((w[0]?.[0] || "") + (w[1]?.[0] || "")).toUpperCase() || "?"; };

/* ---------- trạng thái ---------- */
const S = {
  tq: null, kd: null, hs: nho.lay("hs", ""), viec: nho.lay("viec", "") || null, tatCa: [], moc: {}, viecData: null,
  view: "chat", hsData: null, hsThe: "thuong-hieu", phai: "quy-trinh", kho: { loai: "hieu_ung", q: "", trang: 0, ds: [], tong: 0 },
  dinh: [], moNhom: new Set(), guiCho: false, dangGui: false, daChao: false,
};
const hoSo = (ma) => S.tq?.ho_so.find((h) => h.ten === ma);

/* ---------- vòng lấy dữ liệu ---------- */
/* 1.2.23 (B-13): KHÔNG chồng lượt — đang lấy mà có ai gọi lay() (vòng hẹn giờ, hoặc sau thao tác cần số mới) thì hẹn MỘT lượt nữa
   ngay sau lượt đang chạy; mọi người gọi cùng chờ tới khi lượt cuối xong. Vòng tự hẹn bằng setTimeout sau khi lượt trước xong,
   tab ẩn thì giãn ra. */
let _dangLay = null, _layNua = false, _loiVe = 0;
function lay() {
  if (_dangLay) { _layNua = true; return _dangLay; }
  _dangLay = (async () => {
    try {
      do {
        _layNua = false;
        try { await layMot(); }
        catch (e) {                                                  // lỗi vẽ giao diện: báo (tối đa mỗi 30 s), vòng vẫn chạy tiếp
          console.error("Studio: lỗi khi vẽ lại giao diện", e);
          if (Date.now() - _loiVe > 30000) { _loiVe = Date.now(); bao("Giao diện gặp lỗi khi cập nhật: " + (e?.message || e) + " — tải lại trang (F5) nếu màn hình đứng.", true); }
        }
      } while (_layNua);
    } finally { _dangLay = null; }
  })();
  return _dangLay;
}
const CHU_KY_LAY = 1200, CHU_KY_LAY_AN = 5000;      // ms — nhịp làm mới giao diện (kỹ thuật), tab ẩn thì thưa hơn
let _henLay = 0, _vongLay = 0;
async function vongLay() {
  const ma = ++_vongLay; clearTimeout(_henLay);
  try { await lay(); } catch (e) { console.error("Studio: vòng làm mới lỗi", e); }   // lỗi gì cũng hẹn lượt sau — vòng không được chết
  if (ma !== _vongLay) return;                       // đã có vòng mới hơn (tab vừa hiện lại) → chỉ một vòng hẹn giờ sống
  _henLay = setTimeout(vongLay, document.hidden ? CHU_KY_LAY_AN : CHU_KY_LAY);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) vongLay(); });
/* 1.2.23 (B-13): mỗi yêu cầu của vòng làm mới có HẠN — server kẹt (khoá, ổ ngoài/ổ mạng ngủ) thì lượt này bỏ, báo
   "Studio phản hồi chậm" và vòng hẹn lượt sau như thường; không để một yêu cầu treo làm dừng cả vòng. */
const HAN_LAY = 20000;
async function layMot() {
  let tq;
  try { tq = await api(`/api/tong-quan?viec=${S.viec || ""}`, undefined, { han: HAN_LAY }); }
  catch (e) {
    $("#chuCL").textContent = e?.cham ? "Studio phản hồi chậm — đang thử lại" : "Mất kết nối Studio"; $("#chamCL").className = "cham xau";
    $("#chuCL").title = e?.message || "";
    return;
  }
  $("#chuCL").title = "";
  const cuMoc = S.moc; S.tq = tq; S.moc = tq.moc_viec;
  if (!S.hs || !hoSo(S.hs)) {
    let gan = "";
    try { const ds = await api("/api/viec", undefined, { han: HAN_LAY }); gan = (ds || []).find((v) => hoSo(v.ho_so) && !laHoSoMau(v.ho_so))?.ho_so || ""; } catch { /* */ }
    S.hs = gan || (tq.ho_so.find((h) => !laHoSoMau(h.ten)) || tq.ho_so[0])?.ten || ""; nho.dat("hs", S.hs);
  }
  datMau(hoSo(S.hs)?.mau);
  const doiViec = JSON.stringify(cuMoc) !== JSON.stringify(S.moc);
  let dsOk = true;
  if (doiViec) {
    try { S.tatCa = await api("/api/viec", undefined, { han: HAN_LAY }); } catch { dsOk = false; }
    // 1.2.23 (B-13 vòng 3): tách hai cờ — "danh sách hỏng" ≠ "lấy việc đang chọn hỏng".
    //  · danh sách hỏng → trả cả mốc về cũ, lượt sau lấy lại (không kết luận việc bị xoá);
    //  · danh sách ĐÚNG mà không còn việc đang chọn → việc đã bị xoá (tab/máy khác): bỏ chọn ở dưới, KHÔNG thử lại mãi;
    //  · danh sách đúng, việc vẫn còn mà lấy việc hỏng → chỉ giữ mốc cũ của RIÊNG việc đó để lượt sau lấy lại; lỗi thật (không phải
    //    chậm) lặp quá LAY_VIEC_THU_LAI lần thì thôi thử, báo một dòng — không gọi /api/viec/<id> mỗi 1,2 s vô hạn.
    const vid = S.viec;
    if (vid && cuMoc[vid] !== S.moc[vid]) {
      const okViec = await layViec();
      const conViec = dsOk && S.tatCa.some((v) => v.id === vid);
      if (okViec || S.viec !== vid) delete _loiLayViec[vid];
      else if (conViec) {
        const n = _loiLayViec[vid] = (_loiLayViec[vid] || 0) + (_layViecCham ? 0 : 1);
        if (n <= LAY_VIEC_THU_LAI) S.moc = { ...S.moc, [vid]: cuMoc[vid] };
        else if (n === LAY_VIEC_THU_LAI + 1) bao("Không mở được việc này (Studio báo lỗi khi đọc) — bấm lại vào việc để thử, hoặc xuất gói chẩn đoán ở Hệ thống.", true);
      }
    }
    if (!dsOk) S.moc = cuMoc;               // lấy danh sách hỏng → lượt sau lấy lại (không đứng ở dữ liệu cũ)
  }
  // danh sách vừa lấy hỏng thì KHÔNG kết luận việc đã bị xoá (việc mới tạo chưa có trong danh sách cũ)
  if (dsOk && S.viec && !S.tatCa.some((v) => v.id === S.viec)) { delete _loiLayViec[S.viec]; S.viec = null; S.viecData = null; S.viecDataCua = null; nho.dat("viec", ""); }
  {                                                                     // 1.3.0 (L18): việc đang mở thuộc hồ sơ khác → chuyển hồ sơ theo việc (không hiện việc kênh A dưới kênh B)
    const vv = S.viec && S.tatCa.find((v) => v.id === S.viec);
    if (vv?.ho_so && vv.ho_so !== S.hs && hoSo(vv.ho_so)) { S.hs = vv.ho_so; nho.dat("hs", S.hs); datMau(hoSo(S.hs)?.mau); }
  }
  veTrai(); veDauGiua(); veDoLuong(); veBangBao(); veDangLam(); veHopChon();
  if (S.phai === "quy-trinh") veQuyTrinh();
  if (doiViec || !S.daVe) { veTroChuyen(); S.daVe = true; }
}
/** Trả true khi lấy được (người gọi cũ bỏ qua giá trị trả về). 1.2.23 (B-13): có hạn; quá hạn mà dữ liệu đang hiện
 *  đúng của việc này thì giữ (không xoá trắng đoạn chat vì một lần server chậm); trả về muộn khi khách đã sang việc khác thì bỏ. */
async function layViec() {
  _layViecCham = false;
  if (!S.viec) { S.viecData = null; S.viecDataCua = null; return true; }
  const vid = S.viec;
  try {
    const d = await api(`/api/viec/${vid}`, undefined, { han: HAN_LAY });
    if (S.viec !== vid) return false;
    delete _loiLayViec[vid];                 // lấy được (kể cả khi khách tự bấm lại vào việc) → đếm lỗi về 0
    S.viecData = d; S.viecDataCua = vid; return true;
  } catch (e) {
    _layViecCham = !!e?.cham;
    if (S.viec === vid && !(e?.cham && S.viecDataCua === vid)) { S.viecData = null; S.viecDataCua = null; }
    return false;
  }
}
/* B-13 vòng 3: lần lấy việc hỏng gần nhất là do CHẬM (quá hạn) hay lỗi thật; số lần lỗi thật liên tiếp theo việc */
let _layViecCham = false;
const _loiLayViec = {};
const LAY_VIEC_THU_LAI = 5;

/* ---------- TRÁI ---------- */
const dangChay = () => S.tq?.dong_co?.dang_chay || (S.tq?.dong_co?.viec_chay ? { [S.tq.dong_co.viec_chay]: { bat_dau: S.tq.dong_co.bat_dau } } : {});
const viecChay = (vid) => !!dangChay()[vid];
/* 1.2.23 (T1-09): việc đang CHỜ (lượt Claude, mạng, quá tải, đăng nhập, bản quyền, chỗ trống) — không còn tiến trình Claude nhưng vẫn
   là việc sống, tự làm tiếp, Dừng được. dong_co.trang_thai().dang_cho = {vid: {trang, den (epoch giây, 0 = không rõ), so_lan, ly_do, bat_dau}}. */
const dangCho = () => S.tq?.dong_co?.dang_cho || {};
const TEN_CHO = {
  cho_luot: ["Chờ lượt Claude", "tự làm tiếp khi tới giờ"], gioi_han_toc: ["Claude đang giới hạn tốc độ", "tự làm tiếp"],
  qua_tai: ["Claude đang quá tải", "tự thử lại"], cho_mang: ["Mất mạng", "tự làm tiếp khi có mạng"],
  cho_dang_nhap: ["Chờ đăng nhập Claude", "tự làm tiếp khi đăng nhập xong"], cho_ban_quyen: ["Chờ bản quyền", "tự làm tiếp khi bản quyền hợp lệ"],
  cho_lai: ["Lượt trước lỗi — chờ thử lại", "tự thử lại"], cho_cho: ["Chờ máy rảnh", "tự làm tiếp khi có chỗ"],
};
const TEN_CHO_NGAN = { cho_luot: "chờ lượt", gioi_han_toc: "chờ", qua_tai: "chờ", cho_mang: "mất mạng", cho_dang_nhap: "chờ đăng nhập", cho_ban_quyen: "chờ bản quyền", cho_lai: "chờ thử lại", cho_cho: "chờ máy" };
/** giây còn lại → "4 giờ 48 phút" / "12 phút" / "dưới 1 phút" / "2 ngày 3 giờ" */
function conLai(g) {
  g = Math.max(0, Math.round(+g || 0));
  if (g < 60) return "dưới 1 phút";
  const ngay = Math.floor(g / 86400), gio_ = Math.floor((g % 86400) / 3600), ph = Math.floor((g % 3600) / 60);
  if (ngay) return `${ngay} ngày${gio_ ? ` ${gio_} giờ` : ""}`;
  return gio_ ? `${gio_} giờ${ph ? ` ${ph} phút` : ""}` : `${ph} phút`;
}
/** epoch giây → "19:00" (hôm nay) hoặc "19:00 ngày 16/11" */
function gioDen(ts) {
  const d = new Date(ts * 1000), nay = new Date();
  const hom = d.getFullYear() === nay.getFullYear() && d.getMonth() === nay.getMonth() && d.getDate() === nay.getDate();
  return `${pad(d.getHours())}:${pad(d.getMinutes())}` + (hom ? "" : ` ngày ${d.getDate()}/${d.getMonth() + 1}`);
}
function tinhTrangMay(bs = {}) {
  bs = bs || {};
  const kq = bs.kq || [];
  const hong = kq.filter((x) => x.ok === false && x.bat_buoc !== false);
  const tuyChon = kq.filter((x) => x.ok === false && x.bat_buoc === false);
  const cham = bs.dang_sua || bs.dang_kiem ? "cho" : !kq.length ? "" : hong.length ? "xau" : "tot";
  const chu = bs.dang_sua ? "Đang tự sửa máy…" : bs.dang_kiem ? "Đang kiểm tra máy…" : !kq.length ? "Chưa kiểm tra máy"
    : hong.length ? `Máy: ${hong.length} chỗ cần sửa` : tuyChon.length ? `Máy ổn · ${tuyChon.length} mục tuỳ chọn` : `Máy ổn · ${kq.length}/${kq.length} mục`;
  return { kq, hong, tuyChon, cham, chu };
}
function veTrai() {
  const dc = S.tq.dong_co, dch = dangChay(), soChay = Object.keys(dch).length, chay = soChay > 0;
  const dcho = dangCho(), soCho = Object.keys(dcho).filter((v) => !dch[v]).length;
  const ds = $("#dsHoSo");
  ds.replaceChildren(...S.tq.ho_so.map((h) => {
    const chon = h.ten === S.hs;
    const viecHs = S.tatCa.filter((v) => v.ho_so === h.ten && !(v.loai === "dao_dien" && !v.so_tin));   // 1.4.2 (L01-14): chat Đạo diễn chỉ mở xem (chưa có tin) không tính, không hiện
    const hang = el("button", { class: "hs-hang" + (chon ? " chon" : ""), type: "button", onclick: () => chonHoSo(h.ten) },
      el("span", { class: "hs-o", style: laMau(h.mau) ? `background:${h.mau};color:${chuTren(h.mau)}` : "background:var(--nen-3);color:var(--chu-2)" }, viTat(h.kenh)),
      el("span", { class: "ten" }, h.kenh, el("span", { class: "phu" }, h.ten)),
      S.tatCa.some((v) => v.ho_so === h.ten && dch[v.id]) ? el("i", { class: "lam", title: "Claude đang làm" }) : el("span", { class: "dem" }, viecHs.length || ""));
    if (!chon) return hang;
    const vds = el("div", { class: "ds-viec" },
      viecHs.slice(0, 40).map((v) => el("button", { class: "viec-hang" + (v.id === S.viec && S.view === "chat" ? " chon" : ""), type: "button", title: v.ten, onclick: () => chonViec(v.id) },
        dch[v.id] ? el("i") : null, el("span", { class: "t" }, v.ten),
        v.cho && !dch[v.id] ? el("span", { class: "loai cho" }, "chờ bạn")
          : dcho[v.id] && !dch[v.id] ? el("span", { class: "loai", title: dcho[v.id].ly_do || "" }, TEN_CHO_NGAN[dcho[v.id].trang] || "đang chờ")   // 1.2.23 (T1-09)
          : v.loai === "hoc" ? el("span", { class: "loai" }, "học") : null)),
      el("button", { class: "them", type: "button", onclick: () => moHoSo() }, "Hồ sơ, gu, học từ video →"));
    return [hang, vds];
  }).flat());
  // chân: bản quyền + Claude Code
  const ht = S.tq.he_thong, bq = ht.ban_quyen || {};
  const dangKiemBQ = !bq.hop_le && bq.loai === "loi";                     // 1.2.23 (T1-13): chưa kiểm xong ≠ chưa kích hoạt
  $("#chamBQ").className = "cham " + (bq.hop_le ? "tot" : dangKiemBQ ? "cho" : "xau");
  $("#chuBQ").textContent = bq.hop_le ? `Bản quyền · ${chuBQ(bq.chu)}` : dangKiemBQ ? "Đang kiểm bản quyền…" : "Chưa kích hoạt bản quyền";
  $("#chamCL").className = "cham " + (dc.san_sang ? (chay ? "cho" : "tot") : (dc.da_kiem ? "xau" : ""));
  $("#chuCL").textContent = (dc.san_sang ? (chay ? `Claude đang làm ${soChay} việc` : "Claude sẵn sàng") : (dc.da_kiem ? dc.ly_do : "Đang kiểm tra Claude Code"))
    + (soCho ? ` · ${soCho} việc đang chờ` : "");                                 // 1.2.23 (T1-09): việc chờ lượt/mạng không biến mất
  $("#chuPB").textContent = ht.phien_ban || "—";                                  // 1.2.25: ô phiên bản riêng + nhãn «Có bản mới»
  $("#moiPB").hidden = !ht.cap_nhat?.co_moi;
  if (ht.cap_nhat?.co_moi) $("#moiPB").textContent = ht.cap_nhat.bat_buoc ? "Cần cập nhật" : "Có bản mới";
  // 1.2.21 (1h): ổ chứa dự án dưới ngưỡng cài đặt → dòng đỏ ở chân cột trái
  // 1.2.23 (B-11): dùng đúng ngưỡng khách đặt ở "Dọn khi ổ dự án trống dưới" (0 = tắt cảnh báo) — khớp khối Dung lượng
  const od = ht.o_dia || {}, ng_ = Number(ht.o_trong_toi_thieu_gb ?? 10), nguong = Number.isFinite(ng_) ? ng_ : 10;
  const thap = nguong > 0 && od.trong_gb != null && od.trong_gb < nguong;
  $("#dongO").hidden = !thap;
  if (thap) $("#chuO").textContent = `Ổ dự án chỉ còn ${od.trong_gb} GB — bấm để dọn`;
  const bs = S.tq.bac_si || {}, may = tinhTrangMay(bs);
  $("#chamMay").className = "cham " + may.cham;
  $("#chuMay").textContent = may.chu + (bs.dang_sua && bsSoMuc(bs) ? ` (${bsSoMuc(bs)})` : "");
}
const laMau = (x) => /^#[0-9a-f]{6}$/i.test(x || "");
/** 1.4.2 (V8-3): hồ sơ học mẫu / hồ sơ thử — không phải kênh thật của khách (gom riêng, không chọn sẵn khi mở app) */
function laHoSoMau(ma) {
  const h = (S.tq?.ho_so || []).find((x) => x.ten === ma); const kenh = String(h?.kenh || "");
  return /^(hoc|thu|test|demo)(-|$)/i.test(String(ma || "")) || /\((học|thử)\)\s*$/i.test(kenh) || /^phong cách .+\(học\)/i.test(kenh);
}
const mauCham = (x) => (laMau(x) ? x : "var(--chu-3)");     // chấm màu hồ sơ trên thẻ phiếu: hồ sơ chưa có màu → màu chữ phụ của giao diện
function chuTren(hex) {
  if (!laMau(hex)) return "var(--chu)";
  const r = parseInt(hex.slice(1, 3), 16), g = parseInt(hex.slice(3, 5), 16), b = parseInt(hex.slice(5, 7), 16);
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 > 0.55 ? "#141518" : "#fff";
}
function chonHoSo(ma) {
  if (ma === S.hs && S.view === "chat") return;
  S.hs = ma; nho.dat("hs", ma);
  const cuoi = S.tatCa.find((v) => v.ho_so === ma);
  S.view = "chat"; S.hsData = null;
  chonViec(cuoi?.id || null);
}
async function chonViec(id) {
  S.viec = id; nho.dat("viec", id || ""); S.view = "chat"; S.moNhom.clear();
  await layViec();
  datMau(hoSo(S.hs)?.mau);
  hienView(); veTrai(); veDauGiua(); veTroChuyen(); veDangLam(); veQuyTrinh();
  if (!id) $("#o").focus({ preventScroll: true });
}
async function viecMoi() {
  const nut = $("#nutViecMoi");
  if (nut.disabled) return;
  nut.disabled = true;
  try {
    if (!S.tq) await lay();
    if (!S.tq) throw new Error("Chưa kết nối được Studio. Vui lòng thử lại.");
    if (!S.tq.ho_so.length) { moTao(); return; }
    if (!hoSo(S.hs)) S.hs = S.tq.ho_so[0].ten;
    if (S.dinh.some((d) => d.xhr)) throw new Error("Đợi tải file xong rồi tạo việc mới.");
    const v = await api("/api/viec", { ho_so: S.hs });
    S.tatCa = [v, ...S.tatCa.filter((x) => x.id !== v.id)];
    // Giữ phần đang soạn để người dùng có thể chuyển nó sang việc mới.
    S.guiCho = false;
    await chonViec(v.id);
    o.focus();
    bao("Đã tạo việc mới — nhập yêu cầu hoặc thêm video để bắt đầu");
  } catch (e) { bao(e.message, true); }
  finally { nut.disabled = false; }
}
$("#nutViecMoi").addEventListener("click", viecMoi);
addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "n") { e.preventDefault(); viecMoi(); }
  if (e.key === "Escape") { $("#xemLon").hidden = true; if ($("#khung").classList.contains("kho-rong")) khoRong(false); }
});

/* ---------- GIỮA: đầu ---------- */
function hienView() {
  $("#troChuyen").hidden = S.view !== "chat";
  $("#hoSo").hidden = S.view !== "ho-so";
}
function veDauGiua() {
  const h = hoSo(S.hs);
  $("#dauKenh").textContent = h ? h.kenh : "Studio";
  const o = $("#dauTen");
  if (document.activeElement !== o) o.value = S.view === "ho-so" ? "Hồ sơ kênh" : (S.viecData?.ten || "Việc mới");
  o.disabled = S.view !== "chat" || !S.viec;
}
$("#dauTen").addEventListener("change", (e) => { if (S.viec) api(`/api/viec/${S.viec}/doi-ten`, { ten: e.target.value }).catch((x) => bao(x.message, true)); });
$("#dauTen").addEventListener("keydown", (e) => { if (e.key === "Enter") e.target.blur(); });
$("#nutXoaViec").addEventListener("click", () => {
  if (!S.viec) return;
  const ten = $("#dauTen").value || "đoạn chat này", d = $("#hopXoa");
  $("#xoaMo").textContent = `“${ten}” — đoạn chat bị xoá (Claude đang làm thì dừng). Không tích ô dưới thì video đã giao và thư mục dự án vẫn giữ nguyên.`;
  $("#xoaDuAn").checked = false;
  d.showModal();
});
$("#xoaHuy").addEventListener("click", () => $("#hopXoa").close("huy"));
$("#hopXoa form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const vid = S.viec, xoaDA = $("#xoaDuAn").checked; $("#hopXoa").close("ok");
  if (!vid) return;
  try {
    const r = await api(`/api/viec/${vid}/xoa`, { xoa_du_an: xoaDA });   // 1.2.21: xoá kèm thư mục dự án + bản tải lên + nhật ký + phiếu
    const dx = r.da_xoa;
    bao(dx ? `Đã xoá đoạn chat và ${(dx.xoa_mb / 1000).toFixed(1)} GB dữ liệu của việc (${dx.so_muc} mục${dx.loi?.length ? `, ${dx.loi.length} mục chưa xoá được` : ""})` : "Đã xoá đoạn chat");
    S.viec = null; S.moc = {}; await lay(); chonViec(null);
  } catch (x) { bao(x.message, true); }
});
$("#nutDung").addEventListener("click", () => api(`/api/viec/${S.viec}/dung`, {}).catch((x) => bao(x.message, true)));
$("#nutDung2").addEventListener("click", () => $("#nutDung").click());
$("#nutMoHoSo").addEventListener("click", () => (S.view === "ho-so" ? dongHoSo() : moHoSo()));
$("#nutPhai").addEventListener("click", () => {
  const k = $("#khung");
  if (k.classList.contains("kho-rong")) { khoRong(false); return; }
  if (innerWidth <= 1020) k.classList.toggle("mo-phai"); else { k.classList.toggle("an-phai"); nho.dat("anPhai", k.classList.contains("an-phai") ? "1" : ""); }
});
if (nho.lay("anPhai", "")) $("#khung").classList.add("an-phai");
// 1.4.2 (L01-19): ở ≤ 1020 px ngăn công cụ nổi đè (z-index 30) che cả nút «…» và không có đường đóng → nút ×, Esc, bấm ra ngoài
(() => {
  const k = $("#khung"), ph = $("#phai");
  if (!k || !ph) return;
  const dong = () => k.classList.remove("mo-phai");
  ph.prepend(el("button", { class: "phai-dong", type: "button", "aria-label": "Đóng thanh công cụ", title: "Đóng", onclick: dong }, "×"));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && innerWidth <= 1020 && k.classList.contains("mo-phai") && !document.querySelector("dialog[open]")) dong(); });
  document.addEventListener("pointerdown", (e) => {
    if (innerWidth > 1020 || !k.classList.contains("mo-phai")) return;
    if (e.target.closest("#phai, #nutPhai, dialog, .thong-bao")) return;
    dong();
  });
})();

function veBangBao() {
  const b = $("#bangBao"), ht = S.tq.he_thong, dc = S.tq.dong_co;
  let h = "", do_ = false;
  const bs = S.tq.bac_si || {}, hong = tinhTrangMay(bs).hong.filter((x) => x.sua_duoc);
  bsBaoKetThuc(bs);
  // 1.2.23 (T1-07 đợt 2): lượt tự sửa có TRẦN ở server (tran_giay — mạng chậm, cài venv có thể hơn một giờ) → hiện thật: đang sửa mục nào
  // (i/N), đã chạy bao lâu, tự dừng nếu quá bao lâu, có chặn gửi việc không (chan_gui), nút Huỷ (POST /api/bac-si/huy). Không hứa "vài phút".
  if (bs.dang_sua) {
    const chan = Array.isArray(bs.chan_gui) ? bs.chan_gui : [], dangHuy = !!S.bsHuy && S.bsHuy === (+bs.bat_dau || 1);
    h = `<p><b>Đang tự sửa máy…</b> ${esc(bsTienDoChu(bs))}.</p>`
      + `<p>${chan.length ? `Trong lúc sửa ${esc(chan.join(", "))}, chưa gửi việc dựng được — nội dung bạn gõ vẫn giữ trong ô soạn. ` : Array.isArray(bs.chan_gui) ? "Bạn vẫn gửi việc bình thường trong lúc này. " : ""}`
      + `Mạng chậm thì tải thư viện có thể lâu; quá giới hạn trên Studio tự dừng và báo lý do.</p>`
      + `<pre class="nhat-ky-sua">${esc((bs.log || []).slice(-8).join("\n") || "Bắt đầu…")}</pre>`
      + `<form id="formHuySua"><button class="nut"${dangHuy ? " disabled" : ""}>${dangHuy ? "Đang dừng…" : "Huỷ tự sửa"}</button></form>`;
  }
  else if (hong.length) { do_ = true; const kqc = bsKetQuaChu(bs); h = `<p><b>Máy còn ${hong.length} chỗ cần sửa</b> — ${hong.map((x) => esc(x.ten)).join(" · ")}.</p>${kqc ? `<p class="cn-loi">${esc(kqc)}</p>` : ""}<p>Bấm nút dưới, Studio tự cài và sửa giúp bạn (ffmpeg, thư viện Python, kho…). Không cần biết code.</p><form id="formSua"><button class="nut nut-chinh">Tự sửa tất cả</button></form>`; }
  // 1.2.23 (C-21): .venv thiếu thư viện kiểm chữ ký (cryptography) KHÔNG phải "gói bị sửa" — chỉ cần bác sĩ cài lại thư viện, không tải lại Studio
  else if (ht.ban_quyen && !ht.ban_quyen.hop_le && ht.ban_quyen.loai === "thieu-thu-vien") { do_ = true; h = `<p><b>Studio thiếu một thư viện cần để kiểm bản quyền</b> — ${esc(ht.ban_quyen.chu || "thiếu thư viện cryptography")}.</p><p>Không phải lỗi bản quyền, cũng không phải bộ cài bị sửa: bấm nút dưới, Studio tự cài lại thư viện (không cần tải lại Studio; hồ sơ kênh, bài đã học giữ nguyên).</p><form id="formSua"><button class="nut nut-chinh">Tự sửa tất cả</button></form>`; }
  else if (ht.ban_quyen && !ht.ban_quyen.hop_le && ht.ban_quyen.loai === "toan-ven") { do_ = true; h = `<p><b>Bộ cài đã bị thay đổi</b> — vì an toàn, Studio tạm khoá. ${esc(ht.ban_quyen.chu || "")}.</p><p>Hãy <b>cài lại Studio</b> từ link trong thư giao hàng (hồ sơ kênh, bài đã học của bạn được giữ nguyên), hoặc nhắn Zalo người bán.</p>`; }
  else if (ht.ban_quyen && !ht.ban_quyen.hop_le && ht.ban_quyen.loai === "het-han") { do_ = true; const link = esc(ht.ban_quyen.chu && /^https?:\/\//.test(ht.ban_quyen.chu) ? ht.ban_quyen.chu : "https://editvideo.genos.vn/studio/"); h = `<p><b>Gói tháng đã hết hạn</b> — gia hạn để chat/dựng tiếp. Hồ sơ kênh và bài đã học của bạn được giữ nguyên.</p><p><a class="nut nut-chinh" href="${link}" target="_blank" rel="noopener">Gia hạn ngay</a> &nbsp; <button class="nut" id="nutKiemLai" type="button">Tôi đã gia hạn — kiểm lại</button></p>`; }
  else if (ht.ban_quyen && !ht.ban_quyen.hop_le && ht.ban_quyen.loai === "dieu-khoan") { do_ = true; h = `<p><b>Cần đồng ý Điều khoản sử dụng</b> — Studio có điều khoản sử dụng mới. Đọc và bấm “Tôi đồng ý” để chat/dựng tiếp. Hồ sơ kênh và bài đã học của bạn được giữ nguyên.</p><form id="formDK"><button class="nut nut-chinh">Đọc điều khoản</button></form>`; if (!S.daMoDK) { S.daMoDK = true; setTimeout(() => hopDieuKhoan(dongYDieuKhoan), 400); } }
  // 1.2.23 (T1-13): server CHƯA kiểm xong bản quyền (máy bận / mạng chậm, chưa từng có kết quả rõ trong phiên) — KHÔNG phải "chưa kích hoạt":
  // không hiện ô nhập mã, nói rõ không cần nhập lại, Studio tự kiểm lại.
  else if (ht.ban_quyen && !ht.ban_quyen.hop_le && ht.ban_quyen.loai === "loi") h = `<p><b>Đang kiểm bản quyền…</b> Studio chưa kiểm xong (máy đang bận hoặc mạng chậm) và sẽ tự kiểm lại sau ít giây. <b>Không cần nhập lại mã.</b></p>${ht.ban_quyen.chu ? `<p>${esc(ht.ban_quyen.chu)}</p>` : ""}`;
  else if (ht.ban_quyen && !ht.ban_quyen.hop_le) { do_ = true; h = `<p><b>Chưa kích hoạt bản quyền</b> — chưa nhập mã thì chưa chat/dựng được. Nhập mã trong thư giao hàng (dạng EV123456-XXXX-XXXX-XXXX):</p><form id="formBQ"><input id="oBQ" placeholder="EV123456-XXXX-XXXX-XXXX" aria-label="Mã bản quyền"><button class="nut nut-chinh">Kích hoạt</button></form>`; }
  else if (!S.tq.ho_so.length) h = `<p><b>Chưa có hồ sơ kênh nào.</b> Mỗi kênh một hồ sơ (màu, font, gu). Bấm <b>Tạo hồ sơ kênh</b> ở cột trái để bắt đầu.</p>`;
  else if (!ht.da_cai) { do_ = true; h = `<p><b>Skill chưa cài xong.</b> Bấm nút dưới, Studio tự cài tiếp (môi trường Python, thư viện, kho) — không cần gõ lệnh.</p><form id="formSua"><button class="nut nut-chinh">Tự sửa máy</button></form><p>Nút không chạy? ${lenhCaiTay()}</p>`; }
  else if (dc.da_kiem && !dc.san_sang) { do_ = true; h = `<p><b>Claude chưa sẵn sàng</b> — ${esc(dc.ly_do)}.</p><p>Bấm nút dưới: Studio mở cửa sổ Claude (tự cài nếu máy chưa có). Đăng nhập bằng <b>đúng tài khoản Claude Pro/Max</b> của bạn — nếu trình duyệt không tự mở, chép link trong cửa sổ đó dán vào trình duyệt, bấm Authorize, chép mã về dán vào cửa sổ, Enter. Chỉ cần MỘT cửa sổ; đăng nhập xong cửa sổ tự đóng và Studio tự nhận sau khoảng 15 giây.</p><form id="formDN"><button class="nut nut-chinh">${/chưa có/.test(dc.ly_do) ? "Cài & đăng nhập Claude" : "Đăng nhập Claude"}</button></form>`; }
  else if (ht.cap_nhat?.co_moi) {
    const chay = !!dc.viec_chay, bb = !!ht.cap_nhat.bat_buoc;
    // 1.2.23 (T2-06/T2-07): MỘT lượt cập nhật mỗi lúc (tab này, tab khác, hoặc server báo đang cập nhật) — đang chạy thì nút khoá và nói rõ
    // đang tải (mạng chậm có thể nhiều phút, phần đã tải được giữ); có dòng tiến độ server gửi thì hiện; lượt trước hỏng thì câu lỗi ở lại.
    const cnd = cnDangChay(), td = cnTienDo();
    do_ = bb && !cnd;
    h = cnd
      ? `<p><b>Đang cập nhật lên bản ${esc(ht.cap_nhat.ban || "mới")}</b> — ${cnd === "tab" ? "" : "lượt cập nhật được bấm ở cửa sổ/tab khác. "}Studio đang tải gói rồi cài trong vài giây, xong tự mở lại. Mạng chậm có thể mất nhiều phút; phần đã tải được giữ — lỗi giữa chừng thì bấm lại sẽ tải tiếp từ chỗ dừng. Cứ để cửa sổ mở. <span id="cnGio"></span></p>${td ? `<p class="cn-tien-do">${esc(td)}</p>` : ""}<form id="formCN"><button class="nut nut-chinh" disabled>Đang cập nhật…</button></form>`
      : `<p><b>${bb ? "Bắt buộc cập nhật" : "Có bản mới"} ${esc(ht.cap_nhat.ban || "")}</b> — ${bb ? "Studio tạm khoá gửi việc tới khi lên bản mới (mọi máy phải dùng cùng một bản để người bán hỗ trợ được)." : "tính năng mới và bản sửa lỗi."} Hồ sơ kênh, bài đã học, cấu hình máy giữ nguyên.${chay ? " Claude đang làm việc: đợi xong rồi cập nhật." : ""}</p>${S.cn?.ket ? `<p class="cn-loi">Lần cập nhật trước chưa xong: ${esc(S.cn.ket)}</p>` : ""}<form id="formCN"><button class="nut nut-chinh"${chay ? " disabled" : ""}>Cập nhật ngay</button></form>`;
    if (bb && !chay && !cnd && !S.daBaoCN) { S.daBaoCN = true; setTimeout(hopEpCapNhat, 400); }   // 1.2.19 (Thêm 5): hộp thoại hiện hẳn giữa màn hình
  }
  // 1.2.23 (T1-14): nhật ký Studio (server.log) vừa không ghi được (ổ đầy) — thấp nhất, chỉ khi lỗi còn mới (≤ 10 phút)
  else if (+S.tq.nhat_ky?.loi > 0 && Date.now() / 1000 - (+S.tq.nhat_ky.luc || 0) < 600) h = `<p>${esc(chuNhatKy(S.tq.nhat_ky))}</p>`;
  if (S.choMoLai) { h = chuMoLai(); do_ = !!S.choMoLai.daBao; }   // 1.2.23 (T1-15): đang chờ Studio mở lại sau cập nhật
  b.hidden = !h; b.classList.toggle("do", do_);
  if (b.dataset.h !== h) {
    b.innerHTML = h; b.dataset.h = h;
    $("#formBQ")?.addEventListener("submit", kichHoat);
    $("#formDK")?.addEventListener("submit", (e) => { e.preventDefault(); hopDieuKhoan(dongYDieuKhoan); });
    $("#formSua")?.addEventListener("submit", tuSua);
    $("#formHuySua")?.addEventListener("submit", huySua);
    $("#formDN")?.addEventListener("submit", (e) => { e.preventDefault(); dangNhapClaude(); });
    $("#formCN")?.addEventListener("submit", capNhatNgay);
    $("#nutKiemLai")?.addEventListener("click", kiemLaiGiaHan);
  }
  if (S.view === "chat") { nutGui(); const o = $("#o"); if (o && khoaChat()) o.placeholder = lyDoKhoa(); }
}
/** 1.2.23 (B-10): lệnh cài tay đúng hệ máy (Studio chạy trên chính máy này nên hệ của trình duyệt = hệ của máy). Linux chưa hỗ trợ. */
function lenhCaiTay() {
  const he = String(navigator.userAgentData?.platform || navigator.platform || navigator.userAgent || "");
  if (/win/i.test(he)) return `Mở <b>PowerShell</b> rồi chạy: <code>py "$env:USERPROFILE\\.claude\\skills\\tro-ly-edit-video\\scripts\\cai_dat.py"</code> (máy chưa có lệnh <code>py</code> thì cài Python từ python.org trước).`;
  if (/mac/i.test(he)) return `Mở <b>Terminal</b> rồi chạy: <code>python3 ~/.claude/skills/tro-ly-edit-video/scripts/cai_dat.py</code>`;
  return "Studio hiện chỉ hỗ trợ Windows và macOS.";
}
async function tuSua(e) {
  e?.preventDefault?.();
  try {
    const r = await api("/api/bac-si/sua", {}); bao("Studio đang tự sửa máy");
    // 1.2.23 (T1-07 đợt 2): vẽ ngay khung tiến độ (lượt mới: chưa có kết quả, trần do server trả) — vòng tong-quan sau sẽ thay bằng số thật
    S.tq.bac_si = { ...(S.tq.bac_si || {}), dang_sua: true, log: [], tien_do: {}, ket_qua: "", chan_gui: null,   // null = server chưa báo có chặn gửi không
      bat_dau: Date.now() / 1000, tran_giay: +r?.tran_giay || 0 };
    veBangBao();
  }
  catch (x) { bao(x.message, true); }
}
/* ---------- 1.2.23 (T1-07 đợt 2): lượt tự sửa máy — số thật từ /api/tong-quan › bac_si:
   tien_do {xong, tong, dang}, bat_dau (giây, đồng hồ của chính máy này), tran_giay (server tự dừng khi quá), chan_gui (mục đang sửa mà việc
   dựng cần → server từ chối gửi việc), ket_qua (xong | dung | huy | loi — lượt gần nhất). ---------- */
function thoiLuongChu(giay) {
  const p = Math.floor(Math.max(0, +giay || 0) / 60);
  if (p < 1) return "dưới 1 phút";
  return p < 60 ? `${p} phút` : `${Math.floor(p / 60)} giờ${p % 60 ? ` ${p % 60} phút` : ""}`;
}
/** "mục i/N" của lượt đang sửa ("" khi server chưa biết tổng) */
function bsSoMuc(bs) {
  const td = bs?.tien_do || {}, tong = Math.floor(+td.tong || 0);
  if (tong < 1) return "";
  return `mục ${Math.min(Math.max(0, Math.floor(+td.xong || 0)) + 1, tong)}/${tong}`;
}
/** một câu: đang sửa gì (mục i/N) · đã chạy bao lâu · tự dừng nếu quá bao lâu */
function bsTienDoChu(bs) {
  const td = bs?.tien_do || {}, so = bsSoMuc(bs), bd = +bs?.bat_dau || 0, tran = +bs?.tran_giay || 0;
  return (td.dang ? `Đang sửa: ${td.dang}` : "Đang kiểm máy và chuẩn bị sửa") + (so ? ` (${so})` : "")
    + (bd ? ` · đã chạy ${thoiLuongChu(Date.now() / 1000 - bd)}` : "");
}
/** một dòng kết quả lượt sửa gần nhất khi lượt đó KHÔNG xong trọn (dung / huy / loi) — "" khi đang sửa, chưa sửa lần nào hoặc xong */
function bsKetQuaChu(bs) {
  const kq = bs?.ket_qua;
  if (!bs || bs.dang_sua || !kq || kq === "xong") return "";
  const dau = kq === "huy" ? "Lượt tự sửa vừa rồi đã được huỷ" : kq === "dung" ? "Lượt tự sửa vừa rồi đã tự dừng" : "Lượt tự sửa vừa rồi gặp lỗi";
  const log = (bs.log || []).map(String);
  const dong = [...log].reverse().find((x) => /Đã dừng tự sửa|kết thúc bất thường|Không chạy được tự sửa/.test(x))
    || [...log].reverse().find((x) => /^\s*✗/.test(x)) || "";
  const ct = dong.replace(/^\s*✗\s*/, "").trim();
  return ct ? `${dau}: ${ct}` : `${dau} — bấm «Tự sửa máy» để thử lại.`;
}
/** lượt sửa vừa kết thúc (đang → không) → báo MỘT lần theo ket_qua; mở trang khi lượt đã xong từ trước thì không báo */
function bsBaoKetThuc(bs) {
  const dang = !!bs.dang_sua, bd = +bs.bat_dau || 0;
  if (S.bsDang && !dang && bd && S.bsDaBao !== bd) {
    S.bsDaBao = bd;
    const c = bsKetQuaChu(bs);
    if (c) bao(c, true); else if (bs.ket_qua === "xong") bao("Studio đã tự sửa máy xong");
  }
  if (!dang) S.bsHuy = 0;
  S.bsDang = dang;
}
async function huySua(e) {
  e?.preventDefault?.();
  const bs = S.tq?.bac_si || {}, luot = +bs.bat_dau || 1;
  if (!bs.dang_sua || S.bsHuy === luot) return;                          // không có lượt đang chạy / đã bấm huỷ lượt này
  if (!confirm("Dừng tự sửa máy? Studio dừng mọi tiến trình cài đang chạy; mục chưa xong sẽ được kiểm lại và bạn có thể bấm «Tự sửa máy» sau.")) return;
  S.bsHuy = luot; veBangBao();
  try {
    const r = await api("/api/bac-si/huy", {});
    bao(r?.ok ? "Đang dừng tự sửa máy…" : "Lượt tự sửa đã kết thúc trước khi huỷ");
  } catch (x) { S.bsHuy = 0; bao(x.message, true); }
  veBangBao(); if ($("#hopHT")?.open) veHeThong();
}
async function kiemLaiGiaHan(e) {
  const nut = e.target; nut.disabled = true; nut.textContent = "Đang kiểm…";
  try { const r = await api("/api/nhip", {}); bao(r.ok ? "Đã gia hạn — mời bạn tiếp tục" : "Chưa thấy gia hạn, thử lại sau ít phút", !r.ok); lay(); }
  catch (x) { bao(x.message, true); }
  nut.disabled = false; nut.textContent = "Tôi đã gia hạn — kiểm lại";
}
/* 1.2.22: Điều khoản sử dụng — phải cuộn đọc hết + tích ô mới bấm được "Tôi đồng ý"; máy chủ ghi nhận (mã, máy, phiên bản, IP, giờ) */
function mdDieuKhoan(txt) {
  return txt.split(/\r?\n/).filter((d) => d.trim() && !/^phien_ban:/.test(d)).map((d) => {
    const b = (x) => esc(x).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    if (d.startsWith("# ")) return `<h3>${b(d.slice(2))}</h3>`;
    if (d.startsWith("## ")) return `<h4>${b(d.slice(3))}</h4>`;
    return `<p>${b(d)}</p>`;
  }).join("");
}
async function hopDieuKhoan(khiDongY, chiXem) {
  let dk;
  try { dk = await api("/api/dieu-khoan"); } catch (x) { bao(x.message, true); return; }
  let d = $("#hopDK");
  if (!d) { d = el("dialog", { class: "hop hop-dk", id: "hopDK" }); document.body.appendChild(d); }
  const than = el("div", { class: "dk-than", tabindex: "0" }); than.innerHTML = mdDieuKhoan(dk.noi_dung || "Thiếu tệp điều khoản — cài lại Studio.");
  const o = el("input", { type: "checkbox", disabled: true });
  const nhan = el("label", { class: "dk-nhan" }, o, el("span", {}, "Tôi đã đọc, hiểu và đồng ý toàn bộ Điều khoản sử dụng"));
  const goi = el("p", { class: "hop-mo dk-goi" }, "Cuộn xuống cuối để đọc hết điều khoản.");
  const nut = el("button", { class: "nut nut-chinh", type: "button", disabled: true }, "Tôi đồng ý");
  const xong = () => { if (than.scrollTop + than.clientHeight >= than.scrollHeight - 8) { o.disabled = false; goi.textContent = dk.da_dong_y ? "Bạn đã đồng ý phiên bản này." : "Tích ô bên dưới để đồng ý."; } };
  than.addEventListener("scroll", xong);
  o.addEventListener("change", () => { nut.disabled = !o.checked; });
  nut.addEventListener("click", async () => { nut.disabled = true; nut.textContent = "Đang ghi nhận…"; const ok = await khiDongY(); nut.textContent = "Tôi đồng ý"; if (ok) d.close(); else nut.disabled = !o.checked; });
  d.replaceChildren(el("h2", {}, "Điều khoản sử dụng"), el("p", { class: "hop-mo" }, `Phiên bản ${dk.phien_ban || "?"} · đọc kỹ trước khi sử dụng Studio`), than, goi,
    chiXem ? null : nhan,
    el("div", { class: "hop-chan" }, el("button", { class: "nut nut-phu", type: "button", onclick: () => d.close() }, chiXem ? "Đóng" : "Không đồng ý"), chiXem ? null : nut));
  if (!d.open) d.showModal();
  setTimeout(xong, 50);
}
async function dongYDieuKhoan() {
  try { const r = await api("/api/dong-y-dieu-khoan", { dong_y: true }); bao(r.ok ? "Đã ghi nhận đồng ý điều khoản" : (r.chu || "Chưa ghi nhận được"), !r.ok); lay(); return !!r.ok; }
  catch (x) { bao(x.message, true); return false; }
}
async function kichHoat(e) {
  e.preventDefault();
  const o = e.target.querySelector("input"), ma = o.value.trim(); if (!ma) return;
  const nut = e.target.querySelector("button");
  hopDieuKhoan(async () => {
    nut.disabled = true; nut.textContent = "Đang kích hoạt…";
    let ok = false;
    try {
      const r = await api("/api/kich-hoat", { ma, dong_y: true }); ok = !!r.ok;
      bao(r.ok ? "Đã kích hoạt bản quyền" : (r.chu || "Không kích hoạt được").split("\n").pop(), !r.ok);
      lay(); if ($("#hopHT").open) veHeThong();
    } catch (x) { bao(x.message, true); }
    nut.disabled = false; nut.textContent = "Kích hoạt";
    return ok;
  });
}

/** "còn 6 ngày" là hạn của thẻ xác nhận (tự gia hạn), không phải hạn bản quyền → chỉ nói khi thật sự sắp hết */
function chuBQ(c) { const m = /còn\s+(\d+)\s+ngày/.exec(c || ""); return m && +m[1] >= 2 ? "đang hoạt động" : (c || ""); }
/* ---------- 1.2.23 (T2-06/T2-07): cập nhật — MỘT lượt mỗi lúc, có hạn, câu lỗi ở lại; (T1-15) chờ Studio mở lại có trần ----------
   Ba nút (bảng trên cùng, hộp "bắt buộc cập nhật", Hệ thống → Cài bản mới) cùng đi qua capNhatNgay. Đang chạy ở tab này (S.cn.luc),
   ở tab khác cùng máy (localStorage "cnLuc", tự hết hạn / hết hiệu lực khi phiên bản đã đổi), hoặc server báo
   (he_thong.cap_nhat.dang_cap_nhat — nếu server có) → không khởi chạy lượt mới. cap_nhat.py có khoá riêng (mã 75 "ĐANG CẬP NHẬT
   (lượt khác)") nên lượt trùng lọt qua cũng không phá cài đặt; giao diện chỉ nói rõ thay vì báo "lỗi". */
const CN_HAN = 31 * 60 * 1000;                     // > trần 30 phút của server cho cap_nhat.py cai — không chờ vô hạn
function cnDangChay() {
  if (S.cn?.luc) return "tab";
  const cn = S.tq?.he_thong?.cap_nhat || {};
  if (cn.dang_cap_nhat) return "may";
  let m = null; try { m = JSON.parse(nho.lay("cnLuc", "") || "null"); } catch { m = null; }
  if (m && +m.luc && Date.now() - m.luc < CN_HAN && (!m.ban || m.ban === (S.tq?.he_thong?.phien_ban || m.ban))) return "tab_khac";
  return "";
}
/** dòng tiến độ server gửi (nếu có): he_thong.cap_nhat.tien_do — chuỗi "TẢI x/y MB · …" hoặc {chu} */
function cnTienDo() {
  const t = S.tq?.he_thong?.cap_nhat?.tien_do;
  return typeof t === "string" ? t : (t && typeof t === "object" ? String(t.chu || "") : "");
}
async function capNhatNgay(e) {
  e?.preventDefault?.();
  const dang = cnDangChay();
  if (dang) { bao(dang === "tab" ? "Đang cập nhật — đợi lượt này xong, Studio tự mở lại." : "Đang có một lượt cập nhật ở cửa sổ/tab khác — đợi nó xong, Studio tự mở lại.", true); return null; }
  if (S.tq?.dong_co?.viec_chay) { bao("Claude đang làm việc — đợi xong (hoặc bấm Dừng) rồi cập nhật.", true); return null; }
  S.cn = { luc: Date.now(), ket: "" };
  nho.dat("cnLuc", JSON.stringify({ luc: S.cn.luc, ban: S.tq?.he_thong?.phien_ban || "" }));
  const gio = () => { const g = $("#cnGio"); if (g && S.cn.luc) g.textContent = `Đã chạy ${mmss(Math.floor((Date.now() - S.cn.luc) / 1000))}.`; };
  const tick = setInterval(gio, 1000);
  if (S.tq) veBangBao();
  gio();
  let r = null, loi = "";
  try { r = await api("/api/cap-nhat/cai", {}, { han: CN_HAN }); }
  catch (x) { loi = x?.cham ? `Studio chưa trả lời sau ${Math.round(CN_HAN / 60000)} phút. Phần đã tải được giữ — bấm Cập nhật lại sẽ tải tiếp từ chỗ dừng.` : x.message; }
  finally { clearInterval(tick); S.cn.luc = 0; nho.dat("cnLuc", ""); }
  if (r?.khoi_dong_lai) {
    bao("Đã cập nhật — Studio đang mở lại bằng bản mới…");
    choStudioMoLai("cập nhật");
    return r;
  }
  const khac = /ĐANG CẬP NHẬT \(lượt khác\)/.test(String(r?.chu || ""));   // cap_nhat.py mã 75: lượt khác đang giữ khoá — không phải lỗi
  if (r) {
    const chu = String(r.chu || "");
    if (khac) loi = "Một lượt cập nhật khác đang chạy (cửa sổ/tab khác hoặc lần bấm trước) — đợi nó xong, Studio tự mở lại. Không cần bấm lại.";
    else loi = (chu.trim().split("\n").pop() || "").replace(/^DỪNG:\s*/, "") || (r.ok ? "" : "Không cập nhật được");
  }
  S.cn.ket = r?.ok || khac ? "" : loi;
  if (loi) bao(loi, !r?.ok && !khac);
  if (S.tq) veBangBao();
  return r;
}
/* 1.2.23 (T1-15 phần d): sau "Cập nhật ngay" / khởi động lại, đợi Studio mới trả lời ping rồi tải lại trang — CÓ TRẦN: quá 90 giây
   chưa lên thì nói rõ cách mở lại (lối tắt Desktop); trang vẫn thử tiếp (thưa hơn) và tự tải lại khi Studio lên. Chỉ nhận đúng ping của
   Studio ({app}), không nhận nhầm app khác chiếm cổng; server cũ còn trả lời trong mấy giây đầu thì chưa tải lại (đợi mất kết nối /
   phiên bản đổi / quá 20 giây). */
const CHO_MO_LAI = 90000;
function choStudioMoLai(viec) {
  if (S.choMoLai) return;
  const c = S.choMoLai = { tu: Date.now(), viec: viec || "khởi động lại", matKN: false, daBao: false, ban: S.tq?.he_thong?.phien_ban || "" };
  if (S.tq) veBangBao();
  const thu = async () => {
    if (S.choMoLai !== c) return;
    const qua = Date.now() - c.tu;
    try {
      const r = await api("/api/ping", undefined, { han: 4000 });
      if (r && r.app && (c.matKN || (r.ban && r.ban !== c.ban) || qua > 20000)) { c.xong = true; location.reload(); return; }
    } catch { c.matKN = true; }
    if (qua > CHO_MO_LAI && !c.daBao) {
      c.daBao = true;
      if (S.tq) veBangBao(); else { const b = $("#bangBao"); b.innerHTML = chuMoLai(); b.dataset.h = b.innerHTML; b.hidden = false; }
    }
    setTimeout(thu, qua > CHO_MO_LAI ? 5000 : 1500);
  };
  setTimeout(thu, 3500);
}
function chuMoLai() {
  const c = S.choMoLai || {};
  if (!c.daBao) return `<p><b>Studio đang mở lại sau ${esc(c.viec || "khởi động lại")}…</b> Thường dưới 1 phút. Cứ để cửa sổ này mở — Studio lên là trang tự tải lại.</p>`;
  return `<p><b>Studio chưa mở lại được sau ${Math.round(CHO_MO_LAI / 1000)} giây.</b> Bấm lối tắt <b>Studio</b> trên Desktop để mở lại (máy Mac: mở Studio trong Launchpad / Ứng dụng). Nếu hiện hộp thoại lỗi, chụp màn hình gửi người bán. Trang này vẫn tự thử nối lại — Studio lên là tự tải lại.</p>`;
}
async function dangNhapClaude(e) {
  if (S.dnLuc && Date.now() - S.dnLuc < 60000) { bao("Cửa sổ đăng nhập Claude đang mở — làm xong trong cửa sổ đó, Studio tự nhận."); return; }   // 1.2.22: chặn bấm lặp
  S.dnLuc = Date.now();
  try { const r = await api("/api/claude/dang-nhap", {}); bao(r.chu || (r.co_san ? "Đã mở cửa sổ đăng nhập Claude" : "Đang cài Claude Code trong cửa sổ mới, xong sẽ tới bước đăng nhập"), !r.ok); }
  catch (x) { bao(x.message, true); S.dnLuc = 0; }
}

/* ---------- GIỮA: trò chuyện ---------- */
function md(s) {
  const dong = esc(s).split("\n"); const ra = []; let ds = null, bang = null;
  const inl = (t) => t.replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  const dongDs = () => { if (ds) { ra.push(`<${ds.t}>${ds.i.map((x) => `<li>${inl(x)}</li>`).join("")}</${ds.t}>`); ds = null; } };
  const dongBang = () => { if (bang) { ra.push("<table>" + bang.filter((r) => !/^\s*\|?\s*:?-{2,}/.test(r)).map((r) => "<tr>" + r.replace(/^\||\|$/g, "").split("|").map((c) => `<td>${inl(c.trim())}</td>`).join("") + "</tr>").join("") + "</table>"); bang = null; } };
  for (const l of dong) {
    let m;
    if (/^\s*\|.*\|\s*$/.test(l)) { dongDs(); (bang ||= []).push(l.trim()); continue; } else dongBang();
    if ((m = l.match(/^\s*[-*•]\s+(.*)/))) { if (ds?.t !== "ul") { dongDs(); ds = { t: "ul", i: [] }; } ds.i.push(m[1]); continue; }
    if ((m = l.match(/^\s*\d+[.)]\s+(.*)/))) { if (ds?.t !== "ol") { dongDs(); ds = { t: "ol", i: [] }; } ds.i.push(m[1]); continue; }
    dongDs();
    if ((m = l.match(/^#{1,4}\s+(.*)/))) { ra.push(`<h3>${inl(m[1])}</h3>`); continue; }
    if (l.trim()) ra.push(`<p>${inl(l)}</p>`);
  }
  dongDs(); dongBang();
  return ra.join("");
}
function chuLoiDeDoc(noiDung) {
  const chu = String(noiDung ?? "");
  const loi522 = /\bAPI\s+Error\s*:\s*522\b|\bHTTP\s*(?:Error\s*)?[:=]?\s*522\b|["'](?:status|status_code|statusCode)["']\s*:\s*(?:522(?=\s*[,}])|["']522["'])/i.test(chu);
  return loi522 ? "Máy chủ API đang dùng không phản hồi (HTTP 522). Chờ máy chủ hoạt động lại rồi thử tiếp." : chu;
}
function theLoi(t) {
  const goc = String(t.noi_dung ?? ""), gon = chuLoiDeDoc(goc);
  if (gon === goc) return el("div", { class: "tin-loi" }, goc);
  return el("div", { class: "tin-loi", style: "overflow-wrap:anywhere" }, el("p", {}, gon),
    el("details", {}, el("summary", {}, "Chi tiết kỹ thuật"),
      el("pre", { style: "white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%" }, goc)));
}
function veTroChuyen() {
  hienView();
  const tc = $("#troChuyen"), h = hoSo(S.hs);
  // trong mỗi lượt (giữa hai tin người dùng), thẻ video đã giao được dời xuống cuối — chỗ mắt người dùng đang nhìn
  const tin = [];
  let luot = [];
  const dongLuot = () => { tin.push(...luot.filter((t) => t.vai !== "video"), ...luot.filter((t) => t.vai === "video")); luot = []; };
  for (const t of S.viecData?.tin || []) { if (t.vai === "nguoi_dung") { dongLuot(); tin.push(t); } else luot.push(t); }
  dongLuot();
  // việc rất dài: chỉ vẽ ~300 tin gần nhất để khung chat không nặng khi đang dựng (giữ phần mắt đang nhìn)
  let luoc = 0;
  if (tin.length > 320) { luoc = tin.length - 300; tin.splice(0, luoc); }
  const trong = !tin.length;
  tc.classList.toggle("trong", trong);
  $("#chao").hidden = !trong; $("#goiY").hidden = !trong || !h;
  if (trong) {
    $("#chaoMau").style.background = h?.mau || "var(--chu-3)";
    $("#chaoChu").textContent = h ? `Dựng gì cho ${h.kenh}?` : "Tạo hồ sơ kênh đầu tiên";
    $("#chaoPhu").textContent = h ? "Thả video quay thô vào đây, nói cảm giác bạn muốn người xem có. Gõ /review, /sanpham… hoặc bấm Phong cách để chọn nhanh. Claude làm 3 phần: Đọc · Tư duy · Dựng (máy tự kiểm luật, tự sửa), bạn theo dõi phiếu ở bên phải." : "Mỗi kênh một hồ sơ riêng: màu, font, gu, góp ý. Bấm “Tạo hồ sơ kênh” ở cột trái.";
  }
  $("#soan").hidden = !h;
  dgCapNhat();
  const cuon = $("#cuon"), sat = cuon.scrollHeight - cuon.scrollTop - cuon.clientHeight < 120;
  const nut = [];
  if (luoc) nut.push(el("div", { class: "tin-ht" }, `(đã ẩn ${luoc} dòng cũ cho nhẹ — việc vẫn đủ)`));
  for (let i = 0; i < tin.length; i++) {
    const t = tin[i];
    if (t.vai === "cong_cu") {
      const nhom = []; const dau = i;
      while (i < tin.length && tin[i].vai === "cong_cu") nhom.push(tin[i++]);
      i--;
      const cuoi = i === tin.length - 1 && viecChay(S.viec);
      const mo = S.moNhom.has(dau);
      nut.push(el("div", { class: "nhom-cc" + (mo ? " mo" : "") },
        el("button", { type: "button", onclick: (e) => { S.moNhom.has(dau) ? S.moNhom.delete(dau) : S.moNhom.add(dau); e.currentTarget.parentElement.classList.toggle("mo"); } },
          el("svg", { viewBox: "0 0 24 24", html: '<path d="M9 6l6 6-6 6"/>' }),
          cuoi ? nhom[nhom.length - 1].noi_dung : `${nhom.length} thao tác công cụ`),
        el("ol", {}, nhom.map((x) => el("li", {}, x.noi_dung)))));
      continue;
    }
    if (t.vai === "nguoi_dung") {
      const dinh = [...(t.tep || []).map((x) => el("span", { class: "dinh" }, el("b", {}, "video"), el("span", {}, x))),
        ...(t.mau || []).map((x) => el("span", { class: "dinh dinh-mau" }, el("b", {}, "video mẫu"), el("span", {}, x))),
        ...(t.anh || []).map((x) => el("span", { class: "dinh" }, el("b", {}, "ảnh"), el("span", {}, x))),
        ...(t.am || []).map((x) => el("span", { class: "dinh" }, el("b", {}, "âm thanh"), el("span", {}, x))),
        ...(t.tai_lieu || []).map((x) => el("span", { class: "dinh" }, el("b", {}, "kịch bản"), el("span", {}, x))),
        ...(t.thu_muc || []).map((x) => el("span", { class: "dinh" }, el("b", {}, "thư mục"), el("span", {}, x))),
        ...(t.giong || []).map((x) => el("span", { class: "dinh" }, el("b", {}, "giọng"), el("span", {}, x))),
        ...(t.kho || []).map((x) => el("span", { class: "dinh" }, el("b", {}, x.loai), el("span", {}, x.ten))),
        ...(t.links || []).map((x) => el("span", { class: "dinh" }, el("b", {}, "link"), el("span", {}, x)))];
      nut.push(el("div", { class: "tin-nguoi" }, t.noi_dung || "", dinh.length ? el("div", { class: "dinh-ds" }, dinh) : null));
    } else if (t.vai === "claude") nut.push(el("div", { class: "tin-claude", html: md(t.noi_dung) }));
    else if (t.vai === "hoi") nut.push(theHoi(t, !tin.slice(i + 1).some((x) => x.vai === "nguoi_dung")));
    else if (t.vai === "loi") nut.push(theLoi(t));
    else if (t.vai === "he_thong") nut.push(el("div", { class: "tin-ht" }, t.noi_dung));
    else if (t.vai === "video") nut.push(theVideo(t));
    else if (t.vai === "anh") nut.push(el("div", {}, t.noi_dung ? el("p", { class: "tin-ht", style: "text-align:left" }, t.noi_dung) : null,
      el("div", { class: "luoi-anh-tin" }, (t.anh || []).map((a) => el("button", { type: "button", onclick: () => xemLon(media(a)) }, el("img", { src: media(a), loading: "lazy", alt: tenFile(a) }))))));
  }
  $("#dsTin").replaceChildren(...nut);
  const cho = !!S.viecData?.cho_tra_loi && !viecChay(S.viec);
  $("#choTL").hidden = !cho; $("#soan").classList.toggle("cho", cho);
  o.placeholder = khoaChat() ? lyDoKhoa() : cho ? "Trả lời Claude…" : goiYSoan();
  if (sat || S.cuonDuoi) { cuon.scrollTop = cuon.scrollHeight; S.cuonDuoi = false; }
  nutGui();
}
function theHoi(t, conMo) {
  // 1.2.23 (T1-10): đang gửi / đang đợi tải tệp để gửi tin trước → không đụng ô soạn, nói rõ; chữ khách gõ dở không bao giờ mất
  const tra = async (c) => {
    if (S.dangGui || S.guiCho) { bao(S.dangGui ? "Đang gửi tin trước — gửi xong rồi bấm lại lựa chọn này." : "Đang đợi tải tệp xong để gửi tin trước — gửi xong rồi bấm lại lựa chọn này.", true); return; }
    const nhap = o.value;
    if (nhap.trim() && S.dinh.some((d) => d.xhr)) { bao("Tệp đang tải lên và ô soạn đang có chữ — đợi tải xong rồi bấm lại lựa chọn này (hoặc gõ câu trả lời rồi gửi).", true); return; }
    o.value = c; tuCao();
    const xong = await gui();
    if (S.guiCho) return;                                          // lựa chọn sẽ tự gửi cùng tệp khi tải xong (ô soạn trước đó trống)
    // đã gửi xong → trả lại chữ gõ dở; gửi hỏng/bị chặn → trả lại chữ gõ dở nếu có (không thì để lựa chọn trong ô để bấm Gửi lại)
    if ((xong && !o.value) || (!xong && o.value === c && nhap.trim())) {
      o.value = nhap; tuCao(); nutGui();
      if (xong && nhap.trim() && nhap.trim() !== c) bao("Đã gửi lựa chọn. Chữ bạn đang gõ dở vẫn giữ trong ô.");
    }
  };
  return el("div", { class: "the-hoi" + (conMo ? " mo" : "") },
    el("p", { class: "nhan-muc" }, conMo ? "Claude đang hỏi bạn" : "Claude đã hỏi"),
    el("div", { class: "cau", html: md(t.noi_dung) }),
    (t.lua_chon || []).length ? el("div", { class: "lc" }, t.lua_chon.map((c) => el("button", { class: "nut " + (conMo ? "nut-phu" : "nut-nho"), type: "button", disabled: !conMo, onclick: () => tra(c) }, c))) : null,
    conMo ? el("p", { class: "goi-y" }, (t.lua_chon || []).length ? "Bấm một lựa chọn, hoặc gõ câu trả lời của bạn ở ô bên dưới." : "Gõ câu trả lời ở ô bên dưới rồi Enter.") : null);
}
function theMat(t) {
  const o_ = el("div", { class: "the-mat" },
    el("p", {}, "Không thấy tệp video ở ", el("code", {}, t.tep || "?"), ". Có thể thư mục đã được dời, đổi tên hoặc xoá."),
    el("button", { class: "nut nut-phu", type: "button", onclick: async (e) => {
      const b = e.currentTarget; b.disabled = true;
      try {
        const r = await api("/api/chon-tep", { loai: "thu-muc" });
        const tm = (r.tep || [])[0]; if (!tm) { b.disabled = false; return; }
        const k = await api(`/api/viec/${encodeURIComponent(S.viec)}/tim-lai`, { thu_muc: tm });
        if (k.so) { bao(`Đã nối lại ${k.so} tệp`); if (k.viec) { S.viecData = k.viec; veTroChuyen(); } }
        else { bao("Không thấy tệp cùng tên trong thư mục đó (đã tìm 3 tầng con).", true); b.disabled = false; }
      } catch (x) { bao(x.message || String(x), true); b.disabled = false; }
    } }, "Chỉ chỗ mới…"));
  return o_;
}
function theVideo(t) {
  // 1.3.0: video to hơn; nút CHÍNH = «Trình chỉnh sửa» (việc khách hay làm nhất sau khi nhận video), «Mở thư mục» là nút viền
  return el("div", { class: "the-video", "data-tep": t.tep },
    t.da_don ? el("p", { class: "goi-y" }, "Bản này đã bị dọn: Studio chỉ giữ 6 bản giao gần nhất của mỗi video.")   // 1.4.0 (rà soát, nhỏ 2)
      : el("video", { src: media(t.tep), controls: true, preload: "metadata", playsinline: true,
          // 1.4.2 (5.3 / L09-4 / 7.10): tệp đã dời / xoá → nói rõ + nút chỉ chỗ mới, không để trình phát hỏng không lời
          onerror: (e) => { const v_ = e.target; if (v_.dataset.bao) return; v_.dataset.bao = "1"; v_.replaceWith(theMat(t)); } }),
    el("div", { class: "tt" },
      el("div", { class: "tt-dau" }, el("span", { class: "chip-tt xong" }, el("i"), "Đã giao"), el("span", { class: "ten", title: tenFile(t.tep) }, tenGon(t.tep))),
      t.bia ? el("button", { class: "bia", type: "button", style: `background-image:url("${media(t.bia)}")`, onclick: () => xemLon(media(t.bia)), "aria-label": "Xem ảnh bìa" }) : null,
      t.noi_dung ? el("div", { class: "tin-claude", html: md(t.noi_dung) }) : null,
      el("div", { class: "nut-ds" },
        // 1.3.0: bỏ xuất CapCut — sửa tay ngay trong Studio (trình chỉnh sửa mở đúng dự án của video này)
        el("button", { class: "nut nut-chinh", type: "button", title: "Mở trình chỉnh sửa: kéo thả, sửa chữ, lớp, cắt theo lời thoại",
          onclick: () => moBienTap(t) }, ic("sua"), "Trình chỉnh sửa"),
        el("button", { class: "nut nut-phu", type: "button", onclick: () => api("/api/mo-thu-muc", { p: t.thu_muc || t.tep }).catch((x) => bao(x.message, true)) }, ic("thu_muc"), "Mở thư mục"))));
}
// 1.3.0: trình chỉnh sửa mở NGAY TRONG màn hình Studio (lớp phủ toàn màn hình), không mở tab mới
function moKhungBienTap(url) {
  let k = document.getElementById("khungBienTap");
  if (!k) {
    k = el("div", { id: "khungBienTap", class: "khung-bien-tap" },
      el("div", { class: "kbt-cho" }, el("i"), el("span", {}, "Đang mở trình chỉnh sửa…")),
      el("iframe", { title: "Trình chỉnh sửa", allow: "autoplay; fullscreen" }));
    document.body.appendChild(k);
    addEventListener("message", (e) => {
      if (e.origin !== location.origin || !e.data) return;
      if (e.data.loai === "dong-bien-tap") dongKhungBienTap();
      if (e.data.loai === "bien-tap-san-sang") document.getElementById("khungBienTap")?.classList.add("san-sang");
    });
    addEventListener("keydown", (e) => { if (e.key === "Escape" && document.getElementById("khungBienTap")?.classList.contains("mo") && document.activeElement?.tagName !== "IFRAME") dongKhungBienTap(); });
  }
  clearTimeout(k._h); k.classList.remove("san-sang");
  k.querySelector("iframe").src = url;
  void k.offsetWidth; k.classList.add("mo");                        // ép tính bố cục trước → hiệu ứng mờ dần chạy cả khi khung chưa vẽ lần nào
}
function dongKhungBienTap() {
  const k = document.getElementById("khungBienTap"); if (!k) return;
  k.classList.remove("mo");                                         // mờ dần rồi mới gỡ khung (trình chỉnh sửa đã lưu xong trước khi gửi «đóng»)
  clearTimeout(k._h); k._h = setTimeout(() => { k.classList.remove("san-sang"); k.querySelector("iframe").src = "about:blank"; }, 220);
  try { lay(); } catch (_) { }
}
async function moBienTap(t) {
  try {
    const r = await (await fetch(`/api/v4/ds?viec=${encodeURIComponent(S.viec)}`)).json();
    const ds = r.du_an || [];
    if (!ds.length) return bao("Chưa tìm thấy dự án của video này", true);
    const ten = (p) => p.split(/[\\/]/).pop().replace(/^\d{8}-\d{4}-/, "");
    const khop = ds.filter((p) => (t.tep || "").includes(ten(p)) || (t.thu_muc || "").includes(ten(p)));
    const d = (khop.length ? khop : ds).at(-1);
    moKhungBienTap(`/bien-tap/index.html?duong=${encodeURIComponent(d)}&viec=${encodeURIComponent(S.viec || "")}&nhung=1`);
  } catch (x) { bao(x.message || String(x), true); }
}
/** 1.3.0: tiến độ THẬT theo phiếu (số bước đã xong / tổng) + tên phần / bước đang làm → {so, tong, ten} | null (không đoán thời gian còn lại) */
function tienDoViec() {
  const B2 = S.kd?.buoc2, p2 = (S.tq?.phieu2_ds || []).at(-1);
  if (B2?.buoc?.length && p2 && !p2.dong) {
    const ids = B2.buoc.map((b) => b.id), so = ids.filter((i) => p2.buoc?.[i]).length;
    const ph = (B2.phan || []).find((x) => x.buoc.some((b) => !p2.buoc?.[b]));
    return { so, tong: ids.length, ten: ph ? `Phần ${B2.phan.indexOf(ph) + 1}/${B2.phan.length} · ${ph.ten}` : "" };
  }
  const tb = S.kd?.ten_buoc, ds = S.tq?.phieu_ds?.length ? S.tq.phieu_ds : (S.tq?.phieu ? [S.tq.phieu] : []), p = ds.at(-1);
  if (tb && p?.buoc && !p.buoc["11"]) {
    const ks = Object.keys(tb), ke = ks.find((k) => !p.buoc[k]);
    return { so: ks.filter((k) => p.buoc[k]).length, tong: ks.length, ten: ke ? `Bước ${ke} · ${tb[ke]}` : "" };
  }
  return null;
}
function veVongTienDo(td) {
  const v = $("#dangLamVong"), c = $("#dangLamTien"), CV = 113.1;
  v.classList.toggle("khong-ro", !td);
  c.setAttribute("stroke-dashoffset", td ? String(CV * (1 - Math.min(1, td.so / Math.max(1, td.tong)))) : String(CV * .75));
  $("#dangLamSo").textContent = td ? `${Math.round(100 * td.so / Math.max(1, td.tong))}%` : "";
  $("#dangLamBuoc").hidden = !td?.ten; $("#dangLamBuoc").textContent = td?.ten || "";
}
function veDangLam() {
  const soCho = (S.tatCa || []).filter((v) => v.cho).length;
  const vHoi = (S.tatCa || []).find((v) => v.cho);
  document.title = (soCho ? `(${soCho}) Claude đang hỏi: ${String(vHoi?.ten || "").slice(0, 40)} · ` : "") + "GENoS Studio";
  const dc = S.tq?.dong_co, cua = dangChay()[S.viec]; const dang = !!cua && S.view === "chat";
  const cho = (dc?.hang_doi || []).includes(S.viec);
  // 1.2.23 (T1-09): việc đang chờ (lượt Claude / mạng / quá tải / đăng nhập…) không có tiến trình nhưng vẫn sống → hiện băng chờ
  // (vì sao, tới mấy giờ, còn bao lâu, tự làm tiếp) + nút Dừng; trước đây việc này biến mất khỏi giao diện, không dừng được.
  const ch = !cua && S.viec ? dangCho()[S.viec] : null;
  $("#dangLam").hidden = !(S.view === "chat" && (dang || cho || ch)); $("#dauLam").hidden = !(cua || ch);
  $("#dangLam").classList.toggle("dang-cho", !!(ch || (cho && !cua)));
  veVongTienDo((cua || ch) ? tienDoViec() : null);
  if (ch) {
    const [ten, sau] = TEN_CHO[ch.trang] || ["Đang chờ", "tự làm tiếp"];
    const bay = Date.now() / 1000, den = +ch.den || 0, conGiay = den - bay;
    $("#dangLamGio").textContent = conGiay > 0 ? (conGiay >= 3600 ? `${Math.floor(conGiay / 3600)}:${pad((conGiay % 3600) / 60)}:${pad(conGiay % 60)}` : mmss(Math.floor(conGiay))) : "chờ";
    $("#dangLamGio").title = conGiay > 0 ? "đếm ngược tới giờ Studio tự làm tiếp (giờ do Claude / máy báo)" : "";
    $("#dangLamChu").textContent = ten + (conGiay > 0 ? ` tới ${gioDen(den)} (còn ${conLai(conGiay)})` : "") + ` — ${sau}, không cần gõ gì`;
    $("#dangLamPhu").textContent = ch.ly_do || "Việc dở vẫn giữ nguyên. Bấm Dừng nếu không muốn chờ.";
    $("#dauLamChu").textContent = conGiay > 0 ? `${TEN_CHO_NGAN[ch.trang] || "chờ"} · còn ${conLai(conGiay)}` : (TEN_CHO_NGAN[ch.trang] || "đang chờ");
    return;
  }
  if (cho && !cua) { $("#dangLamGio").textContent = "chờ"; $("#dangLamChu").textContent = "Chờ máy rảnh — đang dựng việc khác"; $("#dangLamPhu").textContent = "Câu hỏi ở việc khác vẫn chạy bình thường"; return; }
  if (!cua) return;
  // 1.2.22: chỉ báo ĐANG LÀM + thời gian đã chạy — không ước tính "còn khoảng" (ước sai làm khách chờ "1 phút" cả tiếng)
  const chu = "Claude đang làm video";
  const giay = Math.max(0, Math.round(Date.now() / 1000 - (cua.bat_dau || dc.bat_dau)));
  const cc = [...(S.viecData?.tin || [])].reverse().find((t) => t.vai === "cong_cu");
  $("#dangLamGio").textContent = mmss(giay);
  $("#dangLamChu").textContent = chu;
  // 1.4.2 (V9-2): bước đang chạy bao lâu + «lần trước bước này mất …» (đo thật trong chính việc này) → khách biết máy không đứng
  let phu = cc ? cc.noi_dung : "";
  if (cc && +cc.luc) {
    const tin = S.viecData?.tin || [], dangG = Math.max(0, Date.now() / 1000 - +cc.luc);
    const truoc = [];
    for (let i = 0; i < tin.length - 1; i++) {
      const t = tin[i];
      if (t === cc || t.vai !== "cong_cu" || t.noi_dung !== cc.noi_dung || !+t.luc) continue;
      const sau = tin.slice(i + 1).find((x) => +x.luc > +t.luc);
      if (sau) truoc.push(+sau.luc - +t.luc);
    }
    if (dangG >= 20) phu += ` · đã ${mmss(Math.round(dangG))}`;
    if (truoc.length && dangG >= 20) {
      const tb = truoc.sort((a, b) => a - b)[Math.floor(truoc.length / 2)];
      phu += tb > dangG + 10 ? ` · lần trước bước này mất khoảng ${phut(tb)}, còn chừng ${phut(tb - dangG)}` : ` · lần trước bước này mất khoảng ${phut(tb)}`;
    }
  }
  $("#dangLamPhu").textContent = phu;
  $("#dauLamChu").textContent = mmss(giay);
}
function phut(g) { g = Math.max(0, +g || 0); return g < 90 ? "1 phút" : Math.round(g / 60) + " phút"; }
function xemLon(u) { const x = $("#xemLon"); $("img", x).src = u; x.hidden = false; }
$("#xemLon").addEventListener("click", () => ($("#xemLon").hidden = true));

/* ---------- soạn + gửi ---------- */
const o = $("#o");
function tuCao() { o.style.height = "auto"; o.style.height = Math.min(240, o.scrollHeight) + "px"; }
function khoaChat() { return !!lyDoKhoa(); }   // chưa kích hoạt / gói bị sửa / bắt buộc cập nhật → khoá gửi
function lyDoKhoa() {
  const bq = S.tq?.he_thong?.ban_quyen, cn = S.tq?.he_thong?.cap_nhat;
  if (bq && !bq.hop_le && bq.loai === "dieu-khoan") return "Đọc và bấm “Tôi đồng ý” Điều khoản sử dụng ở bảng trên để tiếp tục…";
  if (bq && !bq.hop_le && bq.loai === "thieu-thu-vien") return "Bấm “Tự sửa tất cả” ở bảng trên để Studio cài lại thư viện còn thiếu…";   // 1.2.23 (C-21)
  if (bq && !bq.hop_le && bq.loai === "loi") return "Studio đang kiểm bản quyền (không cần nhập lại mã) — đợi vài giây…";   // 1.2.23 (T1-13)
  if (bq && !bq.hop_le) return "Nhập mã bản quyền ở góc dưới bên trái để bắt đầu…";
  // 1.2.23 (T1-07 đợt 2): server đang sửa đúng thứ việc dựng cần (bac_si.chan_gui) → nó sẽ từ chối gửi; nói trước, chữ vẫn giữ trong ô
  const bsx = S.tq?.bac_si, chan = bsx?.dang_sua && Array.isArray(bsx.chan_gui) ? bsx.chan_gui : [];
  if (chan.length) return `Studio đang sửa ${chan.join(", ")} cho máy — gửi được khi sửa xong mục này (xem bảng trên)…`;
  const dangDo = viecChay(S.viec) || !!dangCho()[S.viec] || !!S.viecData?.cho_tra_loi;   // 1.2.19: việc đang dở / đang chờ (T1-09) / Claude đang hỏi → vẫn trả lời được
  if (cn && cn.co_moi && cn.bat_buoc && !dangDo) return "Có bản Studio mới — bấm “Cập nhật ngay” ở bảng trên để dùng tiếp…";
  return "";
}
function hopEpCapNhat() {
  const cn = S.tq?.he_thong?.cap_nhat; if (!cn?.co_moi) return;
  let d = $("#hopEpCN");
  if (!d) { d = el("dialog", { class: "hop", id: "hopEpCN" }); document.body.appendChild(d); }
  d.replaceChildren(el("h3", {}, `Có bản Studio mới ${cn.ban || ""}`),
    el("p", {}, "Bản này là bắt buộc: Studio tạm khoá gửi việc tới khi cập nhật xong. Hồ sơ kênh, bài đã học, video đã giao và cấu hình máy giữ nguyên. Mất khoảng 1–3 phút, Studio tự mở lại."),
    el("pre", { style: "max-height:30vh;overflow:auto;white-space:pre-wrap" }, (cn.chu || "").slice(0, 1500)),
    el("div", { style: "display:flex;gap:8px;justify-content:flex-end" },
      el("button", { class: "nut nut-phu", type: "button", onclick: () => d.close() }, "Để sau (chỉ xem)"),
      el("button", { class: "nut nut-chinh", type: "button", onclick: (e) => { d.close(); capNhatNgay(e); } }, "Cập nhật ngay")));
  if (!d.open) d.showModal();
}
function nutGui() {
  const n = $("#nutGui"); n.setAttribute("aria-busy", S.dangGui ? "true" : "false"); n.title = S.dangGui ? "Đang gửi…" : S.guiCho ? "Đợi tải tệp xong sẽ tự gửi" : "";
  if (dgBat()) { $("#nutGui").disabled = S.dangGui || khoaChat() || S.guiCho || !(dgMoi() ? dgCoChinh() : (o.value.trim() || S.dinh.some((d) => !d.loi))); return; } $("#nutGui").disabled = S.dangGui || khoaChat() || S.guiCho || (!o.value.trim() && !S.dinh.some((d) => d.kind === "kho" || d.kind === "giong" || d.duong_dan || !d.loi)); }
const TEN_DINH = { video: "video", mau: "video mẫu", anh: "ảnh", am: "âm thanh", tai_lieu: "kịch bản", thu_muc: "thư mục", lut: "LUT màu", font: "font" };
const DUOI = { video: /\.(mp4|mov|m4v|mkv|avi|webm|mts|insv)$/i, anh: /\.(png|jpe?g|webp|heic|bmp|gif)$/i, am: /\.(mp3|wav|m4a|aac|flac|ogg|aiff?)$/i,
  tai_lieu: /\.(xlsx|xlsm|xls|docx|pptx|csv|tsv|txt|md|srt|vtt|rtf|pdf)$/i, lut: /\.(cube|3dl)$/i, font: /\.(ttf|otf)$/i };
function loaiTep(ten) { for (const k of ["video", "anh", "am", "tai_lieu", "lut", "font"]) if (DUOI[k].test(ten)) return k; return null; }
function themDuong(ds) {           // ds: [{duong_dan, ten, loai}] từ hộp chọn của máy
  for (const x of ds || []) {
    if (!x.loai || S.dinh.some((d) => d.duong_dan === x.duong_dan)) continue;
    S.dinh.push(dgGan({ kind: ["tai_lieu", "thu_muc", "anh", "am", "mau", "lut", "font"].includes(x.loai) ? x.loai : "video", ten: x.ten || tenFile(x.duong_dan), duong_dan: x.duong_dan, mb: "" }));
  }
}
function loiMacDinh() {
  if (dgBat() || o.value.trim()) return;
  const k = new Set(S.dinh.map((d) => d.kind));
  if (k.has("mau") && k.has("video")) o.value = "Dựng video này theo phong cách của video mẫu";
  else if (k.has("mau")) o.value = "Phân tích phong cách video mẫu này (chữ, màu, chuyển cảnh, nhịp) để mình dùng cho video sắp dựng";
  else if (k.has("video")) o.value = "Dựng video này";
  else if (k.has("thu_muc")) o.value = "Đọc thư mục này rồi dựng video từ tư liệu trong đó";
  else if (k.has("tai_lieu")) o.value = "Đọc kịch bản này";
}
// 1.2.19 (Thêm 3): mẫu câu theo thứ đã đưa vào — dòng 1 "bạn đã đưa vào gì", dòng 2 "muốn video thế nào, để làm gì"; không trả lời vẫn dựng được
function goiYSoan() {
  if (dgBat()) return dgMoi() ? "Muốn video thế nào, để làm gì? Để trống thì AI tự quyết theo hồ sơ kênh." : "Muốn sửa gì ở video này?";
  const tep = S.dinh.filter((d) => d.duong_dan || d.kind === "video" || d.kind === "mau" || d.kind === "thu_muc");
  if (!tep.length) return "Thả video quay thô vào đây (hoặc bấm nút bên dưới), rồi gõ bạn muốn video thế nào — không gõ cũng được, AI tự dựng.";
  const ten = tep.slice(0, 3).map((d) => d.ten).join(", ") + (tep.length > 3 ? ` +${tep.length - 3}` : "");
  return `Bạn đã đưa vào: ${ten}.\nBạn muốn một video như thế nào, để làm gì? (vd: review 60 giây, chữ nhấn ý chính, nhạc nhẹ, đăng TikTok) — để trống cũng được, AI tự dựng theo hồ sơ kênh.`;
}
function veDinh() {
  const _o = $("#o"); if (_o && !khoaChat() && !(S.viecData?.cho_tra_loi)) _o.placeholder = goiYSoan();
  $("#soanDinh").replaceChildren(...S.dinh.map((d, i) => {
    const x = el("button", { class: "x", type: "button", "aria-label": "Bỏ", onclick: () => { d.xhr?.abort(); S.dinh.splice(i, 1); veDinh(); } }, "×");
    if (d.kind === "kho") return el("span", { class: "chip" }, el("span", { class: "l" }, d.loai_ten), el("span", { class: "t", title: d.ten }, d.ten), x);
    if (d.kind === "giong") return el("span", { class: "chip" }, el("span", { class: "l" }, "giọng"), el("span", { class: "t", title: d.ten }, d.ten), x);
    if (d.kind === "thu_muc") return el("span", { class: "chip" }, el("span", { class: "l" }, "thư mục"), el("span", { class: "t", title: d.duong_dan }, d.ten), x);
    // video ↔ video mẫu: bấm nhãn để đổi (video mẫu = chỉ để copy phong cách, không dựng)
    const nhan = (d.kind === "video" || d.kind === "mau")
      ? el("button", { class: "l l-doi" + (d.kind === "mau" ? " la-mau" : ""), type: "button", title: d.kind === "mau" ? "Đang là VIDEO MẪU (copy phong cách) — bấm để đổi về video cần dựng" : "Bấm để đánh dấu là VIDEO MẪU (copy phong cách edit)",
          onclick: () => { d.kind = d.kind === "mau" ? "video" : "mau"; veDinh(); } }, TEN_DINH[d.kind])
      : el("span", { class: "l" }, TEN_DINH[d.kind] || "file");
    return el("span", { class: "chip" + (d.loi ? " loi" : "") + (d.kind === "mau" ? " chip-mau" : "") },
      anhThuNho(d) ? el("img", { class: "chip-thumb", src: anhThuNho(d), alt: "", onerror: (e) => e.target.remove() }) : null, nhan, el("span", { class: "t", title: d.ten }, d.ten),
      el("span", { class: "s" }, d.loi ? "lỗi" : d.duong_dan ? (d.mb ? `${d.mb} MB` : "trên máy") : `${d.pct}%`), x,
      !d.duong_dan && !d.loi ? el("i", { class: "tien", style: `width:${d.pct}%` }) : null);
  }));
  if (dgBat()) veDg();
  nutGui();
}
function taiLen(files, kindEp) {      // kindEp "mau": video chọn từ nút Video mẫu (đường lùi hộp chọn trình duyệt)
  for (const f of files) {
    const lt = loaiTep(f.name);
    if (!lt) { bao(`${f.name}: Studio nhận video, ảnh, âm thanh, kịch bản (xlsx, docx, csv, txt, pdf…), LUT màu (.cube) và font (.ttf, .otf)`, true); continue; }
    const d = dgGan({ kind: kindEp === "mau" && lt === "video" ? "mau" : lt, ten: f.name, mb: (f.size / 1e6).toFixed(1), pct: 0 });
    const x = new XMLHttpRequest(); d.xhr = x;
    // 1.2.21 (1h): trình duyệt cho biết ĐƯỜNG DẪN THẬT (vài vỏ app có f.path) → server hardlink/chép, không truyền thân tệp
    const nguon = typeof f.path === "string" && f.path.length > 3 ? f.path : "";
    x.open("POST", "/api/tai-len?ten=" + encodeURIComponent(f.name) + (nguon ? "&nguon=" + encodeURIComponent(nguon) : ""));
    x.setRequestHeader("Content-Type", "application/octet-stream");
    x.upload.onprogress = (e) => { if (e.lengthComputable) { d.pct = Math.round((e.loaded / e.total) * 100); veDinh(); } };
    x.onload = () => {
      let j = {}; try { j = JSON.parse(x.responseText); } catch { /* thân không phải JSON → báo theo mã HTTP */ }
      if (x.status >= 300 || !j.duong_dan) { d.loi = true; bao(`${f.name}: ${j.loi || "tải lên Studio lỗi (mã " + x.status + ")"}`, true); }
      else Object.assign(d, { duong_dan: j.duong_dan, ten: j.ten, mb: j.mb });
      d.xhr = null; veDinh(); sauTaiXong();
    };
    // 1.2.23 (B-09): mất kết nối / huỷ cũng phải gỡ cờ "đợi tải xong sẽ tự gửi" — không để nút Gửi khoá luôn
    x.onerror = () => { d.loi = true; d.xhr = null; bao(`${f.name}: mất kết nối Studio khi đang tải lên — bỏ tệp này rồi thả lại`, true); veDinh(); sauTaiXong(); };
    x.onabort = () => { d.xhr = null; setTimeout(() => { veDinh(); sauTaiXong(); }, 0); };   // nút × gỡ chip ngay sau abort()
    x.send(nguon ? null : f); S.dinh.push(d);
  }
  veDinh();
  loiMacDinh();
  if (!dgBat()) { o.focus(); o.select(); }
  tuCao();
}
function themKho(k) {
  if (S.dinh.some((d) => d.kind === "kho" && d.ten === k.ten && d.loai === k.loai)) return;
  S.dinh.push({ kind: "kho", loai: k.loai, loai_ten: TEN_LOAI[k.loai] || k.loai, ten: k.ten, duong: k.duong || "", ham: k.ham || "" });
  veDinh(); if (S.view !== "chat") dongHoSo(); o.focus();
}
/** 1.2.23 (B-09): một tệp vừa tải xong / lỗi / bị huỷ. Đang "đợi tải xong sẽ tự gửi" mà có tệp lỗi → HUỶ tự gửi và nói rõ,
 *  không gửi thiếu tệp; hết tệp đang tải và không lỗi → gửi. */
function sauTaiXong() {
  if (!S.guiCho) { nutGui(); return; }
  if (S.dinh.some((z) => z.xhr)) return;
  const loi = S.dinh.filter((z) => z.loi);
  if (loi.length) {
    S.guiCho = false; nutGui();
    bao(`Chưa gửi: ${loi.map((z) => z.ten).join(", ")} tải lên bị lỗi. Bấm × bỏ tệp lỗi (hoặc thả lại tệp đó) rồi bấm Gửi.`, true);
    return;
  }
  gui();
}
const maTin = () => (crypto?.randomUUID ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`);
/* 1.2.23 (T1-10): gửi có HẠN — server kẹt thì không khoá nút Gửi mãi; quá hạn thì mở khoá, giữ chữ + tệp, nói rõ tin CÓ THỂ
   đã tới, và lần gửi lại CÙNG nội dung dùng lại CÙNG mã tin (ma_tin) để máy chủ bỏ được tin trùng. */
const HAN_TAO_VIEC = 60000, HAN_GUI = 180000;
/** Trả true khi máy chủ đã nhận tin (người gọi cũ bỏ qua giá trị trả về). */
async function gui() {
  if (S.dangGui) return false;              // 1.2.23 (T1-10): đang chờ máy nhận tin → Enter / bấm lần hai không gửi trùng
  if (!hoSo(S.hs)) return false;
  if (S.dinh.some((d) => d.xhr)) { S.guiCho = true; nutGui(); bao("Đợi tải file xong sẽ tự gửi"); return false; }
  S.guiCho = false;
  const dg = dgBat();
  if (dg) { const loi = dgKiem(); if (loi) { bao(loi, true); nutGui(); return false; } }
  else if (S.dinh.some((d) => d.loi)) { bao("Có tệp bị lỗi (chip đỏ). Bấm × bỏ tệp đó hoặc thả lại rồi gửi.", true); nutGui(); return false; }   // B-09: chế độ Đầy đủ cũng không gửi thiếu tệp
  let noi = dg ? dgLoi() : o.value.trim();
  const gnTS = typeof window.gnThongSo === "function" ? window.gnThongSo() : "";
  // chỉ việc DỰNG mới / form (cả khi mở lại form cho việc đang làm — S.dgMoTiep): không dính sang tin sửa, tin trả lời, việc Đạo diễn.
  // 1.4.0 (rà soát N5): gửi trong trường RIÊNG `thong_so` — máy chủ không ghi vào bộ não kênh (chỉ áp cho video này)
  const thong_so = gnTS && (dg || dgMoi()) && (noi || S.dinh.length) ? gnTS : "";
  if ((noi + thong_so).length > 12000) { bao("Yêu cầu và thông số dựng quá dài (tối đa 12.000 ký tự). Rút gọn rồi gửi.", true); nutGui(); return false; }   // mục nhỏ 7: cả chế độ ô chat
  const daGui = S.dinh.slice();             // chỉ gỡ đúng những tệp đã gửi — tệp thả thêm trong lúc chờ vẫn giữ lại
  const tep = S.dinh.filter((d) => d.kind === "video" && d.duong_dan).map((d) => d.duong_dan);
  const kho = S.dinh.filter((d) => d.kind === "kho").map(({ loai, loai_ten, ten, duong, ham }) => ({ loai, loai_ten, ten, duong, ham }));
  const giong = S.dinh.filter((d) => d.kind === "giong" && d.duong_dan).map((d) => d.duong_dan);
  const lay_ = (k) => S.dinh.filter((d) => d.kind === k && d.duong_dan).map((d) => d.duong_dan);
  const them = { anh: lay_("anh"), am: lay_("am"), tai_lieu: lay_("tai_lieu"), mau: lay_("mau"), thu_muc: lay_("thu_muc"), lut: lay_("lut"), font: lay_("font") };
  const coThem = Object.values(them).some((x) => x.length);
  if (!noi && !tep.length && !kho.length && !giong.length && !coThem) return false;
  S.dangGui = true; o.readOnly = true; nutGui(); dgCapNhat();
  const hen = setTimeout(() => { if (S.dangGui) bao("Đang gửi… Studio đang đọc tệp và chuẩn bị việc, có thể mất vài chục giây với thư mục lớn hoặc tài liệu dài."); }, 1500);
  try {
    if (!S.viec) { const v = await api("/api/viec", { ho_so: S.hs }, { han: HAN_TAO_VIEC }); S.viec = v.id; nho.dat("viec", v.id); }
    const mau_muc = them.mau.length ? ($("#dgMuc")?.value || "lay_y") : undefined;      // 1.2.22: mẫu trong tin nhắn chỉ cho việc này, theo mức người dùng chọn
    const than = { noi_dung: noi, ...(thong_so ? { thong_so } : {}), tep, kho, giong, ...them, ...(mau_muc ? { mau_muc } : {}), nhanh: nho.lay("nhanh", "") === "1", ...(dg ? { don_gian: true } : {}) };
    // ma_tin: mã do máy khách sinh cho MỖI tin — server dùng để bỏ tin trùng (gói server); server cũ bỏ qua trường lạ.
    // Lần trước quá hạn mà khách gửi lại đúng nội dung đó cho đúng việc đó → dùng lại mã cũ.
    const khoa = S.viec + "|" + JSON.stringify(than);
    const treo = S.tinTreo?.khoa === khoa ? S.tinTreo : null;
    const ma_tin = treo ? treo.ma : maTin();
    // 1.2.23 (T1-10 đợt 2): gửi lại ĐÚNG tin vừa quá hạn → xem đoạn chat trước: máy đã ghi tin đó (cùng ma_tin, hoặc cùng nội dung ghi sau
    // lúc gửi) thì KHÔNG gửi lại — không dựa vào việc server có bỏ tin trùng hay không. Không xem được thì gửi (cùng ma_tin).
    const daToi = treo ? await tinDaToi(S.viec, treo, thong_so ? (noi ? noi + "\n\n" : "") + thong_so : noi) : null;   // tin máy ghi = lời + thông số
    let r = null;
    if (!daToi) {
      const luc = Date.now() / 1000;
      try { r = await api(`/api/viec/${S.viec}/gui`, { ...than, ma_tin }, { han: HAN_GUI }); }
      catch (e) { if (e?.cham) S.tinTreo = { khoa, ma: ma_tin, luc: treo?.luc || luc }; throw e; }
    } else bao(`Tin trước đã tới máy lúc ${gioDen(daToi.luc || Date.now() / 1000)} — Studio không gửi lại lần nữa.`);
    S.tinTreo = null;
    // 1.2.23 (T1-11): lô nhiều video chạy MỘT PHẦN (server trả {tach, loi, chua_chay}) → nói rõ một dòng (chi tiết có trong đoạn chat).
    // server.gui_lo() trả `tach` = DANH SÁCH mã việc con đã vào hàng (đợt 2: đếm độ dài, không ép số — +["…"] = NaN); số cũng nhận.
    if (r && r.loi) {
      const soTach = Array.isArray(r.tach) ? r.tach.length : Math.max(0, Math.floor(+r.tach || 0));
      const soCho = Math.max(0, Math.floor(+r.chua_chay || 0));
      bao(`${soTach ? `Đã tách ${soTach} video vào hàng dựng` : "Chưa video nào chạy"}${soCho ? `, ${soCho} video chưa chạy` : ""}: ${r.loi}`, true);
    }
    o.value = ""; S.dinh = S.dinh.filter((d) => !daGui.includes(d)); S.dgBaiChon = ""; S.dgHs = null; S.dgMoTiep = null; window.gnXoaThongSo?.();
    S.dangGui = false; o.readOnly = false; veDinh(); tuCao(); S.cuonDuoi = true;
    S.moc = {}; await lay(); await layViec(); veTroChuyen();
    return true;
  } catch (e) {
    bao(e?.cham ? `${e.message}. Tin CÓ THỂ đã tới máy — xem đoạn chat; chưa thấy tin thì bấm Gửi lại (chữ và tệp vẫn giữ; Studio xem đoạn chat trước, tin đã tới thì không gửi lại).` : e.message, true);
    return false;
  }
  finally { clearTimeout(hen); S.dangGui = false; o.readOnly = false; nutGui(); dgCapNhat(); }
}
/** 1.2.23 (T1-10): tin đã quá hạn (treo = {ma, luc}) có nằm trong đoạn chat chưa → tin đó, hoặc null (chưa thấy / không đọc được việc) */
async function tinDaToi(vid, treo, noi) {
  try {
    const v = await api(`/api/viec/${vid}`, undefined, { han: HAN_LAY });
    const ds = Array.isArray(v?.tin) ? v.tin : [];
    return ds.find((t) => t && t.vai === "nguoi_dung" && ((t.ma_tin && t.ma_tin === treo.ma)
      || (!t.ma_tin && +t.luc >= (+treo.luc || 0) - 5 && String(t.noi_dung || "").trim() === String(noi || "").trim()))) || null;
  } catch { return null; }
}
$("#soan").addEventListener("submit", (e) => { e.preventDefault(); gui(); });
// 1.3: công tắc "⚡ Làm nhanh" — nhớ lựa chọn trên máy này; áp cho việc gửi tiếp theo
const veNhanh = () => $("#nutNhanh").setAttribute("aria-pressed", nho.lay("nhanh", "") === "1" ? "true" : "false");
$("#nutNhanh").addEventListener("click", () => {
  const bat = nho.lay("nhanh", "") !== "1"; nho.dat("nhanh", bat ? "1" : "");
  veNhanh(); bao(bat ? "Đã bật Làm nhanh — video gửi tiếp theo dựng nhanh (đủ cắt ghép, chữ, SFX, ảnh, cảnh trám; không xoá nền)" : "Đã tắt Làm nhanh — dựng đầy đủ");
});
veNhanh();
o.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !dgBat()) { e.preventDefault(); gui(); } });
o.addEventListener("input", () => { tuCao(); nutGui(); });
/* 1.2.23 (B-06): hộp chọn tệp của máy (/api/chon-tep, tkinter phía server) hỏng → lùi về hộp chọn của trình duyệt.
   chonTepMay trả {chi_tiet} khi hộp của máy chạy (rỗng = khách bấm Huỷ), hoặc {loi} khi server báo lỗi (mã HTTP lỗi hoặc trường loi). */
const DUOI_CHON = {
  video: ".mp4,.mov,.m4v,.mkv,.avi,.webm,.mts,.insv",
  anh: ".png,.jpg,.jpeg,.webp,.heic,.bmp,.gif",
  am: ".mp3,.wav,.m4a,.aac,.flac,.ogg,.aif,.aiff",
  tai_lieu: ".xlsx,.xlsm,.xls,.docx,.pptx,.csv,.tsv,.txt,.md,.srt,.vtt,.rtf,.pdf",
  khac: ".cube,.3dl,.ttf,.otf",
};
const LOAI_CHON = {
  "tat-ca": { accept: "video/*,image/*,audio/*," + Object.values(DUOI_CHON).join(","), nhieu: true },
  video: { accept: "video/*," + DUOI_CHON.video, nhieu: true },
  mau: { accept: "video/*," + DUOI_CHON.video, nhieu: true },
  audio: { accept: "audio/*,.mp3,.wav,.m4a,.aac,.ogg", nhieu: false },
  "thu-muc": { thuMuc: true, nhieu: true },
};
let dangChonTep = false;
async function chonTepMay(loai) {
  if (dangChonTep) { bao("Hộp chọn tệp đang mở. Chọn tệp hoặc bấm Huỷ trong hộp đó trước.", true); return { chi_tiet: [], ban: true }; }
  dangChonTep = true;
  const nuts = [...document.querySelectorAll("[data-chon],#nutKem,#nutThuMuc,#nutMau,#giongMau")].map((n) => [n, n.disabled]);
  const trang = el("div", { role: "status" }, "Đang mở hộp chọn tệp của máy… Nếu chưa thấy, kiểm tra cửa sổ chọn tệp trên thanh tác vụ.");
  nuts.forEach(([n]) => { n.disabled = true; n.setAttribute("aria-busy", "true"); });
  $("#thongBao").append(trang);
  let r;
  S.chonTu = Date.now();
  const hen = setTimeout(veHopChon, 1500);
  try { r = await api("/api/chon-tep", { loai }); }
  catch (e) {
    // 1.2.23 (T1-19): 409 = một hộp chọn ĐANG mở (thường nằm sau cửa sổ Studio) → không mở thêm hộp của trình duyệt, nói rõ + nút Huỷ;
    // 504 = hộp mở quá lâu, Studio đã đóng nó → báo "bấm lại"; mất kết nối Studio → báo (hộp trình duyệt cũng không chép tệp vào được)
    if (e?.status === 409 || e?.status === 504 || e?.matKetNoi) { bao(e.message, true); return { chi_tiet: [], ban: e?.status === 409 }; }
    return { loi: e.message || "hộp chọn tệp của máy không mở được" };
  }
  finally {
    clearTimeout(hen); S.chonTu = 0; veHopChon();
    dangChonTep = false; trang.remove();
    nuts.forEach(([n, disabled]) => { n.disabled = disabled; n.removeAttribute("aria-busy"); });
  }
  if (r && (r.loi || r.ma === "khong_co_hop_chon")) return { loi: r.loi || "hộp chọn tệp của máy không mở được" };
  const tep = Array.isArray(r?.tep) ? r.tep : [];
  const chiTiet = Array.isArray(r?.chi_tiet) ? r.chi_tiet : tep.map((p) => ({ duong_dan: p, ten: tenFile(p), loai: loaiTep(p) }));
  if (!chiTiet.length) bao("Chưa chọn tệp.");
  return { tep, chi_tiet: chiTiet };
}
/** 1.2.23 (T1-19): dòng "Hộp chọn tệp của máy đang mở (có thể nằm sau cửa sổ này)" + nút Huỷ (POST /api/chon-tep/huy) — hiện khi
 *  trang này đang chờ hộp chọn quá 1,5 giây, hoặc server báo hop_chon.mo (hộp mở từ tab khác). Đặt trong hộp thoại đang mở trên cùng
 *  (hộp Giọng nói…) để bấm được, không thì góc dưới trang. */
let _hopChon = null;
function veHopChon() {
  const mo = (S.chonTu && Date.now() - S.chonTu >= 1400) || !!S.tq?.hop_chon?.mo;
  let d = _hopChon;
  if (!mo) { if (d) d.hidden = true; return; }
  if (!d) {
    d = _hopChon = el("div", { class: "hop-chon-mo", role: "status" },
      el("span", {}, "Hộp chọn tệp của máy đang mở — có thể nằm SAU cửa sổ Studio (xem thanh tác vụ Windows / Dock của Mac)."),
      el("button", { class: "nut nut-phu nut-nho", type: "button", onclick: huyHopChon }, "Huỷ hộp chọn"));
  }
  const tren = [...document.querySelectorAll("dialog[open]")].pop() || document.body;
  if (d.parentElement !== tren) tren.append(d);
  d.hidden = false;
}
async function huyHopChon(e) {
  const n = e?.currentTarget; if (n) n.disabled = true;
  try { await api("/api/chon-tep/huy", {}, { han: 20000 }); bao("Đã đóng hộp chọn tệp — bấm lại nút chọn để mở hộp mới."); if (S.tq?.hop_chon) S.tq.hop_chon.mo = false; }
  catch (x) { bao(x.message, true); }
  if (n) n.disabled = false;
  veHopChon();
}
/** mở <input type=file> của trình duyệt → Promise<File[]> (rỗng = huỷ). Trình duyệt chỉ cho mở trong cử chỉ bấm còn hiệu lực;
 *  mất cử chỉ (chờ server lâu) thì hiện một hộp nhỏ để khách bấm thêm một lần — không bao giờ im lặng. */
function chonBangTrinhDuyet(loai, lyDo) {
  const c = LOAI_CHON[loai] || LOAI_CHON["tat-ca"];
  bao(`Hộp chọn tệp của máy không mở được (${lyDo}) — dùng hộp chọn của trình duyệt, tệp sẽ được chép vào Studio.`, true);
  return new Promise((xong) => {
    let daXong = false;
    const ket = (f) => { if (!daXong) { daXong = true; xong(f); } };
    const mo = () => {
      const i = el("input", { type: "file", hidden: true, accept: c.thuMuc ? null : c.accept, multiple: c.nhieu || null, webkitdirectory: c.thuMuc || null });
      i.addEventListener("change", () => { const f = [...(i.files || [])]; i.remove(); ket(f); });
      i.addEventListener("cancel", () => { i.remove(); ket([]); });
      document.body.append(i); i.click();
    };
    if (navigator.userActivation?.isActive) { mo(); return; }
    const d = el("dialog", { class: "hop" },
      el("h3", {}, c.thuMuc ? "Chọn thư mục bằng trình duyệt" : "Chọn tệp bằng trình duyệt"),
      el("p", { class: "hop-mo" }, `Hộp chọn tệp của máy không mở được: ${lyDo}. Bấm nút dưới để chọn bằng hộp của trình duyệt (tệp được chép vào Studio).`),
      el("div", { class: "hop-chan" },
        el("button", { class: "nut nut-phu", type: "button", onclick: () => d.close() }, "Huỷ"),
        el("button", { class: "nut nut-chinh", type: "button", onclick: () => { d.close("chon"); mo(); } }, c.thuMuc ? "Chọn thư mục…" : "Chọn tệp…")));
    d.addEventListener("close", () => { const chon = d.returnValue === "chon"; d.remove(); if (!chon) ket([]); });
    document.body.append(d); d.showModal();
  });
}
/** tệp từ hộp chọn trình duyệt: bỏ tệp Studio không nhận (báo MỘT dòng, không mỗi tệp một dòng khi chọn cả thư mục) */
function locTepNhan(files) {
  const nhan = files.filter((f) => loaiTep(f.name)), bo = files.length - nhan.length;
  if (bo && !nhan.length) bao(`Không có tệp nào Studio nhận (${bo} tệp bị bỏ qua) — Studio nhận video, ảnh, âm thanh, kịch bản, LUT, font.`, true);
  else if (bo) bao(`Bỏ qua ${bo} tệp Studio không nhận; chép ${nhan.length} tệp còn lại.`);
  return nhan;
}
/** tải MỘT tệp lên Studio → Promise<{duong_dan, ten, mb}> (lỗi HTTP / mất kết nối / huỷ đều reject với câu tiếng Việt) */
function taiLenMot(f) {
  return new Promise((ok, hong) => {
    const x = new XMLHttpRequest();
    const nguon = typeof f.path === "string" && f.path.length > 3 ? f.path : "";
    x.open("POST", "/api/tai-len?ten=" + encodeURIComponent(f.name) + (nguon ? "&nguon=" + encodeURIComponent(nguon) : ""));
    x.setRequestHeader("Content-Type", "application/octet-stream");
    x.onload = () => {
      let j = {}; try { j = JSON.parse(x.responseText); } catch { /* thân không phải JSON → báo theo mã HTTP ở dưới */ }
      if (x.status >= 300 || !j.duong_dan) hong(new Error(`${f.name}: ${j.loi || "tải lên Studio lỗi (mã " + x.status + ")"}`)); else ok(j);
    };
    x.onerror = () => hong(new Error(`${f.name}: mất kết nối Studio khi đang tải lên`));
    x.onabort = () => hong(new Error(`${f.name}: đã huỷ tải lên`));
    x.send(nguon ? null : f);
  });
}
// Mở hộp chọn trình duyệt ngay trong lần bấm của người dùng, trước mọi await/fetch.
$("#nutKem").addEventListener("click", () => chonTepTrinhDuyet("tat-ca"));
function chonDac(loai, nutId) {
  if (!hoSo(S.hs)) { bao("Tạo hồ sơ kênh trước đã", true); return; }
  return chonTepTrinhDuyet(loai, loai === "mau" ? "mau" : "phu");
}
$("#nutThuMuc").addEventListener("click", () => chonDac("thu-muc", "#nutThuMuc"));
$("#nutMau").addEventListener("click", () => chonDac("mau", "#nutMau"));
$("#chonTep").addEventListener("change", (e) => { taiLen([...e.target.files]); e.target.value = ""; });
$("#nutMoKho").addEventListener("click", () => { chonPhai("kho"); if (innerWidth <= 1020) $("#khung").classList.add("mo-phai"); else $("#khung").classList.remove("an-phai"); $("#khoTim").focus(); });
$("#goiY").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  const g = b.dataset.goi;
  if (g === "dung") chonTepTrinhDuyet("tat-ca");
  else if (g === "hoc") { moHoSo("hoc"); }
  else if (g === "bia") { o.value = "Làm lại ảnh bìa cho video này (AI tự thiết kế): "; o.focus(); tuCao(); }
  else if (g === "hoi") {                                       // 1.4.2 (4.7): một luồng làm quen — dẫn sang Nạp nhanh của Đạo diễn
    if (typeof window.ddMoNap === "function") { window.ddMoNap().then((ok) => { if (!ok) { o.value = "Hỏi mình 6 câu trong HOI.md để hoàn thiện hồ sơ kênh này (màu, gu, thứ cấm, kiểu bìa)."; o.focus(); tuCao(); nutGui(); } }); }
    else { o.value = "Hỏi mình 6 câu trong HOI.md để hoàn thiện hồ sơ kênh này (màu, gu, thứ cấm, kiểu bìa)."; o.focus(); tuCao(); nutGui(); }
  }
});
// thả: video từ máy → tải lên; tài nguyên từ kho → đính vào yêu cầu
let demKeo = 0;
const coFile = (e) => [...(e.dataTransfer?.types || [])].includes("Files");

// ---------------------------------------------------------------- 1.2.21: soạn việc ĐƠN GIẢN / ĐẦY ĐỦ
// Chỉ là giao diện: gom tệp + ghi chú vào đúng các trường gửi việc cũ (S.dinh, /api/viec/<id>/gui). Máy không thêm gu hay lời khuyên nào;
// ghi chú đi nguyên văn cho AI. Cờ don_gian duy nhất báo server không dò chữ trong ghi chú để tách việc.
const DG_MUC = ["chinh", "phu", "mau"];
const DG_GIU_Y = { chinh: "Ghi chú cho clip này (tuỳ chọn)", phu: "Dùng tệp này khi nào, ở đâu (tuỳ chọn)", mau: "Muốn lấy gì từ mẫu này (tuỳ chọn)" };
function cheDoSoan() {
  let m = nho.lay("che_do_soan", "");
  if (m !== "don_gian" && m !== "day_du") { m = "day_du"; nho.dat("che_do_soan", m); }   // máy đã dùng Studio giữ giao diện cũ; khách mới vào Đơn giản
  return m;
}
const anhThuNho = (d) => (d.duong_dan && ["video", "mau", "anh"].includes(d.kind)) ? `/api/thumb?p=${encodeURIComponent(d.duong_dan)}` : "";
const dgDung = () => !!hoSo(S.hs) && S.view === "chat" && !["hoc", "dao_dien"].includes(S.viecData?.loai);   // việc Đạo diễn: ô chat thường, không form dựng
const dgMoi = () => dgDung() && !(S.viecData?.tin || []).length;
// việc mới theo lựa chọn đã nhớ; đoạn chat đang làm mặc định là ô chat, bấm Đơn giản thì mở form cho riêng việc đó, gửi xong đóng lại
const dgBat = () => dgDung() && (dgMoi() ? cheDoSoan() === "don_gian" : !!S.viec && S.dgMoTiep === S.viec);
const DG_HINH = {
  video: '<rect x="4" y="5" width="16" height="14" rx="2.5"/><path d="M10 9.5v5l4-2.5z"/>',
  mau: '<rect x="4" y="5" width="16" height="14" rx="2.5"/><path d="M10 9.5v5l4-2.5z"/>',
  anh: '<rect x="4" y="5" width="16" height="14" rx="2.5"/><circle cx="9" cy="10" r="1.5"/><path d="m5 17 5-4 3 2.5 2-1.5 4 3"/>',
  am: '<path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>',
  tai_lieu: '<path d="M7 3.5h7l4 4V20a.5.5 0 0 1-.5.5h-10.5a.5.5 0 0 1-.5-.5V4a.5.5 0 0 1 .5-.5z"/><path d="M9 12h6M9 16h6"/>',
  thu_muc: '<path d="M3.5 7.5a2 2 0 0 1 2-2h4l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
  khac: '<path d="M4 7.5 12 4l8 3.5-8 3.5z"/><path d="M4 12l8 3.5 8-3.5M4 16.5 12 20l8-3.5"/>',
};
function dgGan(d) {
  if (S.dgTha && DG_MUC.includes(S.dgTha)) { d.muc = S.dgTha; if (d.muc === "mau" && d.kind === "video") d.kind = "mau"; }
  return d;
}
function mucCua(d) {
  if (d.kind === "mau") return "mau";
  if (d.kind === "video" && d.muc !== "phu") return "chinh";
  return "phu";
}
const dgDs = (muc) => S.dinh.filter((d) => mucCua(d) === muc);
const dgCoChinh = () => dgDs("chinh").some((d) => !d.loi);
function dgDoiMuc(d, muc) { d.muc = muc; if (muc === "mau") d.kind = "mau"; else if (d.kind === "mau") d.kind = "video"; veDinh(); }
function dgDoiCho(d, buoc) {
  const ds = dgDs("chinh"), i = ds.indexOf(d), k = ds[i + buoc];
  if (!k) return;
  const a = S.dinh.indexOf(d), b = S.dinh.indexOf(k);
  [S.dinh[a], S.dinh[b]] = [S.dinh[b], S.dinh[a]];
  veDinh();
}
function dgNhan(d) { return d.kind === "kho" ? d.loai_ten : d.kind === "giong" ? "giọng" : TEN_DINH[d.kind] || "tệp"; }
function hangDg(d) {
  if (!d._h) {
    const trang = el("span", { class: "s" }), ten = el("span", { class: "t" });
    const chon = (d.kind === "video" || d.kind === "mau") ? el("select", { "aria-label": "Vai của clip", onchange: (e) => dgDoiMuc(d, e.target.value) },
      el("option", { value: "chinh" }, "Chính"), el("option", { value: "phu" }, "Phụ"), el("option", { value: "mau" }, "Mẫu")) : null;
    const len = el("button", { class: "dg-len", type: "button", "aria-label": "Đưa clip lên trước", onclick: () => dgDoiCho(d, -1) }, "↑");
    const xuong = el("button", { class: "dg-len", type: "button", "aria-label": "Đưa clip xuống sau", onclick: () => dgDoiCho(d, 1) }, "↓");
    const ghi = el("textarea", { rows: 2, maxlength: 1000, "aria-label": "Ghi chú cho " + (d.ten || "tệp"), oninput: (e) => { d.note = e.target.value; e.target.style.height = "auto"; e.target.style.height = e.target.scrollHeight + "px"; } });
    const tile = el("div", { class: "dg-tile" + (d.kind === "anh" ? " la-anh" : ""), html: `<svg viewBox="0 0 24 24">${DG_HINH[d.kind] || DG_HINH.khac}</svg>` });
    const anh = el("img", { alt: "", draggable: "false", onload: () => tile.classList.add("co-anh"), onerror: () => tile.classList.remove("co-anh") });
    tile.append(anh);
    d._h = el("div", { class: "dg-hang", draggable: "true",
        ondragstart: (e) => { if (e.target.closest?.("textarea,select")) { e.preventDefault(); return; } S.dgKeo = d; e.dataTransfer.setData("application/x-dg", "1"); },
        ondragover: (e) => { if (S.dgKeo && mucCua(S.dgKeo) === mucCua(d)) e.preventDefault(); },
        ondrop: (e) => { const k = S.dgKeo; S.dgKeo = null; if (!k || k === d || mucCua(k) !== mucCua(d)) return; e.preventDefault(); e.stopPropagation(); S.dinh.splice(S.dinh.indexOf(k), 1); S.dinh.splice(S.dinh.indexOf(d), 0, k); veDinh(); },
        ondragend: () => { S.dgKeo = null; } },
      tile,
      el("div", { class: "dg-hang-than" },
        el("div", { class: "dg-hang-tren" }, ten,
          el("button", { class: "x", type: "button", "aria-label": "Bỏ " + (d.ten || "tệp này"), onclick: () => { d.xhr?.abort(); S.dinh.splice(S.dinh.indexOf(d), 1); veDinh(); } }, "×")),
        el("div", { class: "dg-hang-phu" }, el("span", { class: "l" }, dgNhan(d)), trang, el("span", { class: "dg-gian" }), len, xuong, chon),
        ghi));
    d._v = { trang, ten, chon, ghi, len, xuong, anh };
  }
  const v = d._v, muc = mucCua(d), thumb = anhThuNho(d);
  if (thumb && v.anh.dataset.u !== thumb) { v.anh.dataset.u = thumb; v.anh.src = thumb; }
  v.ten.textContent = d.ten || ""; v.ten.title = d.duong_dan || d.ten || "";
  v.trang.textContent = d.dangLink ? "đang tải…" : d.loi ? "lỗi" : d.kind === "kho" || d.kind === "giong" ? "" : d.duong_dan ? (d.mb ? `${d.mb} MB` : "trên máy") : `${d.pct || 0}%`;
  d._h.classList.toggle("loi", !!d.loi);
  if (v.chon) v.chon.value = muc;
  v.len.hidden = v.xuong.hidden = muc !== "chinh";
  v.ghi.placeholder = DG_GIU_Y[muc];
  if (document.activeElement !== v.ghi) v.ghi.value = d.note || "";
  return d._h;
}
function veDg() {
  for (const muc of DG_MUC) {
    const o_ = $("#dgDs_" + muc), hang = dgDs(muc).map(hangDg);
    if (hang.length !== o_.children.length || hang.some((h, i) => h !== o_.children[i])) o_.replaceChildren(...hang);   // không thay khi không đổi: giữ con trỏ đang gõ ghi chú lúc tệp tải lên
    $("#dgRong_" + muc).hidden = hang.length > 0;
    if (muc === "mau") $("#dgMucO").hidden = !hang.length;
    o_.closest(".dg-muc").classList.toggle("co-tep", hang.length > 0);
  }
}
async function dgNapBai() {
  const hs = S.hs; if (S.dgHs === hs) return;
  S.dgHs = hs; S.dgBaiChon = "";
  $("#dgBaiO").hidden = true;
  let ds = [];
  try { ds = ((await api(`/api/ho-so/${hs}`)).thu_vien_hoc || []).filter((b) => b.bat).slice(0, 3); } catch { return; }   // tóm tắt chỉ đưa cho AI 3 bài đang bật mới nhất
  if (S.hs !== hs) return;
  $("#dgBai").replaceChildren(el("option", { value: "" }, "Không chỉ định"), ...ds.map((b) => el("option", { value: b.ten }, b.ten)));
  $("#dgBaiO").hidden = !ds.length;
}
function dgCapNhat() {
  const dung = dgDung(), bat = dgBat(), moi = dgMoi();
  if (bat && !S.dgDangMo) $("#soan").scrollTop = 0;                     // mở form luôn thấy từ đầu
  S.dgDangMo = bat;
  $("#dgDau").hidden = !dung; $("#dgThan").hidden = !bat; $("#dgYc").hidden = !bat;
  $("#soan").classList.toggle("don-gian", bat);
  $("#troChuyen").classList.toggle("soan-dg", bat);
  $("#dgNutDonGian").setAttribute("aria-pressed", bat ? "true" : "false");
  $("#dgNutDayDu").setAttribute("aria-pressed", dung && !bat ? "true" : "false");
  if (!dung) return;
  $("#dgKenh").textContent = (moi ? "Việc mới" : "Sửa tiếp video này") + " · " + (hoSo(S.hs)?.kenh || "");
  if (bat) {
    $("#dgTen_chinh").textContent = moi ? "Video chính" : "Thêm clip chính";
    $("#dgEm_chinh").textContent = moi ? "Bắt buộc" : "Tuỳ chọn";
    $("#dgRongTen_chinh").textContent = moi ? "Thêm video chính" : "Thêm clip chính";
    $("#dgRongMo_chinh").textContent = moi ? "Clip người nói. Nhiều clip sẽ nối theo thứ tự ở đây thành một video. Kéo thả vào đây cũng được." : "Chỉ thêm khi cần ghép thêm cảnh quay vào video này.";
    $("#dgChuGui").textContent = S.dangGui ? "Đang gửi…" : moi ? "Dựng video" : "Gửi yêu cầu sửa";
    veDg(); dgNapBai();
  }
}
function dgLoi() {
  const yc = o.value.trim(), chinh = dgDs("chinh"), phu = dgDs("phu"), mau = dgDs("mau"), bai = S.dgBaiChon || "";
  const ten = (d) => { const t = d.ten || d.duong_dan || ""; return S.dinh.filter((x) => x.ten === d.ten).length > 1 && d.duong_dan ? d.duong_dan : t; };
  const dong = (d, i) => `${i != null ? `${i + 1}.` : "-"} ${ten(d)}${d.link ? ` (tải từ ${d.link})` : ""}${d.note?.trim() ? `: ${d.note.trim()}` : ""}`;
  const coGhi = S.dinh.some((d) => d.note?.trim()), tiep = !dgMoi();
  if (tiep ? (!S.dinh.length && !bai) : (!coGhi && !phu.length && !mau.length && !bai && chinh.length <= 1)) return yc;   // không có gì thêm: gửi như đường cũ
  const p = [yc || (tiep ? "Làm theo ghi chú từng tệp bên dưới." : "Không có yêu cầu chung: tự quyết theo hồ sơ kênh.")];
  p.push(tiep ? "Đây là yêu cầu sửa tiếp video của việc này: giữ dự án và công thức hiện có, chỉ đổi phần được nêu. Vai từng tệp do người dùng chỉ rõ trong form."
              : "Vai từng tệp do người dùng chỉ rõ trong form, không hỏi lại tệp nào là chính.");
  if (chinh.length) p.push((tiep ? "CLIP CHÍNH THÊM (ghép vào video này theo đúng thứ tự):\n" : "VIDEO CHÍNH (clip người nói của MỘT video, nối đúng thứ tự này, dùng --video):\n") + chinh.map((d, i) => dong(d, i)).join("\n"));
  if (phu.length) p.push((tiep ? "TƯ LIỆU PHỤ MỚI (dùng trong công thức của dự án này):\n" : "TƯ LIỆU PHỤ (video ở đây dùng --phu, không phải clip chính):\n") + phu.map((d) => dong(d)).join("\n"));
  if (mau.length) p.push(`VIDEO MẪU (mức giống: ${$("#dgMuc")?.selectedOptions[0]?.textContent || "Lấy ý"}; ghi chú nói rõ muốn lấy gì):\n` + mau.map((d) => dong(d)).join("\n"));
  if (bai) p.push("Bài học ưu tiên trong các bài đang bật của kênh: " + bai);
  return p.join("\n\n");
}
function dgKiem() {
  if (S.dinh.some((d) => d.loi)) return "Có tệp bị lỗi. Bỏ tệp đó hoặc thêm lại rồi gửi.";
  if (dgMoi() && !dgCoChinh()) return "Thêm ít nhất một video chính.";
  if (!dgMoi() && !o.value.trim() && !S.dinh.length) return "Ghi yêu cầu sửa hoặc thêm tệp rồi gửi.";
  if (S.dinh.filter((d) => d.kind === "video").length > 20) return "Mỗi việc nhận tối đa 20 video chính và phụ.";
  if (dgDs("mau").length > 3) return "Mỗi việc nhận tối đa 3 video mẫu.";
  if (dgLoi().length + (typeof window.gnThongSo === "function" ? window.gnThongSo().length : 0) > 12000) return "Yêu cầu và ghi chú quá dài (tối đa 12.000 ký tự). Rút gọn rồi gửi.";
  return "";
}
function dgDoi(m) {
  if (m === (dgBat() ? "don_gian" : "day_du")) return;
  if (m === "day_du") {                                                 // sang Đầy đủ: ghi chú chuyển thành chữ trong ô yêu cầu, không mất
    const goc = { yc: o.value, ghi: S.dinh.map((d) => [d, d.note || ""]) };
    o.value = dgLoi(); goc.gop = o.value; S.dgGoc = goc; S.dinh.forEach((d) => { d.note = ""; });
  } else if (S.dgGoc && o.value === S.dgGoc.gop) {                       // 1.3.0 (L2): về Đơn giản mà chưa sửa chữ gộp → trả ghi chú từng clip + yêu cầu gốc (không gộp, không gửi trùng)
    o.value = S.dgGoc.yc; for (const [d, ghi] of S.dgGoc.ghi) if (S.dinh.includes(d)) d.note = ghi;
    S.dgGoc = null;
  } else S.dgGoc = null;
  if (dgMoi()) nho.dat("che_do_soan", m);                               // đoạn chat đang làm: chỉ mở/đóng form của việc này, không đổi lựa chọn cho việc mới
  else S.dgMoTiep = m === "don_gian" ? S.viec : null;
  dgCapNhat(); veDinh(); tuCao();
  o.placeholder = khoaChat() ? lyDoKhoa() : goiYSoan();
}
$("#dgNutDonGian").addEventListener("click", () => dgDoi("don_gian"));
document.addEventListener("click", (e) => {                             // 1.3.0 (L17): cửa sổ hẹp — chọn xong ở cột trái nổi thì thu cột lại
  if (matchMedia("(max-width: 720px)").matches && e.target.closest?.(".trai .hs-hang, .trai .viec-hang, .trai .nut-viec-moi")) setTimeout(() => document.activeElement?.blur?.(), 0);
});
$("#dgNutDayDu").addEventListener("click", () => dgDoi("day_du"));
$("#dgBai").addEventListener("change", (e) => { S.dgBaiChon = e.target.value; });
async function dgThemLink() {
  const n = $("#dgLink"), url = n.value.trim();
  if (!url) { n.focus(); return; }
  if (!/^https?:\/\/\S+$/i.test(url)) { bao("Link phải bắt đầu bằng http:// hoặc https://", true); return; }
  if (S.dinh.some((x) => x.link === url)) { n.value = ""; return; }
  // 1.2.23 (B-09): nút × gỡ chip link đang tải = huỷ thật (AbortController) + gỡ cờ "đang tải" NGAY và cho phần tự gửi chạy tiếp
  // như x.onabort của taiLen — không để "Đợi tải xong sẽ tự gửi" khoá nút Gửi tới khi /api/tai-mau trả về (có thể ~10 phút).
  const ac = typeof AbortController === "function" ? new AbortController() : null;
  const d = { kind: "mau", muc: "mau", ten: url, link: url, pct: 0, dangLink: true,
    xhr: { abort() { d.huy = true; d.xhr = null; d.dangLink = false; try { ac?.abort(); } catch { /* trình duyệt cũ */ } setTimeout(() => { veDinh(); sauTaiXong(); }, 0); } } };
  S.dinh.push(d); n.value = ""; veDinh();
  try {
    const r = await api("/api/tai-mau", { url }, ac ? { signal: ac.signal } : {});
    if (!d.huy) Object.assign(d, { duong_dan: r.duong_dan, ten: r.ten, mb: r.mb });
  } catch (loi) { if (!d.huy) { d.loi = true; bao(loi.message, true); } }
  if (d.huy) return;                                                     // đã gỡ chip và đã gọi sauTaiXong lúc huỷ
  d.dangLink = false; d.xhr = null; veDinh();
  sauTaiXong();                                                         // 1.2.23 (B-09): link lỗi → huỷ tự gửi, báo rõ
}
$("#dgNutLink").addEventListener("click", dgThemLink);
$("#dgLink").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); dgThemLink(); } });
$("#dgThan").addEventListener("click", (e) => {
  const n = e.target.closest("[data-chon]"); if (!n) return;
  if (!hoSo(S.hs)) { bao("Tạo hồ sơ kênh trước đã", true); return; }
  const c = n.dataset.chon;
  chonTepTrinhDuyet({ chinh: "video", phu: "tat-ca", "thu-muc": "thu-muc", mau: "mau" }[c], c === "thu-muc" ? "phu" : c);
});
for (const k of ["dragover", "dragleave", "drop"]) $("#dgThan").addEventListener(k, (e) => {
  const m = e.target.closest?.(".dg-muc");
  document.querySelectorAll(".dg-muc.tha").forEach((x) => { if (x !== m || k !== "dragover") x.classList.remove("tha"); });
  if (m && k === "dragover" && coFile(e)) m.classList.add("tha");
});

const coKho = (e) => [...(e.dataTransfer?.types || [])].includes("application/x-kho");
addEventListener("dragenter", (e) => { if (coFile(e)) { demKeo++; if (!dgBat()) $("#lopTha").hidden = false; } else if (coKho(e)) $("#soan").classList.add("tha-vao"); });
addEventListener("dragleave", (e) => { if (coFile(e) && --demKeo <= 0) { demKeo = 0; $("#lopTha").hidden = true; } });
addEventListener("dragover", (e) => { if (coFile(e) || coKho(e)) e.preventDefault(); });
addEventListener("dragend", () => $("#soan").classList.remove("tha-vao"));
addEventListener("drop", (e) => {
  $("#soan").classList.remove("tha-vao");
  if (coKho(e)) { e.preventDefault(); try { themKho(JSON.parse(e.dataTransfer.getData("application/x-kho"))); } catch {} return; }
  if (!coFile(e)) return;
  e.preventDefault(); demKeo = 0; $("#lopTha").hidden = true;
  if (!hoSo(S.hs)) { bao("Tạo hồ sơ kênh trước đã", true); return; }
  if (S.view !== "chat") dongHoSo();
  S.dgTha = dgBat() ? (e.target.closest?.("[data-muc]")?.dataset.muc || null) : null;
  taiLen([...e.dataTransfer.files]);
  S.dgTha = null;
});

/* ---------- PHẢI ---------- */
function chonPhai(p) {
  S.phai = p;
  $$("#phaiThe button[data-p]").forEach((b) => b.classList.toggle("chon", b.dataset.p === p));
  $("#pQuyTrinh").hidden = p !== "quy-trinh"; $("#pKho").hidden = p !== "kho";
  $("#nutKhoRong").hidden = p !== "kho";
  if (p !== "kho") khoRong(false);
  if (p === "kho" && !S.kho.daTai) taiKho();
  if (p === "quy-trinh") veQuyTrinh();
}
$("#phaiThe").addEventListener("click", (e) => { const b = e.target.closest("button[data-p]"); if (b) chonPhai(b.dataset.p); });

// 1.2.19: KHO ĐẨY RỘNG tại chỗ — sidebar trái tự thu, kho chiếm ~60 % màn hình; bấm lại / Esc / đổi tab → thu về. Không mở cửa sổ mới.
function khoRong(bat) {
  const k = $("#khung");
  if (bat === undefined) bat = !k.classList.contains("kho-rong");
  if (bat && S.phai !== "kho") chonPhai("kho");
  k.classList.toggle("kho-rong", bat);
  if (bat) { k.classList.remove("an-phai"); if (innerWidth <= 1020) k.classList.add("mo-phai"); }
  const n = $("#nutKhoRong"); n.setAttribute("aria-pressed", bat ? "true" : "false"); n.title = bat ? "Thu kho về (Esc)" : "Đẩy rộng kho ra giữa màn hình (Esc để thu lại)";
  const m = $("#khoMoRong"); if (m) m.textContent = bat ? "⤡ Thu kho về" : "⤢ Đẩy rộng kho";
  nho.dat("khoRong", bat ? "1" : "");
}
$("#nutKhoRong").addEventListener("click", () => khoRong());
$("#khoMoRong").addEventListener("click", () => khoRong());

function veQuyTrinh() {
  if (!S.tq || !S.kd) return;
  const tb = S.kd.ten_buoc, dc = S.tq.dong_co;
  // một việc có thể dựng nhiều video — mỗi video một phiếu: phiếu mới nhất mở rộng, phiếu cũ thu gọn (bấm để mở)
  const ds = S.tq.phieu_ds?.length ? S.tq.phieu_ds : (S.tq.phieu ? [S.tq.phieu] : []);
  S.moPhieu ||= new Set();
  const vePhieu = (p, cuoi) => {
    const khoa = `${p.ten}|${p.mo_luc}`, xong = !!p.buoc["11"];
    const mo = cuoi ? !S.moPhieu.has("dong:" + khoa) : S.moPhieu.has(khoa);
    const hsP = hoSo(p.ho_so) || { kenh: p.ho_so, mau: "" };
    const ke = Object.keys(tb).find((k) => !p.buoc[k]);
    const daXong = Object.keys(p.buoc).length;
    const lat = () => { if (cuoi) S.moPhieu.has("dong:" + khoa) ? S.moPhieu.delete("dong:" + khoa) : S.moPhieu.add("dong:" + khoa); else S.moPhieu.has(khoa) ? S.moPhieu.delete(khoa) : S.moPhieu.add(khoa); veQuyTrinh(); };
    const dau = el("button", { type: "button", class: "phieu-dau", onclick: lat, "aria-expanded": String(mo) },
      el("p", { class: "nhan-muc" }, xong ? el("span", { class: "nm-tt" }, ic("xong"), "Phiếu đã giao") : "Đang làm"),
      el("h3", {}, p.ten),
      el("div", { class: "phieu-tags" },
        el("span", { class: "tag-hs" }, el("i", { style: `background:${mauCham(hsP.mau)}` }), hsP.kenh),
        el("span", {}, { dung: "dựng video", hoc: "học từ video", "ho-so": "hồ sơ" }[p.loai] || p.loai),
        el("span", {}, "mở " + (p.mo_luc || "").slice(-5)),
        p.buoc["11"]?.dau_ra ? el("span", {}, "→ " + tenFile(p.buoc["11"].dau_ra)) : null));
    if (!mo) return el("div", { class: "phieu thu-gon" + (xong ? " da-giao" : "") }, dau);
    const buoc = Object.entries(tb).map(([k, ten]) => {
      const b = p.buoc[k], nhap = (p.nhap || {})[k];
      const lop = b ? "xong" : k === ke && !xong ? "ke" + (viecChay(S.viec) ? " chay" : "") : "";
      return el("li", { class: "buoc " + lop },
        el("span", { class: "so" }, b ? ic("xong") : k), el("span", { class: "ten" }, ten),
        b?.dau_ra ? el("span", { class: "ra", title: b.dau_ra }, (b.luc ? b.luc.slice(0, 5) + " · " : "") + b.dau_ra)
          : nhap?.length ? el("span", { class: "ra nhap", title: nhap.join("\n") }, `đang tra: ${nhap.length} lượt — ${nhap[nhap.length - 1].slice(6)}`) : null);
    });
    return el("div", { class: "phieu" }, dau, el("ol", { class: "buoc-ds" }, buoc),
      el("div", { class: "phieu-chan" }, p.ho_so !== S.hs ? `Phiếu này của hồ sơ “${hsP.kenh}”. ` : "",
        "Dựng thật cần đủ bước 1–7 (bước 5, 7 phải ghi lý do); giao cần 1–10 và ảnh bìa."));
  };
  const phieu = ds.length
    ? el("div", { class: "ds-phieu" },
      ds.length > 1 ? el("p", { class: "nhan-muc" }, `Phiếu của việc này · ${ds.length} video`) : null,
      ds.map((p, i) => vePhieu(p, i === ds.length - 1)))
    : el("div", {},
      el("p", { class: "phieu-trong" }, "Chưa có phiếu nào đang mở. Mỗi video đi 3 phần: ĐỌC (máy) · TƯ DUY (AI nghĩ một lần) · DỰNG (máy dựng một lần, AI nhìn lại). Luật cứng máy tự kiểm và tự sửa trong từng phần."),
      el("div", { class: "phieu mo-nhat" }, el("ol", { class: "buoc-ds" }, [
        ["1", "ĐỌC — máy đọc lời, mặt, cảnh, cắt lặng"],
        ["2", "TƯ DUY — AI nhìn khung hình, thiết kế toàn bộ video một lần (chữ, bố cục, nhạc, bìa)"],
        ["3", "DỰNG — máy kiểm luật chất lượng, dựng, vẽ bìa; AI nhìn lại, sửa nếu cần, giao"],
      ].map(([k, ten]) => el("li", { class: "buoc" }, el("span", { class: "so" }, k), el("span", { class: "ten" }, ten))))));
  const hs = S.hsData && S.hsData.ten === S.hs ? S.hsData : null;
  if (!hs && S.hs && !S.dangTaiHs) taiHoSo();
  const khoi = hs ? el("div", { class: "khoi-phai" },
    el("h4", { class: "nhan-muc" }, "Đã ghi vào hồ sơ", el("button", { type: "button", onclick: () => moHoSo("lich-su") }, "Mở hồ sơ →")),
    el("div", { class: "so-hs" },
      el("div", {}, el("b", {}, hs.lich_su.filter((x) => x.loai === "dung").length), el("span", {}, "video đã giao")),
      el("div", {}, el("b", {}, hs.bai_hoc.length), el("span", {}, "bài đã học")),
      el("div", {}, el("b", {}, hs.gop_y.length), el("span", {}, "góp ý"))),
    el("ul", { class: "ls-mini" }, hs.lich_su.slice(0, 5).map((x) => el("li", {}, el("span", {}, x.ten), el("time", {}, (x.mo_luc || "").slice(5))))))
    : null;
  // đầu ra của việc đang xem: mỗi video đã giao một dòng có bìa — bấm để nhảy tới thẻ video trong chat
  const daGiao = (S.viecData?.tin || []).filter((t) => t.vai === "video");
  const dauRa = daGiao.length ? el("div", { class: "khoi-phai" },
    el("h4", { class: "nhan-muc" }, `Video đã giao · ${daGiao.length}`),
    el("div", { class: "ds-giao" }, daGiao.slice().reverse().map((t) => el("button", { type: "button", class: "giao-hang",
      onclick: () => { const n = [...$$(".the-video")].find((x) => x.dataset.tep === t.tep); if (S.view !== "chat") dongHoSo(); n?.scrollIntoView({ behavior: "smooth", block: "center" }); } },
      el("span", { class: "giao-bia", style: t.bia ? `background-image:url("${media(t.bia)}")` : "" }),
      el("span", { class: "giao-tt", title: tenFile(t.tep) }, el("b", {}, tenGon(t.tep)), el("small", {}, el("i", { class: "cham tot" }), gio(t.luc) + " · bấm để xem"))))))
    : null;
  const p2 = vePhieu2DS();
  $("#pQuyTrinh").replaceChildren(...[dauRa, p2 || phieu, khoi].filter(Boolean));
}

/* kho */
const TEN_LOAI = { hieu_ung: "hiệu ứng", kieu_chu: "kiểu chữ", nhac: "nhạc", sfx: "SFX", font: "font", nen: "nền", chong: "lớp chồng", lut: "LUT", video: "video", icon: "icon", anh: "ảnh" };
async function taiKho(them = false) {
  const k = S.kho; k.daTai = true;
  if (!them) k.trang = 0;
  const r = await api(`/api/kho?loai=${k.loai}&q=${encodeURIComponent(k.q)}&trang=${k.trang}`).catch(() => ({ ds: [], tong: 0 }));
  k.ds = them ? k.ds.concat(r.ds) : r.ds; k.tong = r.tong;
  veKho();
}
function veKho() {
  const k = S.kho, nhom = S.kd?.kho?.nhom || [];
  $("#khoNhom").replaceChildren(...nhom.map((n) => el("button", { type: "button", class: n.ma === k.loai ? "chon" : "", onclick: () => { k.loai = n.ma; taiKho(); } }, n.ten, el("span", {}, n.so))));
  const ds = $("#khoDs");
  if (!k.ds.length) { ds.replaceChildren(el("p", { class: "kho-goi" }, k.q ? "Không thấy gì khớp." : "Kho trống ở mục này.")); return; }
  ds.replaceChildren(...k.ds.map(hangKho), k.ds.length < k.tong ? el("button", { class: "nut nut-phu kho-them", type: "button", onclick: () => { k.trang++; taiKho(true); } }, `Xem thêm (${k.tong - k.ds.length})`) : "");
  $$(".k-hang.font .k-ten", ds).forEach((n) => quanSat.observe(n));
}
const iconPhat = '<svg viewBox="0 0 24 24"><path d="M8 5.5v13l10-6.5z"/></svg>';
function hangKho(x) {
  const keo = (e) => { e.dataTransfer.setData("application/x-kho", JSON.stringify(x)); e.dataTransfer.setData("text/plain", x.ten); e.dataTransfer.effectAllowed = "copy"; };
  let dau, ten = x.ten, phu = "";
  if (x.loai === "hieu_ung") { dau = el("span", { class: "k-dau" }, x.so); phu = (x.che ? "tác giả chê · " : "") + x.dung_khi; ten = `${x.ten}`; }
  else if (x.loai === "kieu_chu") { dau = el("span", { class: "k-dau", style: x.mau[0] ? `color:${x.mau[0]}` : "" }, "Aa"); phu = x.dung_khi || x.nhom; }
  else if (x.loai === "nhac" || x.loai === "sfx") {
    dau = el("button", { class: "k-dau", type: "button", "aria-label": "Nghe thử", html: iconPhat, onclick: (e) => { e.stopPropagation(); ngheThu(x.duong, e.currentTarget.closest(".k-hang")); } });
    phu = [x.giay ? `${x.giay.toFixed(1)}s` : "", (x.the || []).slice(0, 3).join(", "), x.nhom].filter(Boolean).join(" · ");
  } else if (x.loai === "nen" || x.loai === "anh" || x.loai === "icon") {
    const anh = /\.(png|jpe?g|webp)$/i.test(x.duong);
    dau = el("button", { class: "k-dau", type: "button", onclick: () => anh && xemLon(media(x.duong, 1)) }, anh ? el("img", { src: media(x.duong, 1), loading: "lazy", alt: "" }) : "MP4");
    phu = [(x.the || []).slice(0, 3).join(", "), x.nhom].filter(Boolean).join(" · ");
  } else { dau = el("span", { class: "k-dau" }, (x.ten.split(".").pop() || "").slice(0, 4).toUpperCase()); phu = [(x.the || []).slice(0, 3).join(", "), x.nhom].filter(Boolean).join(" · "); }
  const tenNut = x.loai === "font" ? el("div", { class: "k-ten", "data-font": x.duong, title: x.ten }, "Dựng video " + x.ten.replace(/\.(ttf|otf)$/i, "")) : el("div", { class: "k-ten", title: ten }, ten);
  return el("div", { class: `k-hang ${x.loai}${x.che ? " che" : ""}`, draggable: "true", ondragstart: keo, title: x.duong || x.dung_khi || "" },
    dau, el("div", { class: "k-than" }, tenNut,
      el("div", { class: "k-phu" }, x.loai === "kieu_chu" && x.mau.length ? el("span", { class: "k-mau" }, x.mau.map((m) => el("i", { style: `background:${m}` }))) : null, phu)),
    el("button", { class: "k-them", type: "button", title: "Thêm vào yêu cầu", onclick: () => themKho(x) }, "+"));
}
let henTim;
$("#khoTim").addEventListener("input", (e) => { clearTimeout(henTim); henTim = setTimeout(() => { S.kho.q = e.target.value.trim(); taiKho(); }, 220); });
const fontNap = new Map();
function napFont(p) {
  if (fontNap.has(p)) return fontNap.get(p);
  const ho = "kho" + fontNap.size; fontNap.set(p, ho);
  new FontFace(ho, `url("${media(p, 1)}")`).load().then((f) => document.fonts.add(f)).catch(() => {});
  return ho;
}
const quanSat = new IntersectionObserver((ds) => { for (const d of ds) if (d.isIntersecting) { d.target.style.fontFamily = `"${napFont(d.target.dataset.font)}", var(--f-than)`; quanSat.unobserve(d.target); } }, { rootMargin: "120px" });
const nghe = $("#nghe");
function ngheThu(p, hang) {
  const dang = $(".k-hang.dang-nghe");
  if (dang === hang && !nghe.paused) { nghe.pause(); return; }
  nghe.src = media(p, 1); nghe.play().catch(() => {});
  dang?.classList.remove("dang-nghe"); hang.classList.add("dang-nghe");
}
nghe.addEventListener("pause", () => $(".k-hang.dang-nghe")?.classList.remove("dang-nghe"));

/* ---------- HỒ SƠ ---------- */
async function taiHoSo() {
  if (!S.hs) return; S.dangTaiHs = true;
  try { S.hsData = await api(`/api/ho-so/${S.hs}`); } catch { S.hsData = null; }
  S.dangTaiHs = false;
  if (S.phai === "quy-trinh") veQuyTrinh();
}
async function moHoSo(the) {
  if (!S.hs) return;
  S.view = "ho-so"; if (the) S.hsThe = the;
  hienView(); veTrai(); veDauGiua();
  await taiHoSo(); veHoSo();
}
function dongHoSo() { S.view = "chat"; hienView(); veTrai(); veDauGiua(); veTroChuyen(); }
$("#hsDong").addEventListener("click", dongHoSo);
$("#hsLuuTru").addEventListener("click", async () => {
  const h = hoSo(S.hs); if (!h) return;
  if (!confirm(`Lưu trữ hồ sơ “${h.kenh}”?\n\nHồ sơ và các việc của nó được cất đi, không hiện trong danh sách nữa. Dữ liệu không bị xoá (nằm ở nao/ca-nhan/.luu-tru).`)) return;
  try { await api(`/api/ho-so/${S.hs}/luu-tru`, {}); bao("Đã lưu trữ hồ sơ"); S.hs = ""; S.viec = null; S.view = "chat"; S.moc = {}; await lay(); chonViec(null); }
  catch (x) { bao(x.message, true); }
});
$("#hsXoa").addEventListener("click", async () => {
  const h = hoSo(S.hs); if (!h) return;
  const go = prompt(`XOÁ HẲN hồ sơ “${h.kenh}”?

Xoá: gu riêng, thương hiệu, thư viện học, góp ý và mọi đoạn chat của hồ sơ — KHÔNG lấy lại được.
Giữ nguyên: video đã giao và thư mục dự án.

Gõ đúng mã hồ sơ “${S.hs}” để xác nhận:`);
  if (go === null) return;
  if (go.trim() !== S.hs) { bao("Gõ chưa đúng mã hồ sơ — không xoá", true); return; }
  try { await api(`/api/ho-so/${S.hs}/xoa`, { xac_nhan: go.trim() }); bao("Đã xoá hồ sơ"); S.hs = ""; S.viec = null; S.view = "chat"; S.moc = {}; await lay(); chonViec(null); }
  catch (x) { bao(x.message, true); }
});
$("#hsThe").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { S.hsThe = b.dataset.the; veHoSo(); } });

const lay2 = (o, d) => d.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
function dat2(o, d, v) { const k = d.split("."); let a = o; k.slice(0, -1).forEach((x) => (a = a[x] ||= {})); a[k[k.length - 1]] = v; }
function veHoSo() {
  const h = S.hsData; if (!h) return;
  const c = h.cau_hinh, mau = lay2(c, "mau.nhan") || hoSo(h.ten)?.mau;
  datMau(mau);
  $("#hsMau").textContent = viTat(lay2(c, "kenh.ten") || h.ten);
  $("#hsMa").textContent = `Hồ sơ · ${h.ten}` + (c._tu_bo ? ` · từ bộ ${c._tu_bo}` : "") + (h.dang_dung ? " · đang dùng" : "");
  $("#hsTen").textContent = lay2(c, "kenh.ten") || h.ten;
  $$("#hsThe button").forEach((b) => b.classList.toggle("chon", b.dataset.the === S.hsThe));
  const than = $("#hsThan");
  const ve = { "thuong-hieu": veThuongHieu, "bo-nao": veBoNao, gu: veGu, hoc: veHoc, "lich-su": veLichSu }[S.hsThe];
  than.replaceChildren(...[ve(h)].flat().filter(Boolean));
}
function nhom(tieu, mo, ...truong) { return el("section", { class: "hs-nhom" }, el("div", {}, el("h3", {}, tieu), mo ? el("p", { class: "mo" }, mo) : null), el("div", { class: "truong-ds" }, truong)); }
function veThuongHieu(h) {
  const sua = JSON.parse(JSON.stringify(h.cau_hinh));
  const o_ = (nhan, d, kieu = "text", rong) => {
    const v = lay2(sua, d) ?? "";
    if (kieu === "mau") {
      const t = el("input", { value: v, maxlength: 7, spellcheck: "false" });
      const m = el("input", { type: "color", value: /^#[0-9a-f]{6}$/i.test(v) ? v : "#000000", "aria-label": nhan });
      m.addEventListener("input", () => { t.value = m.value.toUpperCase(); dat2(sua, d, t.value); if (d === "mau.nhan") datMau(t.value); });
      t.addEventListener("input", () => { if (/^#[0-9a-f]{6}$/i.test(t.value)) { m.value = t.value; dat2(sua, d, t.value.toUpperCase()); if (d === "mau.nhan") datMau(t.value); } });
      return el("label", {}, nhan, el("div", { class: "mau-truong" }, m, t));
    }
    const i = el("input", { value: v, type: kieu === "so" ? "number" : "text", step: "any", list: kieu === "font" ? "dsFont" : null, spellcheck: "false" });
    i.addEventListener("input", () => dat2(sua, d, kieu === "so" ? (i.value === "" ? null : +i.value) : i.value));
    return el("label", { class: rong ? "rong" : "" }, nhan, i);
  };
  // 1.4.2 (V10): chọn tệp/thư mục bằng nút (hộp chọn của máy) — ô chữ chỉ để xem / dán khi cần
  const oChon = (nhan, d, loai) => {
    const i = el("input", { value: lay2(sua, d) ?? "", type: "text", spellcheck: "false", placeholder: loai === "anh" ? "Chưa chọn logo" : "Mặc định: Tải xuống", "aria-label": nhan });
    i.addEventListener("input", () => dat2(sua, d, i.value));
    const nut = el("button", { class: "nut nut-phu", type: "button", onclick: async () => {
      try { const r = await api("/api/chon-tep", { loai }); const p = (r.tep || [])[0]; if (p) { i.value = p; dat2(sua, d, p); } } catch (e) { bao(e.message, true); }
    } }, loai === "anh" ? "Chọn ảnh…" : "Chọn thư mục…");
    return el("label", { class: "rong" }, nhan, el("div", { class: "o-chon" }, i, nut));
  };
  // 1.2.23 (B-08): hồ sơ chưa có bộ 3 màu → ô TRỐNG, không ghi bảng màu máy đặt. Chỉ ghi khi khách nhập đủ 3 màu; xoá trống cả 3 = bỏ bộ màu.
  const bo3Cu = lay2(h.cau_hinh, "phong_cach.bo_3_mau");
  const coBo3 = Array.isArray(bo3Cu) && bo3Cu.length >= 3;
  const bo3 = coBo3 ? bo3Cu.slice(0, 3).map((x) => String(x || "")) : ["", "", ""];
  let suaBo3 = false;
  const hex = (x) => /^#[0-9a-f]{6}$/i.test(x || "");
  const mau3 = ["Sáng", "Tối", "Nhấn"].map((n, i) => {
    const t = el("input", { value: bo3[i] || "", maxlength: 7, placeholder: "trống", spellcheck: "false" }), m = el("input", { type: "color", "aria-label": `Bộ 3 màu · ${n}` });
    if (hex(bo3[i])) m.value = bo3[i];
    m.addEventListener("input", () => { t.value = m.value.toUpperCase(); bo3[i] = t.value; suaBo3 = true; });
    t.addEventListener("input", () => { const v = t.value.trim().toUpperCase(); if (hex(v)) m.value = v; bo3[i] = v; suaBo3 = true; });
    return el("label", {}, `Bộ 3 màu · ${n}`, el("div", { class: "mau-truong" }, m, t));
  });
  /** trả lỗi (chuỗi) nếu bộ 3 màu dở dang; ghi vào sua chỉ khi khách đã sửa */
  const chotBo3 = () => {
    if (!suaBo3) return "";
    const du = bo3.filter(hex).length, trong = bo3.filter((x) => !x).length;
    if (du === 3) { dat2(sua, "phong_cach.bo_3_mau", bo3.map((x) => x.toUpperCase())); return ""; }
    if (trong === 3 && !coBo3) return "";
    // bỏ hẳn bộ màu đã lưu cần ghi null — scripts/bia.py hiện đọc bo_3_mau[2] không kiểm null → không cho xoá trống ở đây (ghi ở tệp việc B-08)
    if (trong === 3) return "Bộ 3 màu đã lưu chưa xoá trống được ở đây — sửa thành 3 màu khác, hoặc giữ nguyên.";
    return "Bộ 3 màu: nhập đủ cả 3 màu dạng #RRGGBB (Sáng, Tối, Nhấn), hoặc xoá trống cả 3.";
  };
  napDsFont();
  // 1.2.15: mặc định AI chọn màu nhấn + font RIÊNG cho từng video; tick "Khoá" = mọi video của hồ sơ luôn dùng đúng giá trị ở đây
  const khoaO = (nhan, k) => {
    const ds = (sua.khoa ||= []);
    const c = el("input", { type: "checkbox" }); c.checked = ds.includes(k);
    c.addEventListener("change", () => { const i = ds.indexOf(k); if (c.checked && i < 0) ds.push(k); if (!c.checked && i >= 0) ds.splice(i, 1); });
    return el("label", { class: "bh-bat" }, c, nhan);
  };
  return [
    nhom("Kênh", "Tên hiện trên Studio và trong báo cáo giao.", o_("Tên kênh", "kenh.ten"), o_("Tên series", "kenh.seri")),
    nhom("Màu", "Màu nhấn của hồ sơ trên Studio. Trong video, AI tự chọn màu nhấn hợp từng video — tick Khoá nếu muốn mọi video luôn dùng màu thương hiệu này.", o_("Màu nhấn", "mau.nhan", "mau"), khoaO("Khoá màu nhấn cho mọi video", "mau_nhan"), o_("Màu nhấn phụ (tuỳ chọn)", "mau.nhan2", "mau"), o_("Chữ chính", "mau.chu_chinh", "mau"), o_("Nền thẻ", "mau.nen_card", "mau"), mau3),
    nhom("Sáng tạo", "Mức làm mới giữa các video khi bạn không đưa video mẫu. Màu gốc của video luôn được giữ (trừ khi bạn yêu cầu hoặc chọn phong cách).",
      (() => {
        const v = lay2(sua, "sang_tao.muc") || "vua";
        const s_ = el("select", {}, [["giu", "Giữ đúng chất kênh — ít thay đổi"], ["vua", "Làm mới vừa phải (khuyên dùng)"], ["tao_bao", "Thử nghiệm táo bạo"]]
          .map(([k, t]) => el("option", { value: k, selected: k === v ? "" : null }, t)));
        s_.addEventListener("change", () => dat2(sua, "sang_tao.muc", s_.value));
        return el("label", { class: "rong" }, "Mức sáng tạo", s_);
      })()),
    nhom("Chữ", "Để trống / không khoá = AI chọn font hợp từng video từ kho (đủ dấu tiếng Việt). Tick Khoá để mọi video luôn dùng font ở đây.", o_("Phụ đề", "chu.phu_de", "font"), khoaO("Khoá font phụ đề", "font_phu_de"), o_("Tiêu đề lớn", "chu.title_to", "font"), khoaO("Khoá font tiêu đề", "font_tieu_de"), o_("Ảnh bìa", "chu.bia", "font")),
    nhom("Nhịp & âm thanh", "Mức đích khi trộn; càng gần 0 càng to.", o_("Tốc độ nói (×)", "dung.toc_do", "so"), o_("Giọng (LUFS)", "am_thanh.giong", "so"), o_("Nhạc nền (LUFS)", "am_thanh.nhac", "so"), o_("Âm lượng cuối (LUFS)", "am_thanh.dich_cuoi", "so")),
    nhom("Từ cần giữ nguyên", "Tên sản phẩm, thương hiệu, thuật ngữ của kênh. Claude không bao giờ tự “sửa” những từ này khi nhận giọng nói.",
      (() => {
        const i = el("input", { value: (lay2(sua, "tu_giu") || []).join(", "), placeholder: "viền nẻ, vải đũi, Tên Shop của bạn", spellcheck: "false" });
        i.addEventListener("input", () => dat2(sua, "tu_giu", i.value.split(",").map((x) => x.trim()).filter(Boolean)));
        return el("label", { class: "rong" }, "Danh sách, cách nhau bằng dấu phẩy", i);
      })()),
    veMauKenh(sua),
    nhom("Bìa & giao", "Để trống kiểu bìa = Claude tự thiết kế bìa theo gu bìa của kênh.", o_("Kiểu bìa", "bia.kieu"), oChon("Logo kênh", "logo.duong_dan", "anh"), oChon("Thư mục giao video", "ban_giao.thu_muc", "thu-muc")),
    el("div", { class: "hs-luu" }, el("button", { class: "nut nut-chinh", type: "button", onclick: async () => {
      const loi3 = chotBo3(); if (loi3) { bao(loi3, true); return; }
      try { S.hsData = await api(`/api/ho-so/${h.ten}`, { cau_hinh: sua }); bao("Đã lưu hồ sơ"); S.moc = {}; lay(); veHoSo(); } catch (e) { bao(e.message, true); }
    } }, "Lưu thương hiệu")),
  ];
}
/** 1.2.24: MÀU KÊNH — LUT + cường độ cố định cho MỌI video của hồ sơ; chuẩn hoá da trước LUT để các video đều màu nhau. */
function veMauKenh(sua) {
  const mk = (lay2(sua, "mau_kenh") && typeof lay2(sua, "mau_kenh") === "object") ? lay2(sua, "mau_kenh") : {};
  // ghi null (không xoá khoá): máy chủ TRỘN cau-hinh.json theo khoá — khoá vắng mặt giữ giá trị cũ
  const ghi = (k, v) => { const m = Object.assign({}, lay2(sua, "mau_kenh") || {}); m[k] = (v === "" ? null : v); dat2(sua, "mau_kenh", m); };
  const bat = el("input", { type: "checkbox" }); bat.checked = !!mk.lut && mk.bat !== false;
  bat.addEventListener("change", () => ghi("bat", bat.checked));
  const lut = el("input", { value: mk.lut || "", placeholder: "Chưa chọn — bấm Chọn LUT…", spellcheck: "false", list: "dsLut" });
  lut.addEventListener("input", () => { ghi("lut", lut.value.trim()); if (lut.value.trim() && !bat.checked) { bat.checked = true; ghi("bat", true); } });
  const nutChon = el("button", { class: "nut", type: "button", onclick: async (e) => {
    const n = e.currentTarget; n.disabled = true;
    const r = await chonTepMay("lut"); n.disabled = false;
    const p = (r.chi_tiet || [])[0]?.duong_dan;
    if (r.loi) { bao("Hộp chọn tệp không mở được — dán đường dẫn LUT vào ô bên cạnh. " + r.loi, true); return; }
    if (p) { lut.value = p; ghi("lut", p); bat.checked = true; ghi("bat", true); }
  } }, "Chọn LUT…");
  const cd0 = mk.cuong_do != null ? Number(mk.cuong_do) : 1;
  const cd = el("input", { type: "range", min: 0, max: 100, step: 5, value: Math.round(cd0 * 100) });
  const cdChu = el("span", {}, `${Math.round(cd0 * 100)}%`);
  cd.addEventListener("input", () => { cdChu.textContent = `${cd.value}%`; ghi("cuong_do", Number(cd.value) / 100); });
  const da = el("input", { type: "checkbox" }); da.checked = !!mk.chuan_hoa_da;
  da.addEventListener("change", () => ghi("chuan_hoa_da", da.checked));
  const lv = el("input", { type: "checkbox" }); lv.checked = !!mk.ap_lop_video;
  lv.addEventListener("change", () => ghi("ap_lop_video", lv.checked));
  const coChuan = Array.isArray(mk.da_chuan) && mk.da_chuan.length === 3;
  const datLai = el("button", { class: "nut", type: "button", disabled: coChuan ? null : "", onclick: () => { ghi("da_chuan", null); datLai.disabled = true; chuan.textContent = "Video kế tiếp sẽ làm màu da chuẩn (bấm Lưu thương hiệu)."; } }, "Đặt lại màu da chuẩn");
  const chuan = el("span", { class: "rong" }, coChuan ? `Màu da chuẩn của kênh: R ${mk.da_chuan[0]} · G ${mk.da_chuan[1]} · B ${mk.da_chuan[2]}` : "Chưa có màu da chuẩn — video đầu tiên bật chuẩn hoá da sẽ làm chuẩn.");
  api("/api/kho?loai=lut&n=500").then((r) => { if (!document.getElementById("dsLut")) document.body.append(el("datalist", { id: "dsLut" }, (r.ds || []).map((f) => el("option", { value: f.ten })))); }).catch(() => {});
  return nhom("Màu kênh (LUT)", "Dùng một LUT cho MỌI video của kênh, cùng độ mạnh, không đổi theo từng video. Bật chuẩn hoá da: trước khi áp LUT, máy cân màu da của mỗi video về màu da chuẩn của kênh, để các video quay khác đèn/khác giờ vẫn đều màu. Không bật = giữ màu gốc như trước.",
    el("label", { class: "bh-bat rong" }, bat, "Bật Màu kênh cho mọi video của hồ sơ này"),
    el("label", { class: "rong" }, "LUT của kênh (.cube / .3dl)", el("div", { class: "mau-truong" }, lut, nutChon)),
    el("label", {}, "Độ mạnh LUT ", cdChu, cd),
    el("label", { class: "bh-bat rong" }, da, "Chuẩn hoá màu da trước khi áp LUT (khuyên dùng khi quay nhiều buổi / nhiều đèn)"),
    el("label", { class: "bh-bat rong" }, lv, "Áp LUT cho cả lớp video chèn (B-roll quay bằng cùng máy) — bỏ tick nếu B-roll là video tải trên mạng"),
    el("div", { class: "rong" }, chuan, " ", datLai));
}
let daNapFont = false;
async function napDsFont() {
  if (daNapFont) return; daNapFont = true;
  const r = await api("/api/kho?loai=font&n=1000").catch(() => ({ ds: [] }));
  document.body.append(el("datalist", { id: "dsFont" }, r.ds.map((f) => el("option", { value: f.ten }))));
}
function veGu(h) {
  const pc = el("textarea", { class: "md-o" }); pc.value = h.phong_cach;
  const ab = el("textarea", { class: "md-o", style: "min-height:160px" }); ab.value = h.anh_bia;
  return [
    nhom("Phong cách", "Luật riêng của kênh: Thích · Cấm · Ảnh bìa. Chỉ ghi điều bạn đã nói hoặc đã duyệt — luật gốc của nghề vẫn áp dụng.", el("label", { class: "rong" }, "phong-cach.md", pc)),
    nhom("Ảnh bìa", "Mô tả kiểu bìa của kênh (bố cục, chữ, màu). Claude đọc file này khi làm bìa.", el("label", { class: "rong" }, "anh-bia.md", ab)),
    el("div", { class: "hs-luu" }, el("button", { class: "nut nut-chinh", type: "button", onclick: async () => {
      try { S.hsData = await api(`/api/ho-so/${h.ten}`, { phong_cach: pc.value, anh_bia: ab.value }); bao("Đã lưu gu riêng"); } catch (e) { bao(e.message, true); }
    } }, "Lưu gu riêng")),
  ];
}
function veHoc(h) {
  // 1.2.15: TAB HỌC của hồ sơ — tách khung → AI phân tích chi tiết kỹ thuật → hành động cho máy dựng → máy dựng lại so với gốc
  const links = el("textarea", { class: "link-o", placeholder: "Dán link video TikTok / Facebook / YouTube, mỗi dòng một link\nhttps://www.tiktok.com/@kenh/video/…\nhttps://www.facebook.com/reel/…" });
  const ghi = el("input", { placeholder: "Muốn học gì? Ví dụ: cách mở đầu 3 giây, kiểu chữ chạy, cách chèn thẻ bằng chứng" });
  const tep = [];
  const dsTep = el("ul", { class: "ds-dong rong" });
  const veTep = () => dsTep.replaceChildren(...(tep.length ? tep.map((p, i) => el("li", {}, el("span", { title: p }, el("span", { class: "the-tag" }, "máy"), tenFile(p)),
    el("button", { class: "nut", type: "button", onclick: () => { tep.splice(i, 1); veTep(); } }, "Bỏ"))) : [el("span", { class: "rong" }, "Chưa chọn video nào trên máy.")]));
  veTep();
  const chon = async (e) => {
    const n = e?.currentTarget; if (n) n.disabled = true;
    const r = await chonTepMay("video");
    if (n) n.disabled = false;
    let ds = (r.chi_tiet || []).map((x) => x.duong_dan);
    if (r.loi) {                                           // 1.2.23 (B-06): hộp chọn của máy hỏng → chọn bằng trình duyệt rồi chép vào Studio
      const files = locTepNhan(await chonBangTrinhDuyet("video", r.loi)).filter((f) => loaiTep(f.name) === "video");
      ds = [];
      if (n) { n.disabled = true; n.textContent = `Đang chép ${files.length} video…`; }
      for (const f of files) { try { ds.push((await taiLenMot(f)).duong_dan); } catch (x) { bao(x.message, true); } }
      if (n) { n.disabled = false; n.textContent = "Chọn video trên máy…"; }
    }
    ds.forEach((p) => { if (p && !tep.includes(p)) tep.push(p); }); veTep();
  };
  const nguon = h.nguon_hoc || [];
  const hoc = async () => {
    const ds = links.value.split(/\s+/).map((x) => x.trim()).filter((x) => /^https?:\/\//.test(x));
    if (!ds.length && !tep.length) { bao("Dán link hoặc chọn ít nhất một video", true); return; }
    try {
      if (ds.length) {
        const moi = nguon.concat(ds.filter((u) => !nguon.some((n) => n.url === u)).map((u) => ({ url: u, nen_tang: /tiktok/.test(u) ? "tiktok" : /facebook|fb\.watch/.test(u) ? "facebook" : /youtu/.test(u) ? "youtube" : "khác", them_luc: Date.now() / 1000 })));
        await api(`/api/ho-so/${h.ten}`, { nguon_hoc: moi });
      }
      const v = await api(`/api/ho-so/${h.ten}/hoc`, { links: ds, tep, ghi_chu: ghi.value });
      bao("Đã giao việc học — AI tách khung, phân tích rồi báo lại đã học gì"); S.moc = {}; await lay(); chonViec(v.id);
    } catch (e) { bao(e.message, true); }
  };
  const tv = h.thu_vien_hoc || [];
  const suaBai = async (id, body) => { try { S.hsData = await api(`/api/ho-so/${h.ten}/hoc/${id}`, body); veHoSo(); } catch (e) { bao(e.message, true); } };
  const theBai = (x) => {
    const bat = el("input", { type: "checkbox" }); bat.checked = x.bat !== false;
    bat.addEventListener("change", () => suaBai(x.id, { bat: bat.checked }));
    const ul = (ds) => el("ul", { class: "bh-ds" }, ...(ds.length ? ds.map((t) => el("li", {}, t)) : [el("li", { class: "mo" }, "—")]));
    return el("article", { class: "bh-the" + (x.bat === false ? " tat" : "") },
      el("header", {}, el("div", {}, el("strong", {}, x.ten), el("span", { class: "mo" }, ` · ${x.nguon || "?"} · ${x.luc || ""}`)),
        el("div", { class: "bh-nut" }, el("label", { class: "bh-bat" }, bat, x.bat === false ? "Đang tắt" : "AI đang dùng"),
          el("button", { class: "nut", type: "button", onclick: () => { if (confirm(`Xoá bài học «${x.ten}»?`)) suaBai(x.id, { xoa: true }); } }, "Xoá"))),
      x.anh ? el("a", { class: "bh-anh", href: `/api/ho-so/${h.ten}/hoc/${x.id}.jpg`, target: "_blank", title: "Bảng khung mẫu (hoặc đối chiếu gốc | máy dựng lại nếu đã chạy vòng kiểm) — bấm để xem to" },
        el("img", { src: `/api/ho-so/${h.ten}/hoc/${x.id}.jpg`, alt: "bảng khung mẫu / đối chiếu", loading: "lazy" })) : null,
      el("div", { class: "bh-2cot" }, el("div", {}, el("h4", {}, "Đã học"), ul(x.da_hoc || [])), el("div", {}, el("h4", {}, "Hành động cho AI"), ul(x.hanh_dong || []))),
      el("p", { class: "mo" }, `Hợp: ${(x.hop || []).join(", ") || "—"} · Cần tư liệu: ${(x.can || []).join(", ") || "không"}` + ((x.thieu || []).length ? ` · Máy chưa làm được: ${x.thieu.join(", ")}` : "")));
  };
  return [
    nhom("Dạy cho hồ sơ này", "AI tách khung từng khoảnh khắc có chuyện trong video mẫu, đọc và phân tích chi tiết kỹ thuật (chữ, đồ hoạ, nhịp, camera, âm thanh), viết thành HÀNH ĐỘNG cho máy dựng, rồi máy dựng lại để so với gốc. Chỉ học cách làm — không chép nội dung, logo, tên kênh.",
      el("label", { class: "rong" }, "Link video", links),
      el("div", { class: "rong", style: "display:flex;gap:10px;align-items:center" }, el("button", { class: "nut", type: "button", onclick: chon }, "Chọn video trên máy…")),
      dsTep, el("label", { class: "rong" }, "Ghi chú cho AI (tuỳ chọn)", ghi),
      el("div", { class: "rong", style: "display:flex;gap:10px" }, el("button", { class: "nut nut-chinh", type: "button", onclick: hoc }, "Bắt đầu học"))),
    nhom(`Đã học (${tv.length})`, "Mỗi bài: AI đã học gì và hành động nó sẽ dùng. Bài đang bật thì AI thấy trong mọi video của hồ sơ này và TỰ quyết dùng khi hợp nội dung. Tắt để AI bỏ qua.",
      el("div", { class: "rong bh-lua" }, ...(tv.length ? tv.map(theBai) : [el("span", { class: "rong" }, "Chưa có bài nào — dạy hồ sơ bằng một vài video mẫu ở trên.")]))),
    nhom("Nguồn đã đưa", `${nguon.length} link`, el("ul", { class: "ds-dong rong" }, nguon.length ? nguon.slice().reverse().map((n) => el("li", {}, el("span", {}, el("span", { class: "the-tag" }, n.nen_tang), n.url), el("span", { class: "n" }, luc(n.them_luc)))) : el("span", { class: "rong" }, "Chưa có."))),
    nhom("Bài nguyên tắc (não)", "Bài học dạng nguyên tắc chung của hồ sơ trong tầng kiến thức của não.", el("ul", { class: "ds-dong rong" }, h.bai_hoc.length ? h.bai_hoc.map((b) => el("li", {}, el("span", {}, b.tieu || b.file), el("span", { class: "n" }, b.ngay), el("span", { class: "p" }, `${b.nguon} · tin cậy ${b.tin_cay} · ${b.the}`))) : el("span", { class: "rong" }, "Chưa có."))),
  ];
}
/* 1.3.0 (A6): tab «Bộ não kênh» — điều kênh đã dặn / đã chê (thẻ nhớ máy nạp vào MỌI video), tin chờ phân loại, lịch sử video, từ riêng.
   Thẻ không bao giờ bị xoá: gỡ = hết hiệu lực, vẫn tra lại được; sửa giữ lịch sử. */
function veBoNao(h) {
  const hop = el("div", {}, el("p", { class: "mo" }, "Đang tải bộ não…"));
  const lam = async (duong, body, xong) => {
    try { const r = await api(`/api/ho-so/${h.ten}/bo-nao/${duong}`, body); if (xong) bao(xong); return r; }
    catch (x) { bao(x.message, true); return null; }
  };
  const ve = async () => {
    let d;
    try { d = await api(`/api/ho-so/${h.ten}/bo-nao`); } catch (x) { hop.replaceChildren(el("p", { class: "mo" }, x.message)); return; }
    const cd = d.chu_de || {}, ng = d.nguon || {};
    const pv = (p) => (!p || p.kieu === "kenh" ? "cả kênh" : p.kieu === "video" ? `chỉ video ${p.gia_tri}` : `chỉ loại video «${p.gia_tri}»`);
    const dong = (t) => {
      const nut = [];
      if (t.trang_thai === "hieu_luc") {
        nut.push(el("button", { class: "nut-nho", type: "button", onclick: async () => {
          const m = prompt("Sửa điều kênh cần nhớ:", t.dieu); if (m == null || !m.trim() || m.trim() === t.dieu) return;
          if (await lam("sua", { ma: t.id, dieu: m.trim() }, "Đã sửa")) ve(); } }, "Sửa"));
        if (t.nguon !== "khach_noi") nut.push(el("button", { class: "nut-nho", type: "button", onclick: async () => {
          if (await lam("sua", { ma: t.id, xac_nhan: true }, "Đã xác nhận — từ giờ là điều kênh dặn")) ve(); } }, "Xác nhận đúng"));
        nut.push(el("button", { class: "nut-nho", type: "button", onclick: async () => {
          const p = t.pham_vi && t.pham_vi.kieu !== "kenh" ? { kieu: "kenh" } : (() => { const v = prompt("Chỉ áp cho loại video nào? (vd: video flex, video giới thiệu)"); return v && v.trim() ? { kieu: "loai_video", gia_tri: v.trim() } : null; })();
          if (p && await lam("sua", { ma: t.id, pham_vi: p }, "Đã đổi phạm vi")) ve(); } }, t.pham_vi && t.pham_vi.kieu !== "kenh" ? "Áp cả kênh" : "Chỉ một loại video"));
        nut.push(el("button", { class: "nut-nho", type: "button", onclick: async () => {
          if (!confirm(`Gỡ điều này khỏi bộ não?\n\n${t.dieu}\n\n(Vẫn tra lại được trong mục «Điều đã thay / đã gỡ».)`)) return;
          if (await lam("sua", { ma: t.id, trang_thai: "da_go" }, "Đã gỡ")) ve(); } }, "Gỡ"));
      } else if (t.trang_thai === "da_go") {
        nut.push(el("button", { class: "nut-nho", type: "button", onclick: async () => { if (await lam("sua", { ma: t.id, trang_thai: "hieu_luc" }, "Đã khôi phục")) ve(); } }, "Khôi phục"));
      }
      return el("li", {}, el("span", {}, t.dieu), el("span", { class: "n" }, `${ng[t.nguon] || t.nguon} · ${t.ngay || ""}`),
        el("span", { class: "p" }, [t.nguyen_van ? `Lời gốc: «${t.nguyen_van}»` : "", pv(t.pham_vi), t.thay_boi ? `đã thay bởi ${t.thay_boi}` : "",
          +t.xac_nhan ? `khách nhắc lại ${t.xac_nhan} lần` : "", t.id].filter(Boolean).join(" · ")),
        nut.length ? el("span", { class: "p" }, ...nut.flatMap((n) => [n, " "])) : null);
    };
    const hl = d.the.filter((t) => t.trang_thai === "hieu_luc");
    const nhomCd = {};
    hl.forEach((t) => (nhomCd[t.chu_de || "khac"] ||= []).push(t));
    const oDan = el("input", { placeholder: "vd: phụ đề luôn để giữa khung, không dùng nhạc buồn", "aria-label": "Dặn thêm cho kênh", style: "flex:1;min-width:220px" });
    const chonCd = el("select", { "aria-label": "Chủ đề" }, ...Object.entries(cd).map(([k, v]) => el("option", { value: k }, v)));
    chonCd.value = "khac";
    const fDan = el("form", { style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center", onsubmit: async (e) => {
      e.preventDefault(); const v = oDan.value.trim(); if (!v) return;
      if (await lam("dan", { dieu: v, chu_de: chonCd.value }, "Đã nhớ cho kênh")) { oDan.value = ""; ve(); } } },
      oDan, chonCd, el("button", { class: "nut nut-chinh", type: "submit" }, "Nhớ cho kênh"));
    const cu = d.the.filter((t) => t.trang_thai !== "hieu_luc");
    hop.replaceChildren(
      nhom("Bộ não kênh", `Studio nạp TOÀN BỘ điều dưới đây vào mọi video của kênh — AI buộc phải làm theo. Đang nhớ ${hl.length} điều · ${d.cho.length} tin chờ phân loại · ${d.so_video} video đã giao · phiên bản ${d.phien_ban}.`,
        el("div", { style: "grid-column:1/-1;display:flex;flex-direction:column;gap:10px" }, fDan,
          el("div", { style: "display:flex;gap:8px;flex-wrap:wrap" },
            el("button", { class: "nut nut-phu", type: "button", onclick: async () => { const r = await lam("xuat", {}); if (r) bao("Đã xuất: " + r.tep); } }, "Xuất bộ não"),
            el("button", { class: "nut nut-phu", type: "button", onclick: async () => {
              const p = prompt("Đường dẫn tệp .zip bộ não đã xuất (từ máy cũ):"); if (!p) return;
              const r = await lam("nhap", { tep: p }); if (r) { bao(`Đã nhập: thêm ${r.su_kien_them} sự kiện, ${r.the} thẻ`); ve(); } } }, "Nhập bộ não"),
            d.cho.length ? el("button", { class: "nut nut-phu", type: "button", onclick: async () => { if (await lam("phan-loai", {}, "Đang phân loại nền — vài phút")) setTimeout(ve, 4000); } }, "Phân loại ngay") : null))),
      ...Object.entries(nhomCd).sort((a, b) => (Object.keys(cd).indexOf(a[0]) + 99) % 99 - (Object.keys(cd).indexOf(b[0]) + 99) % 99)
        .map(([k, ds]) => nhom(cd[k] || k, k === "khac" ? "" : null, el("ul", { class: "ds-dong rong", style: "grid-column:1/-1" }, ds.map(dong)))),
      d.cho.length ? nhom("Tin chờ phân loại", "Nguyên văn — được coi là lời dặn còn hiệu lực cho tới khi được phân loại.",
        el("ul", { class: "ds-dong rong" }, d.cho.slice(-60).reverse().map((s) => el("li", {}, el("span", {}, s.noi_dung.slice(0, 400)), el("span", { class: "n" }, s.ngay), s.ten_tep ? el("span", { class: "p" }, s.ten_tep) : null)))) : null,
      d.tu.length ? nhom("Tên riêng của kênh", "Phụ đề và chữ trên hình viết đúng như sau.", el("ul", { class: "ds-dong rong" },
        d.tu.map((x) => el("li", {}, el("span", {}, x.tu), el("span", { class: "n" }, (x.nghe_nham || []).length ? "hay nghe nhầm: " + x.nghe_nham.join(", ") : ""))))) : null,
      nhom("Video của kênh", "Máy ghi lúc giao: yêu cầu, nghiệm thu, góp ý sau giao.", el("ul", { class: "ds-dong rong" }, d.video.length ? d.video.map((v) => el("li", {},
        el("span", {}, v.ma + (v.chua_ung ? " — KHÁCH CHƯA ƯNG" : "")), el("span", { class: "n" }, v.luc_giao ? new Date(v.luc_giao * 1000).toLocaleDateString("vi-VN") : ""),
        el("span", { class: "p" }, [v.dai ? `${v.dai} s` : "", v.nghiem_thu ? `nghiệm thu ${v.nghiem_thu.dat}/${v.nghiem_thu.tong}` : "", v.tu_ban_cu ? "từ bản cũ" : "",
          ...(v.gop_y || []).map((g) => `góp ý ${g.ngay}: «${String(g.noi_dung).slice(0, 160)}»`)].filter(Boolean).join(" · ")))) : el("span", { class: "rong" }, "Chưa có video nào."))),
      cu.length ? nhom("Điều đã thay / đã gỡ", "Không nạp vào video nữa, giữ để tra lại.", el("details", {}, el("summary", {}, `${cu.length} điều`), el("ul", { class: "ds-dong rong" }, cu.map(dong)))) : null,
    );
  };
  ve();
  return hop;
}
function veLichSu(h) {
  return [
    nhom("Việc đã giao", `Mỗi dòng là một video đã giao cho kênh (${h.lich_su.length} video).`, el("ul", { class: "ds-dong rong" }, h.lich_su.length ? h.lich_su.map((x) => el("li", {},
      el("span", {}, el("span", { class: "the-tag" }, { dung: "dựng", hoc: "học", "ho-so": "hồ sơ" }[x.loai] || x.loai), x.ten), el("span", { class: "n" }, x.mo_luc),
      x.giao ? el("span", { class: "p" }, el("button", { class: "nut-nho", type: "button", onclick: () => api("/api/mo-thu-muc", { p: x.giao }).catch((e) => bao(e.message, true)) }, "Mở thư mục"), " ", x.giao) : null,
      x.gop_y ? el("span", { class: "p" }, "Góp ý: " + x.gop_y) : null)) : el("span", { class: "rong" }, "Chưa giao việc nào."))),
    nhom("Góp ý cho cả kênh", "Góp ý cho cả kênh được AI ghi thành quyết định của kênh (giữ lịch sử, hoàn tác được).",
      veGopYKenh(h),
      el("ul", { class: "ds-dong rong" }, h.gop_y.length ? h.gop_y.map((g) => el("li", {}, el("span", {}, g[1]), el("span", { class: "n" }, g[0]), el("span", { class: "p" }, [g[2], g[3]].filter(Boolean).join(" · ")))) : el("span", { class: "rong" }, "Chưa có góp ý."))),
  ];
}
/* 1.2.21 (A4): ô gửi góp ý kênh → POST /api/ho-so/<hs>/gop-y — "Cần AI…" là lời nhắc, không phải lỗi; có tep_quyet_dinh → "đã lưu quyết định kênh (phiên n)" */
function veGopYKenh(h) {
  const o = el("input", { placeholder: "vd: lần sau phụ đề để giữa, bỏ nhạc, chữ to hơn", "aria-label": "Góp ý cho kênh", style: "flex:1;min-width:200px" });
  const nut = el("button", { class: "nut nut-chinh", type: "submit" }, "Gửi góp ý");
  const kq = el("div", { class: "ht-ghi", style: "width:100%;margin-top:6px" });
  const f = el("form", { style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px", onsubmit: async (e) => {
    e.preventDefault();
    const cau = o.value.trim(); if (!cau) return;
    nut.disabled = true; nut.textContent = "AI đang chuyển… (1–3 phút)"; kq.textContent = "";
    try {
      const r = await api(`/api/ho-so/${h.ten}/gop-y`, { cau });
      const dong = [];
      if (r.can_ai) dong.push(el("span", {}, r.tom_tat || "Cần AI để chuyển góp ý thành quyết định kênh — đăng nhập Claude ở bảng Máy rồi gửi lại."));
      else {
        if (r.tom_tat) dong.push(el("span", {}, r.tom_tat));
        if (r.tep_quyet_dinh) dong.push(el("b", { style: "color:var(--xong)" }, ` · đã lưu quyết định kênh${r.phien != null ? ` (phiên ${r.phien})` : ""}`));
        if ((r.loi_quyet_dinh || []).length) dong.push(el("span", { style: "color:var(--cat)" }, " · chưa lưu, sai khuôn: " + r.loi_quyet_dinh.slice(0, 3).join("; ")));
        if ((r.loi_schema || []).length) dong.push(el("span", { style: "color:var(--cat)" }, " · Style Spec chưa đổi: " + r.loi_schema.slice(0, 2).join("; ")));
      }
      kq.replaceChildren(...dong); o.value = "";
      if (!r.can_ai) api(`/api/ho-so/${h.ten}`).then((hs) => { S.hsData = hs; }).catch(() => {});
    } catch (x) { kq.replaceChildren(el("span", { style: "color:var(--cat)" }, x.message)); }
    nut.disabled = false; nut.textContent = "Gửi góp ý";
  } }, o, nut, kq);
  return f;
}

/* ---------- tạo hồ sơ ---------- */
// 1.2.23 (B-07): KHÔNG tự gán màu và không có bảng màu soạn sẵn của người bán. Mặc định "AI tự chọn" = không gửi mau → hồ sơ không có
// mau.nhan, AI không bị neo vào màu máy chọn. Khách CHỦ ĐỘNG chọn màu ở ô màu thì mới ghi mau.nhan (AI nhận là gợi ý; khoá ở tab Thương hiệu).
// 1.2.23 (C-26/C-27): gỡ "bộ phong cách mẫu" của người bán khỏi bước tạo hồ sơ — chỉ còn hồ sơ trống + học từ video/kênh của chính khách.
let taoMau = "";
$("#nutTaoHoSo").addEventListener("click", moTao);
function moTao() {
  $("#taoKenh").value = ""; $("#taoMa").value = "";
  taoMau = "";
  veTaoMau(); $("#hopTao").showModal(); $("#taoKenh").focus();
}
function veTaoMau() {
  datMau(taoMau || hoSo(S.hs)?.mau);
  const ai = el("button", { type: "button", class: taoMau ? "" : "chon", "aria-pressed": taoMau ? "false" : "true",
    style: "width:auto;padding:0 10px;font-size:12px;background:var(--nen-3);color:var(--chu)",
    title: "Không đặt màu thương hiệu — AI chọn màu hợp từng video", onclick: () => { taoMau = ""; veTaoMau(); } }, "AI tự chọn");
  const tuy = el("input", { type: "color", title: "Chọn màu thương hiệu của kênh", "aria-label": "Màu thương hiệu của kênh", oninput: (e) => {          // không vẽ lại ô màu khi đang kéo trong bảng chọn — chỉ cập nhật nhãn
    taoMau = e.target.value.toUpperCase(); datMau(taoMau); ai.className = ""; ai.setAttribute("aria-pressed", "false"); nhan.textContent = `Màu thương hiệu: ${taoMau}`; } });
  if (taoMau) tuy.value = taoMau;
  const nhan = el("span", { style: "font-size:12px;color:var(--chu-3)" }, taoMau ? `Màu thương hiệu: ${taoMau}` : "hoặc bấm ô bên cạnh để đặt màu thương hiệu");
  $("#taoMauDs").replaceChildren(ai, tuy, nhan);
}
$("#taoKenh").addEventListener("input", (e) => { $("#taoMa").placeholder = e.target.value.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/gi, "d").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "tự tạo từ tên kênh"; });
$("#taoHuy").addEventListener("click", () => $("#hopTao").close());
$("#hopTao").addEventListener("close", () => datMau(hoSo(S.hs)?.mau));
$("#formTao").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const gu = { ve: $("#taoVe").value.trim(), cam_giac: $("#taoCam").value.trim(), cam: $("#taoCam2").value.trim(), link: $("#taoLink").value.trim() };
    const r = await api("/api/ho-so", { kenh: $("#taoKenh").value.trim(), ...(taoMau ? { mau: taoMau } : {}), ma: $("#taoMa").value.trim(), gu });
    $("#hopTao").close(); bao("Đã tạo hồ sơ"); await lay(); chonHoSo(r.ten); await chonViec(null);
    ["#taoVe", "#taoCam", "#taoCam2", "#taoLink"].forEach((s) => { const e = $(s); if (e) e.value = ""; });
    o.value = gu.link ? "Học phong cách từ link mình vừa ghi trong hồ sơ (thẻ Học từ video), rồi hỏi mình thêm nếu còn thiếu." : "Hỏi mình 6 câu trong HOI.md để hoàn thiện hồ sơ kênh này (màu, gu, thứ cấm, kiểu bìa)."; tuCao(); nutGui();
  } catch (x) { bao(x.message, true); }
});

/* ---------- bản quyền & cập nhật ---------- */
// 1.2.25: bấm ô phiên bản → mở thẳng tab «Phiên bản & cập nhật»; bấm chỗ khác của khối → tab xem gần nhất
$("#nutHeThong").addEventListener("click", (e) => { if (e.target.closest("#oPB")) S.htTab = "pb"; S.htVeLai = true; veHeThong(); $("#hopHT").showModal(); });
$("#htDong").addEventListener("click", () => $("#hopHT").close());

/* ---------- Giọng nói AI ---------- */
$("#nutGiong").addEventListener("click", () => { $("#hopGiong").showModal(); veGiong(); });
$("#giongDong").addEventListener("click", () => $("#hopGiong").close());
function themGiongVaoChat(tep, ten) {
  if (!hoSo(S.hs)) { bao("Chọn một hồ sơ kênh trước", true); return; }
  if (!S.dinh.some((d) => d.duong_dan === tep)) S.dinh.push({ kind: "giong", ten: ten || tenFile(tep), duong_dan: tep });
  if (S.view !== "chat") dongHoSo();
  veDinh(); if (!o.value.trim()) o.value = "Lồng giọng này vào video"; tuCao(); nutGui();
  $("#hopGiong").close(); o.focus();
}
async function veGiong(doiKhoa) {
  const t = $("#giongThan"); t.replaceChildren(el("p", { class: "giong-cho" }, "Đang tải…"));
  let st; try { st = await api("/api/giong"); } catch (e) { st = { co_khoa: null, loi_mang: e.message }; }
  if (st.loi_mang && !doiKhoa) {                                   // 1.2.19: lỗi nối máy chủ ≠ chưa có khoá — không bắt dán lại khoá
    t.replaceChildren(el("p", { class: "giong-loi" }, "Không nối được máy chủ giọng nói (mạng, tường lửa hoặc proxy) — khoá của bạn vẫn còn. Thử lại sau, hoặc kiểm tra mạng."),
      el("button", { class: "nut nut-phu", type: "button", onclick: () => veGiong() }, "Thử lại"), " ",
      el("a", { href: "#", onclick: (e) => { e.preventDefault(); veGiong(true); } }, "đổi khoá"));
    return;
  }
  // 1.2.23 (T2-09): máy chủ báo khoá sai / bị thu hồi (quota.loai = khoa_sai) → mở ô nhập khoá kèm lý do, không hiện "?" lượt
  const khoaSai = st.co_khoa && st.quota?.loai === "khoa_sai";
  if (!st.co_khoa || doiKhoa || khoaSai) {
    const inp = el("input", { placeholder: "Dán khoá giọng nói của bạn", "aria-label": "Khoá giọng nói" });
    t.replaceChildren(
      khoaSai && !doiKhoa ? el("p", { class: "giong-loi" }, "Khoá giọng nói đang lưu không được máy chủ chấp nhận (sai hoặc đã bị thu hồi)" + (st.quota.loi ? ": " + st.quota.loi : "") + ". Dán lại khoá đúng.") : null,
      el("p", { class: "hop-mo" }, "Dán khoá API giọng nói của bạn (lấy ở trang ", el("b", {}, "aizening.com"), " → Nối Claude AI / khoá API). Mỗi người một khoá; khoá lưu trên máy bạn."),
      el("form", { onsubmit: async (e) => {
        e.preventDefault(); const k = inp.value.trim(); if (k.length < 20) return bao("Khoá chưa đúng", true);
        const n = e.target.querySelector("button"); n.disabled = true; n.textContent = "Đang lưu…";
        try { const r = await api("/api/giong/khoa", { khoa: k }); if (r.ok || r.co_khoa) { bao(r.canh_bao ? "Đã lưu khoá (chưa kiểm được với máy chủ: " + r.canh_bao + ")" : "Đã lưu khoá — máy chủ xác nhận" + (r.quota?.con != null ? `, còn ${r.quota.con} lượt` : "")); veGiong(); } else bao(r.loi || "Không lưu được", true); }
        catch (x) { bao(x.message, true); } n.disabled = false; n.textContent = "Lưu khoá";
      } }, inp, el("button", { class: "nut nut-chinh" }, "Lưu khoá")));
    return;
  }
  const q = st.quota || {};
  const conLuot = q.con != null ? ` · còn ${q.con} lượt hôm nay${+q.con <= 0 && q.mo_lai ? ` (mở lại lúc ${q.mo_lai})` : ""}`
    : q.loi ? ` · chưa biết số lượt còn: ${(chuLoiGiong(q) || {}).tieu || q.loi}` : "";      // 1.2.23 (T2-09): không còn im lặng khi hỏi lượt lỗi
  let voices = []; try { voices = (await api("/api/giong/voices")).voices || []; } catch (e) {}
  const sel = el("select", { class: "giong-sel", "aria-label": "Chọn giọng" },
    ...(voices.length ? voices : [{ index: 0, ten: "Giọng mặc định" }]).map((v) => el("option", { value: String(v.index) }, `${v.index} — ${v.ten}`)));
  // 1.2.11: nghe thử giọng trước khi tạo (mẫu có sẵn → không tốn lượt)
  const ngheThu = el("audio", { style: "display:none" });
  const nutThu = el("button", { class: "nut nut-phu giong-thu", type: "button", title: "Nghe thử giọng này" }, "▶ Nghe thử");
  nutThu.addEventListener("click", async () => {
    nutThu.disabled = true; const cu = nutThu.textContent; nutThu.textContent = "Đang mở…";
    try {
      const v = voices.find((x) => String(x.index) === sel.value) || {};
      const r = await api("/api/giong/nghe-thu", { voice: sel.value, ten: v.ten || "" });
      // 1.2.23 (A-07/C-14): hết giờ chờ máy chủ → giong_noi giữ mã việc; bấm Nghe thử lại = lấy lại đúng việc đó, không gửi mới
      if (!r.ok || !r.tep) {
        const pl = chuLoiGiong(r);                                   // 1.2.23 (T2-09): hết lượt / khoá sai / bận → câu theo loại, kèm giờ mở lại
        bao((pl ? pl.tieu : (r.loi || "Không nghe thử được")) + (r.ma_viec || ["cho", "mang"].includes(r.loai) ? " — " + GOI_Y_NGHE_LAI : ""), true);
        if (pl?.khoa) veGiong(true);
      }
      else { ngheThu.src = media(r.tep); ngheThu.play().catch(() => {}); if (r.mat_luot) bao("Đã tạo mẫu nghe thử (dùng 1 lượt) — lần sau nghe lại không tốn lượt"); }
    } catch (x) { bao(x.message + " — " + GOI_Y_NGHE_LAI, true); }
    nutThu.disabled = false; nutThu.textContent = cu;
  });
  sel.addEventListener("change", () => { ngheThu.pause(); G.voice = sel.value; });
  if (G.voice && [...sel.options].some((x) => x.value === G.voice)) sel.value = G.voice;
  // 1.2.23 (B-03): đếm ký tự + báo trước số lượt khi lời dài (giong_noi.py tự chia đoạn ≤ GIOI_HAN_GIONG, mỗi đoạn 1 lượt)
  const ta = el("textarea", { class: "giong-ta", rows: "3", placeholder: "Gõ lời cần đọc thành giọng…" });
  ta.value = G.loi;
  const dem = el("p", { class: "hop-mo", "aria-live": "polite", style: "margin:4px 0 0" });
  const veDem = () => {
    const n = ta.value.trim().normalize("NFC").length, k = soDoanGiong(n);
    dem.textContent = !n ? "" : `${n.toLocaleString("vi-VN")} ký tự` + (k > 1 ? ` · lời dài: máy chia thành khoảng ${k} đoạn, mỗi đoạn dùng 1 lượt` : "");
    dem.style.color = k > 1 ? "var(--cat)" : "";
  };
  ta.addEventListener("input", () => { G.loi = ta.value; veDem(); });
  veDem();
  const kq = el("div", { class: "giong-kq" });
  // 1.2.23 (B-02): một cờ chung G.dang — mọi nút tạo khoá trong lúc chờ (kể cả khi đóng/mở lại hộp), xong thì vẽ lại hộp để số lượt mới
  const nutTao = el("button", { class: "nut nut-chinh", type: "button", onclick: () => taoGiong(false) }, "Tạo giọng");
  // 1.2.23 (B-01): nút CHỌN mẫu và nút TẠO nhân bản là hai nút riêng, mỗi nút một trình xử lý
  const nutChonMau = el("button", { class: "nut nut-phu", type: "button", onclick: () => chonMauGiong() }, G.mau ? "Đổi mẫu…" : "Chọn mp3 mẫu…");
  const tenMau = el("span", { class: "giong-mau-ten", title: G.mau || "" }, G.mau ? tenFile(G.mau) : "chưa chọn mẫu");
  const nutClone = el("button", { class: "nut nut-phu", type: "button", onclick: () => taoGiong(true) }, "Tạo giọng nhân bản");
  const khoaNut = () => {
    const ban = !!(G.dang || G.chonMau);
    nutTao.disabled = ban;
    nutClone.disabled = ban || !G.mau;
    nutChonMau.disabled = ban;
    ta.readOnly = !!G.dang;
  };
  khoaNut();
  const veKq = () => {
    if (G.dang) { kq.replaceChildren(el("p", { class: "giong-cho" }, el("span", { class: "spin" }), G.dang)); return; }
    const r = G.kq; if (!r) { kq.replaceChildren(); return; }
    if (r.loi) {
      // 1.2.23 (A-07/C-14): hết giờ / mất kết nối / máy chủ chậm → máy chủ có thể ĐÃ nhận lời và trừ lượt. Chỉ cách lấy lại, không gửi mới:
      // việc một đoạn có mã → nút "Lấy lại"; mọi trường hợp → tạo lại ĐÚNG lời + giọng thì giong_noi tự dùng lại việc cũ (không trừ lượt lần hai).
      const coTheDaNhan = r.mat_ket_noi || ["cho", "mang"].includes(r.loai) || (r.ma_viec && r.loai !== "viec_hong");
      const motDoan = !(+r.so_doan > 1);
      const pl = chuLoiGiong(r);                                     // 1.2.23 (T2-09): phân loại của giong_noi (loai, mo_lai)
      kq.replaceChildren(pl ? el("p", { class: "giong-loi" }, el("b", {}, pl.tieu)) : null,
        el("p", { class: pl ? "hop-mo" : "giong-loi" }, r.loi),
        pl?.khoa ? el("div", { class: "giong-nut" }, el("button", { class: "nut nut-chinh", type: "button", onclick: () => veGiong(true) }, "Nhập lại khoá")) : null,
        coTheDaNhan && !/lấy lại việc cũ/i.test(r.loi) ? el("p", { class: "hop-mo" }, GOI_Y_TAO_LAI) : null,
        r.ma_viec && r.loai !== "viec_hong" && motDoan ? el("div", { class: "giong-nut" },
          el("button", { class: "nut nut-phu", type: "button", disabled: G.dang || null, onclick: () => layLaiGiong(r.ma_viec, r.ten) }, "Lấy lại giọng này (không trừ lượt)")) : null);
      return;
    }
    const nghe = el("audio", { controls: true, style: "width:100%;margin-top:8px", src: media(r.tep) });
    kq.replaceChildren(nghe,
      r.cut ? el("p", { class: "giong-loi" }, r.cut) : null,
      el("div", { class: "giong-nut" },
        el("button", { class: "nut nut-chinh", type: "button", onclick: () => themGiongVaoChat(r.tep, r.ten) }, "Dùng cho video này"),
        el("button", { class: "nut nut-phu", type: "button", onclick: () => api("/api/mo-thu-muc", { p: r.tep }).catch((x) => bao(x.message, true)) }, "Mở thư mục")));
  };
  veKq();
  const taoGiong = async (clone) => {
    if (G.dang || G.chonMau) return;
    const text = ta.value.trim(); if (!text) return bao("Gõ lời cần đọc", true);
    if (clone && !G.mau) return bao("Chọn mp3 mẫu trước", true);
    const k = soDoanGiong(text.normalize("NFC").length);
    if (q.con != null && k > q.con) return bao(`Lời dài ${text.length.toLocaleString("vi-VN")} ký tự cần ít nhất ${k} lượt, bạn còn ${q.con} lượt hôm nay — rút ngắn lời hoặc chờ ${q.mo_lai ? "tới " + q.mo_lai : "sang ngày mới"}.`, true);
    if (k > 1 && !confirm(`Lời dài ${text.length.toLocaleString("vi-VN")} ký tự: máy chia thành khoảng ${k} đoạn theo câu, mỗi đoạn dùng 1 lượt (khoảng ${k} lượt), rồi ghép thành một tệp.\n\nTiếp tục?`)) return;
    G.dang = "Đang tạo giọng" + (k > 1 ? ` (${k} đoạn)` : "") + "… thường 20–60 giây mỗi đoạn, đừng đóng Studio."; G.kq = null;
    khoaNut(); veKq();
    try {
      const r = await api("/api/giong/tao", { text, voice: sel.value, ten: text.slice(0, 30), clone: clone ? 1 : "", mau: clone ? G.mau : "" });
      if (!r.ok || !r.tep) G.kq = { loi: r.loi || "Không tạo được giọng", loai: r.loai || "", ma_viec: r.ma_viec || "", so_doan: r.so_doan, ten: text.slice(0, 24), mo_lai: r.mo_lai || "" };
      else {
        G.kq = { tep: r.tep, ten: text.slice(0, 24) };
        // máy chủ đọc ít hơn lời gửi đi (bản server còn cắt) → báo rõ, không để khách phát hiện khi đã lồng vào video
        const nfc = text.normalize("NFC").length;          // server đếm sau chuẩn hoá NFC (chữ dán từ macOS hay ở dạng NFD, dài hơn)
        if (r.so_ky_tu != null && +r.so_ky_tu < nfc) G.kq.cut = `Chú ý: máy chỉ đọc ${(+r.so_ky_tu).toLocaleString("vi-VN")}/${nfc.toLocaleString("vi-VN")} ký tự — phần cuối lời bị thiếu trong tệp này. Tách phần còn lại thành lần tạo riêng.`;
      }
    } catch (x) { G.kq = { loi: x.message, mat_ket_noi: true, so_doan: k, ten: text.slice(0, 24) }; }   // 504 / mất kết nối: máy chủ có thể đã nhận
    G.dang = "";
    if ($("#hopGiong").open) veGiong(); else bao(G.kq.loi ? "Tạo giọng lỗi: " + G.kq.loi : "Đã tạo xong giọng — mở lại Giọng nói AI để nghe", !!G.kq.loi);
  };
  /* 1.2.23 (C-14): lấy về giọng của một việc máy chủ đã nhận (đã trừ lượt) theo mã việc — server gọi `giong_noi.py tai <mã>`, KHÔNG gửi /tts mới */
  const layLaiGiong = async (ma, ten) => {
    if (G.dang || G.chonMau || !ma) return;
    G.dang = "Đang lấy lại giọng máy chủ đã làm (không trừ lượt)…"; G.kq = null;
    khoaNut(); veKq(); veCho();
    try {
      const r = await api("/api/giong/lay-lai", { ma_viec: ma });
      G.kq = r.ok && r.tep ? { tep: r.tep, ten: String(ten || "giọng").slice(0, 24) }
        : { loi: r.loi || "Chưa lấy lại được giọng", loai: r.loai || "", ma_viec: r.loai === "viec_hong" ? "" : (r.ma_viec || ma), ten, mo_lai: r.mo_lai || "" };
    } catch (x) { G.kq = { loi: x.message, mat_ket_noi: true, ma_viec: ma, ten }; }
    G.dang = "";
    if ($("#hopGiong").open) veGiong(); else bao(G.kq.loi ? "Lấy lại giọng lỗi: " + G.kq.loi : "Đã lấy lại giọng — mở lại Giọng nói AI để nghe", !!G.kq.loi);
  };
  /* C-14: các việc giọng đã gửi máy chủ (có thể đã trừ lượt) mà chưa lấy về — GET /api/giong/viec-cho (giong_noi.py viec-cho) */
  const vungCho = el("div", { class: "giong-cho-ds" });
  const veCho = () => {
    const ds = (G.choDs || []).filter((x) => x && x.ma_viec && !x.da_tai);
    if (!ds.length) { vungCho.replaceChildren(); return; }
    vungCho.replaceChildren(
      el("p", { class: "hop-mo" }, `Có ${ds.length} đoạn giọng đã gửi máy chủ (có thể đã trừ lượt) nhưng chưa lấy về:`),
      el("ul", { class: "giong-cho-ul" }, ds.map((x) => el("li", {},
        el("span", { class: "giong-cho-loi", title: x.dau_loi || "" }, "«" + String(x.dau_loi || "").slice(0, 60) + ((+x.so_ky_tu || 0) > 60 ? "…" : "") + "»", x.luc ? el("small", {}, " · " + x.luc) : null),
        el("button", { class: "nut nut-phu nut-nho", type: "button", disabled: G.dang || null, onclick: () => layLaiGiong(x.ma_viec, x.dau_loi) }, "Lấy lại")))),
      el("p", { class: "hop-mo" }, "Lời nhiều đoạn: gõ lại đúng lời và giọng đó rồi bấm Tạo giọng — máy dùng lại các đoạn đã xong, chỉ gửi đoạn còn thiếu."));
  };
  veCho();
  api("/api/giong/viec-cho", undefined, { han: 45000 }).then((r) => {
    G.choDs = Array.isArray(r) ? r : (r?.ds || r?.viec || []);
    if (t.contains?.(vungCho) !== false) veCho();
  }).catch((e) => console.warn("Studio: chưa đọc được danh sách giọng chờ lấy về", e?.message || e));
  const chonMauGiong = async () => {
    if (G.dang || G.chonMau) return;
    G.chonMau = true; khoaNut();
    try {
      const c = await chonTepMay("audio");
      let m = c.chi_tiet?.[0]?.duong_dan || "";
      if (c.loi) {
        G.chonMau = false; khoaNut();
        const f = (await chonBangTrinhDuyet("audio", c.loi))[0];
        if (f) { G.chonMau = true; khoaNut(); tenMau.textContent = "đang chép " + f.name + "…"; m = (await taiLenMot(f)).duong_dan; }
      }
      if (m) { G.mau = m; G.kq = null; }
    } catch (x) { bao(x.message, true); }
    G.chonMau = false;
    tenMau.textContent = G.mau ? tenFile(G.mau) : "chưa chọn mẫu"; tenMau.title = G.mau || "";
    nutChonMau.textContent = G.mau ? "Đổi mẫu…" : "Chọn mp3 mẫu…";
    khoaNut(); veKq();
  };
  t.replaceChildren(
    el("p", { class: "giong-quota" }, "Đọc văn bản thành giọng" + conLuot,
      " · ", el("a", { href: "#", onclick: (e) => { e.preventDefault(); veGiong(true); } }, "đổi khoá")),
    el("label", { class: "giong-nhan" }, "Giọng mẫu"), el("div", { class: "giong-chon" }, sel, nutThu, ngheThu),
    ta, dem, el("div", { class: "giong-nut" }, nutTao),
    kq, vungCho,
    el("details", { class: "giong-clone", open: G.mau ? true : null }, el("summary", {}, "Nhân bản giọng của bạn (nâng cao)"),
      el("p", { class: "hop-mo" }, "Chọn một tệp .mp3 bạn nói rõ 10–60 giây, gõ lời cần đọc ở ô trên, rồi bấm Tạo giọng nhân bản — giọng ra sẽ giống giọng mẫu."),
      el("div", { class: "giong-nut" }, nutChonMau, tenMau),
      el("div", { class: "giong-nut" }, nutClone)));
}
/** 1.2.23 (T2-09): lỗi giọng nói đã phân loại (scripts/giong_noi.py: loai het_luot | khoa_sai | ban | mang | dang_chay …, mo_lai "HH:MM dd/mm")
 *  → {tieu: câu cho người dùng, khoa: cần nhập lại khoá}; loại khác (cho, viec_hong, dau_vao, loi_may) → null (dùng nguyên câu máy báo). */
function chuLoiGiong(r) {
  const mo = r?.mo_lai ? String(r.mo_lai) : "";
  switch (r?.loai) {
    case "het_luot": return { tieu: `Hết lượt giọng nói${mo ? ` — mở lại lúc ${mo}` : " — chờ máy chủ mở lượt mới (thường sang ngày mới)"}. Tạo lại trước giờ đó sẽ không được.` };
    case "khoa_sai": return { tieu: "Khoá giọng nói không được máy chủ chấp nhận (sai hoặc đã bị thu hồi) — bấm Nhập lại khoá.", khoa: true };
    case "ban": return { tieu: `Máy chủ giọng nói đang bận / giới hạn tốc độ — thử lại ${mo ? "lúc " + mo : "sau ít phút"}.` };
    case "mang": return { tieu: "Không nối được máy chủ giọng nói (mạng, tường lửa hoặc proxy) — kiểm tra mạng rồi thử lại." };
    case "dang_chay": return { tieu: "Một lượt tạo giọng khác đang chạy — đợi lượt đó xong rồi thử lại." };
    default: return null;
  }
}
/* 1.2.23: trạng thái hộp Giọng nói sống qua lần đóng/mở hộp — lời đang gõ, giọng chọn, mẫu nhân bản, việc đang tạo, kết quả gần nhất */
const G = { loi: "", voice: "", mau: "", dang: "", chonMau: false, kq: null, choDs: [] };
const GOI_Y_TAO_LAI = "Máy chủ có thể đã nhận lời (và trừ lượt): bấm Tạo giọng lại với ĐÚNG lời và giọng này — Studio lấy lại việc cũ, không gửi mới, không trừ lượt lần hai.";
const GOI_Y_NGHE_LAI = "máy chủ có thể vẫn đang làm: bấm Nghe thử lại sau ít phút — Studio lấy lại mẫu máy chủ đã nhận, không trừ lượt mới.";
const GIOI_HAN_GIONG = 4000;      // ký tự mỗi lượt máy chủ giọng nói — khớp scripts/giong_noi.py GIOI_HAN (giới hạn kỹ thuật, không phải thẩm mỹ)
const soDoanGiong = (n) => Math.max(1, Math.ceil((+n || 0) / GIOI_HAN_GIONG));   // cận dưới: chia theo câu có thể ra nhiều đoạn hơn
function veHeThong() {
  const ht = S.tq.he_thong, bq = ht.ban_quyen || {}, dc = S.tq.dong_co, kh = S.kd?.kho || {};
  const out = el("pre", { hidden: true });
  const fBQ = el("form", { onsubmit: kichHoat }, el("input", { placeholder: "EV123456-XXXX-XXXX-XXXX", "aria-label": "Mã bản quyền" }), el("button", { class: "nut nut-chinh" }, "Kích hoạt"));
  const kiemCN = async (e) => {
    const n = e.currentTarget; n.disabled = true; n.textContent = "Đang kiểm tra…";
    try { const r = await api("/api/cap-nhat"); out.hidden = false; out.textContent = r.chu; if (r.co_moi) cai.hidden = false; } catch (x) { bao(x.message, true); }
    n.disabled = false; n.textContent = "Kiểm tra bản mới";
  };
  // 1.2.23 (T2-07): cùng một đường với nút ở bảng trên cùng (capNhatNgay) — không chạy hai lượt song song từ hai nút
  const cai = el("button", { class: "nut nut-chinh", type: "button", hidden: true, disabled: cnDangChay() ? true : null, onclick: async (e) => {
    const n = e.currentTarget; n.disabled = true; n.textContent = "Đang tải và cài…"; out.hidden = false;
    out.textContent = "Đang tải gói rồi cài — mạng chậm có thể mất nhiều phút; phần đã tải được giữ. Xong Studio tự mở lại.";
    const r = await capNhatNgay(e);
    if (r) out.textContent = r.chu || ""; else if (S.cn?.ket) out.textContent = S.cn.ket;
    if (!r?.khoi_dong_lai) { n.disabled = false; n.textContent = "Cài bản mới"; }
  } }, "Cài bản mới");
  const khoiBQ = () => el("div", { class: "ht-dong" }, el("h4", {}, el("i", { class: "cham " + (bq.hop_le ? "tot" : bq.loai === "loi" ? "cho" : "xau") }), "Bản quyền"),
      el("p", {}, bq.hop_le ? `Hợp lệ · ${chuBQ(bq.chu)}. Bản quyền trọn đời; máy tự xác nhận lại với máy chủ mỗi vài ngày khi có mạng.`
        : bq.loai === "loi" ? "Studio chưa kiểm xong bản quyền (máy đang bận hoặc mạng chậm) — tự kiểm lại sau ít giây, không cần nhập lại mã." + (bq.chu ? " " + bq.chu : "")
        : (bq.chu || "Chưa kích hoạt")),
      // 1.2.23 (T1-13): đang hợp lệ mà lần kiểm gần nhất chưa xong → một dòng nhỏ, không khoá gì
      bq.hop_le && bq.kiem_loi ? el("small", { style: "display:block;color:var(--chu-3)" }, String(bq.kiem_loi)) : null,
      bq.hop_le || bq.loai === "loi" ? null : (bq.loai === "dieu-khoan" ? el("button", { class: "nut nut-chinh", type: "button", onclick: () => hopDieuKhoan(dongYDieuKhoan) }, "Đọc điều khoản")
        : bq.loai === "thieu-thu-vien" ? el("button", { class: "nut nut-chinh", type: "button", onclick: () => tuSua().then(() => $("#hopHT").close()) }, "Tự sửa tất cả")   // 1.2.23 (C-21)
        : fBQ),
      el("button", { class: "nut nut-phu", type: "button", style: "margin-top:8px", onclick: () => hopDieuKhoan(null, true) }, "Xem Điều khoản sử dụng"));
  const cn = ht.cap_nhat || {};
  const khoiPB = () => el("div", { class: "ht-dong" }, el("h4", {}, "Phiên bản ", el("b", {}, ht.phien_ban || "—"),
        cn.co_moi ? el("span", { class: "o-pb-moi", style: "margin-left:6px" }, (cn.bat_buoc ? "Cần cập nhật " : "Có bản mới ") + (cn.ban || "")) : null),
      el("p", {}, cn.co_moi ? "Bản mới đã sẵn sàng — bấm «Cài bản mới» (Studio tải, kiểm chữ ký rồi tự mở lại)." : "Studio tự kiểm bản mới khi mở và định kỳ."),
      el("p", {}, "Cập nhật chỉ thay phần của người bán; hồ sơ, bài tự học, cấu hình máy giữ nguyên. Bản cập nhật phải có chữ ký số mới được cài."),
      el("div", { style: "display:flex;gap:8px" }, el("button", { class: "nut nut-phu", type: "button", onclick: kiemCN }, "Kiểm tra bản mới"), cai), out);
  if (cn.co_moi && !cnDangChay()) cai.hidden = false;
  const khoiCL = () => el("div", { class: "ht-dong" }, el("h4", {}, el("i", { class: "cham " + (dc.san_sang ? "tot" : "xau") }), "Claude Code"), el("p", {}, dc.san_sang ? "Đã đăng nhập — Studio tự gọi Claude chạy ngầm." : `${dc.ly_do}.`),
      dc.san_sang ? null : el("button", { class: "nut nut-chinh", type: "button", onclick: dangNhapClaude }, "Đăng nhập Claude"));
  const bs = S.tq.bac_si || {}, kq = bs.kq || [];
  const khoiMay = () => {
      const nhanCham = (x) => "cham " + (x.ok ? "tot" : x.ok === false && x.bat_buoc !== false ? "xau" : "");
      // 1.2.23 (D-08): gỡ nút cài thư viện GPU (~1 GB) cho nhận giọng (B-19 đợt 2): lõi 1.3 luôn nhận giọng bằng faster-whisper trên CPU
      // (v3/doc/loi.py device="cpu"), cài thư viện CUDA ~1 GB không làm nhận giọng nhanh hơn. Mục "gpu" của bác sĩ chỉ để xem.
      return el("div", { class: "ht-dong" }, el("h4", {}, "Máy của bạn"),
        el("p", {}, "Studio tự kiểm các điều kiện cần để chạy. Mục đỏ cần sửa; các mục tuỳ chọn có thể làm sau."),
        el("ul", { class: "bs-ds" }, kq.map((x) => el("li", {}, el("i", { class: nhanCham(x) }), el("span", {}, x.ten + (x.bat_buoc === false ? " (tuỳ chọn)" : ""), el("small", {}, x.chi_tiet))))),
        // 1.2.23 (T1-07 đợt 2): đang sửa → tiến độ thật + nút Huỷ; lượt trước không xong → một dòng kết quả
        bs.dang_sua ? el("p", { class: "bs-tien-do" }, bsTienDoChu(bs) + ".") : null,
        bsKetQuaChu(bs) ? el("p", { class: "bs-ket-qua" }, bsKetQuaChu(bs)) : null,
        bs.log?.length ? el("details", { class: "bs-chi-tiet" }, el("summary", {}, "Chi tiết kỹ thuật (cho người hỗ trợ)"), el("pre", {}, bs.log.slice(-12).join("\n"))) : null,
        el("div", { style: "display:flex;gap:8px;flex-wrap:wrap" },
          el("button", { class: "nut nut-phu", type: "button", onclick: () => api("/api/bac-si/kiem", {}).then(() => bao("Đang kiểm tra lại máy")) }, "Kiểm tra lại"),
          el("button", { class: "nut nut-chinh", type: "button", disabled: bs.dang_sua || null, onclick: () => tuSua().then(() => $("#hopHT").close()) }, bs.dang_sua ? "Đang tự sửa…" : "Tự sửa máy"),
          bs.dang_sua ? el("button", { class: "nut", type: "button", disabled: (!!S.bsHuy && S.bsHuy === (+bs.bat_dau || 1)) || null, onclick: huySua },
            S.bsHuy && S.bsHuy === (+bs.bat_dau || 1) ? "Đang dừng…" : "Huỷ tự sửa") : null));
  };
  // 1.4.2: kho ~8 GB khách TỰ tải từ Google Drive (không tải từ hosting) — chỉ có nút mở link + 3 bước nạp
  const khoiKho = () => el("div", { class: "ht-dong" }, el("h4", {}, "Kho tài nguyên"), el("p", {}, "Kho sạch: ", el("code", {}, kh.goc || "—")),
    el("p", {}, "Bộ quà tặng: ", el("code", {}, kh.bo_mua || "chưa có")),
    kh.bo_mua ? null : el("div", { class: "kho-tai" },
      kh.link_bo_qua
        ? el("a", { class: "nut nut-chinh", href: kh.link_bo_qua, target: "_blank", rel: "noopener noreferrer" }, "Tải kho tài nguyên (Google Drive)")
        : el("button", { class: "nut", type: "button", disabled: true, title: "Người bán chưa dán link Drive" }, "Tải kho tài nguyên — Link đang chờ người bán cập nhật"),
      el("ol", { class: "kho-tai-buoc" },
        el("li", {}, "Tải tệp GENoS-Kho-Tai-Nguyen.zip (~8 GB) từ Google Drive."),
        el("li", {}, "Giải nén vào thư mục Tải xuống (Downloads), giữ nguyên tên thư mục."),
        el("li", {}, "Mở tab «Claude & máy» › Bác sĩ, bấm «Tự sửa máy» — Studio tự tìm bộ này và lập chỉ mục ở nền."))));
  // 1.2.25: CHIA TAB — trước đây mọi khối xếp một cột dài, khách phải cuộn rất xa mới tới phần cần (anh báo 21/11)
  const mayXau = kq.some((x) => x.ok === false);
  const TAB = [
    { id: "pb", ten: "Phiên bản & cập nhật", cham: cn.co_moi ? "cho" : "", ve: () => [khoiPB(), veThayDoi()] },
    { id: "bq", ten: "Bản quyền", cham: bq.hop_le ? "" : bq.loai === "loi" ? "cho" : "xau", ve: () => [khoiBQ()] },
    { id: "may", ten: "Claude & máy", cham: !dc.san_sang || mayXau ? "xau" : "", ve: () => [khoiCL(), khoiMay(), veNangLucMay()] },
    { id: "cd", ten: "Cài đặt", ve: () => [veCaiDatMay()] },
    { id: "dl", ten: "Dung lượng", ve: () => [veDungLuong()] },
    { id: "sd", ten: "Token & báo lỗi", ve: () => [veSoDo(), veBaoLoi()] },
    { id: "cdk", ten: "Chẩn đoán & kho", ve: () => [veChanDoan(), khoiKho()] },
  ];
  if (!TAB.some((t) => t.id === S.htTab)) S.htTab = nho.lay("htTab", "pb");
  if (!TAB.some((t) => t.id === S.htTab)) S.htTab = "pb";
  const dangTab = TAB.find((t) => t.id === S.htTab);
  $("#htTab").replaceChildren(...TAB.map((t) => el("button", { type: "button", role: "tab", "aria-selected": String(t.id === S.htTab),
    onclick: () => { S.htTab = t.id; nho.dat("htTab", t.id); S.htVeLai = true; veHeThong(); $("#htThan").scrollTop = 0; } },
    t.cham ? el("i", { class: "cham " + t.cham }) : null, t.ten)));
  // vẽ lại định kỳ (lay) khi hộp đang mở: tab có hộp nhập / số liệu tải mạng (cài đặt, token, chẩn đoán) giữ nguyên tới khi đổi tab
  const giuNguyen = ["cd", "sd", "cdk"].includes(dangTab.id) && $("#htThan").dataset.tab === dangTab.id && $("#hopHT").open && !S.htVeLai;
  S.htVeLai = false;
  if (giuNguyen) return;
  $("#htThan").dataset.tab = dangTab.id;
  $("#htThan").replaceChildren(...dangTab.ve().filter(Boolean));
}

/* 1.2.25: «Có gì mới» — các mục gần nhất của THAY-DOI.md (đọc một lần mỗi lần mở Studio) */
function veThayDoi() {
  const than = el("div", {}, el("p", {}, "Đang đọc…"));
  const hop = el("div", { class: "ht-dong" }, el("h4", {}, "Có gì mới"), than);
  const ve = (r) => {
    const muc = r?.muc || [];
    if (!muc.length) { than.replaceChildren(el("p", {}, "Chưa đọc được nhật ký thay đổi.")); return; }
    // dòng **…** của THAY-DOI.md → tiêu đề nhóm in đậm; dòng khác giữ nguyên chữ (bỏ dấu ** lẻ)
    const dong = (s) => String(s || "").split("\n").map((l) => {
      const m = l.match(/^\s*\*\*(.+?)\*\*\s*$/);
      return m ? el("b", { style: "display:block;margin-top:6px;color:var(--chu)" }, m[1]) : el("span", { style: "display:block" }, l.replace(/\*\*/g, ""));
    });
    than.replaceChildren(...muc.map((m, i) => el("details", { class: "td-muc", open: i === 0 || null }, el("summary", {}, m.tieu_de), el("div", {}, ...dong(m.noi_dung)))));
  };
  if (S.thayDoi) ve(S.thayDoi);
  else api("/api/thay-doi", undefined, { han: 15000 }).then((r) => { S.thayDoi = r; ve(r); }).catch((e) => than.replaceChildren(el("p", {}, "Chưa đọc được: " + e.message)));
  return hop;
}

/* 1.2.25: TOKEN — số đo mỗi lượt Claude trên máy (7 ngày) + gửi số đo về người bán (chỉ số, không nội dung) */
const soTok = (n) => { n = +n || 0; return n >= 1e6 ? (n / 1e6).toLocaleString("vi-VN", { maximumFractionDigits: 2 }) + " triệu" : n >= 1e3 ? Math.round(n / 1e3).toLocaleString("vi-VN") + " nghìn" : String(Math.round(n)); };
function veSoDo() {
  const than = el("div", {}, el("p", {}, "Đang đọc…"));
  const hop = el("div", { class: "ht-dong" }, el("h4", {}, "Token Claude trên máy này"), than);
  const ve = async () => {
    let r;
    try { r = await api("/api/so-do", undefined, { han: 20000 }); }
    catch (e) { than.replaceChildren(el("p", {}, "Chưa đọc được số đo: " + e.message)); return; }
    const tk = r.thong_ke || {}, ngay = tk.ngay || [], viec = tk.viec || [];
    const lon = Math.max(1, ...ngay.map((x) => +x.token || 0));
    const tong = ngay.reduce((a, x) => a + (+x.token || 0), 0), luot = ngay.reduce((a, x) => a + (+x.so_luot || 0), 0);
    const bat = !!r.cho_phep, ghi = el("div", { class: "ht-ghi" });
    const dat = async (gt, n) => {
      if (gt === bat) return;
      n.disabled = true; ghi.textContent = "Đang lưu…";
      try { await api("/api/so-do", { bat: gt }, { han: 20000 }); bao(gt ? "Đã bật gửi số đo" : "Đã tắt gửi số đo — Studio không gửi số đo nữa"); ve(); }
      catch (e) { ghi.textContent = "Không lưu được: " + e.message; n.disabled = false; }
    };
    const nutBat = (gt, nhan) => el("button", { type: "button", class: bat === gt ? "chon" : "", "aria-pressed": String(bat === gt), onclick: (e) => dat(gt, e.currentTarget) }, nhan);
    const xem = el("pre", { hidden: true });
    xem.textContent = (r.hang || []).length ? r.hang.map((x) => JSON.stringify(x)).join("\n") : "Hàng chờ trống.";
    const nutXem = el("button", { class: "nut nut-phu", type: "button", onclick: () => { xem.hidden = !xem.hidden; nutXem.textContent = xem.hidden ? "Xem số đo sẽ gửi" : "Ẩn"; } }, "Xem số đo sẽ gửi");
    than.replaceChildren(...[
      el("p", {}, luot ? `${tk.so_ngay || 7} ngày qua: ${luot} lượt Claude · ${soTok(tong)} token (≈ ${soTok((tk.ngay || []).reduce((a, x) => a + (+x.quy_doi || 0), 0))} quy đổi theo giá — đọc lại ngữ cảnh rẻ hơn 20 lần)`
        + (tk.nen && tk.nen.so_luot ? ` · việc nền (thủ thư, kỹ thuật viên): ${tk.nen.so_luot} lượt, ${soTok(tk.nen.token)} token.` : ".") : "Chưa có lượt Claude nào được đo (Studio đo từ bản 1.2.25)."),
      ngay.length ? el("div", { class: "sd-cot", title: "Token mỗi ngày" }, ...ngay.map((x) => el("span", { style: `height:${Math.max(3, Math.round((+x.token || 0) / lon * 100))}%`, title: `${x.ngay}: ${soTok(x.token)} · ${x.so_luot} lượt` }))) : null,
      ngay.length ? el("div", { class: "sd-nhan" }, ...ngay.map((x) => el("span", {}, String(x.ngay).slice(8) + "/" + String(x.ngay).slice(5, 7)))) : null,
      viec.length ? el("table", { class: "sd-bang" }, el("thead", {}, el("tr", {}, el("th", {}, "Chat tốn nhiều nhất"), el("th", {}, "Lượt"), el("th", {}, "Token"), el("th", {}, "Phiên hiện tại"))),
        el("tbody", {}, ...viec.map((v) => el("tr", {}, el("td", {}, v.ten || v.id), el("td", { class: "so" }, String(v.so_luot)), el("td", { class: "so" }, soTok(v.token)),
          el("td", { class: "so" }, v.ngu_canh ? soTok(v.ngu_canh) : "—"))))) : null,
      el("small", { style: "display:block;margin-top:6px;color:var(--chu-3)" },
        "Mỗi lần gọi, Claude đọc lại phần chat đang mở. Chat dài thì Studio tự nén phần cũ — không mất dự án và điều bạn đã dặn."),
      el("h4", { style: "margin-top:12px" }, "Gửi số đo về người bán"),
      el("p", {}, "Studio gửi SỐ của từng lượt Claude (token, thời gian, số lần gọi, loại lỗi…) để người bán tìm chỗ tốn lượt và sửa ở bản sau. KHÔNG gửi video, âm thanh, hình, lời nói, yêu cầu, câu trả lời, tên tệp hay đường dẫn (Điều khoản sử dụng, mục 5.5)."),
      el("div", { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:6px" },
        el("span", { class: "nut-bat", role: "group", "aria-label": "Gửi số đo" }, nutBat(true, "Bật"), nutBat(false, "Tắt")),
        el("span", { class: "bl-so" }, `Đã gửi ${+r.da_gui || 0} · chờ gửi ${+r.cho_gui || 0}${r.lan_cuoi ? " · lần cuối " + r.lan_cuoi : ""}`)),
      r.ly_do ? el("small", { style: "display:block;margin-top:6px;color:var(--chu-3)" }, (bat ? "Đang bật — " : "Đang tắt — ") + r.ly_do) : null,
      r.loi_cuoi ? el("small", { style: "display:block;color:var(--cat)" }, "Lần gửi trước chưa được: " + r.loi_cuoi + " — Studio giữ số đo và tự thử lại sau.") : null,
      el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-top:8px" }, nutXem), xem, ghi].filter(Boolean));
  };
  ve();
  return hop;
}

/* ---------- 1.2.23 (T1-14): gói chẩn đoán — kết quả hiện LÂU trong khối (không chỉ thông báo 3 giây); ổ đầy thì server dựng zip
   trong bộ nhớ ({trong_bo_nho, tai: "/api/chan-doan/tai/<tên>", canh_bao}) → tải qua trình duyệt để lưu sang ổ khác / USB;
   nhật ký Studio không ghi được (tong-quan.nhat_ky.loi > 0) → một dòng nói rõ. ---------- */
function veChanDoan() {
  const kq = el("div", { class: "ht-ghi" });
  const nk = S.tq?.nhat_ky || {};
  const nut = el("button", { class: "nut nut-phu", type: "button", onclick: async () => {
    nut.disabled = true; nut.textContent = "Đang gom…"; kq.replaceChildren(el("p", {}, "Đang gom nhật ký và thông số máy…"));
    try {
      const r = await api("/api/chan-doan", {}, { han: 300000 });
      const canh = r.canh_bao ? el("p", { style: "color:var(--cat)" }, r.canh_bao) : null;
      if (r.trong_bo_nho && r.tai) {
        const ten = String(r.tai).split("/").pop() || "goi-chan-doan.zip";
        const link = el("a", { class: "nut nut-chinh", href: r.tai, download: ten }, `Tải gói chẩn đoán (${r.mb ?? "?"} MB)`);
        kq.replaceChildren(el("p", {}, "Ổ đĩa không ghi được nên gói chẩn đoán được giữ tạm trong bộ nhớ Studio. Bấm nút dưới để trình duyệt tải về — lưu sang ổ khác hoặc USB rồi gửi người bán (tắt Studio là mất gói này)."), canh, link);
        try { link.click(); } catch { /* trình duyệt chặn tự tải → khách bấm nút */ }
        bao(`Gói chẩn đoán ${r.mb ?? "?"} MB đang tải về qua trình duyệt`);
      } else {
        kq.replaceChildren(el("p", {}, `Đã tạo gói chẩn đoán ${r.mb ?? "?"} MB: `, el("code", {}, r.tep || "")), canh,
          r.tep ? el("button", { class: "nut nut-phu", type: "button", onclick: () => api("/api/mo-thu-muc", { p: r.tep }).catch((x) => bao(x.message, true)) }, "Mở thư mục chứa gói") : null);
        bao(`Đã tạo gói chẩn đoán ${r.mb ?? "?"} MB`);
        if (r.tep) api("/api/mo-thu-muc", { p: r.tep }).catch(() => {});
      }
    } catch (x) { kq.replaceChildren(el("p", { style: "color:var(--cat)" }, "Chưa tạo được gói chẩn đoán: " + x.message)); bao(x.message, true); }
    nut.disabled = false; nut.textContent = "Xuất gói chẩn đoán";
  } }, "Xuất gói chẩn đoán");
  return el("div", { class: "ht-dong" }, el("h4", {}, "Gói chẩn đoán"),
    el("p", {}, "Gặp lỗi khó tả? Bấm để gom nhật ký, việc gần nhất và thông số máy (không chứa khoá/mật khẩu) thành một tệp zip gửi người bán."),
    +nk.loi > 0 ? el("p", { style: "color:var(--cat)" }, chuNhatKy(nk)) : null,
    nut, kq);
}
/** tong-quan.nhat_ky {loi, chu, luc} → một câu (T1-14) */
function chuNhatKy(nk) {
  return `Nhật ký Studio không ghi được ${+nk.loi} lần (lần cuối ${nk.luc ? gioDen(nk.luc) : "?"}${nk.chu ? ": " + nk.chu : ""}) — ổ đĩa có thể đã đầy. Giải phóng ổ (Hệ thống → Dung lượng); Studio vẫn chạy nhưng thiếu nhật ký để chẩn đoán.`;
}

/* ---------- 1.2.23 (BAO-LOI): báo lỗi tự động — Bật/Tắt, số đã gửi / chờ gửi, xem đúng nội dung sẽ gửi ----------
   GET /api/bao-loi → trang_thai() của scripts/bao_loi.py ({cho_phep, ly_do, cho_gui, da_gui, lan_cuoi, loi_cuoi, cai_dat}) + xem_hang(20)
   (nhận cả dạng gộp {…trang_thai, hang:[…]} lẫn {trang_thai:{…}, hang:[…]}); POST {bat: true|false} ghi cài đặt; POST {gui: true} gửi ngay. */
function veBaoLoi() {
  const than = el("div", {}, el("p", {}, "Đang đọc…"));
  const hop = el("div", { class: "ht-dong", id: "htBaoLoi" }, el("h4", {}, "Báo lỗi tự động"), than);
  const ve = async () => {
    let r;
    try { r = await api("/api/bao-loi", undefined, { han: 20000 }); }
    catch (e) { than.replaceChildren(el("p", {}, "Chưa đọc được trạng thái báo lỗi: " + e.message)); return; }
    const tt = (r && typeof r.trang_thai === "object" && r.trang_thai) || r || {};
    const hang = [r?.hang, r?.xem_hang, r?.ds, tt.hang].find(Array.isArray) || [];
    const bat = !!tt.cho_phep, ghi = el("div", { class: "ht-ghi" });
    const dat = async (gt, n) => {
      if (gt === bat) return;
      n.disabled = true; ghi.textContent = "Đang lưu…";
      try { await api("/api/bao-loi", { bat: gt }, { han: 20000 }); bao(gt ? "Đã bật báo lỗi tự động" : "Đã tắt báo lỗi tự động — Studio không gửi gì nữa"); ve(); }
      catch (e) { ghi.textContent = "Không lưu được: " + e.message; n.disabled = false; }
    };
    const nutBat = (gt, nhan) => el("button", { type: "button", class: bat === gt ? "chon" : "", "aria-pressed": String(bat === gt), onclick: (e) => dat(gt, e.currentTarget) }, nhan);
    const xem = el("pre", { hidden: true });
    xem.textContent = hang.length ? hang.map((x) => `[${x.luc || ""}] ${x.loai || ""}${x.buoc ? " · bước " + x.buoc : ""}${(+x.so_lan || 1) > 1 ? ` · ${x.so_lan} lần` : ""}\n${x.chu || ""}`).join("\n\n")
      : "Hàng chờ trống — không có báo cáo nào đang chờ gửi.";
    const nutXem = el("button", { class: "nut nut-phu", type: "button", onclick: () => { xem.hidden = !xem.hidden; nutXem.textContent = xem.hidden ? "Xem nội dung sẽ gửi" : "Ẩn nội dung"; } }, "Xem nội dung sẽ gửi");
    const nutGuiNgay = bat && +tt.cho_gui > 0 ? el("button", { class: "nut nut-phu", type: "button", onclick: async (e) => {
      const n = e.currentTarget; n.disabled = true; n.textContent = "Đang gửi…";
      try { const k = await api("/api/bao-loi", { gui: true }, { han: 60000 });
        ghi.textContent = k?.loi ? "Chưa gửi được: " + k.loi + " — Studio tự thử lại sau." : k?.bo_qua ? "Không gửi: " + k.bo_qua : `Đã gửi ${k?.gui ?? 0} báo cáo.`; }
      catch (x) { ghi.textContent = "Chưa gửi được: " + x.message + " — Studio tự thử lại sau."; }
      setTimeout(ve, 1500);
    } }, "Gửi ngay") : null;
    than.replaceChildren(...[            // 1.2.25: lọc null (replaceChildren in chữ «null» cho phần tử rỗng)
      el("p", {}, "Khi Studio gặp lỗi kỹ thuật, Studio tự gửi báo cáo lỗi (mã lỗi, nội dung lỗi kỹ thuật, bước, phiên bản, cấu hình máy) về người bán để sửa. KHÔNG gửi video, âm thanh, hình, lời nói, kịch bản, tên tệp hay đường dẫn thư mục của bạn (Điều khoản sử dụng, mục 5.4)."),
      el("div", { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:6px" },
        el("span", { class: "nut-bat", role: "group", "aria-label": "Báo lỗi tự động" }, nutBat(true, "Bật"), nutBat(false, "Tắt")),
        el("span", { class: "bl-so" }, `Đã gửi ${+tt.da_gui || 0} · chờ gửi ${+tt.cho_gui || 0}${tt.lan_cuoi ? " · lần cuối " + tt.lan_cuoi : ""}`)),
      tt.ly_do ? el("small", { style: "display:block;margin-top:6px;color:var(--chu-3)" }, (bat ? "Đang bật — " : "Đang tắt — ") + tt.ly_do) : null,
      tt.loi_cuoi ? el("small", { style: "display:block;color:var(--cat)" }, "Lần gửi trước chưa được: " + tt.loi_cuoi + " — Studio giữ báo cáo và tự thử lại sau.") : null,
      el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-top:8px" }, nutXem, nutGuiNgay),
      xem, ghi].filter(Boolean));
  };
  ve();
  return hop;
}

/* ---------- 1.2.21 (1a): cài đặt máy — dựng cùng lúc, tăng tốc auto/cpu, dọn rác tự động ---------- */
function veCaiDatMay() {
  const ghi = el("div", { class: "ht-ghi" });
  const hop = el("div", { class: "ht-dong" }, el("h4", {}, "Máy: dựng cùng lúc · tăng tốc · dọn rác"), el("p", {}, "Đang đọc cài đặt…"), ghi);
  const luu = async (moi, chu) => {
    try { const cd = await api("/api/cai-dat", moi); ghi.textContent = chu || "Đã lưu."; S.caiDat = cd; return cd; }
    catch (e) { ghi.textContent = "Không lưu được: " + e.message; throw e; }
  };
  api("/api/cai-dat").then((cd) => {
    S.caiDat = cd;
    const tdn = cd.toi_da_nang, tuDong = !cd.song_song;
    const soSS = el("input", { type: "number", min: 1, max: 32, step: 1, value: tuDong ? String(tdn || 1) : String(cd.song_song), disabled: tuDong || null, "aria-label": "Số video dựng cùng lúc" });
    const oTD = el("input", { type: "checkbox", checked: tuDong || null });
    const apSS = () => {
      if (oTD.checked) { soSS.disabled = true; soSS.value = String(tdn || 1); return luu({ song_song: "" }, `Đã lưu — tự động theo máy (${cd.luong} luồng · ${cd.ram_gb} GB RAM → ${tdn} video cùng lúc).`); }
      soSS.disabled = false;
      const n = Math.max(1, Math.min(32, parseInt(soSS.value, 10) || 1)); soSS.value = String(n);
      return luu({ song_song: String(n) }, `Đã lưu — ${n} video dựng cùng lúc (áp dụng cho việc gửi tiếp theo).`);
    };
    oTD.addEventListener("change", apSS); soSS.addEventListener("change", apSS);
    // 1.3.0: sáng đúng nút vừa bấm — lấy nút TRƯỚC await (sau await e.currentTarget đã là null → nút không đổi + lỗi trang)
    const sangNut = (n) => [...n.parentElement.children].forEach((b) => { b.classList.toggle("chon", b === n); b.setAttribute("aria-pressed", String(b === n)); });
    const bamLuu = async (e, moi, chu, sau) => {
      const n = e.currentTarget;
      try { const r = await luu(moi, typeof chu === "function" ? chu() : chu); sangNut(n); sau?.(r); } catch (_) { /* luu() đã ghi lý do */ }
    };
    const nutTT = (gt, nhan) => el("button", { type: "button", class: (cd.tang_toc || "auto") === gt ? "chon" : "", onclick: (e) =>
      bamLuu(e, { tang_toc: gt }, gt === "cpu" ? "Đã lưu — chỉ dùng CPU: mọi bước dựng/đọc từ việc tiếp theo nhận STUDIO_CPU_ONLY=1 (không thử card đồ hoạ)." : "Đã lưu — tự động: máy tự đo card đồ hoạ, lỗi thì tự về CPU và nhớ.") }, nhan);
    const nutAI = (gt, nhan) => el("button", { type: "button", class: (cd.che_do_ai || "v4") === gt ? "chon" : "", onclick: (e) =>
      bamLuu(e, { che_do_ai: gt }, gt === "v4" ? "Đã lưu — Đạo diễn: Claude chỉ dùng công cụ Studio, tự dựng – tự xem – tự sửa tới khi ưng, giữ gu theo sổ kênh." : gt === "mot_lan" ? "Đã lưu — cách cũ: một lần." : "Đã lưu — cách cũ: nhiều lượt.",
        () => { const v4 = gt === "v4"; $$(".chi-cach-cu").forEach((x) => (x.hidden = v4)); }) }, nhan);
    // 1.2.25: phiên Claude — ngưỡng làm mới phiên, mô hình lượt phụ, ghi nhớ tự động
    const oPhien = el("input", { type: "number", min: 0, max: 2000, step: 10, value: String(Math.round((+(cd.nguong_phien ?? 150000)) / 1000)), "aria-label": "Ngưỡng làm mới phiên (nghìn token)" });
    oPhien.addEventListener("change", () => {
      let n = Math.round(+oPhien.value || 0); if (n && n < 40) n = 40; if (n > 2000) n = 2000; oPhien.value = String(n);
      luu({ nguong_phien: n * 1000 }, n ? `Đã lưu — phiên Claude của một chat dài quá ${n} nghìn token thì Studio nén hoặc mở phiên mới kèm bàn giao (từ yêu cầu tiếp theo).` : "Đã lưu — tắt làm mới phiên: chat giữ một phiên mãi như bản cũ (tốn token hơn nhiều khi chat dài).");
    });
    const nutChon = (khoa, gt, nhan, chu, macDinh) => el("button", { type: "button", class: ((cd[khoa] ?? macDinh) || macDinh) === gt ? "chon" : "", onclick: (e) =>
      bamLuu(e, { [khoa]: gt }, () => (khoa === "cong_ai" && gt === "api_key" && !(S.caiDat?.co_khoa_api) ? "Đã chọn Khoá API riêng — CHƯA có khoá: dán khoá vào ô bên dưới. Tới lúc đó Studio vẫn dùng gói Claude." : chu)) }, nhan);
    const dr = cd.don_rac || {};
    const oDR = el("input", { type: "checkbox", checked: dr.tu_dong !== false || null });
    const oNg = el("input", { type: "number", min: 0, max: 10000, step: 1, value: String(dr.o_trong_toi_thieu_gb ?? 10) });
    const oGi = el("input", { type: "number", min: 0, max: 3650, step: 1, value: String(dr.giu_cache_ngay ?? 3) });
    const apDR = () => luu({ don_rac: { tu_dong: oDR.checked, o_trong_toi_thieu_gb: +oNg.value, giu_cache_ngay: +oGi.value } },
      oDR.checked ? `Đã lưu — tự dọn lúc mở, mỗi 6 giờ, và trước khi dựng nếu ổ trống < ${oNg.value} GB; cache dự án đã đóng giữ ${oGi.value} ngày.` : "Đã lưu — không tự dọn; bạn dọn tay ở khối Dung lượng.");
    [oDR, oNg, oGi].forEach((o) => o.addEventListener("change", apDR));
    hop.replaceChildren(el("h4", {}, "Máy: dựng cùng lúc · tăng tốc · dọn rác"),
      el("div", { class: "ht-may" },
        el("label", {}, "Dựng cùng lúc", el("span", { class: "hang" }, soSS, el("label", { style: "flex-direction:row;align-items:center;gap:5px" }, oTD, "tự động")),
          el("small", {}, `Máy này: ${cd.luong} luồng · ${cd.ram_gb} GB RAM → tự động ${tdn}. Số lớn hơn sức máy sẽ chậm, không nhanh hơn.`)),
        el("label", {}, "Tăng tốc phần cứng", el("span", { class: "hang" }, el("span", { class: "nut-bat" }, nutTT("auto", "Tự động"), nutTT("cpu", "Chỉ CPU"))),
          el("small", {}, "Card đồ hoạ lỗi lặp (NVENC, hwaccel) → chọn Chỉ CPU; chậm hơn nhưng chắc.")),
        el("label", {}, "Cách Claude làm việc", el("span", { class: "hang" }, el("span", { class: "nut-bat" }, nutAI("v4", "Đạo diễn (khuyên dùng)"), nutAI("mot_lan", "Cách cũ: một lần"), nutAI("nhieu_luot", "Cách cũ: nhiều lượt"))),
          el("small", {}, "Đạo diễn: Claude chỉ dùng công cụ của Studio (không tự chạy lệnh), tự dựng – tự xem – tự sửa tới khi ưng; gu kênh lấy từ sổ kênh; mỗi video một phiên. Hai cách cũ giữ lại để so sánh.")),
        el("label", {}, "Cổng AI", el("span", { class: "hang" }, el("span", { class: "nut-bat" },
            nutChon("cong_ai", "goi", "Gói Claude của bạn", "Đã lưu — dùng gói Claude Pro/Max đăng nhập trong Claude Code.", "goi"),
            nutChon("cong_ai", "api_key", "Khoá API riêng", "Đã lưu — dùng khoá API Anthropic của bạn (tính tiền theo API).", "goi"))),
          (() => { const o = el("input", { type: "password", placeholder: "sk-ant-… (chỉ khi chọn Khoá API riêng)", value: cd.co_khoa_api ? "••••••••" : "" });
                   o.addEventListener("change", () => { if (!o.value.includes("•")) luu({ khoa_api: o.value.trim() }, o.value.trim() ? "Đã lưu khoá API trên máy này." : "Đã xoá khoá API.").catch(() => { }); }); return o; })(),
          el("small", {}, "Gói Claude: dùng hạn mức gói bạn đăng nhập. Khoá API: Claude Code dùng khoá API Anthropic của bạn — không chạm hạn mức gói; khoá chỉ lưu trên máy này.")),
        el("label", { class: "chi-cach-cu", hidden: (cd.che_do_ai || "v4") === "v4" || null }, "Làm mới phiên Claude khi dài quá (nghìn token) — chỉ cho hai cách cũ", el("span", { class: "hang" }, oPhien),
          el("small", {}, "Mỗi lần gọi, Claude đọc lại cả phiên của chat — phiên càng dài càng tốn. Quá ngưỡng (hoặc khi bạn gửi video mới vào chat cũ) Studio nén phiên hoặc mở phiên mới kèm bàn giao dự án + điều bạn đã dặn. 0 = tắt.")),
        el("label", {}, "Lượt sửa lỗi máy báo", el("span", { class: "hang" }, el("span", { class: "nut-bat" },
            nutChon("model_phu", "sonnet", "Sonnet (rẻ)", "Đã lưu — lượt sửa lỗi máy chặn dùng Sonnet.", "sonnet"),
            nutChon("model_phu", "giong_chinh", "Như lượt chính", "Đã lưu — lượt sửa lỗi máy chặn dùng cùng mô hình với lượt chính.", "sonnet"))),
          el("small", {}, "Lượt ngắn chỉ sửa đúng lỗi máy in ra (luồng Một lần). Lượt lên công thức và nhìn lại thành phẩm luôn dùng mô hình chính.")),
        el("label", {}, "Ghi nhớ tự động của Claude", el("span", { class: "hang" }, el("span", { class: "nut-bat" },
            nutChon("ghi_nho_ai", "theo_kenh", "Theo từng kênh", "Đã lưu — ghi nhớ của Claude tách riêng theo hồ sơ kênh.", "theo_kenh"),
            nutChon("ghi_nho_ai", "tat", "Tắt", "Đã lưu — Claude không dùng ghi nhớ tự động trong Studio; gu kênh vẫn giữ ở góp ý / quyết định kênh.", "theo_kenh"))),
          el("small", {}, "Điều Claude tự ghi nhớ lúc dựng (mẹo, gu) — mỗi kênh một ngăn, không trộn kênh này sang kênh khác.")),
        el("label", {}, "Dọn rác tự động", el("span", { class: "hang" }, oDR, el("span", {}, "bật")),
          el("small", {}, "Chỉ xoá thứ máy tạo lại được (cache dự án đã đóng, cache trình duyệt, tệp tạm). Bản chép tư liệu gốc bạn kéo thả vào Studio chỉ tự xoá khi tệp gốc vẫn còn trên máy; bản chép có thể là duy nhất thì chỉ xoá khi bạn xác nhận ở khối Dung lượng.")),
        el("label", {}, "Dọn khi ổ dự án trống dưới (GB)", el("span", { class: "hang" }, oNg), el("small", {}, "trước khi gửi việc dựng")),
        el("label", {}, "Giữ cache dự án đã đóng (ngày)", el("span", { class: "hang" }, oGi), el("small", {}, "sửa lại video trong khoảng này không phải dựng lại từ đầu; bản chép tư liệu gốc có thể là duy nhất thì không bị tự xoá"))),
      ghi, veCaiDatKho());
  }).catch((e) => { hop.replaceChildren(el("h4", {}, "Máy"), el("p", {}, "Không đọc được cài đặt: " + e.message)); });
  return hop;
}

/* 1.2.21 (A6): cấu hình kho mới — cau-hinh.json → v3.kho; máy chủ kho đọc lúc bật nên đổi xong cần mở lại Studio */
function veCaiDatKho() {
  const ghi = el("div", { class: "ht-ghi" });
  const hop = el("div", { style: "margin-top:10px;border-top:1px dashed var(--vach-2);padding-top:8px" }, el("h4", {}, "Kho tài nguyên (tra theo nghĩa)"), el("p", {}, "Đang đọc…"), ghi);
  api("/api/cau-hinh-kho").then((k) => {
    const o = (ten, kieu, gt, them) => el("input", { type: kieu, value: String(gt), "aria-label": ten, ...them });
    const oBac = o("bac_it_dung", "number", k.bac_it_dung, { min: 0, max: 1, step: 0.01 }), oUV = o("so_ung_vien", "number", k.so_ung_vien, { min: 1, max: 50 }),
      oLS = o("n_lich_su", "number", k.n_lich_su, { min: 1, max: 500 }), oTh = o("thang_dem", "number", k.thang_dem, { min: 1, max: 120 }),
      oNong = el("input", { type: "checkbox", checked: k.lam_nong !== false || null }), oLuot = o("toi_da_luot", "number", k.toi_da_luot ?? 2, { min: 1, max: 10 });
    const luu = async () => {
      try { await api("/api/cau-hinh-kho", { bac_it_dung: +oBac.value, so_ung_vien: +oUV.value, n_lich_su: +oLS.value, thang_dem: +oTh.value, lam_nong: oNong.checked, toi_da_luot: +oLuot.value }); ghi.textContent = "Đã lưu vào cau-hinh.json — máy chủ kho đọc lúc bật: mở lại Studio để áp dụng; số lần nhắc AI áp dụng cho việc tiếp theo."; }
      catch (e) { ghi.textContent = "Không lưu được: " + e.message; }
    };
    [oBac, oUV, oLS, oTh, oNong, oLuot].forEach((x) => x.addEventListener("change", luu));
    hop.replaceChildren(el("h4", {}, "Kho tài nguyên (tra theo nghĩa)"),
      el("div", { class: "ht-may" },
        el("label", {}, "Ứng viên mỗi bảng", el("span", { class: "hang" }, oUV), el("small", {}, "số mục kho đưa cho AI chọn mỗi loại")),
        el("label", {}, "Lịch sử chống lặp (video)", el("span", { class: "hang" }, oLS), el("small", {}, "đếm tài nguyên đã dùng trong N video gần nhất")),
        el("label", {}, "Bậc “ít dùng”", el("span", { class: "hang" }, oBac), el("small", {}, "0–1, tỉ lệ dùng dưới mức này coi là ít dùng")),
        el("label", {}, "Đếm toàn máy (tháng)", el("span", { class: "hang" }, oTh), el("small", {}, "cửa sổ thống kê dùng tài nguyên")),
        el("label", {}, "Làm nóng ảnh/âm xem trước", el("span", { class: "hang" }, oNong, el("span", {}, "bật")), el("small", {}, "tắt trên máy yếu / kho lớn")),
        el("label", {}, "AI: số lần nhắc khi JSON hỏng", el("span", { class: "hang" }, oLuot), el("small", {}, "v3.ai.toi_da_luot — mỗi lần nhắc tốn một lượt AI"))),
      ghi);
  }).catch((e) => hop.replaceChildren(el("p", {}, "Không đọc được cấu hình kho: " + e.message)));
  return hop;
}

/* ---------- 1.2.21 (1b): khối NĂNG LỰC MÁY — bản kê đo bằng việc thật (phan-cung.json nang_luc), Đo lại / Thử lại GPU ---------- */
function veNangLucMay() {
  const than = el("div", {}, el("p", {}, "Đang đọc…"));
  const hop = el("div", { class: "ht-dong", id: "htNangLuc" }, el("h4", {}, "Năng lực máy"), than);
  const ve = async () => {
    let m;
    try { m = await api("/api/may"); } catch (e) { than.replaceChildren(el("p", {}, "Không đọc được: " + e.message)); return; }
    const nl = m.nang_luc || {}, ghi = el("div", { class: "ht-ghi" }, m.loi ? "Lần đo trước lỗi: " + m.loi : "");
    const doLai = async (e) => {
      const n = e.currentTarget; const cu = n.textContent; n.disabled = true; n.textContent = "Đang đo (~1 phút)…"; ghi.textContent = "Máy đang đo mã hoá, giải mã, tách người, nghe — để máy rảnh.";
      try { const r = await api("/api/may/do-lai", {}); bao(r.loi ? "Đo máy lỗi: " + r.loi : "Đã đo lại máy"); ve(); }
      catch (x) { ghi.textContent = x.message; n.disabled = false; n.textContent = cu; }
    };
    const hang = (ten, gt, phu) => el("tr", {}, el("td", {}, ten, phu ? el("small", {}, phu) : null), el("td", { class: "so" }, gt));
    const rows = [];
    // 1.4.2 (V10): bộ mã hoá không có trên máy (card Intel/AMD vắng) → câu ngắn, không in nguyên văn lỗi ffmpeg
    const loiGon = (x) => /qsv|amf|nvenc|videotoolbox/i.test(x || "") || /Invalid argument|not found|No device|Could not|Error while opening/i.test(x || "") ? "máy không có / không dùng được" : "lỗi khi thử";
    for (const [enc, v] of Object.entries(nl.ma_hoa || {})) { const r_ = hang("Mã hoá " + enc, v.loi ? loiGon(enc + " " + v.loi) : `${v.fps_1080x1920 ?? "?"} fps`, "1080×1920"); if (v.loi && r_?.setAttribute) r_.setAttribute("title", String(v.loi).slice(0, 400)); rows.push(r_); }
    for (const [k, v] of Object.entries(nl.giai_ma || {})) rows.push(hang("Giải mã " + k.replace("|", " · ") + " bit", `${v.fps ?? "?"} fps`, v.hwaccel ? "hwaccel " + v.hwaccel : "CPU"));
    const tn = nl.tach_nguoi; if (tn) rows.push(hang("Tách người", tn.loi ? "lỗi: " + tn.loi : `${tn.ms_khung_540 ?? tn.ms_khung ?? "?"} ms/khung`, tn.provider ? "provider " + tn.provider : "mạng 512"));
    const ng = nl.nhan_giong; if (ng) rows.push(hang("Nghe (Whisper)", ng.loi ? "lỗi: " + ng.loi : `${ng.giay_moi_phut ?? "?"} giây / phút video`, (ng.model || "").split("/").pop()));
    const od = nl.o_dia; if (od) rows.push(hang("Ổ đĩa", `ghi ${od.mb_s ?? "?"} · đọc ${od.doc_mb_s ?? "?"} MB/s`));
    const loiNho = [...Object.entries(m.encoder_loi || {}).map(([k, v]) => `${k}: ${v?.lan || 1} lần${v?.loi ? " — " + String(v.loi).slice(0, 80) : ""}`),
      ...Object.keys(m.hwaccel_loi || {}).map((k) => `hwaccel ${k}`)];
    than.replaceChildren(
      el("p", {}, m.mo_ta_may || (rows.length ? "Chưa có dòng mô tả." : "Chưa đo — bấm “Đo lại máy” (khoảng 1 phút, lúc máy rảnh).")),
      rows.length ? el("table", { class: "bang-rac bang-may" }, el("tr", {}, el("th", {}, "Đo bằng việc thật"), el("th", {}, "Kết quả")), rows) : null,
      nl.luc ? el("small", { style: "color:var(--chu-3)" }, `Đo lúc ${nl.luc}${nl.tong_giay ? " · " + Math.round(nl.tong_giay) + " s" : ""}${nl.do_luc_may_ban ? " · máy đang bận lúc đo (số có thể thấp)" : ""}`) : null,
      loiNho.length ? el("p", { style: "color:var(--cat);margin-top:8px" }, "Lỗi phần cứng đã nhớ (không thử lại tới khi bấm): " + loiNho.join(" · ")) : null,
      el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;margin-top:8px" },
        el("button", { class: "nut nut-phu", type: "button", disabled: m.dang_do || null, onclick: doLai }, m.dang_do ? "Đang đo…" : "Đo lại máy"),
        loiNho.length ? el("button", { class: "nut nut-chinh", type: "button", disabled: m.dang_do || null, onclick: doLai }, "Thử lại GPU") : null),
      ghi);
  };
  ve();
  return hop;
}

/* ---------- 1.2.21 (1h): khối DUNG LƯỢNG — thanh ổ trống, bảng nhóm rác, nút dọn ---------- */
function veDungLuong() {
  const than = el("div", {}, el("p", {}, "Đang quét…"));
  const hop = el("div", { class: "ht-dong", id: "htDungLuong" }, el("h4", {}, "Dung lượng"), than);
  // 1.2.23 (B-24): tệp kéo thả mà Studio chép vào tai-len/ có thể là bản DUY NHẤT của tư liệu gốc → không phải "tái tạo được";
  // don_rac đánh dấu can_xac_nhan (tự dọn bỏ qua). Giao diện tách riêng phần đó: không tính vào "dọn được", hỏi rõ trước khi xoá.
  const TEN_NHOM = { a: ["Tái tạo được", "cache trình duyệt, bản Studio cũ, tệp tạm, ảnh xem trước kho cũ, bản chữ đọc từ tài liệu, bản chép tư liệu khi tệp gốc còn trên máy"],
                     b: ["Cache dự án đã đóng", "sprite, khúc, proxy, alpha, base, âm, web của video đã giao"],
                     c: ["Đầu ra trùng", "giao/*.mp4 khi Downloads còn bản, base cũ hơn bản mới nhất"] };
  const NHAN_XN = { a: "bản chép tư liệu gốc kéo thả (có thể là bản DUY NHẤT — chỉ xoá khi bạn xác nhận)", b: "gói CapCut (hỏi trước khi xoá)", c: "cần hỏi trước khi xoá" };
  const HOI_XN = {
    a: "Xoá cả các BẢN CHÉP TƯ LIỆU GỐC (video/ảnh bạn kéo thả vào Studio) của các việc đã đóng?\n\nNếu bạn đã xoá tệp gốc trên máy thì đây là bản DUY NHẤT — xoá rồi thì không sửa tiếp được video đó.\n\nOK = xoá cả các bản chép này · Huỷ = chỉ dọn phần tạo lại được.",
    b: "Xoá cả gói tách lớp CapCut (.mov) của các dự án đã đóng? Chỉ nên xoá khi đã mở xong trong CapCut.\n\nOK = xoá cả gói CapCut · Huỷ = chỉ dọn phần tạo lại được.",
    c: "Xoá cả các mục cần xác nhận của nhóm này?" };
  const tuDo = (t) => Math.max(0, Math.round(((t?.mb || 0) - (t?.can_xac_nhan_mb || 0)) * 10) / 10);   // phần dọn được KHÔNG cần hỏi
  const ve = async (moi) => {
    let r;
    try { r = await api("/api/don-rac" + (moi ? "?moi=1" : "")); } catch (e) { than.replaceChildren(el("p", {}, "Không quét được: " + e.message)); return; }
    const o = r.o || {}, nguong = r.cau_hinh?.o_trong_toi_thieu_gb ?? 10, thap = o.trong_gb != null && o.trong_gb < nguong;
    const pct = o.tong_gb ? Math.max(1, Math.round(100 * (o.tong_gb - o.trong_gb) / o.tong_gb)) : 0;
    const tt = r.tom_tat || {};
    const tongMB = ["a", "b", "c"].reduce((s, k) => s + tuDo(tt[k]), 0);       // "Dọn mọi thứ" gửi xac_nhan=false → chỉ phần không cần hỏi
    const dl = (mb) => (mb || 0) >= 1000 ? (mb / 1000).toFixed(1) + " GB" : Math.round(mb || 0) + " MB";
    const ghi = el("div", { class: "ht-ghi" });
    const don = async (nhom, xacNhan) => {
      const k0 = nhom[0], mb = nhom.length > 1 ? tongMB : xacNhan ? (tt[k0]?.mb || 0) : tuDo(tt[k0]);
      if (!mb) { ghi.textContent = "Không có gì dọn được mà không cần xác nhận."; return; }
      const chuXN = nhom.length > 1 ? `Dọn mọi thứ tái tạo được (${dl(mb)})?` : `Dọn nhóm “${TEN_NHOM[k0][0]}” (${dl(mb)})?`;
      const chuThem = xacNhan ? `Gồm cả ${NHAN_XN[k0].replace(/\s*\(.*\)$/, "")} bạn vừa đồng ý xoá — phần này KHÔNG tạo lại được.`
        : "Chỉ xoá thứ máy tạo lại được; bản chép tư liệu gốc, gói CapCut, việc đang chạy, hồ sơ, công thức, video đã giao ra Downloads không bị đụng.";
      if (!confirm(chuXN + "\n\n" + chuThem)) return;
      ghi.textContent = "Đang dọn…";
      try {
        const k = await api("/api/don-rac", { nhom, ngay: 0, xac_nhan: !!xacNhan });
        ghi.textContent = `Đã dọn ${dl(k.xoa_mb)} (${k.so_tep} tệp, ${k.so_muc} mục)${k.loi?.length ? ` · ${k.loi.length} mục chưa xoá được (đang mở?)` : ""} — ổ còn ${k.o?.trong_gb} GB.`;
        bao(ghi.textContent); lay(); setTimeout(() => ve(true), 400);
      } catch (e) { ghi.textContent = "Dọn lỗi: " + e.message; }
    };
    than.replaceChildren(
      el("div", { class: "dl-thanh" + (thap ? " thap" : "") }, el("i", { style: `width:${pct}%` })),
      el("div", { class: "dl-so" }, el("span", {}, "Ổ chứa dự án ", el("code", {}, o.duong || "")), el("b", { class: thap ? "do" : "" }, `còn ${o.trong_gb ?? "?"} / ${o.tong_gb ?? "?"} GB${thap ? " — dưới ngưỡng " + nguong + " GB" : ""}`)),
      el("table", { class: "bang-rac" },
        el("tr", {}, ...["Nhóm", "Dọn được", "Số tệp", "Đang dùng", ""].map((h) => el("th", {}, h))),
        ...["a", "b", "c"].map((k) => { const t = tt[k] || {}; return el("tr", {},
          el("td", {}, TEN_NHOM[k][0], el("small", {}, TEN_NHOM[k][1] + (t.can_xac_nhan_mb ? ` · ${dl(t.can_xac_nhan_mb)} ${NHAN_XN[k]}` : ""))),
          el("td", { class: "so" }, dl(tuDo(t)), t.can_xac_nhan_mb ? el("small", {}, `+ ${dl(t.can_xac_nhan_mb)} cần hỏi`) : null),
          el("td", { class: "so" }, String(t.so_tep || 0)),
          el("td", { class: "so" }, t.dang_dung_mb ? dl(t.dang_dung_mb) : "—"),
          el("td", {}, el("button", { class: "nut nut-phu nut-nho", type: "button", disabled: !(t.mb || t.can_xac_nhan_mb) || null,
            onclick: () => don([k], !!t.can_xac_nhan_mb && confirm(HOI_XN[k])) }, "Dọn nhóm này"))); })),
      el("div", { style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center" },
        el("button", { class: "nut nut-chinh", type: "button", disabled: !tongMB || null, onclick: () => don(["a", "b", "c"], false) }, `Dọn mọi thứ tái tạo được (${dl(tongMB)})`),
        el("button", { class: "nut nut-phu", type: "button", onclick: () => { than.replaceChildren(el("p", {}, "Đang quét lại…")); ve(true); } }, "Quét lại"),
        el("small", { style: "color:var(--chu-3)" }, `${r.so_muc} mục · “đang dùng” là của việc đang chạy, không xoá`)),
      r.cac_ban?.so_tep ? el("p", { class: "ht-ghi" }, `Các bản đã giao được giữ lại (thư mục cac-ban): ${r.cac_ban.so_tep} tệp, chiếm ${dl(r.cac_ban.mb)}`
        + (r.cac_ban.mb_lien_ket ? ` (thêm ${dl(r.cac_ban.mb_lien_ket)} dùng chung dữ liệu với tệp khác)` : "")
        + ". Studio không tự xoá các bản này; muốn bớt chỗ thì xoá bản cũ trong thư mục đó.") : null,
      ghi);
  };
  ve(false);
  return hop;
}

/* ---------- chạy ---------- */
(async function () {
  S.kd = await api("/api/khoi-dau").catch(() => ({ ten_buoc: {}, kho: { nhom: [] } }));
  batKhoMoi();                                   // 1.2.21: cổng kho từ cấu hình
  await lay();
  if (S.viec) { await layViec(); veTroChuyen(); veDauGiua(); }
  _henLay = setTimeout(vongLay, CHU_KY_LAY);       // 1.2.23 (B-13): vòng tự hẹn sau khi lượt trước xong (thay setInterval chồng lượt)
  setInterval(veDangLam, 1000);
})();


/* ---------- Studio 1.3: phiếu 3 phần (Đọc · Tư duy · Dựng) — kiểm tự động bên trong ---------- */
function vePhieu2DS() {
  const ds = S.tq?.phieu2_ds || [], B2 = S.kd?.buoc2;
  if (!ds.length || !B2?.buoc) return null;
  S.moPhieu ||= new Set();
  const dc = S.tq.dong_co;
  const ve1 = (p, cuoi) => {
    const khoa = "v2|" + p.du_an, xong = !!p.dong;
    const mo = cuoi ? !S.moPhieu.has("dong:" + khoa) : S.moPhieu.has(khoa);
    const hsP = hoSo(p.ho_so) || { kenh: p.ho_so, mau: "" };
    const daXong = Object.keys(p.buoc || {}).length;
    const ke = B2.buoc.find((b) => !p.buoc[b.id]);
    const lat = () => { const k = cuoi ? "dong:" + khoa : khoa; S.moPhieu.has(k) ? S.moPhieu.delete(k) : S.moPhieu.add(k); veQuyTrinh(); };
    const pc = p.thong_tin?.goi;
    const dau = el("button", { type: "button", class: "phieu-dau", onclick: lat, "aria-expanded": String(mo) },
      el("p", { class: "nhan-muc" }, xong ? el("span", { class: "nm-tt" }, ic("xong"), "Đã giao") : "Đang làm · 3 phần",
        null),
      el("h3", { title: p.ten }, tenGon(p.ten)),
      el("div", { class: "phieu-tags" },
        el("span", { class: "tag-hs" }, el("i", { style: `background:${mauCham(hsP.mau)}` }), hsP.kenh),
        pc ? el("span", {}, "phong cách /" + pc) : null,
        el("span", {}, "mở " + (p.mo_luc || "").slice(11, 16))));
    // 1.3.0: lựa chọn máy (proxy, mô hình nghe, tách người…) là chữ kỹ thuật → thu gọn trong «Chi tiết máy», khách cần mới mở
    const chiTietMay = p._may ? el("details", { class: "chi-tiet-may" }, el("summary", {}, "Chi tiết máy"), el("p", { title: "Lựa chọn máy đo được cho video này (doc/nguon.json)" }, String(p._may).replace(/^Máy:\s*/, ""))) : null;
    if (!mo) return el("div", { class: "phieu thu-gon" + (xong ? " da-giao" : "") }, dau);
    // 1.3: 3 PHẦN (Đọc · Tư duy · Dựng) — bước con chỉ là mốc + phép kiểm tự động bên trong
    const P3 = B2.phan || [], eta = p._eta || {};
    const nhom = P3.map((ph, i) => {
      const bs = ph.buoc, so = bs.filter((b) => p.buoc[b]).length, xongP = so === bs.length;
      const dang = !xong && eta.phan === i;
      const congs = Object.entries(B2.cong).filter(([n, c]) => bs.includes(c.sau));
      return el("li", { class: "gd phan3" + (xongP ? " xong" : "") + (dang ? " dang" + (viecChay(S.viec) ? " chay" : "") : "") },
        el("p", { class: "gd-ten" }, `Phần ${i + 1} · ${ph.ten}`,
          el("small", {}, xongP ? [ic("xong"), "xong"] : dang ? "đang làm" : "")),
        el("p", { class: "phan-mo" }, ph.mo_ta),
        congs.length ? el("div", { class: "phan-kiem" }, congs.map(([n, c]) => {
          const k = (p.cong || {})[n];
          return el("span", { class: "kiem " + (k ? (k.dat ? "dat" : "truot") : ""), title: c.ten + ((k?.loi || []).length ? "\n" + k.loi.join("\n") : "") },
            ic(k ? (k.dat ? "xong" : "truot") : "chua"), c.ngan || c.ten.split(/[·:]/)[0].trim());
        })) : null);
    });
    return el("div", { class: "phieu phieu2" }, dau, chiTietMay,
      p._ke_hoach_png ? el("button", { type: "button", class: "kh-anh", onclick: () => xemLon(media(p._ke_hoach_png)) },
        el("img", { src: media(p._ke_hoach_png), alt: "Đường cường độ kế hoạch" }), el("small", {}, "Kế hoạch từng giây — bấm để xem")) : null,
      el("ol", { class: "ds-gd" }, nhom),
      el("div", { class: "phieu-chan" }, "Luật cứng được máy tự kiểm và tự sửa trong từng phần."));
  };
  return el("div", { class: "ds-phieu" },
    ds.length > 1 ? el("p", { class: "nhan-muc" }, `Phiếu của việc này · ${ds.length} video`) : null,
    ds.map((p, i) => ve1(p, i === ds.length - 1)));
}

/* ---------- phong cách nhanh: thư viện + lệnh /review /sanpham … ---------- */
function bangLenh() { return (S.kd?.phong_cach_nhanh || []).flatMap((g) => (g.lenh || []).map((l) => ({ l, g }))); }
const NHOM_PC = [
  ["Dạy & chia sẻ kiến thức", ["kienthuc", "huongdan", "giaoduc", "congnghe", "taichinh", "podcast"]],
  ["Bán hàng & sản phẩm", ["review", "sanpham", "batdongsan", "thoitrang", "amthuc"]],
  ["Đời sống & cảm xúc", ["vlog", "tamsu", "dulich", "thethao", "sukien"]],
  ["Điện ảnh · tin tức · giải trí", ["dienanh", "tintuc", "hai", "showcase"]],
];
async function moPhongCach() {
  const hop = $("#hopPC"), than = $("#pcThan");
  if (!(S.kd?.phong_cach_nhanh || []).length) {          // cửa sổ mở trước khi máy chủ có dữ liệu → tự tải lại, không để trống
    than.replaceChildren(el("p", { class: "pc-cho" }, "Đang tải danh mục phong cách…"));
    hop.showModal();
    try { S.kd = await api("/api/khoi-dau"); } catch (e) { /* thử lại ở dưới */ }
  }
  const ds = S.kd?.phong_cach_nhanh || [];
  if (!ds.length) {
    than.replaceChildren(el("p", { class: "pc-cho" }, "Chưa tải được danh mục. ", el("button", { type: "button", class: "nut nut-chinh", onclick: () => location.reload() }, "Tải lại Studio")));
    if (!hop.open) hop.showModal();
    return;
  }
  const theoId = Object.fromEntries(ds.map((g) => [g.id, g]));
  const dung = (g) => { o.value = (g.lenh?.[0] || "/" + g.id) + " " + o.value.replace(/^\/\S+\s*/, ""); tuCao(); nutGui(); hop.close(); o.focus(); };
  const the = (g) => el("article", { class: "pc-the", tabindex: "0", onclick: () => dung(g), onkeydown: (e) => { if (e.key === "Enter") dung(g); } },
    el("div", { class: "pc-anh" },
      g.anh ? el("img", { src: media(g.anh, 1), alt: "Minh hoạ " + g.ten, loading: "lazy" }) : el("span", {}, "chưa có ảnh"),
      el("button", { type: "button", class: "pc-phong", title: "Xem lớn", onclick: (e) => { e.stopPropagation(); xemLon(media(g.anh, 1)); } }, "⤢")),
    el("div", { class: "pc-tt" },
      el("div", { class: "pc-dong1" }, el("h4", {}, g.ten),
        el("span", { class: "pc-mau" }, ...["sang", "toi", "nhan"].map((k) => g.mau?.[k] ? el("i", { style: `background:${g.mau[k]}` }) : null))),
      el("p", { class: "pc-mo" }, g.mo_ta),
      el("div", { class: "pc-chan" }, el("code", {}, g.lenh?.[0] || "/" + g.id), el("span", { class: "pc-dung" }, "Dùng →"))));
  const daXep = new Set();
  const khoi = NHOM_PC.map(([ten, ids]) => {
    const gs = ids.map((i) => theoId[i]).filter(Boolean); gs.forEach((g) => daXep.add(g.id));
    return gs.length ? el("section", { class: "pc-nhom" }, el("h3", {}, ten, el("small", {}, gs.length)), el("div", { class: "pc-luoi" }, gs.map(the))) : null;
  });
  const con = ds.filter((g) => !daXep.has(g.id));
  if (con.length) khoi.push(el("section", { class: "pc-nhom" }, el("h3", {}, "Khác"), el("div", { class: "pc-luoi" }, con.map(the))));
  than.replaceChildren(
    el("p", { class: "pc-ghi" }, `${ds.length} phong cách dựng sẵn — bấm một thẻ để dùng. Hoặc gõ thẳng lệnh trong ô chat, vd. `, el("code", {}, "/review"), ". Claude vẫn tự quyết thủ pháp theo nội dung video."),
    el("div", { class: "pc-cuon" }, khoi));
  if (!hop.open) hop.showModal();
}

(function ganPhongCach() {
  const chan = $(".soan-chan");
  if (chan && !$("#nutPC")) {
    const n = el("button", { class: "nut-chip", id: "nutPC", type: "button", title: "20 phong cách edit dựng sẵn", onclick: moPhongCach },
      el("span", { html: '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg>' }), "Phong cách");
    $("#nutMoKho").after(n);
  }
  if (!$("#hopPC")) {
    document.body.append(el("dialog", { class: "hop hop-pc", id: "hopPC" },
      el("div", { class: "hop-dau" }, el("h2", {}, "Phong cách nhanh"), el("button", { type: "button", class: "nut nut-phu", onclick: () => $("#hopPC").close() }, "Đóng")),
      el("div", { id: "pcThan" })));
  }
  const goi = el("div", { class: "goi-lenh", id: "goiLenh", hidden: true });
  $("#soan").prepend(goi);
  o.addEventListener("input", () => {
    const m = o.value.match(/^\/(\S*)$/);
    if (!m) { goi.hidden = true; return; }
    const q = m[1].toLowerCase();
    const kq = bangLenh().filter(({ l }) => l.slice(1).toLowerCase().startsWith(q)).slice(0, 8);
    goi.replaceChildren(...kq.map(({ l, g }) => el("button", { type: "button", onclick: () => { o.value = l + " "; goi.hidden = true; tuCao(); nutGui(); o.focus(); } },
      el("code", {}, l), el("span", {}, g.ten), el("small", {}, (g.hop_voi || []).slice(0, 2).join(", ")))));
    goi.hidden = !kq.length;
  });
})();


/* ---------- model của việc đang xem (1.2.21: bỏ hẳn token/USD; model nhập tự do, không chip "sai") ---------- */
const TEN_MODEL = { "claude-opus-5-5": "Opus 5.5", "claude-sonnet-5-5": "Sonnet 5.5", "claude-fable-5-2": "Fable 5.2", "claude-haiku-5-5": "Haiku 5.5" };
function veDoLuong() {
  let chip = $("#chipDL");
  if (!chip) {
    chip = el("button", { type: "button", class: "chip-dl", id: "chipDL", title: "Model AI của việc này — bấm để đổi model / số lượt", onclick: moDoLuong });
    $("#dauLam").before(chip);
  }
  const v = S.viecData, t = v?.tong;
  if (!v) { chip.hidden = true; return; }
  chip.hidden = false;
  chip.className = "chip-dl";
  // 1.4.0: việc chưa chạy lượt nào (chưa có v.model) → hiện model mặc định trong cài đặt, không in chữ «model»
  const md = v.model || S.caiDat?.model || S.modelMacDinh;
  if (!md && !S.dangLayMD) { S.dangLayMD = true; api("/api/cai-dat").then((cd) => { S.modelMacDinh = cd?.model || ""; veDoLuong(); }).catch(() => {}); }
  chip.replaceChildren(...[el("b", {}, md ? (TEN_MODEL[md] || md) : "Model AI"),      // 1.3.0 (L1): bỏ null (replaceChildren in ra chữ «null»)
    t?.so_luot ? el("span", { class: "ten-may" }, `${t.so_luot} lượt · ${Math.round((t.giay || 0) / 60)} phút`) : null].filter(Boolean));
}
async function moDoLuong() {
  const v = S.viecData || {}, t = v.tong || {};
  let hop = $("#hopDL");
  if (!hop) { hop = el("dialog", { class: "hop hop-dl", id: "hopDL" }); document.body.append(hop); }
  const cd = await api("/api/cai-dat").catch(() => ({ model: "claude-opus-5-5", ten_model: TEN_MODEL }));
  const ten = cd.ten_model || TEN_MODEL, biet = Object.prototype.hasOwnProperty.call(ten, cd.model || "");
  const chon = el("select", { class: "dl-chon", "aria-label": "Model cho các lượt sau" },
    Object.entries(ten).map(([k, n]) => el("option", { value: k, selected: k === cd.model }, n)),
    el("option", { value: "__khac", selected: !biet || null }, "Khác (nhập tên)…"));
  const khac = el("input", { class: "dl-khac", type: "text", placeholder: "vd claude-opus-5-5", value: biet ? "" : (cd.model || ""), hidden: biet || null, "aria-label": "Tên model" });
  const bao = el("small", { class: "dl-bao" });
  const luuModel = async (m) => {
    try { await api("/api/cai-dat", { model: m }); bao.textContent = `Đã lưu ${m || "(để Claude Code tự chọn)"} — áp dụng từ lượt Claude tiếp theo.`; }
    catch (e) { bao.textContent = "Không lưu được: " + e.message; }
  };
  chon.addEventListener("change", () => { if (chon.value === "__khac") { khac.hidden = false; khac.focus(); } else { khac.hidden = true; luuModel(chon.value); } });
  khac.addEventListener("change", () => { const m = khac.value.trim(); if (!/^[a-z0-9.\-]{1,80}$/.test(m)) { bao.textContent = "Tên model chỉ gồm a-z, 0-9, dấu chấm, gạch ngang."; return; } luuModel(m); });
  const luot = (v.luot || []).slice().reverse().slice(0, 40);
  hop.replaceChildren(
    el("div", { class: "hop-dau" }, el("h2", {}, "Model · lượt Claude"), el("button", { type: "button", class: "nut nut-phu", onclick: () => hop.close() }, "Đóng")),
    el("div", { class: "dl-model" }, el("span", {}, "Việc này đang chạy: ", el("b", {}, v.model ? (TEN_MODEL[v.model] || v.model) : "—")),
      el("label", {}, "Khoá model cho Studio: ", chon, khac),
      el("small", { class: "dl-ghi" }, "Số video dựng cùng lúc, Chỉ CPU, dọn rác: bảng “Máy, bản quyền & cập nhật” ở góc dưới bên trái."), bao),
    el("div", { class: "dl-luoi" },
      el("div", { class: "dl-o" }, el("span", {}, "Số lượt"), el("b", {}, String(t.so_luot || 0))),
      el("div", { class: "dl-o" }, el("span", {}, "Thời gian Claude làm"), el("b", {}, `${Math.round((t.giay || 0) / 60)} phút`))),
    luot.length ? el("table", { class: "dl-bang" },
      el("tr", {}, ...["Lúc", "Bước", "Thời gian", "Kết quả"].map((h) => el("th", {}, h))),
      luot.map((l) => el("tr", { class: l.loi ? "loi" : "" },
        el("td", {}, gio(l.luc)), el("td", {}, l.so_buoc ?? ""), el("td", {}, mmss(Math.round(l.giay || 0))), el("td", {}, l.loi ? "lỗi" : "xong"))))
      : el("p", { class: "dl-trong" }, "Chưa có lượt nào."));
  hop.showModal();
}

// 1.3: KHO MỚI — nghe nhạc/SFX, xem font bằng chính font đó, nền, LUT, video hiệu ứng mẫu (máy chủ kho, cổng cai_dat.cong_kho — Studio tự bật).
// Nút "Dùng" trong kho → chèn mã tài nguyên vào ô chat để Claude dùng đúng thứ đó. 1.2.21: cổng đọc từ /api/khoi-dau (không ghi cứng 4789).
function batKhoMoi() {
  const f = document.getElementById("khoMoi"), mr = document.getElementById("khoMoRong");
  if (!f || S.khoDaBat) return;
  S.khoDaBat = true;
  const cong = S.kd?.cong_kho || 4789;
  const url = `http://127.0.0.1:${cong}/kho.html`;
  let thu = 0;
  const bat = () => {
    const anh = new Image();          // dò máy chủ kho bằng một ảnh nhỏ (không vướng CORS)
    anh.onload = anh.onerror = () => {
      if (anh.width > 0 || thu > 20) {
        if (anh.width > 0) {
          f.src = url; f.hidden = false; mr.hidden = false;
          if (nho.lay("khoRong", "") && S.phai === "kho") khoRong(true);     // nhớ trạng thái đẩy rộng lần trước
          ["khoNhom", "khoDs"].forEach((id) => { const e = document.getElementById(id); if (e) e.hidden = true; });
          const t = document.querySelector(".kho-tim"), g = document.querySelector(".kho-goi");
          if (t) t.hidden = true; if (g) g.hidden = true;
        }
        return;
      }
      thu++; setTimeout(bat, 1500);
    };
    anh.src = `http://127.0.0.1:${cong}/favicon-kho.png?` + Date.now();
  };
  bat();
  window.addEventListener("message", (e) => {
    const d = e.data || {};
    if (d.kieu !== "kho_dung" || !d.id) return;
    const o = document.getElementById("o");
    if (!o) return;
    o.value = (o.value ? o.value.replace(/\s*$/, " ") : "") + d.id + " ";
    o.dispatchEvent(new Event("input", { bubbles: true }));
    o.focus();
  });
}

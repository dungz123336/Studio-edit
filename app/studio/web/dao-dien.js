/* Studio — KHU «Đạo diễn kênh» (Agent Đạo Diễn GenOS), tách riêng khỏi Hồ sơ và khỏi việc dựng video.
   Bấm nút ở cột trái → vào khu: hàng TAB hướng làm việc (Lên ý tưởng · Quay và dựng · Báo cáo kênh · Lên chiến lược · Trợ lý đạo diễn),
   bên dưới là ĐOẠN CHAT THẬT của Studio (ô soạn, kéo thả tệp như bình thường) — mỗi (kênh, tab) một đoạn chat liên tục (việc loai "dao_dien"
   có `dd_tab`), bên phải là góc «Bộ não của kênh» (nạp nhanh, nhập thủ công, xuất file, nhập file).
   Nạp SAU app.js / genos.js; không sửa hai tệp đó: chỉ bọc veTroChuyen / veDangLam và thêm phần tử riêng (tiền tố dd-).
   Bảng tab, việc, ô nhập lấy từ máy chủ (studio/dao_dien_kenh.py) qua GET /api/ho-so/<hs>/dao-dien. */
(() => {
  "use strict";
  if (typeof S !== "object" || typeof el !== "function" || typeof api !== "function" || typeof chonViec !== "function") return;
  const q = (s, r = document) => r.querySelector(s);
  const luu = { lay(k, d) { try { return localStorage.getItem(k) ?? d; } catch { return d; } }, dat(k, v) { try { localStorage.setItem(k, v); } catch { /* chế độ riêng tư */ } } };
  const LOAI = "dao_dien";
  const DUOI = { video: /\.(mp4|mov|m4v|mkv|avi|webm|mts|insv)$/i, anh: /\.(png|jpe?g|webp|heic|bmp|gif)$/i,
    tai_lieu: /\.(xlsx|xlsm|xls|docx|pptx|csv|tsv|txt|md|srt|vtt|rtf|pdf|png|jpe?g|webp)$/i };
  const HOP_CHON = { video: "video", anh: "tu-lieu", tai_lieu: "tat-ca" };
  const TEN_TEP = { video: "video", anh: "ảnh", tai_lieu: "tài liệu" };
  const MEO = {
    khu: "<b>Đạo diễn kênh</b> là đạo diễn nội dung riêng của từng kênh.<br><br><b>Cách dùng:</b> bấm một tab là chọn hướng làm việc. Sau đó cứ gõ điều anh chị cần hoặc thả tệp (video, ảnh, tài liệu) vào ô bên dưới như chat bình thường — Đạo diễn hiểu theo đúng hướng của tab. Các nút «Gợi ý» là việc hay dùng, bấm là làm.<br><br>Mỗi tab giữ một đoạn chat riêng cho kênh này, lần sau mở lại vẫn còn.",
    nao: "<b>Bộ não</b> là hồ sơ về người làm kênh: bán gì, cho ai, ai lên hình, mục tiêu, giọng nói, điều không được nói. Mọi tab đều dựa vào đây.<br><br><b>Bốn cách nạp:</b> trả lời 7 câu (nhanh nhất) · gõ / sửa trực tiếp · xuất file ra điền rồi nhập lại · gửi phiếu Word đã điền cho Đạo diễn đọc.<br><br>Khác với tab «Bộ não kênh» trong Hồ sơ (ghi nhớ về cách dựng video).",
    lai: "Mở một đoạn chat mới cho tab này. Đoạn chat cũ không bị xoá, xem lại ở ô «Việc cũ».",
  };

  const T = { hs: "", dl: null, luc: 0, dangNap: false, tab: luu.lay("dd_tab", "y_tuong"), mo: "", gt: {}, dangGui: false, truoc: null, daAnPhai: false, dangChon: false, dangVao: false, dangRoi: false, napLai: false, truocChay: false, bamKenh: 0 };
  const gtCua = (ma) => (T.gt[ma] ||= { truong: {}, tep: {} });
  const viecCua = (ma) => T.dl?.viec.find((v) => v.ma === ma);
  const tabCua = (ma) => T.dl?.tab.find((t) => t.ma === ma);
  const dangMo = () => document.body.classList.contains("dd-mo");
  const laDD = () => S.view === "chat" && S.viecData?.loai === LOAI;

  const giua = q("#giua"), troChuyen = q("#troChuyen"), nutVM = q("#nutViecMoi"), phai = q("#phai"), khung = q("#khung");
  if (!giua || !troChuyen || !nutVM) return;
  const thanh = el("section", { class: "dd-thanh", id: "ddThanh", "aria-label": "Đạo diễn kênh" }); troChuyen.before(thanh);
  const goc = el("div", { class: "dd-goc", id: "ddGoc", "aria-label": "Bộ não của kênh" }); phai?.append(goc);
  const rong = el("div", { class: "dd-rong" }); troChuyen.append(rong);
  const hop = el("dialog", { class: "hop dd-hop", id: "ddHop" }); document.body.append(hop);
  const chonFile = el("input", { type: "file", accept: ".md,.markdown,.txt", hidden: true }); document.body.append(chonFile);

  // ───────────────────────── chữ i
  const hopMeo = el("div", { class: "dd-meo", role: "tooltip", hidden: true }); document.body.append(hopMeo);
  function hienMeo(b) {
    const k = b.dataset.meo || "";
    if (MEO[k]) hopMeo.innerHTML = MEO[k];
    else { const v = viecCua(k); if (!v) return; hopMeo.replaceChildren(el("b", {}, v.ten), el("p", {}, v.meo)); }
    hopMeo.hidden = false; (b.closest("dialog") || document.body).append(hopMeo);
    const r = b.getBoundingClientRect(), w = hopMeo.offsetWidth, h = hopMeo.offsetHeight;
    hopMeo.style.left = Math.max(12, Math.min(innerWidth - w - 12, r.left + r.width / 2 - w / 2)) + "px";
    hopMeo.style.top = (r.bottom + 8 + h > innerHeight - 8 && r.top - h - 8 > 8 ? r.top - h - 8 : r.bottom + 8) + "px";
  }
  const anMeo = () => { hopMeo.hidden = true; };
  const nutI = (k, nhan) => el("button", { class: "dd-i", type: "button", "data-meo": k, "aria-label": "Hướng dẫn: " + nhan }, "i");
  document.addEventListener("mouseover", (e) => { const b = e.target.closest?.(".dd-i"); if (b) hienMeo(b); });
  document.addEventListener("mouseout", (e) => { if (e.target.closest?.(".dd-i")) anMeo(); });
  document.addEventListener("focusin", (e) => { const b = e.target.closest?.(".dd-i"); if (b) hienMeo(b); });
  document.addEventListener("focusout", (e) => { if (e.target.closest?.(".dd-i")) anMeo(); });
  document.addEventListener("click", (e) => { const b = e.target.closest?.(".dd-i"); if (b) { e.preventDefault(); e.stopPropagation(); hienMeo(b); } else if (!hopMeo.hidden) anMeo(); }, true);

  // ───────────────────────── dữ liệu
  async function nap(ep) {
    const hs = S.hs;
    if (!hs) return;
    if (T.dangNap) { if (ep) T.napLai = true; return; }                  // RÀ SOÁT: đang tải dở → hẹn tải lại, không bỏ rơi yêu cầu
    if (!ep && T.hs === hs && T.dl && Date.now() - T.luc < 4000) return;
    T.dangNap = true;
    try {
      const dl = await api(`/api/ho-so/${hs}/dao-dien`);
      if (S.hs !== hs) return;
      if (T.hs !== hs) { T.mo = ""; T.gt = {}; T.truoc = null; }
      T.hs = hs; T.dl = dl; T.luc = Date.now();
      if (!tabCua(T.tab)) T.tab = dl.tab[0]?.ma || "";
    } catch (e) { if (T.hs !== hs) T.dl = null; T.hs = hs; bao("Chưa tải được khu Đạo diễn: " + (e.message || ""), true); }
    finally {
      T.dangNap = false;
      if (T.napLai || (S.hs && S.hs !== hs)) { T.napLai = false; setTimeout(() => nap(true), 0); }   // kênh đã đổi trong lúc tải, hoặc có yêu cầu tải lại
    }
    ve();
  }
  const SVG_PHIM = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10h16v9a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path d="M4 10 3.2 6.6 18.6 3l.9 3.4z"/><path d="m8 5.5 2.4 3.6M13 4.3l2.4 3.6"/></svg>';
  function ngay(ts) { const d = new Date(ts * 1000), p2 = (n) => String(n).padStart(2, "0"); return `${p2(d.getHours())}:${p2(d.getMinutes())} ${p2(d.getDate())}/${p2(d.getMonth() + 1)}`; }
  const tenKenh = () => (typeof hoSo === "function" && hoSo(S.hs)?.kenh) || S.hs || "";

  // ───────────────────────── vào / rời khu
  async function moKhu(tab) {
    if (!S.hs) { manChao(); return; }
    T.dangVao = true;
    try {
      if (!dangMo()) { T.truoc = S.viec && S.viecData?.loai !== LOAI ? S.viec : null; batCheDo(true); }
      await nap(true);
      await chonTab(tab || T.tab);
    } finally { T.dangVao = false; }
  }
  function batCheDo(bat) {
    if (bat === dangMo()) return;
    document.body.classList.toggle("dd-mo", bat); nutVao.classList.toggle("chon", bat);
    if (bat) { T.daAnPhai = !!khung?.classList.contains("an-phai"); khung?.classList.remove("an-phai"); }
    else { if (T.daAnPhai) khung?.classList.add("an-phai"); T.mo = ""; anMeo(); }
    ve();
  }
  async function dongKhu() {
    if (!dangMo()) return;
    T.dangRoi = true;
    try {
      batCheDo(false);
      if (laDD()) { if (T.truoc && (S.tatCa || []).some((v) => v.id === T.truoc && v.ho_so === S.hs)) await chonViec(T.truoc); else nutVM.click(); }
    } finally { setTimeout(() => { T.dangRoi = false; }, 600); }
  }
  async function chonTab(ma, moi) {
    if (!tabCua(ma)) return;
    if (T.dangChon) { T.choTab = [ma, moi]; return; }            // 1.4.2 (L01-13): nhớ cú bấm, làm ngay khi chuyển xong
    T.dangChon = true; T.tab = ma; T.mo = ""; luu.dat("dd_tab", ma); ve();
    try {
      const v = await api(`/api/ho-so/${S.hs}/dao-dien`, { tab: ma, moi: !!moi });
      S.moc = {}; S.cuonDuoi = true;
      if (typeof lay === "function") await lay();
      await chonViec(v.id);
      if (moi) nap(true);
    } catch (e) { bao(e.message || String(e), true); }
    finally { T.dangChon = false; ve(); if (T.choTab) { const [m2, n2] = T.choTab; T.choTab = null; if (m2 !== T.tab || n2) chonTab(m2, n2); } }
  }

  // lối vào ở cột trái
  const nutVao = el("button", { class: "dd-vao", type: "button", title: "Đạo diễn nội dung của kênh: ý tưởng, quay và dựng, báo cáo, chiến lược, trợ lý hằng ngày",
    onclick: () => { if (!dangMo() || !laDD()) moKhu(); } },                    // luôn là «vào khu» (rời khu bằng «Về dựng video» hoặc bấm việc khác)
    el("span", { class: "dd-vao-bieu", html: SVG_PHIM }),
    el("span", { class: "dd-vao-chu" }, el("b", {}, "Đạo diễn kênh"), el("small", {}, "Ý tưởng, quay dựng, báo cáo")));
  nutVM.after(nutVao);
  q(".trai")?.addEventListener("click", (e) => {
    if (e.target.closest(".dd-vao")) return;
    if (!dangMo()) { if (e.target.closest(".hs-hang")) T.bamKenh = Date.now(); return; }     // đang dựng video mà bấm kênh: xem trangTri (không tự vào khu)
    if (e.target.closest(".hs-hang")) { T.dangVao = true; setTimeout(() => moKhu(T.tab), 400); return; }       // đổi kênh: ở lại khu, mở đoạn chat của kênh mới
    if (e.target.closest(".viec-hang, .nut-viec-moi, .gn-loi-tat button, #nutTaoHoSo, .gn-nhom-thu")) batCheDo(false);
  });
  // việc Đạo diễn không lẫn trong danh sách việc dựng ở cột trái
  const dsHS = q("#dsHoSo");
  const anViecDD = () => dsHS?.querySelectorAll(".viec-hang").forEach((x) => x.classList.toggle("dd-an", /^Đạo diễn · /.test(x.title || x.textContent || "")));
  if (dsHS) { new MutationObserver(anViecDD).observe(dsHS, { childList: true, subtree: true }); anViecDD(); }

  // ───────────────────────── ô nhập của một gợi ý
  function oTep(v, t, g) {
    const ds = (g.tep[t.ma] ||= []);
    const chon = async () => {
      if (typeof chonTepMay !== "function") { bao("Bản Studio này chưa mở được hộp chọn tệp của máy.", true); return; }
      const r = await chonTepMay(HOP_CHON[t.chon] || "tat-ca");
      if (r?.loi) { bao(r.loi, true); return; }
      const moi = (r?.chi_tiet || []).map((x) => x.duong_dan).filter((p) => p && DUOI[t.chon].test(p));
      const bo = (r?.chi_tiet || []).length - moi.length;
      if (bo > 0) bao(`Bỏ qua ${bo} tệp không phải ${TEN_TEP[t.chon]}.`, true);
      if (!moi.length) return;
      g.tep[t.ma] = t.nhieu ? [...new Set([...ds, ...moi])].slice(0, 12) : [moi[0]];
      veLai();
    };
    return el("div", { class: "dd-truong rong" },
      el("span", { class: "dd-nhan-o" }, t.nhan, t.bat_buoc ? el("i", {}, "bắt buộc") : null),
      el("div", { class: "dd-tep" },
        ds.map((p) => el("span", { class: "dd-chip", title: p }, el("span", {}, typeof tenFile === "function" ? tenFile(p) : p),
          el("button", { type: "button", "aria-label": "Bỏ tệp", onclick: () => { g.tep[t.ma] = ds.filter((x) => x !== p); veLai(); } }, "×"))),
        el("button", { class: "nut-nho", type: "button", onclick: chon }, ds.length && t.nhieu ? "Thêm " + TEN_TEP[t.chon] : ds.length ? "Đổi tệp" : "Chọn " + TEN_TEP[t.chon] + (t.nhieu ? " (được nhiều tệp)" : ""))));
  }
  function oNhap(v, t, g) {
    if (t.kieu === "tep") return oTep(v, t, g);
    const nhan = el("span", { class: "dd-nhan-o" }, t.nhan, t.bat_buoc ? el("i", {}, "bắt buộc") : null);
    if (t.kieu === "chon") {
      const da = (g.truong[t.ma] ||= []);
      return el("div", { class: "dd-truong rong" }, nhan, el("div", { class: "dd-chon" },
        (t.lua_chon || []).map((c) => el("button", { type: "button", class: "dd-lc" + (da.includes(c) ? " chon" : ""), "aria-pressed": String(da.includes(c)),
          onclick: (e) => { const i = da.indexOf(c); if (i >= 0) da.splice(i, 1); else da.push(c); e.currentTarget.classList.toggle("chon", i < 0); e.currentTarget.setAttribute("aria-pressed", String(i < 0)); } }, c))));
    }
    const dai = t.kieu === "dai";
    const o_ = el(dai ? "textarea" : "input", { ...(dai ? { rows: v.ma === "nap" ? "2" : "3" } : { type: "text" }), placeholder: t.goi_y || (t.kieu === "link" ? "https://…" : ""),
      oninput: (e) => { g.truong[t.ma] = e.target.value; },
      onkeydown: (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey || !dai)) { e.preventDefault(); batDau(v.ma); } } });
    o_.value = g.truong[t.ma] || "";
    return el("label", { class: "dd-truong" + (dai ? " rong" : "") }, nhan, o_);
  }
  function veForm(v, trongHop) {
    const g = gtCua(v.ma);
    return el("div", { class: "dd-form" + (trongHop ? " dd-form-nao" : ""), "data-viec": v.ma },
      el("div", { class: "dd-form-dau" }, el("h3", {}, v.ten), el("p", {}, v.ma === "nap" ? "Trả lời ngắn thôi, câu nào chưa biết cứ để trống." : v.mo_ta), nutI(v.ma, v.ten)),
      v.truong.length ? el("div", { class: "dd-o-ds" }, v.truong.map((t) => oNhap(v, t, g))) : null,
      v.it_nhat?.length ? el("p", { class: "dd-ghi" }, "Cần ít nhất một trong các mục trên.") : null,
      el("div", { class: "dd-form-chan" },
        el("p", {}, `Kết quả hiện ngay trong đoạn chat của tab «${tabCua(T.tab)?.ten || ""}» bên dưới.`),
        el("button", { class: "nut nut-phu", type: "button", onclick: () => { if (trongHop) hop.close(); else { T.mo = ""; ve(); } } }, "Đóng"),
        el("button", { class: "nut dd-cta", type: "button", disabled: T.dangGui, onclick: () => batDau(v.ma) }, T.dangGui ? "Đang gửi…" : "Bắt đầu")));
  }
  let hopViec = "";
  function moHopViec(ma) {
    const v = viecCua(ma); if (!v) return; hopViec = ma;
    if (ma === "nap" && T.dl?.tu_ho_so) { const g = gtCua("nap"); for (const [k, x] of Object.entries(T.dl.tu_ho_so)) if (x && !String(g.truong[k] || "").trim()) g.truong[k] = x; }   // 1.4.2 (4.7): điền sẵn điều đã khai lúc tạo kênh
    hop.replaceChildren(veForm(v, true)); if (!hop.open) hop.showModal(); q("textarea, input", hop)?.focus();
  }
  window.ddMoNap = async () => { if (!S.hs) return false; try { batCheDo(true); await nap(true); moHopViec("nap"); return true; } catch { return false; } };   // 1.4.2: nút «6 câu» của khung dựng
  const veLai = () => { if (hop.open && hopViec) hop.replaceChildren(veForm(viecCua(hopViec), true)); else ve(); };

  async function batDau(ma) {
    const v = viecCua(ma); if (!v || T.dangGui) return;
    if (typeof khoaChat === "function" && khoaChat()) { bao(typeof lyDoKhoa === "function" ? lyDoKhoa() : "Studio đang khoá gửi.", true); return; }
    const g = gtCua(ma), co = (t) => (t.kieu === "tep" ? (g.tep[t.ma] || []).length > 0 : t.kieu === "chon" ? (g.truong[t.ma] || []).length > 0 : !!String(g.truong[t.ma] || "").trim());
    const thieu = v.truong.find((t) => t.bat_buoc && !co(t));
    if (thieu) { bao("Còn thiếu: " + thieu.nhan, true); return; }
    if (v.it_nhat?.length && !v.truong.some((t) => v.it_nhat.includes(t.ma) && co(t))) { bao("Cần ít nhất một trong các mục: " + v.truong.filter((t) => v.it_nhat.includes(t.ma)).map((t) => t.nhan.toLowerCase()).join("; "), true); return; }
    T.dangGui = true; veLai();
    try {
      const r = await api(`/api/ho-so/${S.hs}/dao-dien`, { tab: T.tab, viec: ma, truong: g.truong, tep: g.tep }, { han: 90000 });
      delete T.gt[ma]; T.mo = ""; T.luc = 0; if (hop.open) hop.close(); hopViec = "";
      S.moc = {}; S.cuonDuoi = true;
      if (typeof lay === "function") await lay();
      await chonViec(r.id);
    } catch (e) { bao(e?.cham ? e.message + ". Yêu cầu có thể đã gửi: xem đoạn chat trước khi bấm lại." : e.message, true); }
    finally { T.dangGui = false; veLai(); }
  }

  // ───────────────────────── góc Bộ não: nhập thủ công · xuất file · nhập file
  function moSoan(chu, nguon) {
    hopViec = "";
    const o_ = el("textarea", { class: "dd-soan", spellcheck: "false", "aria-label": "Nội dung Bộ não" }); o_.value = chu;
    const luuLai = async (e) => {
      e.target.disabled = true;
      try { await api(`/api/ho-so/${S.hs}/dao-dien`, { bo_nao: o_.value }); hop.close(); bao("Đã lưu Bộ não của kênh"); nap(true); }
      catch (x) { bao(x.message || String(x), true); e.target.disabled = false; }
    };
    hop.replaceChildren(el("div", { class: "dd-soan-hop" },
      el("h2", {}, "Bộ não của kênh " + tenKenh()),
      el("p", { class: "hop-mo" }, nguon || "Gõ hoặc sửa trực tiếp. Giữ nguyên các tiêu đề mục (dòng bắt đầu bằng ##) để Đạo diễn đọc đúng. Chỗ chưa biết cứ để trống."),
      o_,
      el("div", { class: "hop-chan" }, el("button", { class: "nut nut-phu", type: "button", onclick: () => hop.close() }, "Huỷ"), el("button", { class: "nut nut-chinh", type: "button", onclick: luuLai }, "Lưu Bộ não"))));
    if (!hop.open) hop.showModal(); o_.focus(); o_.setSelectionRange(0, 0); o_.scrollTop = 0;
  }
  function xuatFile() {
    const bn = T.dl.bo_nao, chu = bn.co ? bn.noi_dung : T.dl.mau;
    if (!chu) { bao("Chưa lấy được khung Bộ não để xuất.", true); return; }
    const a = el("a", { href: URL.createObjectURL(new Blob([chu], { type: "text/markdown;charset=utf-8" })), download: `BO-NAO-${S.hs}.md` });
    document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 2000);
    bao(bn.co ? "Đã xuất Bộ não hiện tại. Sửa trong file rồi bấm «Nhập file» để nạp lại." : "Đã xuất khung Bộ não trống. Điền vào file rồi bấm «Nhập file».", false, 7);
  }
  chonFile.addEventListener("change", () => {
    const f = chonFile.files[0]; chonFile.value = ""; if (!f) return;
    if (f.size > 400000) { bao("File quá lớn so với một Bộ não (tối đa khoảng 400 KB).", true); return; }
    const r = new FileReader();
    r.onload = () => moSoan(String(r.result || ""), `Nội dung đọc từ file «${f.name}». Xem lại rồi bấm «Lưu Bộ não» để thay Bộ não hiện tại.`);
    r.onerror = () => bao("Không đọc được file này.", true);
    r.readAsText(f, "utf-8");
  });
  async function nhapPhieu() {                                // phiếu Word / PDF đã điền → Đạo diễn đọc và ghi vào Bộ não (trong đoạn chat của tab đang mở)
    if (typeof chonTepMay !== "function") { bao("Bản Studio này chưa mở được hộp chọn tệp của máy.", true); return; }
    const r = await chonTepMay("tat-ca"); if (r?.loi) { bao(r.loi, true); return; }
    const tep = (r?.chi_tiet || []).map((x) => x.duong_dan).filter((p) => p && DUOI.tai_lieu.test(p)).slice(0, 4);
    if (!tep.length) return;
    const g = gtCua("cap_nhat"); g.truong.thay_doi = "Nạp Bộ não từ phiếu / tài liệu đã điền trong tệp kèm theo: đọc hết rồi ghi đủ vào các mục của Bộ não."; g.tep.tai_lieu = tep;
    batDau("cap_nhat");
  }
  function veGoc() {
    if (!T.dl || T.hs !== S.hs) { goc.replaceChildren(el("p", { class: "dd-cho" }, "Đang tải…")); return; }
    const bn = T.dl.bo_nao, co = !!bn.co;
    const so = co ? [bn.phien_ban && ["Bản", bn.phien_ban], bn.cap_nhat && ["Cập nhật", bn.cap_nhat], bn.do_day && ["Độ đầy", bn.do_day], ["Cần xác nhận", (bn.can_xac_nhan || 0) + " điều"]].filter(Boolean) : [];
    const nut = (ten, mo, fn, lop) => el("button", { class: "dd-goc-nut" + (lop ? " " + lop : ""), type: "button", onclick: fn }, el("b", {}, ten), el("span", {}, mo));
    goc.replaceChildren(...[          // replaceChildren in null thành chữ «null» → lọc bỏ mục rỗng
      el("div", { class: "dd-goc-dau" }, el("h3", {}, "Bộ não của kênh"), nutI("nao", "Bộ não của kênh")),
      el("div", { class: "dd-goc-tt " + (co ? "co" : "chua") }, el("span", { class: "dd-cham" }), el("div", {}, el("b", {}, co ? "Đã nạp" : "Chưa nạp"),
        el("p", {}, co ? (bn.ten || tenKenh()) : "Đạo diễn chưa biết kênh bán gì, cho ai, ai lên hình. Nạp xong thì mọi tab làm sát với kênh hơn."))),
      so.length ? el("dl", { class: "dd-goc-so" }, so.flatMap(([a, b]) => [el("dt", {}, a), el("dd", {}, b)])) : null,
      co && bn.tom_tat?.length ? el("ul", { class: "dd-goc-tom" }, bn.tom_tat.slice(0, 5).map((d) => el("li", {}, d))) : null,
      el("p", { class: "dd-goc-nhan" }, "Nạp và sửa"),
      nut(co ? "Trả lời lại 7 câu" : "Nạp nhanh 5 phút", "Trả lời 7 câu ngắn, Đạo diễn tự dựng Bộ não", () => moHopViec("nap"), co ? "" : "chinh"),
      nut("Nhập thủ công", co ? "Mở Bộ não ra gõ, sửa trực tiếp rồi lưu" : "Tự gõ vào khung Bộ não rồi lưu", async () => { await nap(true); const b = T.dl.bo_nao; moSoan(b.co ? b.noi_dung : T.dl.mau); }),
      co ? nut("Cập nhật bằng lời", "Nói điều thay đổi, Đạo diễn sửa đúng mục", () => moHopViec("cap_nhat")) : null,
      el("p", { class: "dd-goc-nhan" }, "Qua file"),
      nut("Xuất file", co ? "Tải Bộ não hiện tại (.md) về máy để sửa" : "Tải khung Bộ não trống (.md) về để điền", async () => { await nap(true); xuatFile(); }),
      nut("Nhập file", "Chọn file .md / .txt đã điền để nạp lại", () => chonFile.click()),
      el("a", { class: "dd-goc-nut", href: `/api/ho-so/${S.hs}/dao-dien?phieu=1`, download: "Phieu-nap-bo-nao.docx" }, el("b", {}, "Tải phiếu Word"), el("span", {}, "Phiếu câu hỏi đầy đủ để in hoặc điền trên Word")),
      nut("Nhập phiếu đã điền", "Chọn file Word / PDF, Đạo diễn đọc và ghi vào Bộ não", nhapPhieu),
      el("p", { class: "dd-goc-nhan" }, "Tự động"),
      nut("Lịch tự động", "Ý tưởng mỗi sáng, đọc số liệu hằng tuần — đổi giờ, bật / tắt, thêm lịch", moLich, "chinh")].filter(Boolean));
  }

  // ───────────────────────── 1.4.2: LỊCH TỰ ĐỘNG — Studio tự chạy thẻ Đạo diễn theo giờ (mặc định: ý tưởng 7:00 hằng ngày, số liệu thứ 2 8:00)
  const THU = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];
  // 1.4.2 (V1-1): khách mới bấm Đạo diễn khi chưa có kênh → màn chào MỘT luồng 3 bước (trước: một dòng báo mờ ở đáy)
  function manChao() {
    hopViec = "";
    hop.replaceChildren(el("div", { class: "dd-chao" },
      el("h2", {}, "Đạo diễn kênh"),
      el("p", { class: "hop-mo" }, "Đạo diễn lên ý tưởng, viết kịch bản quay được ngay, đọc số liệu kênh và tự chạy theo lịch mỗi sáng. Bắt đầu trong 3 bước:"),
      el("ol", { class: "dd-chao-buoc" },
        el("li", {}, el("b", {}, "Tạo hồ sơ kênh"), " — nút «Tạo hồ sơ kênh» ở cột trái (tên kênh, kênh nói về gì)."),
        el("li", {}, el("b", {}, "Nạp nhanh 5 phút"), " — 7 câu ngắn về sản phẩm và khách; điều đã khai lúc tạo kênh được điền sẵn."),
        el("li", {}, el("b", {}, "Nhận kịch bản đầu tiên"), " — bấm «Kịch bản hôm nay» ở tab Lên ý tưởng.")),
      el("div", { class: "hop-chan" }, el("button", { class: "nut nut-phu", type: "button", onclick: () => hop.close() }, "Để sau"),
        el("button", { class: "nut nut-chinh", type: "button", onclick: () => { hop.close(); (q("#nutTaoHoSo") || q("[data-lam='tao-ho-so']") || q("#taoHoSo"))?.click(); } }, "Tạo hồ sơ kênh"))));
    if (!hop.open) hop.showModal();
  }

  async function moLich() {
    hopViec = "";
    let d; try { d = await api(`/api/ho-so/${S.hs}/dao-dien/lich`); } catch (x) { bao(x.message || String(x), true); return; }
    const VIEC_CO = (Array.isArray(T.dl?.viec) ? T.dl.viec : []).filter((v) => !["nap", "cap_nhat"].includes(v.ma)).map((v) => [v.ma, v.ten]);
    const ds = (d.lich || []).map((m) => ({ ...m, truong: { ...(m.truong || {}) } }));
    const hang = el("div", { class: "dd-lich-ds" });
    const veHang = () => hang.replaceChildren(...ds.map((m, i) => {
      const gio = el("input", { type: "time", value: m.gio, "aria-label": "Giờ chạy", onchange: (e) => { m.gio = e.target.value; } });
      const ngay = el("div", { class: "dd-lich-thu" }, THU.map((t, k) => el("label", {}, el("input", { type: "checkbox", checked: m.thu.includes(k + 1) || null,
        onchange: (e) => { m.thu = e.target.checked ? [...new Set([...m.thu, k + 1])].sort() : m.thu.filter((x) => x !== k + 1); } }), t)));
      const link = m.viec === "so_lieu" || m.viec === "kham_kenh" ? el("input", { type: "url", placeholder: "Link kênh (TikTok / YouTube)", value: m.truong.link || "", "aria-label": "Link kênh",
        oninput: (e) => { m.truong.link = e.target.value.trim(); } }) : null;
      return el("div", { class: "dd-lich-muc" + (m.bat ? "" : " tat") },
        el("div", { class: "dd-lich-dau" }, el("label", { class: "dd-lich-bat" }, el("input", { type: "checkbox", checked: m.bat || null, onchange: (e) => { m.bat = e.target.checked; veHang(); } }), el("b", {}, m.ten)),
          el("button", { class: "nut nut-phu nho", type: "button", onclick: async (e) => { e.target.disabled = true; try { const r = await api(`/api/ho-so/${S.hs}/dao-dien/lich`, { lich: ds, chay_ngay: m.id }); bao("Lịch: " + (r.chay || "đã chạy"), false, 6); } catch (x) { bao(x.message, true); } e.target.disabled = false; } }, "Chạy ngay"),
          el("button", { class: "nut nut-phu nho", type: "button", onclick: () => { ds.splice(i, 1); veHang(); } }, "Xoá")),
        el("div", { class: "dd-lich-dong" }, el("span", {}, "Lúc"), gio, ngay), link,
        m.ket_qua_cuoi ? el("p", { class: "dd-lich-kq" }, "Lần chạy gần nhất: " + m.ket_qua_cuoi) : null);
    }));
    veHang();
    const chonThem = el("select", { "aria-label": "Việc muốn thêm lịch" }, VIEC_CO.map(([ma, ten]) => el("option", { value: ma }, ten)));
    const khiTat = el("input", { type: "checkbox", checked: d.khi_tat || null });
    const luuLich = async (e) => {
      e.target.disabled = true;
      try { const r = await api(`/api/ho-so/${S.hs}/dao-dien/lich`, { lich: ds, khi_tat: khiTat.checked }); hop.close();
        bao(r.khi_tat_loi ? "Đã lưu lịch. Chạy khi Studio tắt: " + r.khi_tat_loi : "Đã lưu lịch tự động", !!r.khi_tat_loi, 8); }
      catch (x) { bao(x.message || String(x), true); e.target.disabled = false; }
    };
    hop.replaceChildren(el("div", { class: "dd-lich-hop" },
      el("h2", {}, "Lịch tự động · " + tenKenh()),
      el("p", { class: "hop-mo" }, "Đến giờ, Studio tự gửi việc này cho Đạo diễn, kết quả hiện trong đoạn chat của tab tương ứng. Mỗi lần chạy tốn một lượt AI. Máy tắt lúc đến giờ thì Studio chạy bù khi mở lại trong ngày."),
      hang,
      el("div", { class: "dd-lich-them" }, chonThem, el("button", { class: "nut nut-phu", type: "button", onclick: () => { const ma = chonThem.value; ds.push({ id: "l" + Date.now(), ten: (VIEC_CO.find((x) => x[0] === ma) || [ma, ma])[1], viec: ma, gio: "09:00", thu: [1, 2, 3, 4, 5], bat: true, truong: {} }); veHang(); } }, "Thêm lịch")),
      el("label", { class: "dd-lich-tat" }, khiTat, " Chạy cả khi Studio đang tắt (Windows: mở Studio ngầm vào giờ sớm nhất)"),
      el("div", { class: "hop-chan" }, el("button", { class: "nut nut-phu", type: "button", onclick: () => hop.close() }, "Đóng"), el("button", { class: "nut nut-chinh", type: "button", onclick: luuLich }, "Lưu lịch"))));
    if (!hop.open) hop.showModal();
  }

  // ───────────────────────── thanh trên đoạn chat: tên khu · chọn kênh · tab · gợi ý
  function ve() {
    if (!dangMo()) return;
    const kenh = [...document.querySelectorAll("#dsHoSo .hs-hang")].map((h) => ({ ten: (q(".ten", h)?.firstChild?.textContent || "").trim(), ma: q(".phu", h)?.textContent || "" })).filter((k) => k.ma);
    const chonKenh = el("select", { class: "dd-chon-kenh", "aria-label": "Kênh đang làm", onchange: (e) => { if (typeof chonHoSo === "function") chonHoSo(e.target.value); setTimeout(() => moKhu(T.tab), 400); } },
      kenh.map((k) => el("option", { value: k.ma, ...(k.ma === S.hs ? { selected: "" } : {}) }, k.ten)));
    const cu = T.dl?.viec_cu || [];
    const chonCu = cu.length ? el("select", { class: "dd-chon-cu", "aria-label": "Việc cũ", onchange: (e) => { const id = e.target.value; e.target.value = ""; if (id) chonViec(id); } },
      el("option", { value: "" }, `Việc cũ (${cu.length})`), cu.map((v) => el("option", { value: v.id }, String(v.ten || "").replace(/^Đạo diễn · /, "") + " · " + ngay(v.cap_nhat || 0)))) : null;
    const dau = el("div", { class: "dd-dau" },
      el("span", { class: "dd-bieu", html: SVG_PHIM }), el("h2", {}, "Đạo diễn kênh", nutI("khu", "Đạo diễn kênh")),
      el("span", { class: "dd-gian" }), kenh.length > 1 ? el("label", { class: "dd-kenh" }, el("span", {}, "Kênh"), chonKenh) : el("span", { class: "dd-kenh" }, tenKenh()), chonCu,
      el("button", { class: "nut nut-phu", type: "button", onclick: dongKhu }, "Về dựng video"));
    if (!T.dl || T.hs !== S.hs) { thanh.replaceChildren(dau, el("p", { class: "dd-cho" }, "Đang tải…")); veGoc(); return; }
    const tb = tabCua(T.tab), laTab = !S.viecData?.dd_tab || S.viecData.dd_tab === T.tab;
    const tab = el("div", { class: "dd-tab", role: "tablist", "aria-label": "Hướng làm việc" }, T.dl.tab.map((t) => el("button", { type: "button", role: "tab", class: t.ma === T.tab && laDD() && laTab ? "chon" : "",
      "aria-selected": String(t.ma === T.tab), title: t.mo_ta, onclick: () => chonTab(t.ma) }, el("b", {}, t.ten), el("small", {}, t.mo_ta))));
    const goiY = tb ? el("div", { class: "dd-goi-y" }, el("span", { class: "dd-goi-y-nhan" }, "Gợi ý"),
      tb.viec.map((ma) => { const v = viecCua(ma); return v ? el("button", { type: "button", class: "dd-goi" + (T.mo === ma ? " chon" : ""), title: v.mo_ta,
        onclick: () => { if (!v.truong.length) { batDau(ma); return; } T.mo = ma; ve(); q(".dd-form textarea, .dd-form input", thanh)?.focus({ preventScroll: true }); } }, v.ten) : null; }),
      el("span", { class: "dd-gian" }),
      el("button", { type: "button", class: "nut-nho", onclick: () => { if (confirm(`Mở đoạn chat mới cho tab «${tb.ten}»?\n\nĐoạn chat hiện tại không bị xoá, xem lại ở ô «Việc cũ».`)) chonTab(T.tab, true); } }, "Bắt đầu lại"), nutI("lai", "Bắt đầu lại")) : null;
    const vMo = T.mo ? viecCua(T.mo) : null;
    thanh.replaceChildren(...[dau, tab, goiY, vMo ? veForm(vMo, false) : null].filter(Boolean));
    rong.replaceChildren(...[el("b", {}, tb ? tb.ten : ""), el("p", {}, "Anh chị cứ gõ điều cần làm vào ô bên dưới, thả video, ảnh, tài liệu vào đây, hoặc bấm một «Gợi ý» ở trên."),
      !T.dl.bo_nao.co ? el("p", { class: "dd-rong-nao" }, "Kênh chưa nạp Bộ não. Nạp ở góc «Bộ não của kênh» bên phải để Đạo diễn làm sát với kênh hơn.") : null].filter(Boolean));
    veGoc();
  }

  // ───────────────────────── trong đoạn chat của việc Đạo diễn: nút bước tiếp theo, ảnh thẻ
  const dsTin = q("#dsTin");
  let dauTiep = "[TIẾP]", dauAnh = "[ẢNH THẺ]";
  const dangChayDD = () => { try { return typeof viecChay === "function" && viecChay(S.viec); } catch { return false; } };
  window.ddMoNap = () => { if (!dangMo()) moKhu().then(() => moHopViec("nap")); else moHopViec("nap"); };
  window.ddMoKhu = moKhu;
  async function traLoi(c) {
    if (/^\s*nạp nhanh/i.test(c)) { window.ddMoNap(); return; }
    if (S.dangGui || S.guiCho) { bao("Đang gửi tin trước. Gửi xong rồi bấm lại lựa chọn này.", true); return; }
    const o_ = q("#o"); if (!o_ || typeof gui !== "function") return;
    const nhap = o_.value;
    o_.value = c; if (typeof tuCao === "function") tuCao();
    const xong = await gui();
    if (!xong && !S.guiCho) { o_.value = nhap; if (typeof tuCao === "function") tuCao(); if (typeof nutGui === "function") nutGui(); }
    if (xong && nhap.trim() && !o_.value) { o_.value = nhap; if (typeof tuCao === "function") tuCao(); if (typeof nutGui === "function") nutGui(); }
  }
  let khoaVe = "";
  function trangTri() {
    const dd = laDD();
    document.body.classList.toggle("dd-viec", dd);
    // đang xem một việc Đạo diễn (mở từ đâu cũng vậy) → ở trong khu; rời đoạn chat Đạo diễn (hồ sơ, việc dựng) → rời khu
    if (dd && !dangMo() && !T.dangRoi && !T.dangVao) {
      if (Date.now() - T.bamKenh < 2500) {                              // RÀ SOÁT: bấm kênh để DỰNG video mà việc gần nhất của kênh là việc Đạo diễn → mở việc dựng, không kéo vào khu
        T.bamKenh = 0;
        const v = (S.tatCa || []).find((x) => x.ho_so === S.hs && x.loai !== LOAI);
        if (v) chonViec(v.id); else nutVM.click();
        return;
      }
      batCheDo(true); nap();
    }
    // rời đoạn chat Đạo diễn (hồ sơ, việc dựng, màn «Việc mới», xoá đoạn chat) → rời khu; không tắt khi đang vào / đang đổi tab
    if (!dd && dangMo() && !T.dangChon && !T.dangVao && (S.view !== "chat" || !S.viec || (S.viecData && S.viecDataCua === S.viec))) batCheDo(false);
    const chay = dd && dangChayDD();
    if (T.truocChay && !chay && dangMo()) nap(true);                    // Đạo diễn vừa làm xong → tải lại góc Bộ não (AI có thể vừa ghi)
    T.truocChay = chay;
    if (!dd || !dsTin) return;
    if (S.viecData.dd_tab && S.viecData.dd_tab !== T.tab && !T.dangChon) { T.tab = S.viecData.dd_tab; luu.dat("dd_tab", T.tab); }
    const k = S.viec + "|" + T.tab + "|" + (S.viecData.dd_tab || "") + "|" + (T.dl ? T.luc : 0);
    if (k !== khoaVe) { khoaVe = k; ve(); }
    document.body.classList.toggle("dd-chat-rong", !(S.viecData.tin || []).length);
    const o_ = q("#o");
    if (o_ && !(typeof khoaChat === "function" && khoaChat())) o_.placeholder = `Nhắn Đạo diễn về «${tabCua(T.tab)?.ten || "kênh"}», hoặc thả video, ảnh, tài liệu vào đây…`;
    if (T.dl) { dauTiep = T.dl.dau_tiep || dauTiep; dauAnh = T.dl.dau_anh || dauAnh; }
    const tin = [...dsTin.children], cuoi = [...dsTin.querySelectorAll(".tin-claude")].at(-1);
    const sauCung = cuoi && !tin.slice(tin.indexOf(cuoi) + 1).some((x) => x.classList.contains("tin-nguoi"));
    const mo = !!sauCung && !dangChayDD();
    dsTin.querySelectorAll(".tin-claude").forEach((e) => {
      if (!e.dataset.dd) {
        e.dataset.dd = "1";
        // 1.4.2 (4.4): khối câu lệnh Studio trong câu trả lời → nút «Dựng ngay theo câu lệnh này» (việc dựng mới, kèm clip đã đưa)
        e.querySelectorAll("pre").forEach((pre) => {
          const lenh = (pre.textContent || "").trim();
          if (lenh.length < 40 || pre.nextElementSibling?.classList?.contains("dd-sang-dung")) return;
          pre.after(el("button", { class: "nut nut-chinh dd-sang-dung", type: "button", onclick: async (ev) => {
            const b = ev.currentTarget; b.disabled = true; b.textContent = "Đang mở việc dựng…";
            try {
              const r = await api(`/api/viec/${encodeURIComponent(S.viec)}/sang-dung`, { noi_dung: lenh }, { han: 90000 });
              bao(r.so_clip ? `Đã mở việc dựng mới với ${r.so_clip} clip và câu lệnh này` : "Đã mở việc dựng mới — thả video quay thô vào rồi gửi", false, 7);
              S.moc = {}; if (typeof lay === "function") await lay(); await chonViec(r.id);
            } catch (x) { bao(x.message || String(x), true); b.disabled = false; b.textContent = "Dựng ngay theo câu lệnh này"; }
          } }, "Dựng ngay theo câu lệnh này"));
        });
        for (const p of [...e.querySelectorAll("p")]) {
          const chu = (p.textContent || "").trim();
          if (chu.startsWith(dauAnh)) {
            const duong = chu.slice(dauAnh.length).trim().replace(/^[`"'«]+|[`"'»]+$/g, "");
            if (/\.(png|jpe?g|webp)$/i.test(duong) && typeof media === "function") {
              const u = media(duong);
              p.replaceWith(el("button", { class: "dd-anh", type: "button", title: "Bấm để xem lớn", onclick: () => { if (typeof xemLon === "function") xemLon(u); } },
                el("img", { src: u, alt: "Ảnh thẻ", loading: "lazy", onerror: (ev) => { ev.target.closest(".dd-anh")?.replaceWith(el("p", { class: "dd-anh-loi" }, "Ảnh thẻ: " + duong)); } })));
            }
          } else if (chu.startsWith(dauTiep)) {
            const ul = p.nextElementSibling?.matches("ul, ol") ? p.nextElementSibling : null;
            const lc = ul ? [...ul.children].map((li) => (li.textContent || "").trim()).filter(Boolean).slice(0, 6) : [];
            if (!lc.length) { p.remove(); continue; }
            const hopT = el("div", { class: "dd-tiep" }, el("p", { class: "dd-tiep-nhan" }, "Bước tiếp theo", el("small", {}, " · mỗi nút là một lượt AI")),
              el("div", { class: "dd-tiep-nut" }, lc.map((c, i) => el("button", { class: "nut " + (i ? "nut-phu" : "dd-cta"), type: "button", title: "Gửi cho Đạo diễn (tốn một lượt AI)", onclick: () => traLoi(c) }, c))));
            ul.remove(); p.replaceWith(hopT);
          }
        }
      }
      const hopT = e.querySelector(".dd-tiep");
      if (hopT) { const bat = mo && e === cuoi; hopT.classList.toggle("tat", !bat); hopT.querySelectorAll("button").forEach((b) => { b.disabled = !bat; }); }
    });
  }
  let henTT = 0;
  const henTrangTri = () => { if (henTT) return; henTT = requestAnimationFrame(() => { henTT = 0; try { trangTri(); } catch (e) { console.error(e); } }); };
  if (dsTin) new MutationObserver(henTrangTri).observe(dsTin, { childList: true });
  if (typeof veTroChuyen === "function") { const cu = veTroChuyen; veTroChuyen = function () { const r = cu.apply(this, arguments); try { trangTri(); } catch (e) { console.error(e); } return r; }; }   // eslint-disable-line no-global-assign
  if (typeof veDangLam === "function") {
    const cu = veDangLam;
    veDangLam = function () {                                 // eslint-disable-line no-global-assign
      const r = cu.apply(this, arguments);
      try {
        const c = q("#dangLamChu");
        if (laDD() && c && c.textContent === "Claude đang làm video") c.textContent = "Đạo diễn đang làm việc";
        trangTri();
      } catch (e) { console.error(e); }
      return r;
    };
  }
  trangTri();
})();

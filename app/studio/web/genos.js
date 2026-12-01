/* GenOS Studio — lớp giao diện 1.3.x (nạp SAU app.js; trang trình chỉnh sửa cũng nạp để đồng bộ giao diện).
   Chỉ là GIAO DIỆN: đổi giao diện (3 bộ màu), chữ i hướng dẫn, thông số dựng (đi thành CHỮ trong yêu cầu gửi AI, không thêm trường
   mới cho máy chủ), sân khấu «AI đang dựng» đọc tiến độ THẬT của phiếu (tienDoViec) và thao tác công cụ thật — không số giả. */
(() => {
  "use strict";
  const q = (s, r = document) => r.querySelector(s);
  // 1.4.2 (V9-3): dòng nhật ký cho khách — bỏ dấu markdown (** __ ` #) và rút đường dẫn dài C:\…\tệp.mp4 về «tệp.mp4»
  const chuGon = (s) => String(s || "").replace(/\*\*|__|`/g, "").replace(/^#+\s*/, "")
    .replace(/(?:[A-Za-z]:[\\/]|\/(?:Users|home|Volumes)\/)[^"'«»\n]*?([^\\/"'«»\n]+\.[A-Za-z0-9]{2,5})\b/g, "$1");
  const taoEl = (the, lop, html) => { const e = document.createElement(the); if (lop) e.className = lop; if (html != null) e.innerHTML = html; return e; };
  const luu = { lay: (k, m) => { try { return localStorage.getItem(k) ?? m; } catch { return m; } }, dat: (k, v) => { try { localStorage.setItem(k, v); } catch { /* chế độ riêng tư */ } } };
  const GD = [["dem", "Đêm xanh", "Nền xanh đêm, điểm xanh ngọc", "linear-gradient(135deg,#0B1124 55%,#38E1FF)"],
              ["la", "Xanh lá GENoS", "Nền xanh lục đậm theo logo", "linear-gradient(135deg,#062017 55%,#9BEA6A)"],
              ["sang", "Nền sáng", "Nền trắng, chữ đậm", "linear-gradient(135deg,#FFFFFF 55%,#2F6BFF)"]];
  const datGD = (g) => { document.documentElement.dataset.gd = GD.some((x) => x[0] === g) ? g : "dem"; };
  addEventListener("storage", (e) => { if (e.key === "genos_gd") datGD(e.newValue); });   // trình chỉnh sửa (iframe) đổi theo ngay
  if (!q("#khung")) return;                                                               // trang trình chỉnh sửa: chỉ cần đồng bộ giao diện

  // ───────────────────────── đổi giao diện
  const nutGD = q("#gnNutGD");
  let menu = null;
  const dongMenu = () => { menu?.remove(); menu = null; nutGD?.setAttribute("aria-expanded", "false"); };
  nutGD?.addEventListener("click", (e) => {
    e.stopPropagation();
    if (menu) return dongMenu();
    const dang = document.documentElement.dataset.gd || "dem";
    menu = taoEl("div", "gn-gd-menu", "<p>Giao diện</p>" + GD.map(([k, ten, mo, nen]) =>
      `<button type="button" role="menuitemradio" data-g="${k}" aria-checked="${k === dang}"><i style="background:${nen}"></i><span>${ten}<small>${mo}</small></span></button>`).join("") +
      `<p style="margin-top:10px">Khi AI đang dựng</p><button type="button" data-hu="1" aria-checked="${luu.lay("genos_san_khau", "1") === "1"}"><span>Hiện sân khấu dựng<small>Tiến độ lớn giữa màn hình, bấm Thu nhỏ để ẩn</small></span></button>`);
    document.body.append(menu);
    const r = nutGD.getBoundingClientRect();
    menu.style.left = Math.max(8, Math.min(innerWidth - 244, r.left)) + "px"; menu.style.top = r.bottom + 6 + "px";
    nutGD.setAttribute("aria-expanded", "true");
    menu.addEventListener("click", (ev) => {
      const b = ev.target.closest("button"); if (!b) return;
      if (b.dataset.g) { datGD(b.dataset.g); luu.dat("genos_gd", b.dataset.g); q("#khoMoi")?.contentWindow?.postMessage?.({ genos_gd: b.dataset.g }, "*"); }
      else if (b.dataset.hu) luu.dat("genos_san_khau", luu.lay("genos_san_khau", "1") === "1" ? "0" : "1");
      dongMenu();
    });
  });
  document.addEventListener("click", (e) => { if (menu && !menu.contains(e.target)) dongMenu(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { dongMenu(); anMeo(); } });

  // ───────────────────────── chữ i hướng dẫn (một hộp nổi dùng chung, đặt theo vị trí nút — không bị khung cuộn cắt)
  const MEO = {
    che_do: `<b>Cơ bản:</b> thả tệp vào ô, dặn 1–3 câu, Studio tự quyết phần còn lại. Hợp khi cần video nhanh.<br><b>Chuyên nghiệp:</b> tự xếp video chính, tư liệu chèn, video mẫu và đặt từng thông số dựng. Hợp khi anh chị đã biết mình muốn gì ở từng khâu.<br>Đổi qua lại lúc nào cũng được, tệp và ghi chú đã thêm vẫn giữ.`,
    co_ban: `<b>Viết 1–3 câu theo công thức:</b><br>Video nói về gì → cho ai xem → điều muốn nhất → điều không muốn.<span class="vd">Video chia sẻ về chuyến thăm trường ngày 20/11, cho cựu sinh viên xem. Muốn ấm áp, tự nhiên. Không dùng nhạc sôi động, không chỉnh màu da.</span>Nói bằng lời thường là đủ. Bỏ trống thì Studio dựng theo hồ sơ kênh. Thả nhiều clip thì nói rõ clip nào đứng trước.`,
    chinh: `Clip người nói của <b>một</b> video. Nhiều clip sẽ nối theo thứ tự từ trên xuống, bấm ↑ ↓ hoặc kéo để đổi.<br>Ô ghi chú dùng khi cần cắt riêng clip đó.<span class="vd">Chỉ lấy từ 0:05 đến 1:40 · Bỏ câu mở đầu</span>`,
    phu: `Cảnh chèn, ảnh, nhạc, kịch bản. Ô ghi chú là chỗ quan trọng nhất: ghi <b>câu nói hoặc ý</b> mà tư liệu này phải hiện ra.<span class="vd">Khi nhắc đến thầy hiệu trưởng · Dùng 3–5 giây đầu, lúc nói về thăm trường</span>Bỏ trống thì Studio tự tìm chỗ hợp, hoặc không dùng nếu không khớp lời.`,
    mau: `Video anh chị thích cách dựng. Studio đo nhịp cắt, kiểu chữ, màu, chuyển cảnh ngay trong việc này.<br><b>Chỉ tham khảo:</b> chất kênh là chính. <b>Lấy ý:</b> giữ cách làm, đổi chi tiết. <b>Sát mẫu:</b> theo đúng nhịp, vị trí chữ.<br>Ghi chú nên nói rõ muốn lấy gì: <span class="vd">Lấy kiểu chữ nhấn và nhịp cắt, không lấy màu</span>`,
    thong_so: `Phía trên là 6 thông số hay dùng. Bấm <b>Thông số nâng cao</b> để mở thêm nhịp cắt, mở đầu, kết video, chuyển cảnh, kiểu phụ đề, làm đẹp mặt, giọng nói, độ dài, ảnh bìa.<br>Mỗi ô có hai cách: <b>bấm chọn</b> mức có sẵn, hoặc <b>gõ mô tả bằng lời</b> vào dòng bên dưới (dùng cả hai cũng được).<br>Mỗi ô là một khâu dựng. <b>Tự quyết</b> = Studio làm theo hồ sơ kênh và nội dung video. Chỉ đổi ô nào anh chị muốn khác đi cho riêng video này.<br>Các lựa chọn được ghi thành chữ ở khung «Lệnh sẽ gửi» bên dưới để soát trước khi dựng.`,
    yeu_cau: `<b>Mỗi dòng một lệnh, theo công thức:</b><br>Việc cần làm · ở đâu hoặc khi nào · mức độ<span class="vd">Zoom cut · câu "điều vô cùng đặc biệt" · rõ
0:45–0:52 · cắt bỏ
Chữ "LÃNH ĐẠO TỰ LÀM AI" · lúc 1:10 · gradient tím hồng
Kết · giữ cảnh nhìn camera · 2 giây</span><b>Nói rõ cả điều không muốn.</b> Mốc giờ tính theo clip gốc. Lệnh ở đây được ưu tiên hơn Thông số dựng.`,
  };
  MEO.bd_mau = `Kéo thanh là thấy ngay trên khung hình, <b>không cần dựng lại</b>. Tick «Xem trước và sau» để đặt bản đang giao và bản đang chỉnh thành hai màn hình cạnh nhau.<br>Ưng rồi bấm <b>Áp dụng thành bản mới</b>: máy xuất lại video (không tốn lượt AI), bản cũ vẫn được giữ.<br>Mịn da, sáng da không xem trực tiếp được: bấm «Xem thử làm đẹp trên khung này» để máy lấy đúng khung hình thật trước và sau.`;
  MEO.bd_nhanh = `Những chỗ hay phải sửa sau khi nhận video. <b>Bấm chọn</b> một hay nhiều mục, gõ thêm nếu cần, rồi bấm «Gửi AI sửa nhanh». AI chỉ sửa đúng các mục đó, phần còn lại giữ nguyên, và giao thành bản mới (bản cũ vẫn giữ).<br>Sửa màu thì kéo thanh ở bảng bên phải video. Sửa từng chữ, từng lớp, từng mốc cắt thì bấm <b>Sửa chuyên sâu</b> để vào Trình chỉnh sửa.`;
  MEO.bd_tg = `<b>Bấm vào đúng chỗ muốn sửa</b> trên thanh: video nhảy tới đó và mốc giờ tự điền vào ô góp ý. Gõ điều cần sửa rồi bấm Ghim.<span class="vd">0:44 · đoạn này bị lặp, cắt đi</span>Ghim hết các chỗ rồi bấm <b>Gửi góp ý</b>, AI sửa một lượt.<br><b>Cột âm lượng:</b> cột cao là chỗ nói to, cột cam thấp là khoảng lặng. Sóng âm lấy từ tiếng thật của bản mới nhất.`;
  MEO.bd_ban = `Mỗi lần AI giao video là một bản, <b>bản cũ được giữ lại</b> trong thư mục «cac-ban» cạnh video (tối đa 6 bản gần nhất). Bấm một bản để xem.<br><b>So sánh với bản trước:</b> hai màn hình chạy cùng lúc, bản trước bên trái.<br><b>Dùng bản này:</b> đưa bản đó về làm bản giao chính; bản đang dùng vẫn được giữ. Lưu ý: nhờ AI sửa tiếp thì AI vẫn sửa từ bản mới nhất.`;
  const hopMeo = taoEl("div", "gn-meo"); hopMeo.hidden = true; hopMeo.setAttribute("role", "tooltip"); document.body.append(hopMeo);
  const chuI = (k, nhan) => { const b = taoEl("button", "gn-i", "i"); b.type = "button"; b.dataset.meo = k; b.setAttribute("aria-label", "Hướng dẫn: " + nhan); return b; };
  function hienMeo(b) {
    const html = MEO[b.dataset.meo] || THONG_SO.find((t) => t.k === b.dataset.meo)?.meo; if (!html) return;
    hopMeo.innerHTML = html; hopMeo.hidden = false;
    const r = b.getBoundingClientRect(), w = hopMeo.offsetWidth, h = hopMeo.offsetHeight;
    hopMeo.style.left = Math.max(12, Math.min(innerWidth - w - 12, r.left - 14)) + "px";
    hopMeo.style.top = (r.bottom + 8 + h > innerHeight - 8 && r.top - h - 8 > 8 ? r.top - h - 8 : r.bottom + 8) + "px";
  }
  function anMeo() { hopMeo.hidden = true; }
  document.addEventListener("mouseover", (e) => { const b = e.target.closest?.(".gn-i"); if (b) hienMeo(b); });
  document.addEventListener("mouseout", (e) => { if (e.target.closest?.(".gn-i")) anMeo(); });
  document.addEventListener("focusin", (e) => { const b = e.target.closest?.(".gn-i"); if (b) hienMeo(b); });
  document.addEventListener("focusout", (e) => { if (e.target.closest?.(".gn-i")) anMeo(); });
  document.addEventListener("click", (e) => { const b = e.target.closest?.(".gn-i"); if (b) { e.preventDefault(); e.stopPropagation(); hienMeo(b); } }, true);

  // ───────────────────────── thông số dựng: lựa chọn → CÂU CHỮ gửi cho AI (không chọn = không gửi gì, máy làm như cũ)
  const THONG_SO = [
    { k: "cat", ten: "Cắt lời", nhieu: true, chon: [["lang", "Khoảng lặng"], ["vap", "Nói vấp, nói lặp"], ["um", "Ừm, à"]],
      cau: (v) => "Cắt lời: bỏ " + v.map((x) => ({ lang: "khoảng lặng dài", vap: "chỗ nói vấp và câu nói lặp (giữ lần nói tốt hơn)", um: "tiếng đệm ừm, à, ờ" })[x]).join("; ") + ". Câu cắt xong vẫn phải liền mạch.",
      meo: `Bấm thứ cần bỏ. <b>Nói vấp, nói lặp:</b> câu nói lại hai lần chỉ giữ lần tốt hơn. <b>Ừm, à:</b> bỏ tiếng đệm. Không bấm gì thì Studio tự quyết.` },
    { k: "zoom", ten: "Zoom cut", chon: [["", "Tự quyết"], ["tat", "Tắt"], ["nhe", "Nhẹ"], ["ro", "Rõ"]],
      cau: { tat: "Zoom cut: không dùng.", nhe: "Zoom cut: nhẹ (khoảng 1,15 lần) ở các câu nhấn mạnh.", ro: "Zoom cut: rõ (khoảng 1,3 lần, lấy tâm vào mặt) ở các câu nhấn mạnh; so khung trước và sau phải thấy rõ khác." },
      meo: `Phóng nhanh vào mặt ở câu nhấn mạnh. <b>Nhẹ:</b> khoảng 1,15 lần. <b>Rõ:</b> khoảng 1,3 lần, thấy rõ đổi cỡ cảnh. Muốn chỉ định câu nào thì ghi ở Yêu cầu chung.` },
    { k: "mau", ten: "Màu video", co_ban: true, chon: [["", "Tự quyết"], ["goc", "Giữ màu gốc"], ["tuoi", "Tươi nhẹ"]],
      cau: { goc: "Màu video: giữ 100% màu gốc, không chỉnh màu, không LUT.", tuoi: "Chỉnh màu video: tăng nhẹ độ tươi và độ sáng, giữ nguyên màu da tự nhiên (không làm đỏ da)." },
      meo: `<b>Giữ màu gốc:</b> không đụng vào màu. <b>Tươi nhẹ:</b> tăng nhẹ độ tươi, giữ nguyên màu da. Dựng xong vẫn chỉnh tiếp được ở Trình chỉnh sửa › Màu, kéo thanh là thấy ngay.` },
    { k: "phu_de", ten: "Phụ đề", co_ban: true, chon: [["", "Tự quyết"], ["tat", "Không"], ["duoi", "Luôn ở dưới"], ["giua", "Giữa khung"]],
      cau: { tat: "Phụ đề: không dùng phụ đề chạy.", duoi: "Phụ đề: có, luôn nằm ở phần dưới khung (kể cả lúc zoom), không che mặt.", giua: "Phụ đề: có, đặt giữa khung, chữ cộng dồn theo lời." } },
    { k: "nhac", ten: "Nhạc nền", co_ban: true, chon: [["", "Tự quyết"], ["khong", "Không"], ["nho", "Nhỏ"], ["vua", "Vừa"], ["to", "To"]],
      cau: { khong: "Nhạc nền: không dùng.", nho: "Nhạc nền: có, mức nhỏ, nằm rất thấp dưới giọng nói.", vua: "Nhạc nền: có, mức vừa, vẫn nghe rõ giọng nói.", to: "Nhạc nền: có, mức to rõ, nhưng giọng nói vẫn phải nghe được." } },
    { k: "khung", ten: "Khung hình", chon: [["", "Tự quyết"], ["doc", "Dọc 9:16"], ["ngang", "Ngang 16:9"], ["vuong", "Vuông 1:1"]],
      cau: { doc: "Khung hình: dọc 9:16.", ngang: "Khung hình: ngang 16:9.", vuong: "Khung hình: vuông 1:1." } },
    // ── nâng cao (xổ ra khi bấm «Thông số nâng cao»)
    { k: "nhip", nc: true, ten: "Nhịp cắt", chon: [["", "Tự quyết"], ["cham", "Chậm rãi"], ["vua", "Vừa"], ["nhanh", "Nhanh"]],
      cau: { cham: "Nhịp cắt: chậm rãi, giữ khoảng thở giữa các câu, ít đổi cảnh.", vua: "Nhịp cắt: vừa, cắt gọn nhưng không gấp.", nhanh: "Nhịp cắt: nhanh, đổi cỡ cảnh hoặc chèn hình mỗi 2–4 giây, bỏ hết khoảng thở thừa." },
      meo: `Nhịp quyết định cảm giác của cả video. <b>Chậm rãi:</b> hợp tâm sự, kể chuyện. <b>Nhanh:</b> hợp mẹo ngắn, bán hàng, giữ chân người xem TikTok.` },
    { k: "mo_dau", nc: true, ten: "Mở đầu (3 giây đầu)", chon: [["", "Tự quyết"], ["thang", "Vào thẳng"], ["hook", "Chữ hook lớn"], ["hoi", "Câu hỏi"]],
      cau: { thang: "Mở đầu: vào thẳng nội dung, không lời chào, không intro.", hook: "Mở đầu: 3 giây đầu có chữ hook lớn 2 tầng (dòng nhỏ + dòng nhấn) lấy từ ý đắt nhất của video.", hoi: "Mở đầu: 3 giây đầu là một câu hỏi bằng chữ lớn gợi tò mò, lấy đúng từ nội dung video." },
      meo: `3 giây đầu quyết định người xem ở lại hay lướt. <b>Chữ hook lớn:</b> Studio lấy ý đắt nhất trong lời nói làm tiêu đề mở. Muốn tự đặt câu hook thì gõ vào ô mô tả bên dưới.` },
    { k: "ket", nc: true, ten: "Kết video", chon: [["", "Tự quyết"], ["camera", "Nhìn camera"], ["cta", "Kêu gọi hành động"], ["logo", "Kết bằng logo"]],
      cau: { camera: "Kết video: giữ cảnh người nói nhìn vào camera khoảng 2 giây, zoom chậm, không cắt cụt.", cta: "Kết video: có thẻ kêu gọi hành động (theo dõi / bình luận / liên hệ) trong 2–3 giây cuối.", logo: "Kết video: kết bằng logo kênh trong hồ sơ, 1–2 giây." } },
    { k: "chuyen_canh", nc: true, ten: "Chuyển cảnh", chon: [["", "Tự quyết"], ["thang", "Cắt thẳng"], ["muot", "Mượt nhẹ"], ["ro", "Hiệu ứng rõ"]],
      cau: { thang: "Chuyển cảnh: chỉ cắt thẳng, không dùng hiệu ứng chuyển.", muot: "Chuyển cảnh: mượt nhẹ (mờ chồng hoặc trượt ngắn) ở chỗ đổi ý, còn lại cắt thẳng.", ro: "Chuyển cảnh: dùng hiệu ứng thấy rõ (zoom, trượt, quét) ở chỗ đổi phần, không lạm dụng." } },
    { k: "broll", nc: true, ten: "Mật độ tư liệu chèn", chon: [["", "Tự quyết"], ["it", "Ít"], ["vua", "Vừa"], ["day", "Dày"]],
      cau: { it: "Tư liệu chèn: ít, chỉ chèn ở chỗ lời nói nhắc trực tiếp đến hình đó.", vua: "Tư liệu chèn: vừa, khoảng 30–40% thời lượng có hình minh hoạ.", day: "Tư liệu chèn: dày, phần lớn thời lượng có hình minh hoạ; thiếu thì lấy thêm từ kho." },
      meo: `Tư liệu chèn (B-roll) là cảnh, ảnh phủ lên lúc người nói. <b>Dày:</b> nếu tệp anh chị đưa không đủ, Studio lấy thêm trong Kho.` },
    { k: "kieu_pd", nc: true, ten: "Kiểu phụ đề", chon: [["", "Tự quyết"], ["tu", "Từng từ sáng lên"], ["cau", "Cả câu"], ["don", "Cộng dồn"]],
      cau: { tu: "Kiểu phụ đề: hiện theo cụm ngắn, từ đang nói đổi màu nhấn.", cau: "Kiểu phụ đề: hiện cả câu, chữ gọn, không hiệu ứng từng từ.", don: "Kiểu phụ đề: chữ cộng dồn theo lời (từng từ hiện ra và ở lại đến hết cụm)." } },
    { k: "dep", nc: true, ten: "Làm đẹp mặt", chon: [["", "Tự quyết"], ["khong", "Không"], ["min", "Mịn da nhẹ"], ["sang", "Mịn và sáng da"]],
      cau: { khong: "Làm đẹp mặt: không dùng.", min: "Chỉnh màu / làm đẹp mặt: mịn da nhẹ (lam_dep.muot khoảng 0,3), giữ nét mắt, tóc, răng.", sang: "Chỉnh màu / làm đẹp mặt: mịn da nhẹ và sáng da (lam_dep.muot khoảng 0,3, lam_dep.sang_da khoảng 0,3), da trắng hơi hồng tự nhiên, không đỏ." },
      meo: `Mịn da và sáng da chỉ tác động vùng da, giữ nét mắt, tóc, răng. Mức ở đây là mức nhẹ, tự nhiên. Muốn mạnh hơn thì chỉnh ở Trình chỉnh sửa › Màu › Làm đẹp mặt, có nút xem trước và sau.` },
    { k: "chu", nc: true, ten: "Chữ nhấn mạnh", chon: [["", "Tự quyết"], ["kenh", "Màu kênh"], ["gradient", "Gradient"], ["trang", "Trắng viền tối"]],
      cau: { kenh: "Chữ nhấn mạnh: dùng màu nhấn của kênh, font đậm.", gradient: "Chữ nhấn mạnh: font rất đậm, màu gradient (luân phiên xanh dương, tím–hồng, đỏ–cam), có viền tối.", trang: "Chữ nhấn mạnh: chữ trắng, viền tối, không gradient." } },
    { k: "sfx", nc: true, ten: "Tiếng động (SFX)", chon: [["", "Tự quyết"], ["tat", "Tắt"], ["nhe", "Rất nhẹ"], ["ro", "Rõ"]],
      cau: { tat: "Tiếng động (SFX): không dùng.", nhe: "Tiếng động (SFX): rất nhẹ, chỉ đủ cảm nhận, không át giọng.", ro: "Tiếng động (SFX): nghe rõ, đi kèm chữ nhấn và chuyển cảnh." },
      meo: `Tiếng "vút", chuông đi kèm chữ nhấn. <b>Rất nhẹ:</b> chỉ đủ cảm nhận. <b>Rõ:</b> nghe thấy rõ, hợp video nhịp nhanh.` },
    { k: "giong", nc: true, ten: "Xử lý giọng nói", chon: [["", "Tự quyết"], ["nguyen", "Giữ nguyên"], ["loc", "Lọc ồn nhẹ"], ["day", "Lọc ồn, làm dày"]],
      cau: { nguyen: "Giọng nói: giữ nguyên tiếng gốc, không lọc.", loc: "Giọng nói: lọc ồn nhẹ (quạt, xe, ù phòng), giữ chất giọng tự nhiên.", day: "Giọng nói: lọc ồn, cắt ù thấp và làm giọng dày, rõ hơn; không để méo tiếng." } },
    { k: "do_dai", nc: true, ten: "Độ dài thành phẩm", chon: [["", "Tự quyết"], ["30", "Dưới 30 giây"], ["60", "30–60 giây"], ["du", "Giữ đủ ý"]],
      cau: { "30": "Độ dài: rút còn dưới 30 giây, chỉ giữ ý đắt nhất.", "60": "Độ dài: khoảng 30–60 giây, giữ các ý chính.", du: "Độ dài: giữ đủ mọi ý người nói, chỉ bỏ chỗ thừa và chỗ vấp." } },
    { k: "bia", nc: true, ten: "Ảnh bìa", chon: [["", "Tự quyết"], ["khong", "Không cần"], ["1", "1 bìa"], ["3", "3 bìa để chọn"]],
      cau: { khong: "Ảnh bìa: không cần làm.", "1": "Ảnh bìa: làm 1 bìa.", "3": "Ảnh bìa: làm 3 phương án bìa khác nhau để chọn." } },
  ];
  const TS = {};                                             // k → giá trị ("" / mảng rỗng = chưa chọn)
  const TS_CHU = {};                                         // k → lời người dùng tự mô tả cho thông số đó (đi nguyên văn cho AI)
  const coBan = THONG_SO.filter((t) => t.co_ban);
  function dongTS(dsDung) {
    const ra = [];
    for (const t of dsDung) {
      const v = TS[t.k];
      let c = t.nhieu ? (v?.length ? t.cau(v) : "") : (v && t.cau[v]) || "";
      const chu = (TS_CHU[t.k] || "").trim().replace(/\s+/g, " ");
      if (chu) c = (c ? c + " Người dùng ghi thêm: " : t.ten + " (người dùng tự mô tả): ") + "«" + chu + "»";
      if (c) ra.push(c);
    }
    return ra;
  }
  const dangChuyen = () => { try { return dgBat(); } catch { return false; } };
  /** app.js gọi lúc gửi: chữ thêm vào cuối yêu cầu ("" = không thêm). Cơ bản chỉ gửi các ô đang hiện ở Cơ bản. */
  window.gnThongSo = () => {
    const d = dongTS(dangChuyen() ? THONG_SO : coBan);
    return d.length ? "THÔNG SỐ DỰNG (người dùng chọn sẵn trong form — làm đúng, không hỏi lại):\n- " + d.join("\n- ") : "";
  };
  window.gnXoaThongSo = () => { for (const k of Object.keys(TS)) delete TS[k]; for (const k of Object.keys(TS_CHU)) delete TS_CHU[k]; document.querySelectorAll(".gn-chu").forEach((i) => { i.value = ""; }); veTS(); };
  function oTS(t, coChu) {
    const o = taoEl("div", "gn-o"), ten = taoEl("span", "", t.ten);
    if (t.meo) ten.append(chuI(t.k, t.ten));
    const seg = taoEl("div", "gn-seg"); seg.dataset.k = t.k; seg.setAttribute("role", "group"); seg.setAttribute("aria-label", t.ten);
    for (const [v, nhan] of t.chon) { const b = taoEl("button", "", nhan); b.type = "button"; b.dataset.v = v; seg.append(b); }
    o.append(ten, seg);
    if (coChu) {                                             // ô nhập tay: khách thích mô tả bằng lời thì gõ ở đây
      const i = taoEl("input", "gn-chu"); i.type = "text"; i.maxLength = 300; i.dataset.k = t.k; i.placeholder = "Hoặc mô tả bằng lời của anh chị…"; i.setAttribute("aria-label", t.ten + ": mô tả bằng lời");
      i.addEventListener("input", () => { TS_CHU[t.k] = i.value; veTS(); });
      i.addEventListener("keydown", (e) => { if (e.key === "Enter") e.preventDefault(); });   // RÀ SOÁT: ô nằm trong <form>, Enter không được gửi việc dở
      o.append(i);
    }
    return o;
  }
  function veTS() {
    document.querySelectorAll(".gn-seg").forEach((seg) => {
      const t = THONG_SO.find((x) => x.k === seg.dataset.k), v = TS[t.k];
      seg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(t.nhieu ? !!v?.includes(b.dataset.v) : (v || "") === b.dataset.v)));
    });
    const nNC = THONG_SO.filter((t) => t.nc && ((t.nhieu ? TS[t.k]?.length : TS[t.k]) || (TS_CHU[t.k] || "").trim())).length;
    const dem = q("#gnDemNC"); if (dem) { dem.textContent = nNC ? `${nNC} mục đã chọn` : `${THONG_SO.filter((t) => t.nc).length} mục`; }
    const tom = q("#gnTom"); if (tom) { const d = dongTS(THONG_SO); tom.innerHTML = d.length ? "<b>Lệnh sẽ gửi kèm:</b>\n" + d.map((x) => "• " + x.replace(/</g, "&lt;")).join("\n") : ""; }
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest?.(".gn-seg button"); if (!b) return;
    const t = THONG_SO.find((x) => x.k === b.parentNode.dataset.k), v = b.dataset.v;
    if (t.nhieu) { const a = TS[t.k] || []; TS[t.k] = a.includes(v) ? a.filter((x) => x !== v) : [...a, v]; } else TS[t.k] = v;
    veTS();
  });

  // khối «Thông số dựng» trong form Chuyên nghiệp + hàng chọn nhanh ở Cơ bản
  const dgThan = q("#dgThan"), soan = q("#soan");
  if (dgThan && soan) {
    const muc = taoEl("section", "dg-muc gn-ts"); muc.dataset.muc = "thong-so";
    const tieu = taoEl("div", "dg-tieu", "<b>4</b><h3>Thông số dựng</h3><em>Tuỳ chọn</em>"); tieu.append(chuI("thong_so", "Thông số dựng"));
    const luoi = taoEl("div", "gn-luoi"); THONG_SO.filter((t) => !t.nc).forEach((t) => luoi.append(oTS(t, true)));
    const nutNC = taoEl("button", "gn-nut-nc", `<span>Thông số nâng cao</span><small id="gnDemNC"></small><i aria-hidden="true">▾</i>`); nutNC.type = "button"; nutNC.setAttribute("aria-expanded", "false");
    const luoiNC = taoEl("div", "gn-luoi gn-nc"); luoiNC.hidden = true; THONG_SO.filter((t) => t.nc).forEach((t) => luoiNC.append(oTS(t, true)));
    nutNC.addEventListener("click", () => { luoiNC.hidden = !luoiNC.hidden; nutNC.setAttribute("aria-expanded", String(!luoiNC.hidden)); luu.dat("genos_nc_mo", luoiNC.hidden ? "0" : "1"); });
    if (luu.lay("genos_nc_mo", "0") === "1") { luoiNC.hidden = false; nutNC.setAttribute("aria-expanded", "true"); }
    const tom = taoEl("p", "gn-tom"); tom.id = "gnTom";
    muc.append(tieu, luoi, nutNC, luoiNC, tom); dgThan.append(muc);
    const nhanh = taoEl("div", "gn-nhanh"); nhanh.id = "gnNhanh"; nhanh.hidden = true; coBan.forEach((t) => nhanh.append(oTS(t)));
    q(".dg-khoi-yc", soan)?.before(nhanh);
    // chữ i ở tiêu đề các mục có sẵn
    const gan = (sel, k, nhan) => q(sel)?.append(chuI(k, nhan));
    q(".dg-che-do")?.after(chuI("che_do", "Cơ bản và Chuyên nghiệp"));
    gan('.dg-muc[data-muc="chinh"] .dg-tieu em', "chinh", "Video chính"); gan('.dg-muc[data-muc="phu"] .dg-tieu em', "phu", "Tư liệu phụ");
    gan('.dg-muc[data-muc="mau"] .dg-tieu em', "mau", "Video mẫu");
    document.querySelectorAll(".dg-tieu em > .gn-i").forEach((b) => b.parentNode.after(b));   // đặt SAU nhãn «Tuỳ chọn», không nằm trong nhãn
    const yc = q("#dgYc"); if (yc) { q("b", yc).textContent = "5"; yc.append(chuI("yeu_cau", "Yêu cầu chung")); }
    const goiGo = q(".soan-goi", soan); if (goiGo) { const i = chuI("co_ban", "Cách ra lệnh"); i.id = "gnIGo"; goiGo.before(i); }
    veTS();
  }
  let khoaViecTS = null;
  function capNhatSoan() {
    let dung = false, chuyen = false, moi = false;
    try { dung = dgDung(); chuyen = dgBat(); moi = dgMoi(); } catch { /* app.js đổi tên hàm → chỉ mất phần hiện/ẩn này */ }
    const kV = (S.hs || "") + "|" + (S.viec || "");
    if (kV !== khoaViecTS) { if (khoaViecTS !== null) window.gnXoaThongSo(); khoaViecTS = kV; }      // RÀ SOÁT: lựa chọn chưa gửi không theo sang việc khác
    const nhanh = q("#gnNhanh"); if (nhanh) nhanh.hidden = !(dung && !chuyen && moi);
    const i = q("#gnIGo"); if (i) i.hidden = chuyen;
  }
  if (typeof dgCapNhat === "function") {                     // dgCapNhat là hàm khai báo toàn cục của app.js → bọc lại để cập nhật phần GenOS cùng nhịp
    const cu = dgCapNhat;
    dgCapNhat = function () { const r = cu.apply(this, arguments); capNhatSoan(); return r; };   // eslint-disable-line no-global-assign
  }
  setTimeout(capNhatSoan, 0);

  // ───────────────────────── báo cáo dài của AI: thu gọn còn vài dòng, bấm «Xem chi tiết» để mở
  const dsTin = q("#dsTin"), daMo = new Set();
  function gonTin() {
    dsTin.querySelectorAll(".tin-claude:not([data-gn])").forEach((e) => {
      e.dataset.gn = "1";
      const chu = e.textContent || ""; if (chu.length < 520 || e.closest(".the-video")) return;
      const khoa = chu.length + ":" + chu.slice(0, 60);
      const nut = taoEl("button", "gn-xem-them"); nut.type = "button";
      const dat = (mo) => { e.classList.toggle("gn-gon", !mo); nut.textContent = mo ? "Thu gọn" : "Xem chi tiết"; };
      nut.addEventListener("click", () => { const mo = e.classList.contains("gn-gon"); if (mo) daMo.add(khoa); else daMo.delete(khoa); dat(mo); });
      dat(daMo.has(khoa)); e.after(nut);
    });
  }
  if (dsTin) { new MutationObserver(gonTin).observe(dsTin, { childList: true, subtree: true }); gonTin(); }

  // ───────────────────────── sân khấu «AI đang dựng» — chỉ ĐỌC trạng thái thật của app.js
  const troChuyen = q("#troChuyen");
  if (troChuyen && typeof S === "object") {
    const sk = taoEl("div", "gn-sk", `
      <div class="gn-sk-trong">
        <div class="gn-sk-video"><img class="dau" src="/genos-logo.png" alt=""><i class="gn-quet"></i></div>
        <div>
          <div class="gn-sk-dau">
            <div class="gn-vong khong-ro"><svg viewBox="0 0 100 100"><circle class="nen" cx="50" cy="50" r="45"/><circle class="chay" cx="50" cy="50" r="45"/></svg><b></b></div>
            <div><p class="gn-sk-phu"></p><h2></h2></div>
          </div>
          <div class="gn-pha"></div>
          <div class="gn-song">${Array.from({ length: 40 }, (_, i) => `<i style="height:${20 + Math.abs(Math.sin(i * 1.3)) * 80}%;animation-delay:${i * 35}ms"></i>`).join("")}</div>
          <div class="gn-nhat" aria-live="polite"></div>
          <div class="gn-sk-chan">Đã chạy <b class="gn-gio">00:00</b><span>Tiến độ lấy từ phiếu dựng thật của máy.</span></div>
        </div>
      </div>
      <div class="gn-sk-nut"><button type="button" data-lam="thu">Thu nhỏ, xem đoạn chat</button><button type="button" data-lam="dung">Dừng</button></div>`);
    sk.hidden = true; troChuyen.append(sk);
    const moLai = taoEl("button", "gn-mo-sk", "Xem sân khấu dựng"); moLai.type = "button"; moLai.hidden = true; q("#dangLam")?.append(moLai);
    const thuNho = new Set();
    let anhGui = "", anhViec = {};
    try { anhViec = JSON.parse(luu.lay("genos_anh_viec", "{}")) || {}; } catch { anhViec = {}; }
    if (typeof gui === "function") {                         // nhớ video đầu tiên của lần gửi để làm khung hình sân khấu
      const guiCu = gui;
      gui = function () { try { const d = S.dinh.find((x) => (x.kind === "video" || x.kind === "mau") && x.duong_dan); if (d) anhGui = d.duong_dan; } catch { /* không có tệp */ } return guiCu.apply(this, arguments); };   // eslint-disable-line no-global-assign
    }
    let viecHien = null, anhHien = "", dongCu = "", henAn = null;
    sk.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.lam === "thu") { thuNho.add(S.viec); nhip(); } else q("#nutDung2")?.click();
    });
    moLai.addEventListener("click", () => { thuNho.delete(S.viec); nhip(); });
    const TEN_PHA = ["Đang nghe lời nói và xem từng cảnh", "Đang lên kịch bản dựng", "Đang dựng và tự kiểm tra"];
    function nhip() {
      let cua = null, td = null;
      try { cua = dangChay()[S.viec]; td = cua ? tienDoViec() : null; } catch { cua = null; }
      const dang = !!cua && S.view === "chat" && !["hoc", "dao_dien"].includes(S.viecData?.loai);   // sân khấu chỉ cho việc DỰNG
      const choTL = !q("#choTL")?.hidden;                               // Claude đang hỏi → nhường chỗ cho câu hỏi
      const bat = luu.lay("genos_san_khau", "1") === "1";
      const hien = dang && bat && !choTL && !thuNho.has(S.viec);
      moLai.hidden = !(dang && bat && !hien && !choTL);
      if (!dang && viecHien) { thuNho.delete(viecHien); viecHien = null; }
      if (!hien) { if (!sk.hidden && !henAn) { sk.classList.add("xong"); henAn = setTimeout(() => { sk.hidden = true; sk.classList.remove("xong"); henAn = null; }, 380); } return; }
      if (henAn) { clearTimeout(henAn); henAn = null; }
      sk.hidden = false;
      if (viecHien !== S.viec) { viecHien = S.viec; q(".gn-nhat", sk).replaceChildren(); dongCu = ""; }
      // tiến độ + phần đang làm (theo phiếu thật)
      const vong = q(".gn-vong", sk), pt = td ? Math.min(1, td.so / Math.max(1, td.tong)) : 0;
      vong.classList.toggle("khong-ro", !td);
      q(".chay", vong).style.strokeDashoffset = td ? String(283 * (1 - pt)) : "";
      q("b", vong).textContent = td ? Math.round(pt * 100) + "%" : "";
      const phan = S.kd?.buoc2?.phan || [], m = /Phần (\d+)\/(\d+)/.exec(td?.ten || ""), so = m ? +m[1] : 0;
      const ten = phan.length ? phan.map((p) => p.ten) : ["Đọc", "Nghĩ", "Dựng"];
      const pha = q(".gn-pha", sk);
      if (pha.dataset.k !== ten.join("|")) { pha.dataset.k = ten.join("|"); pha.innerHTML = ten.map((t, i) => `<span>${i + 1} · ${String(t).replace(/</g, "&lt;")}</span>`).join(""); }
      [...pha.children].forEach((x, i) => { x.className = so ? (i + 1 < so ? "qua" : i + 1 === so ? "dang" : "") : ""; });
      sk.className = "gn-sk" + (so ? " pha-" + Math.min(3, so) : "");
      q("h2", sk).textContent = so && ten.length === 3 ? TEN_PHA[so - 1] : "Claude đang làm video";
      q(".gn-sk-phu", sk).textContent = (q("#dauTen")?.value || "").trim() || "Việc đang chạy";
      q(".gn-gio", sk).textContent = q("#dangLamGio")?.textContent || "";
      // nhật ký: thao tác công cụ + lời AI mới nhất (nguyên văn, cắt ngắn)
      const tin = S.viecData?.tin || [];
      const moi = [...tin].reverse().find((t) => t.vai === "cong_cu" || t.vai === "claude");
      const dong = moi ? chuGon(String(moi.noi_dung || "").split("\n")[0]).slice(0, 130) : "";
      if (dong && dong !== dongCu) {
        dongCu = dong; const nhat = q(".gn-nhat", sk);
        nhat.querySelectorAll(".moi").forEach((x) => x.classList.remove("moi"));
        const d = taoEl("div", "moi"); d.textContent = dong; nhat.append(d);
        while (nhat.children.length > 8) nhat.firstChild.remove();
      }
      // khung hình: ảnh thu nhỏ của video người dùng gửi (không có thì giữ logo)
      // (tin chỉ lưu TÊN tệp → đường dẫn lấy lúc bấm gửi, nhớ theo việc để tải lại trang vẫn còn)
      if (!anhViec[S.viec] && anhGui) { anhViec[S.viec] = anhGui; anhGui = ""; const ks = Object.keys(anhViec); if (ks.length > 30) delete anhViec[ks[0]]; luu.dat("genos_anh_viec", JSON.stringify(anhViec)); }
      const anh = anhViec[S.viec] ? `/api/thumb?p=${encodeURIComponent(anhViec[S.viec])}` : "";
      if (anh !== anhHien) {
        anhHien = anh; const hop = q(".gn-sk-video", sk); hop.querySelector(".khung-hinh")?.remove();
        if (anh) { const im = taoEl("img", "khung-hinh"); im.alt = ""; im.onerror = () => im.remove(); im.src = anh; hop.prepend(im); }
      }
    }
    setInterval(nhip, 800);
  }

  // ───────────────────────── BÀN DỰNG: việc đã có video giao → video lớn + dòng thời gian (sóng âm thật, ghim góp ý theo mốc giờ)
  //                           + các bản đã giao ở bên trái, trò chuyện thu sang cột phải. Chỉ đọc S.viecData; gửi góp ý qua gui() sẵn có.
  if (troChuyen && typeof S === "object") {
    const fmt = (g) => { g = Math.max(0, Math.round(g)); return Math.floor(g / 60) + ":" + String(g % 60).padStart(2, "0"); };
    const sach = (x) => String(x).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
    const bd = taoEl("div", "gn-bd", `
      <div class="gn-bd-dau"><div class="gn-bd-ten"><p>Bàn dựng</p><h2></h2></div>
        <button class="nut nut-phu" type="button" data-lam="sua" title="Mở Trình chỉnh sửa: sửa từng chữ, từng lớp, cắt theo lời thoại">Mở Trình chỉnh sửa</button>
        <button class="nut nut-phu" type="button" data-lam="thu-muc">Mở thư mục</button>
        <button class="nut nut-phu" type="button" data-lam="chat" title="Về bố cục trò chuyện như cũ">Xem dạng trò chuyện</button></div>
      <div class="gn-bd-tren">
        <div class="gn-bd-san"><div class="gn-o-vd phu" hidden><video muted playsinline preload="metadata"></video><img class="thu" alt="" hidden><b></b></div><div class="gn-o-vd"><video controls playsinline preload="metadata"></video><img class="thu" alt="" hidden><b hidden></b></div></div>
        <aside class="gn-mau">
          <div class="gn-bd-tieu"><h3>Chỉnh màu trực tiếp</h3><span class="gn-cho-i" data-i="bd_mau"></span></div>
          <div class="gn-truot" data-k="bao_hoa"><div><span>Độ tươi</span><output>0</output></div><input type="range" min="-100" max="100" step="5" value="0" aria-label="Độ tươi"></div>
          <div class="gn-truot" data-k="am_lanh"><div><span>Độ ấm của da</span><output>0</output></div><input type="range" min="-100" max="100" step="5" value="0" aria-label="Độ ấm của da"></div>
          <div class="gn-truot" data-k="sang"><div><span>Độ sáng</span><output>0</output></div><input type="range" min="-100" max="100" step="5" value="0" aria-label="Độ sáng"></div>
          <label class="gn-tick"><input type="checkbox" class="gn-truoc-sau"> Xem trước và sau (hai màn hình)</label>
          <button class="gn-nut-nc gn-mau-mo" type="button" data-lam="mau-nc" aria-expanded="false"><span>Chỉnh nâng cao</span><i aria-hidden="true">▾</i></button>
          <div class="gn-mau-nc" hidden>
            <div class="gn-truot" data-k="tuong_phan"><div><span>Tương phản</span><output>0</output></div><input type="range" min="-100" max="100" step="5" value="0" aria-label="Tương phản"></div>
            <div class="gn-truot" data-k="muot"><div><span>Mịn da</span><output>0</output></div><input type="range" min="0" max="100" step="5" value="0" aria-label="Mịn da"></div>
            <div class="gn-truot" data-k="sang_da"><div><span>Trắng sáng da</span><output>0</output></div><input type="range" min="0" max="100" step="5" value="0" aria-label="Trắng sáng da"></div>
            <div class="gn-truot" data-k="moi"><div><span>Môi hồng</span><output>0</output></div><input type="range" min="0" max="100" step="5" value="0" aria-label="Môi hồng"></div>
            <div class="gn-truot" data-k="thon"><div><span>Thon mặt</span><output>0</output></div><input type="range" min="0" max="100" step="5" value="0" aria-label="Thon mặt"></div>
            <button class="nut nut-phu gn-thu-dep" type="button" data-lam="thu-dep">Xem thử làm đẹp trên khung này</button>
          </div>
          <div class="gn-mau-nut"><button class="nut nut-phu" type="button" data-lam="mau-goc">Về màu gốc</button><button class="nut nut-chinh" type="button" data-lam="ap-mau">Áp dụng thành bản mới</button></div>
          <p class="gn-mau-tt"></p>
        </aside>
      </div>
      <section class="gn-bd-khoi gn-nhanh-khoi">
        <div class="gn-bd-tieu"><h3>Sửa nhanh</h3><span class="gn-cho-i" data-i="bd_nhanh"></span><small class="gn-sn-dem"></small></div>
        <div class="gn-sn-may">
          <p class="gn-sn-may-tieu">Máy làm ngay · không tốn lượt AI</p>
          <div class="gn-truot" data-m="nhac"><div><span>Nhạc nền</span><output></output></div><input type="range" min="-40" max="-4" step="1" aria-label="Âm lượng nhạc nền"></div>
          <label class="gn-tick" data-m="bo_nhac"><input type="checkbox"> Bỏ nhạc nền</label>
          <div class="gn-truot" data-m="sfx"><div><span>Tiếng động</span><output></output></div><input type="range" min="-40" max="6" step="1" aria-label="Âm lượng tiếng động"></div>
          <div class="gn-truot" data-m="co"><div><span>Cỡ chữ phụ đề</span><output></output></div><input type="range" min="20" max="140" step="2" aria-label="Cỡ chữ phụ đề"></div>
          <label class="gn-tick" data-m="bo_pd"><input type="checkbox"> Bỏ phụ đề</label>
          <div class="gn-sn-may-nut"><button class="nut nut-chinh" type="button" data-lam="ap-may" disabled>Áp dụng thành bản mới</button><span class="gn-sn-may-tt"></span></div>
        </div>
        <p class="gn-sn-may-tieu">Nhờ AI sửa (cần phán đoán)</p>
        <div class="gn-sn-ds"></div>
        <div class="gn-sn-gui"><input type="text" maxlength="400" placeholder="Hoặc gõ điều cần sửa, ví dụ: đổi chữ mở đầu thành «…»" aria-label="Điều cần sửa nhanh"><button class="nut gn-nut-nhan" type="button" data-lam="gui-nhanh" disabled>Gửi AI sửa nhanh</button><button class="nut nut-phu" type="button" data-lam="sua">Sửa chuyên sâu →</button></div>
      </section>
      <section class="gn-bd-khoi">
        <div class="gn-bd-tieu"><h3>Dòng thời gian</h3><span class="gn-cho-i" data-i="bd_tg"></span><small class="gn-bd-so"></small></div>
        <div class="gn-tg"><div class="lop-doan"></div><canvas></canvas><div class="ghim-lop"></div><i class="kim"></i><i class="re"><b></b></i></div>
        <div class="gn-tg-moc"><span>0:00</span><span></span><span></span></div>
        <div class="gn-chu-giai"><span><i class="doan"></i>Đoạn hình</span><span><i class="chen"></i>Tư liệu, chữ chèn</span><span><i class="noi"></i>Âm lượng giọng nói</span><span><i class="lang"></i>Khoảng lặng</span><span><i class="g"></i>Góp ý đã ghim</span></div>
        <div class="gn-ghim-nhap"><span class="gio">--:--</span><input type="text" maxlength="300" placeholder="Bấm vào dòng thời gian ở trên, rồi gõ điều cần sửa ở đây" aria-label="Góp ý tại mốc giờ đã chọn"><button class="nut nut-phu" type="button" data-lam="ghim">Ghim góp ý</button></div>
        <div class="gn-ghim-ds"></div>
        <button class="nut gn-gui-ghim" type="button" data-lam="gui-ghim" hidden></button>
      </section>
      <section class="gn-bd-khoi">
        <div class="gn-bd-tieu"><h3>Các bản đã dựng</h3><span class="gn-cho-i" data-i="bd_ban"></span><span class="gn-gian"></span><button class="nut nut-phu gn-nut-ss" type="button" data-lam="so-sanh" hidden>So sánh với bản trước</button><button class="nut nut-phu" type="button" data-lam="thu-muc">Mở thư mục</button></div>
        <div class="gn-ban-ds"></div>
      </section>`);
    bd.hidden = true; troChuyen.prepend(bd);
    bd.querySelectorAll(".gn-cho-i").forEach((x) => x.replaceWith(chuI(x.dataset.i, ({ bd_tg: "Dòng thời gian", bd_mau: "Chỉnh màu trực tiếp", bd_nhanh: "Sửa nhanh" })[x.dataset.i] || "Các bản đã giao")));
    const vd = q(".gn-o-vd:not(.phu) video", bd), oPhu = q(".gn-o-vd.phu", bd), vd2 = q("video", oPhu), nhanChinh = q(".gn-o-vd:not(.phu) b", bd), nutSS = q(".gn-nut-ss", bd), tg = q(".gn-tg", bd), cv = q("canvas", tg), kim = q(".kim", tg), re = q(".re", tg), lopGhim = q(".ghim-lop", tg);
    const oGhim = q(".gn-ghim-nhap input", bd), gioGhim = q(".gn-ghim-nhap .gio", bd), dsGhim = q(".gn-ghim-ds", bd), nutGuiGhim = q(".gn-gui-ghim", bd), banDs = q(".gn-ban-ds", bd);
    const nutBD = taoEl("button", "nut-nho gn-nut-bd", "Bàn dựng"); nutBD.type = "button"; nutBD.hidden = true; nutBD.title = "Video lớn, dòng thời gian và các bản đã giao";
    q("#nutXoaViec")?.before(nutBD);
    let khoa = "", ds = [], chon = -1, song = null, tGhim = null, GHIM = {}, soSanh = false, truocSau = false, duongDA = "", duAn = null, mauGoc = {}, henDung = null, daAnPhai = false, choXuatLai = "";
    const khungApp = q("#khung"), oMau = q(".gn-mau", bd), lopDoan = q(".lop-doan", tg), oTS = q(".gn-truoc-sau", bd), ttMau = q(".gn-mau-tt", bd);
    try { GHIM = JSON.parse(luu.lay("genos_ghim", "{}")) || {}; } catch { GHIM = {}; }
    const ghimViec = () => (GHIM[S.viec] = GHIM[S.viec] || []);
    const luuGhim = () => { for (const k of Object.keys(GHIM)) if (!GHIM[k].length) delete GHIM[k]; luu.dat("genos_ghim", JSON.stringify(GHIM)); };
    const dai = () => (isFinite(vd.duration) && vd.duration > 0 ? vd.duration : 0);
    const biDe = (i) => ds.slice(i + 1).some((x) => x.tep === ds[i].tep);
    const laDuAn = () => chon === ds.length - 1 && !ds[chon]?.lay_lai;          // bản đang xem có đúng là trạng thái hiện tại của DỰ ÁN không       // AI giao đè đúng tên tệp → bản cũ không còn trên đĩa

    function veSong() {
      const w = tg.clientWidth, h = cv.clientHeight || tg.clientHeight, dpr = devicePixelRatio || 1; if (!w || !h) return;
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
      const c = cv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, w, h);
      const cs = getComputedStyle(document.documentElement), lay = (k, m) => cs.getPropertyValue(k).trim() || m;
      const cot = Math.max(30, Math.floor(w / 4));
      if (!song || !dai() || !laDuAn()) { c.fillStyle = lay("--vach-2", "#2B3C74"); for (let i = 0; i < cot; i++) c.fillRect(i * 4 + 1, h / 2 - 1, 2.5, 2); return; }
      const dinh = song.dinh, n = dinh.length; let mx = 1; for (let i = 0; i < n; i++) if (dinh[i] > mx) mx = dinh[i];
      const mauNoi = lay("--nhan", "#38E1FF"), mauLang = lay("--gn-cta", "#FFB21E");
      for (let i = 0; i < cot; i++) {
        let v = 0; for (let j = Math.floor(i / cot * n), k = Math.max(j + 1, Math.floor((i + 1) / cot * n)); j < k && j < n; j++) if (dinh[j] > v) v = dinh[j];
        v /= mx; const lang = v < 0.06, cao = lang ? 3 : Math.max(4, v * (h - 12));
        c.fillStyle = lang ? mauLang : mauNoi; c.globalAlpha = lang ? 1 : .8; c.fillRect(i * 4 + 1, (h - cao) / 2, 2.5, cao);
      }
      c.globalAlpha = 1;
    }
    function veGhim() {
      const g = S.viec ? ghimViec() : [], D = dai();
      const tt = (x) => !x.gui ? "" : ds.length > (x.ban || 0) ? "xong" : "cho";      // đã gửi + đã có bản mới sau đó = đã sửa
      lopGhim.innerHTML = D ? g.map((x) => `<i class="${tt(x)}" style="left:${Math.min(100, x.t / D * 100)}%" title="${fmt(x.t)} · ${sach(x.chu)}"></i>`).join("") : "";
      dsGhim.innerHTML = g.map((x, i) => `<div><b>${fmt(x.t)}</b><span>${sach(x.chu)}</span>${tt(x) ? `<em class="${tt(x)}">${tt(x) === "xong" ? "Đã sửa" : "Chờ dựng lại"}</em>` : ""}<button type="button" data-x="${i}" aria-label="Bỏ góp ý này">×</button></div>`).join("");
      const moi = g.filter((x) => !x.gui).length;
      nutGuiGhim.hidden = !moi; nutGuiGhim.textContent = `Gửi ${moi} góp ý cho AI sửa`;
    }
    async function napSong() {                               // sóng âm thật của dự án (đỉnh mỗi 50 ms) — chỉ cho bản mới nhất
      song = null; duAn = null; duongDA = ""; veSong(); veDoan(); veMau(); try { veMay(); } catch { /* khối máy chưa dựng xong */ }
      const viec = S.viec, t = ds[ds.length - 1]; if (!viec || !t) return;
      try {
        const r = await (await fetch(`/api/v4/ds?viec=${encodeURIComponent(viec)}`)).json(), da = r.du_an || []; if (!da.length) return;
        const ten = (x) => x.split(/[\\/]/).pop().replace(/^\d{8}-\d{4}-/, "");
        const khop = da.filter((x) => (t.tep || "").includes(ten(x)) || (t.thu_muc || "").includes(ten(x)));
        const dd = (khop.length ? khop : da).at(-1);
        const [j, dj] = await Promise.all([fetch(`/api/v4/song-am?duong=${encodeURIComponent(dd)}`).then((x) => x.json()), fetch(`/api/v4/du-an?duong=${encodeURIComponent(dd)}`).then((x) => x.json()).catch(() => null)]);
        if (S.viec !== viec) return;
        duongDA = dd; duAn = dj?.du_an || null;
        const mv = duAn && typeof duAn.mau_video === "object" && duAn.mau_video ? duAn.mau_video : {};
        mauGoc = { sang: +mv.sang || 0, tuong_phan: +mv.tuong_phan || 0, bao_hoa: +mv.bao_hoa || 0, am_lanh: +mv.am_lanh || 0, muot: +(mv.lam_dep || {}).muot || 0, sang_da: +(mv.lam_dep || {}).sang_da || 0, moi: +(mv.lam_dep || {}).moi || 0, thon: +(mv.lam_dep || {}).thon || 0 };
        datTruot(mauGoc); veDoan(); veMau(); try { veMay(); } catch { /* khối máy chưa dựng xong */ }     // 1.4.2 (nghiệm thu): dự án vừa tìm ra → mở khoá Sửa nhanh bằng máy
        if (Array.isArray(j.dinh) && j.dinh.length) { song = j; veSong(); }
      } catch { /* không có sóng âm → giữ vạch nền */ }
    }
    function veBan() {
      banDs.innerHTML = ds.map((t, i) => {
        const gio = t.luc ? new Date(t.luc * 1000).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" }) : "";
        if (biDe(i) && i !== ds.length - 1) return `<div class="bi-de" aria-disabled="true"><b>Bản ${i + 1}</b><span>${sach(gio)}</span><small>Tệp đã bị bản sau ghi đè — không còn để xem</small></div>`;
        return `<div role="button" tabindex="0" data-b="${i}" class="${i === chon ? "chon" : ""}"><b>Bản ${i + 1}${i === ds.length - 1 ? ' <em>Bản giao</em>' : ""}</b><span>${sach(gio)}</span><span>${sach(tenGon(t.tep_goc || t.tep))}</span>${biDe(i) ? "<small>Tệp đã bị bản sau ghi đè</small>" : ""}${t.da_don ? "<small>Bản này đã bị dọn (Studio giữ 6 bản gần nhất)</small>" : ""}${t.tep_goc && !t.da_don && i !== ds.length - 1 ? `<button type="button" class="gn-dung" data-dung="${i}">Dùng bản này</button>` : ""}</div>`;
      }).join("");
      veSoSanh();
    }
    function veSoSanh() {                                   // hai màn hình: bản trước (trái, tắt tiếng) | bản đang xem (phải), chạy đồng bộ
      const co = chon > 0 && !biDe(chon - 1);
      nutSS.hidden = !co; if (!co) soSanh = false;
      if (!laDuAn()) truocSau = false;         // trước/sau màu chỉ có nghĩa với bản đang giao
      oTS.checked = truocSau;
      nutSS.textContent = soSanh ? "Thôi so sánh" : "So sánh với bản trước";
      const hai = soSanh || truocSau;
      oPhu.hidden = !hai; nhanChinh.hidden = !hai;
      if (!hai) { vd2.pause(); bd.querySelectorAll("img.thu").forEach((i) => { i.hidden = true; }); return; }
      const t = truocSau ? ds[chon] : ds[chon - 1], src = truocSau ? vd.dataset.src : media(t.tep) + "&gn=" + encodeURIComponent(String(t.luc || chon - 1));
      if (vd2.dataset.src !== src) { vd2.dataset.src = src; vd2.src = src; }
      q("b", oPhu).textContent = truocSau ? "Đang giao" : "Bản " + chon; nhanChinh.textContent = truocSau ? "Đang chỉnh" : "Bản " + (chon + 1);
    }
    const dongBo = () => { if ((soSanh || truocSau) && Math.abs(vd2.currentTime - vd.currentTime) > .25) vd2.currentTime = vd.currentTime; };
    vd.addEventListener("play", () => { bd.querySelectorAll("img.thu").forEach((i) => { i.hidden = true; }); if (soSanh || truocSau) { dongBo(); vd2.play().catch(() => { }); } });
    vd.addEventListener("pause", () => { vd2.pause(); dongBo(); });
    vd.addEventListener("seeked", dongBo);
    async function dungBan(i) {
      const t = ds[i]; if (!t?.tep_goc) return;
      try { await api("/api/ban/dung", { viec: S.viec, tep: t.tep }); bao(`Đã lấy lại Bản ${i + 1} làm bản giao. Bản vừa thay vẫn được giữ trong danh sách.`); }
      catch (x) { bao(x.message || String(x), true); }
    }
    function chonBan(i) {
      chon = i; const t = ds[i]; if (!t) return;
      const src = media(t.tep) + "&gn=" + encodeURIComponent(String(t.luc || i));
      if (vd.dataset.src !== src) { vd.dataset.src = src; vd.src = src; }
      q("h2", bd).textContent = tenGon(t.tep); q("h2", bd).title = t.tep;
      tGhim = null; gioGhim.textContent = "--:--"; veBan(); veSong(); veGhim(); veMau();
    }
    vd.addEventListener("loadedmetadata", () => {
      const D = dai(), moc = q(".gn-tg-moc", bd).children; moc[1].textContent = fmt(D / 2); moc[2].textContent = fmt(D);
      q(".gn-bd-so", bd).textContent = "Dài " + fmt(D) + (ds.length > 1 ? ` · đang xem bản ${chon + 1}/${ds.length}` : "");
      veSong(); veGhim(); veDoan();
    });
    vd.addEventListener("timeupdate", () => { const D = dai(); kim.style.left = D ? vd.currentTime / D * 100 + "%" : "0"; });
    const viTri = (e) => { const r = tg.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)); };
    tg.addEventListener("mousemove", (e) => { const D = dai(), f = viTri(e); re.style.left = f * 100 + "%"; re.firstChild.textContent = D ? fmt(f * D) : ""; });
    tg.addEventListener("click", (e) => { const D = dai(); if (!D) return; tGhim = viTri(e) * D; vd.currentTime = tGhim; gioGhim.textContent = fmt(tGhim); oGhim.focus(); });
    function themGhim() {
      const chu = oGhim.value.trim();
      if (!dai()) return;
      if (!chu) { bao("Gõ điều cần sửa vào ô bên cạnh rồi bấm Ghim.", true); oGhim.focus(); return; }
      const g = ghimViec(); g.push({ t: tGhim == null ? vd.currentTime : tGhim, chu }); g.sort((a, b) => a.t - b.t);
      oGhim.value = ""; luuGhim(); veGhim();
    }
    oGhim.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); themGhim(); } });
    dsGhim.addEventListener("click", (e) => { const b = e.target.closest("[data-x]"); if (!b) return; ghimViec().splice(+b.dataset.x, 1); luuGhim(); veGhim(); });
    banDs.addEventListener("click", (e) => { const d = e.target.closest("[data-dung]"); if (d) { e.stopPropagation(); dungBan(+d.dataset.dung); return; } const b = e.target.closest("[data-b]"); if (b) chonBan(+b.dataset.b); });
    banDs.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches("[data-b]")) { e.preventDefault(); chonBan(+e.target.dataset.b); } });
    async function guiGhim() {
      const tatCa = ghimViec(), g = tatCa.filter((x) => !x.gui), t = ds[chon]; if (!g.length || !t) return;
      const loi = `Sửa video theo các góp ý ghim trên dòng thời gian (mốc giờ tính theo bản đã giao «${tenFile(t.tep)}»):\n` + g.map((x) => `- ${fmt(x.t)}: ${x.chu}`).join("\n") + "\nGiữ nguyên mọi phần không được nhắc tới.";
      const cu = o.value.trim(), viec = S.viec; o.value = (cu ? cu + "\n\n" : "") + loi;
      const kq = await gui();
      if (kq === false) o.value = cu;                                                       // chưa gửi được → trả ô soạn về như cũ, bấm lại không nhân đôi
      if (kq !== false && !o.value.trim()) {                                                // gui() xoá ô soạn khi máy đã nhận tin
        g.forEach((x) => { x.gui = true; x.ban = ds.length; });
        const da = tatCa.filter((x) => x.gui); while (da.length > 12) tatCa.splice(tatCa.indexOf(da.shift()), 1);   // giữ 12 góp ý đã gửi gần nhất
        if (S.viec === viec) { luuGhim(); veGhim(); } else luuGhim();
      }
    }
    bd.addEventListener("click", (e) => {
      const b = e.target.closest("[data-lam]"); if (!b) return; const t = ds[chon];
      if (b.dataset.lam === "sua" && t) moBienTap(ds[ds.length - 1] || t);
      else if (b.dataset.lam === "thu-muc" && t) api("/api/mo-thu-muc", { p: t.thu_muc || t.tep }).catch((x) => bao(x.message, true));
      else if (b.dataset.lam === "chat") { datBD(false); nhipBD(); }
      else if (b.dataset.lam === "so-sanh") { soSanh = !soSanh; veSoSanh(); if (soSanh) dongBo(); }
      else if (b.dataset.lam === "gui-nhanh") guiNhanh();
      else if (b.dataset.lam === "mau-nc") { const o_ = q(".gn-mau-nc", bd); o_.hidden = !o_.hidden; b.setAttribute("aria-expanded", String(!o_.hidden)); }
      else if (b.dataset.lam === "mau-goc") { datTruot({}); veMau(); }
      else if (b.dataset.lam === "thu-dep") thuDep();
      else if (b.dataset.lam === "ap-mau") apMau();
      else if (b.dataset.lam === "ap-may") apMay();
      else if (b.dataset.lam === "ghim") themGhim();
      else if (b.dataset.lam === "gui-ghim") guiGhim();
    });
    nutBD.addEventListener("click", () => { datBD(!bdBat()); nhipBD(); });
    // 1.4.2 (5.1): bật/tắt Bàn dựng THEO TỪNG VIỆC (trước: một cờ chung — bấm «Xem dạng trò chuyện» ở một việc là mất Bàn dựng ở mọi việc)
    function bdBat() { let m = {}; try { m = JSON.parse(luu.lay("genos_bd_viec", "{}")) || {}; } catch { m = {}; } return S.viec in m ? m[S.viec] !== 0 : luu.lay("genos_ban_dung_v2", "1") === "1"; }
    function datBD(bat) { let m = {}; try { m = JSON.parse(luu.lay("genos_bd_viec", "{}")) || {}; } catch { m = {}; } m[S.viec] = bat ? 1 : 0; const ks = Object.keys(m); if (ks.length > 200) delete m[ks[0]]; luu.dat("genos_bd_viec", JSON.stringify(m)); }
    // 1.4.2 (5.1): MỞ TO ĐOẠN CHAT — nút ở đầu cột chat + vạch kéo giữa hai cột; độ rộng nhớ trong máy
    const oChatW = () => { const w = +luu.lay("genos_chat_w", "0"); return w > 0 ? w : 0; };
    function datChatW(px) {
      const r = troChuyen.getBoundingClientRect(), max = Math.max(360, r.width * .72), w = Math.round(Math.min(max, Math.max(320, px)));
      troChuyen.style.setProperty("--gn-chat-w", w + "px"); luu.dat("genos_chat_w", String(w));
      nutRong.setAttribute("aria-pressed", String(w > r.width * .5)); nutRong.textContent = w > r.width * .5 ? "Thu chat ⤡" : "Mở rộng chat ⤢";
    }
    const nutRong = taoEl("button", "nut-nho gn-nut-rong", "Mở rộng chat ⤢"); nutRong.type = "button"; nutRong.hidden = true;
    nutRong.title = "Mở rộng / thu gọn cột trò chuyện (hoặc kéo vạch chia giữa video và trò chuyện)";
    nutRong.addEventListener("click", () => { const r = troChuyen.getBoundingClientRect(); datChatW(oChatW() > r.width * .5 ? 420 : r.width * .62); });
    nutBD.after(nutRong);
    const chia = taoEl("div", "gn-chia"); chia.title = "Kéo để đổi độ rộng cột trò chuyện"; chia.setAttribute("role", "separator"); chia.setAttribute("aria-orientation", "vertical");
    troChuyen.append(chia);
    chia.addEventListener("pointerdown", (e) => {
      e.preventDefault(); chia.setPointerCapture(e.pointerId); chia.classList.add("dang-keo");
      const keo = (ev) => { const r = troChuyen.getBoundingClientRect(); datChatW(r.right - ev.clientX); };
      const tha = () => { chia.classList.remove("dang-keo"); chia.removeEventListener("pointermove", keo); chia.removeEventListener("pointerup", tha); chia.removeEventListener("pointercancel", tha); };
      chia.addEventListener("pointermove", keo); chia.addEventListener("pointerup", tha); chia.addEventListener("pointercancel", tha);
    });
    chia.addEventListener("keydown", (e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); datChatW((oChatW() || 420) + (e.key === "ArrowLeft" ? 40 : -40)); } });
    chia.tabIndex = 0;
    if (oChatW()) troChuyen.style.setProperty("--gn-chat-w", oChatW() + "px");
    if (typeof ResizeObserver === "function") new ResizeObserver(() => veSong()).observe(tg);
    new MutationObserver(() => veSong()).observe(document.documentElement, { attributes: true, attributeFilter: ["data-gd"] });
    // ── chỉnh màu trực tiếp: xem ngay bằng bộ lọc (cùng công thức xem gần đúng của trình chỉnh sửa), áp dụng = sửa dự án + máy xuất lại
    const truot = (k) => q(`.gn-truot[data-k="${k}"] input`, bd);
    const docTruot = () => Object.fromEntries(["sang", "tuong_phan", "bao_hoa", "am_lanh", "muot", "sang_da", "moi", "thon"].map((k) => [k, +truot(k).value / 100]));
    function datTruot(v) { for (const k of ["sang", "tuong_phan", "bao_hoa", "am_lanh", "muot", "sang_da", "moi", "thon"]) truot(k).value = Math.round((+v[k] || 0) * 100); }
    const khacGoc = () => { const v = docTruot(); return Object.keys(v).some((k) => Math.abs(v[k] - (mauGoc[k] || 0)) > .001); };
    function veMau() {
      const moi = laDuAn() && !!duongDA, v = docTruot();
      oMau.classList.toggle("khoa", !moi);
      bd.querySelectorAll(".gn-truot").forEach((e) => { const n = Math.round(+q("input", e).value); q("output", e).textContent = (n > 0 && +q("input", e).min < 0 ? "+" : "") + n; q("input", e).disabled = !moi; });
      const d = (k) => v[k] - (mauGoc[k] || 0), al = d("am_lanh");
      vd.style.filter = moi && khacGoc() ? `brightness(${1 + d("sang") * .5}) contrast(${1 + d("tuong_phan") * .6}) saturate(${Math.max(0, 1 + d("bao_hoa"))})` + (al > 0 ? ` sepia(${al * .35})` : al < 0 ? ` hue-rotate(${al * 18}deg) saturate(${1 + al * .15})` : "") : "";
      q('[data-lam="ap-mau"]', bd).disabled = !moi || (!khacGoc() && choXuatLai !== duongDA) || !!henDung;   // xuất lỗi → vẫn bấm lại được
      if (typeof veMay === "function") try { veMay(); } catch { }
      if (!henDung) ttMau.textContent = !ds.length ? "" : ds[chon]?.lay_lai ? "Đây là bản lấy lại. Dự án dựng vẫn ở bản AI làm gần nhất, nên chỉnh màu ở đây sẽ ra bản đó: muốn chỉnh thì bấm «Dùng bản này» ở bản AI làm gần nhất trước, hoặc nhờ AI." : chon !== ds.length - 1 ? "Chỉnh màu chỉ áp cho bản mới nhất. Bấm bản mới nhất ở dưới để chỉnh." : !duongDA ? "Chưa tìm thấy dự án của video này nên chưa chỉnh màu được ở đây." : "";
    }
    bd.querySelectorAll(".gn-truot input").forEach((i) => i.addEventListener("input", () => { bd.querySelectorAll("img.thu").forEach((x) => { x.hidden = true; }); veMau(); }));
    oTS.addEventListener("change", () => { truocSau = oTS.checked; if (truocSau) soSanh = false; veSoSanh(); if (truocSau) dongBo(); });
    function veDoan() {                                     // rãnh đoạn hình + lớp chữ / hình chèn của dự án (bản mới nhất)
      const D = dai(), ranh = laDuAn() && duAn ? duAn.ranh || [] : [];
      if (!D || !ranh.length) { lopDoan.innerHTML = ""; return; }
      const o = (x, lop) => `<i class="${lop}" style="left:${Math.max(0, x.t / D * 100)}%;width:${Math.max(.4, Math.min(100, x.dai / D * 100))}%"></i>`;
      const vdo = ranh.filter((r) => r.loai === "video").flatMap((r) => r.doan || []), chen = ranh.filter((r) => !["video", "am"].includes(r.loai)).flatMap((r) => r.doan || []);
      lopDoan.innerHTML = vdo.map((x) => o(x, "doan")).join("") + chen.map((x) => o(x, "chen")).join("");
      const soChu = ranh.filter((r) => r.loai === "chu").flatMap((r) => r.doan || []).length, zoom = Array.isArray(duAn.camera) ? duAn.camera.length : 0;
      q(".gn-bd-so", bd).textContent = `Dài ${fmt(D)} · ${zoom} lần zoom · ${chen.length - soChu} tư liệu chèn · ${soChu} lớp chữ` + (ds.length > 1 ? ` · bản ${chon + 1}/${ds.length}` : "");
    }
    async function thuDep() {                               // khung hình THẬT trước | sau làm đẹp tại chỗ đang xem (máy dựng từ video gốc)
      if (!duongDA || !laDuAn()) return;
      const v = docTruot(); if (!(v.muot > 0 || v.sang_da > 0 || v.moi > 0 || v.thon > 0)) { bao("Làm đẹp đang tắt — kéo một thanh (mịn da, sáng da, môi hồng, thon mặt) trước đã.", true); return; }
      vd.pause(); truocSau = true; soSanh = false; veSoSanh();
      const u = (ban) => `/api/v4/lam-dep-thu?duong=${encodeURIComponent(duongDA)}&t=${vd.currentTime.toFixed(2)}&muot=${v.muot}&sang_da=${v.sang_da}&moi=${v.moi}&thon=${v.thon}&ban=${ban}`;
      const [a, b_] = [q("img.thu", oPhu), q(".gn-o-vd:not(.phu) img.thu", bd)];
      ttMau.textContent = "Đang lấy khung hình từ video gốc…";
      const nap = (im, src) => new Promise((ok) => { im.onload = () => { im.hidden = false; ok(true); }; im.onerror = () => ok(false); im.src = src; });
      const kq = await Promise.all([nap(a, u("truoc")), nap(b_, u("sau"))]);
      ttMau.textContent = kq.every(Boolean) ? "Đang xem khung hình thật: trái là gốc, phải là đã làm đẹp. Bấm phát để về video." : "Chưa lấy được khung hình thử.";
    }
    async function apMau() {
      if (!duongDA || henDung) return;
      const v = docTruot(), viec = S.viec, dd = duongDA;
      // 1.4.0: lần trước màu ĐÃ ghi vào dự án nhưng xuất lỗi → thanh màu không còn «khác gốc»; bấm lại = chỉ gửi lại lệnh xuất
      const chiXuat = choXuatLai === dd && !khacGoc();
      const mv = Object.assign({}, duAn && typeof duAn.mau_video === "object" && duAn.mau_video ? duAn.mau_video : {});
      for (const k of ["sang", "tuong_phan", "bao_hoa", "am_lanh"]) { if (Math.abs(v[k]) > .001) mv[k] = v[k]; else delete mv[k]; }
      // 1.4.2: làm đẹp MẶC ĐỊNH TẮT — khách kéo thanh = khách bật (boi: khach); về 0 hết = tắt
      if (v.muot > 0 || v.sang_da > 0 || v.moi > 0 || v.thon > 0) mv.lam_dep = { muot: v.muot, sang_da: v.sang_da, moi: v.moi, thon: v.thon, boi: "khach" }; else delete mv.lam_dep;
      if (Object.keys(mv).some((k) => k !== "cuong_do") && mv.cuong_do == null) mv.cuong_do = 1;
      if (!Object.keys(mv).some((k) => k !== "cuong_do")) delete mv.cuong_do;
      try {
        if (!chiXuat) {
          const r = await api("/api/v4/thao-tac", { duong: dd, ops: [{ op: "dat", dat: { mau_video: Object.keys(mv).length ? mv : null } }], ghi_chu: "Bàn dựng: chỉnh màu" });
          if (r && r.ok === false) throw new Error(r.loi || "không lưu được chỉnh màu");
          choXuatLai = dd;                                  // màu đã vào dự án — tới khi xuất xong, nút vẫn bấm được để xuất lại
        }
        const j = await api("/api/v4/dung", { duong: dd, giao: true, bia: null, viec });
        if (!j.ok) throw new Error(j.loi || "máy chưa nhận lệnh xuất");
      } catch (x) { bao(x.message || String(x), true); veMau(); return; }
      const t0 = Date.now(); ttMau.textContent = "Máy đang xuất bản mới…"; veMau();
      henDung = setInterval(async () => {
        let x; try { x = await api(`/api/v4/dung?duong=${encodeURIComponent(dd)}`); } catch { return; }
        if (x.dang) { ttMau.textContent = `Máy đang ${x.buoc === "giao" ? "giao" : "xuất"} bản mới… ${Math.round((Date.now() - t0) / 1000)} giây`; return; }
        clearInterval(henDung); henDung = null;
        // veMau() TRƯỚC câu báo: veMau xoá dòng trạng thái khi không còn hẹn xuất (bản cũ ghi câu lỗi rồi veMau xoá mất)
        if (x.ma === 0) { choXuatLai = ""; veMau(); ttMau.textContent = "Đã giao bản mới. Bản trước vẫn nằm trong danh sách bên dưới."; bao("Đã xuất và giao bản mới", false, 6); khoa = ""; }
        else { veMau(); ttMau.textContent = "Máy chưa xuất được bản mới (màu đã lưu vào dự án). Bấm «Áp dụng thành bản mới» để xuất lại, hoặc mở Trình chỉnh sửa › Số đo để xem lý do."; bao("Máy chưa xuất được bản mới", true, 10); }
      }, 3000);
      q('[data-lam="ap-mau"]', bd).disabled = true;
    }
    // ── sửa nhanh ngay trên màn bàn giao: chọn mục → một yêu cầu gọn cho AI (sửa sâu thì vào Trình chỉnh sửa)
    const SUA_NHANH = [
      ["Phụ đề", [["Luôn ở dưới", "Phụ đề: luôn nằm ở phần dưới khung, kể cả lúc zoom."]]],
      ["Nhạc và tiếng", [["Đổi nhạc khác", "Nhạc nền: đổi sang một bài khác trong kho, cùng không khí với nội dung."], ["Bớt tiếng động", "Tiếng động (SFX): bớt SỐ LƯỢNG, chỉ giữ ở chỗ thật cần (âm lượng thì kéo thanh «Tiếng động» ở trên)."]]],
      ["Nhịp và hình", [["Cắt gọn hơn", "Nhịp: cắt gọn hơn — bỏ thêm khoảng lặng, câu thừa, tiếng đệm; câu cắt xong vẫn liền mạch."], ["Zoom rõ hơn", "Zoom cut: phóng rõ hơn (khoảng 1,3 lần, lấy tâm vào mặt) ở các câu nhấn mạnh."], ["Bớt zoom", "Zoom cut: giảm số lần và mức zoom, hình đứng yên nhiều hơn."], ["Kết nhìn camera", "Kết video: giữ cảnh người nói nhìn camera khoảng 2 giây, không cắt cụt."]]],
      ["Chữ và bìa", [["Thêm chữ nhấn", "Chữ nhấn mạnh: thêm ở các ý chính còn thiếu, không che mặt."], ["Bớt chữ nhấn", "Chữ nhấn mạnh: bớt đi, chỉ giữ ở 2–3 ý quan trọng nhất."], ["Chữ nổi hơn", "Chữ nhấn mạnh: font đậm hơn, màu tương phản rõ với nền, có viền tối."], ["Làm lại bìa", "Ảnh bìa: làm lại 3 phương án bìa mới, khác bố cục với bìa hiện tại."]]],
    ];
    const snDs = q(".gn-sn-ds", bd), snO = q(".gn-sn-gui input", bd), snNut = q('[data-lam="gui-nhanh"]', bd), snChon = new Set();
    snDs.innerHTML = SUA_NHANH.map(([nhom, ds_], i) => `<div class="gn-sn-nhom"><span>${nhom}</span>${ds_.map(([ten], j) => `<button type="button" data-sn="${i}.${j}" aria-pressed="false">${ten}</button>`).join("")}</div>`).join("");
    const veNhanh = () => { snDs.querySelectorAll("[data-sn]").forEach((b) => b.setAttribute("aria-pressed", String(snChon.has(b.dataset.sn)))); snNut.disabled = !(snChon.size || snO.value.trim()); q(".gn-sn-dem", bd).textContent = snChon.size ? `${snChon.size} mục đã chọn` : ""; };
    snDs.addEventListener("click", (e) => { const b = e.target.closest("[data-sn]"); if (!b) return; if (snChon.has(b.dataset.sn)) snChon.delete(b.dataset.sn); else snChon.add(b.dataset.sn); veNhanh(); });
    snO.addEventListener("input", veNhanh);
    snO.addEventListener("keydown", (e) => { if (e.key === "Enter" && !snNut.disabled) { e.preventDefault(); guiNhanh(); } });
    async function guiNhanh() {
      const t = ds[ds.length - 1], them = snO.value.trim(); if (!t || !(snChon.size || them)) return;
      const dong = [...snChon].sort().map((k) => { const [i, j] = k.split(".").map(Number); return SUA_NHANH[i][1][j][1]; });
      if (them) dong.push(them);
      const cu = o.value.trim();
      o.value = (cu ? cu + "\n\n" : "") + `Sửa nhanh video đã giao «${tenFile(t.tep_goc || t.tep)}» — chỉ sửa đúng các mục dưới đây, giữ nguyên mọi phần khác, rồi giao lại:\n- ` + dong.join("\n- ");
      const kq = await gui();
      if (kq === false) o.value = cu;
      if (kq !== false && !o.value.trim()) { snChon.clear(); snO.value = ""; veNhanh(); }
    }
    { const sn = q(".gn-nhanh-khoi", bd); sn.nextElementSibling?.after(sn); }
    // 1.4.2 (5.2): SỬA NHANH BẰNG MÁY — đọc giá trị đang dùng trong dự án, khách kéo tới đâu máy làm đúng tới đó, xuất lại như «Áp dụng màu»
    const may = (k) => q(`.gn-sn-may [data-m="${k}"] input`, bd), ttMay = q(".gn-sn-may-tt", bd), nutMay = q('[data-lam="ap-may"]', bd);
    let mayGoc = null;
    const amDoan = () => (duAn?.ranh || []).filter((r) => r.loai === "am").flatMap((r) => r.doan || []);
    const laNhac = (d) => d.loai === "nhac" || d.loai === "nhac_them";
    const tbDb = (ds) => (ds.length ? Math.round(ds.reduce((s, d) => s + (+(d.am?.db ?? -12)), 0) / ds.length) : null);
    function docMay() {
      const a = amDoan(), nh = a.filter(laNhac), sf = a.filter((d) => d.loai === "sfx"), pd = duAn?.phu_de || {};
      return { nhac: tbDb(nh), bo_nhac: nh.length > 0 && nh.every((d) => d.tat), sfx: tbDb(sf), co: +(pd.kieu_dang?.co || 0) || null, bo_pd: pd.che_do === "tat", co_nhac: nh.length, co_sfx: sf.length, co_pd: !!duAn?.phu_de };
    }
    function veMay() {
      const moi = laDuAn() && !!duongDA && !!duAn; const g = moi ? docMay() : null;
      if (moi && (!mayGoc || mayGoc._da !== duongDA)) { mayGoc = Object.assign(g, { _da: duongDA }); if (g.nhac != null) may("nhac").value = g.nhac; if (g.sfx != null) may("sfx").value = g.sfx; if (g.co) may("co").value = g.co; may("bo_nhac").checked = g.bo_nhac; may("bo_pd").checked = g.bo_pd; }
      const hien = (k, co) => { const o_ = q(`.gn-sn-may [data-m="${k}"]`, bd); if (o_) o_.hidden = !co; };
      hien("nhac", g?.co_nhac); hien("bo_nhac", g?.co_nhac); hien("sfx", g?.co_sfx); hien("co", g?.co_pd && g?.co); hien("bo_pd", g?.co_pd);
      for (const k of ["nhac", "sfx", "co"]) { const i = may(k); i.disabled = !moi || !!henDung; q(`.gn-sn-may [data-m="${k}"] output`, bd).textContent = i.value + (k === "co" ? " px" : " dB"); }
      for (const k of ["bo_nhac", "bo_pd"]) may(k).disabled = !moi || !!henDung;
      const doi = moi && mayGoc && ((g.co_nhac && +may("nhac").value !== mayGoc.nhac) || (g.co_sfx && +may("sfx").value !== mayGoc.sfx) || (g.co && +may("co").value !== mayGoc.co)
        || may("bo_nhac").checked !== mayGoc.bo_nhac || may("bo_pd").checked !== mayGoc.bo_pd);
      nutMay.disabled = !doi || !!henDung;
      q(".gn-sn-may", bd).classList.toggle("khoa", !moi);
      if (!moi && !henDung) ttMay.textContent = !ds.length ? "" : chon !== ds.length - 1 ? "Chỉ sửa được bản mới nhất." : !duongDA ? "Chưa tìm thấy dự án của video này." : "";
      else if (moi && !henDung && /^(Chưa tìm thấy dự án|Chỉ sửa được bản mới nhất)/.test(ttMay.textContent)) ttMay.textContent = "";   // 1.4.2: bỏ câu báo cũ khi đã sửa được
    }
    q(".gn-sn-may", bd).addEventListener("input", veMay);
    async function apMay() {
      if (!duongDA || henDung || !duAn) return;
      const dd = duongDA, viec = S.viec, ops = [], g = docMay();
      const nhacDb = +may("nhac").value, sfxDb = +may("sfx").value, boNhac = may("bo_nhac").checked, co = +may("co").value, boPd = may("bo_pd").checked;
      for (const d of amDoan()) {
        if (laNhac(d) && (nhacDb !== mayGoc.nhac || boNhac !== mayGoc.bo_nhac)) ops.push({ op: "sua_doan", id: d.id, dat: { am: Object.assign({}, d.am || {}, { db: nhacDb }), tat: boNhac || null } });
        else if (d.loai === "sfx" && sfxDb !== mayGoc.sfx) ops.push({ op: "sua_doan", id: d.id, dat: { am: Object.assign({}, d.am || {}, { db: Math.max(-40, Math.min(6, (+(d.am?.db ?? -12)) + (sfxDb - mayGoc.sfx))) }) } });
      }
      if (duAn.phu_de && ((g.co && co !== mayGoc.co) || boPd !== mayGoc.bo_pd)) {
        const pd = JSON.parse(JSON.stringify(duAn.phu_de)); pd.kieu_dang = Object.assign({}, pd.kieu_dang || {}); if (g.co) pd.kieu_dang.co = co;
        if (boPd) pd.che_do = "tat"; else if (pd.che_do === "tat") pd.che_do = mayGoc.bo_pd ? "cum" : pd.che_do;
        ops.push({ op: "dat", dat: { phu_de: pd } });
      }
      if (!ops.length) return;
      nutMay.disabled = true;
      try {
        const r = await api("/api/v4/thao-tac", { duong: dd, ops, ghi_chu: "Bàn dựng: sửa nhanh bằng máy" });
        if (r && r.ok === false) throw new Error(r.loi || "không lưu được");
        const j = await api("/api/v4/dung", { duong: dd, giao: true, bia: null, viec });
        if (!j.ok) throw new Error(j.loi || "máy chưa nhận lệnh xuất");
      } catch (x) { bao(x.message || String(x), true); veMay(); return; }
      const t0 = Date.now(); ttMay.textContent = "Máy đang xuất bản mới…";
      henDung = setInterval(async () => {
        let x; try { x = await api(`/api/v4/dung?duong=${encodeURIComponent(dd)}`); } catch { return; }
        if (x.dang) { ttMay.textContent = `Máy đang ${x.buoc === "giao" ? "giao" : "xuất"} bản mới… ${Math.round((Date.now() - t0) / 1000)} giây`; return; }
        clearInterval(henDung); henDung = null; mayGoc = null;
        if (x.ma === 0) { ttMay.textContent = `Đã giao bản mới sau ${Math.round((Date.now() - t0) / 1000)} giây. Bản trước vẫn nằm trong danh sách bên dưới.`; bao("Đã xuất và giao bản mới", false, 6); khoa = ""; }
        else ttMay.textContent = "Máy chưa xuất được (thay đổi đã lưu vào dự án). Bấm lại «Áp dụng thành bản mới» hoặc mở Sửa chuyên sâu › Số đo.";
        veMay(); veMau();
      }, 3000);
      veMay(); veMau();
    }
    {
      const KIEU = [["Gốc", {}], ["Tươi sáng", { bao_hoa: .35, sang: .08, tuong_phan: .08 }], ["Phim ấm", { am_lanh: .3, tuong_phan: .15, bao_hoa: .15 }], ["Lạnh sạch", { am_lanh: -.3, tuong_phan: .1 }]];
      const nc = q(".gn-mau-nc", bd), oO = (k) => q(`.gn-truot[data-k="${k}"]`, bd), thu = q(".gn-thu-dep", bd);
      const seg = taoEl("div", "gn-mau-tab", `<button type="button" data-n="0" class="chon">Ánh sáng</button><button type="button" data-n="1">Màu</button><button type="button" data-n="2">Da mặt</button>`);
      const o0 = taoEl("div", "gn-mau-o"), o1 = taoEl("div", "gn-mau-o"), o2 = taoEl("div", "gn-mau-o"); o1.hidden = o2.hidden = true;
      o0.append(oO("tuong_phan"));
      o1.innerHTML = `<p class="gn-mau-ghi">Bấm một kiểu để đặt nhanh các thanh màu, rồi chỉnh thêm nếu cần.</p><div class="gn-kieu-mau">${KIEU.map(([t], i) => `<button type="button" data-kieu="${i}">${t}</button>`).join("")}</div>`;
      const tn = taoEl("label", "gn-tick", `<input type="checkbox" class="gn-tu-nhien" checked> Giữ tự nhiên (giới hạn mức kéo)`);
      const tatDep = taoEl("p", "gn-mau-ghi", "Làm đẹp đang TẮT. Kéo một thanh để bật cho video này (máy làm theo khuôn mặt: chỉ vùng da / môi / đường hàm, nền không đổi).");
      o2.append(tatDep, tn, oO("muot"), oO("sang_da"), oO("moi"), oO("thon"), thu);
      nc.replaceChildren(seg, o0, o1, o2);
      seg.addEventListener("click", (e) => { const b = e.target.closest("[data-n]"); if (!b) return; seg.querySelectorAll("button").forEach((x) => x.classList.toggle("chon", x === b)); [o0, o1, o2].forEach((x, i) => { x.hidden = i !== +b.dataset.n; }); });
      o1.addEventListener("click", (e) => { const b = e.target.closest("[data-kieu]"); if (!b || !laDuAn()) return; datTruot(Object.assign(docTruot(), { sang: 0, tuong_phan: 0, bao_hoa: 0, am_lanh: 0 }, KIEU[+b.dataset.kieu][1])); veMau(); });
      const gioiHan = () => { const m = q("input", tn).checked ? 60 : 100; ["muot", "sang_da", "moi", "thon"].forEach((k) => { const i = truot(k); i.max = m; if (+i.value > m) i.value = m; }); veMau(); };
      q("input", tn).addEventListener("change", gioiHan); gioiHan();
    }
    function nhipBD() {
      const vids = S.view === "chat" && S.viec ? (S.viecData?.tin || []).filter((t) => t.vai === "video" && t.tep) : [];
      const bat = vids.length > 0 && bdBat();
      nutBD.hidden = !vids.length; nutBD.setAttribute("aria-pressed", String(bat)); nutRong.hidden = !bat;
      if (troChuyen.classList.contains("gn-ban") !== bat) {
        troChuyen.classList.toggle("gn-ban", bat); bd.hidden = !bat; if (!bat) vd.pause();
        // như bản demo: vào Bàn dựng thì cột Quy trình / Kho thu lại (mở lại bằng tab «Tiến độ», «Kho» trên cột trợ lý)
        if (bat) { daAnPhai = !khungApp.classList.contains("an-phai"); khungApp.classList.add("an-phai"); } else if (daAnPhai) { khungApp.classList.remove("an-phai"); daAnPhai = false; }
      }
      if (!bat) { khoa = ""; return; }
      const k = S.viec + "|" + vids.map((t) => t.tep + "@" + (t.luc || "")).join("|");   // tep đổi khi bản cũ được trỏ sang cac-ban/ → tự vẽ lại
      if (k === khoa) return;
      // 1.4.0: việc lô (nhiều video trong một việc) → chỉ lấy các bản của CÙNG video với bản giao mới nhất,
      // để «So sánh với bản trước», «Bản giao», «Dùng bản này» không lẫn sang video khác
      const tepGoc = (t) => String(t.tep_goc || t.tep).replace(/\//g, "\\").toLowerCase();
      const cuoi = tepGoc(vids[vids.length - 1]);
      khoa = k; ds = vids.filter((t) => tepGoc(t) === cuoi); chonBan(ds.length - 1); napSong();
    }
    setInterval(nhipBD, 800);
  }

  // ───────────────────────── theo bản demo đã duyệt: thanh đầu, cột trái, câu hỏi ghim, tab cột trợ lý
  {
    const huyHoi = taoEl("span", "gn-huy-hoi", "1 câu hỏi đang chờ anh chị"); huyHoi.hidden = true; q(".giua-tieu")?.after(huyHoi);
    const dau = q(".giua-dau");
    if (dau) {
      const o = taoEl("div", "gn-dau-gd", `<span>Giao diện:</span><div class="gn-gd-seg" role="group" aria-label="Giao diện">${GD.map(([k, ten]) => `<button type="button" data-g="${k}">${ten}</button>`).join("")}</div><button type="button" class="nut-nho gn-nut-td" aria-pressed="false" title="Làm mờ tên kênh, tên việc, tên tệp để quay video giới thiệu">Chế độ trình diễn</button>`);
      (q("#dauLam") || q("#nutXoaViec"))?.before(o);
      const ve = () => o.querySelectorAll("[data-g]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.g === (document.documentElement.dataset.gd || "dem"))));
      o.addEventListener("click", (e) => {
        const b = e.target.closest("button"); if (!b) return;
        if (b.dataset.g) { datGD(b.dataset.g); luu.dat("genos_gd", b.dataset.g); }
        else { const bat = document.body.classList.toggle("gn-trinh-dien"); b.setAttribute("aria-pressed", String(bat)); }
      });
      new MutationObserver(ve).observe(document.documentElement, { attributes: true, attributeFilter: ["data-gd"] }); ve();
      // ── DIỄN HOẠ 3D (1.4.2): chế độ riêng toàn màn hình — cảnh 3D trình diễn quá trình AI dựng (web/dien-hoa/).
      //    Việc đang dựng → gửi trạng thái THẬT (phần, %, dòng thao tác, video, ảnh) qua postMessage mỗi 0,8 s; không có → bản trình diễn.
      {
        const nutDH = taoEl("button", "nut-nho gn-nut-dh", "Diễn hoạ 3D"); nutDH.type = "button"; nutDH.title = "Chế độ diễn hoạ: xem AI dựng video trong không gian 3D (Esc để thoát)";
        o.before(nutDH);
        let lop = null, hen = null;
        const anhGuiCua = (v) => { try { return (JSON.parse(luu.lay("genos_anh_viec", "{}")) || {})[v] || ""; } catch { return ""; } };
        const guiDH = () => {
          const f = lop?.querySelector("iframe"); if (!f?.contentWindow) return;
          let cua = null, td = null; try { cua = dangChay()[S.viec]; td = cua ? tienDoViec() : null; } catch { cua = null; }
          const v = S.viecData || {}, laDung = !["hoc", "dao_dien"].includes(v.loai);
          const chay = !!cua && laDung, m = /Phần (\d+)\/(\d+)/.exec(td?.ten || "");
          const tin = Array.isArray(v.tin) ? v.tin : [];
          const vc = laDung ? [...tin].reverse().find((t) => t.vai === "video" && t.tep) : null;
          const ag = anhGuiCua(S.viec);
          const an = document.body.classList.contains("gn-trinh-dien");          // đang «Chế độ trình diễn» → không lộ tên việc
          f.contentWindow.postMessage({ loai: "gn-dh", viec: laDung ? (S.viec || "") : "", ten: an || !laDung ? "" : ((q("#dauTen")?.value || "").trim() || v.ten || ""),
            chay, so: m ? +m[1] : chay ? 1 : 0, pt: td ? Math.min(1, td.so / Math.max(1, td.tong)) : 0,
            nhat: chay ? tin.filter((t) => t.vai === "cong_cu" || t.vai === "claude").slice(-3).map((t) => chuGon(String(t.noi_dung || "").split("\n")[0]).slice(0, 110)).filter(Boolean) : [],
            video: vc ? media(vc.tep) : "", anh: vc?.bia ? media(vc.bia) : ag ? `/api/thumb?p=${encodeURIComponent(ag)}` : "" }, location.origin);
        };
        const dongDH = () => { if (!lop) return; clearInterval(hen); hen = null; lop.remove(); lop = null; nutDH.setAttribute("aria-pressed", "false"); };
        const moDH = () => {
          if (lop) return dongDH();
          lop = taoEl("div", "gn-dh"); lop.setAttribute("role", "dialog"); lop.setAttribute("aria-label", "Diễn hoạ 3D");
          const f = document.createElement("iframe"); f.src = "/dien-hoa/index.html"; f.title = "Diễn hoạ 3D"; f.allow = "fullscreen; autoplay";
          f.addEventListener("load", () => { guiDH(); try { f.contentWindow.focus(); } catch { /* */ } });
          lop.append(f); document.body.append(lop); hen = setInterval(guiDH, 800); nutDH.setAttribute("aria-pressed", "true");
        };
        nutDH.addEventListener("click", moDH);
        addEventListener("message", (e) => { if (e.origin === location.origin && e.data?.loai === "gn-dh-dong") dongDH(); });
        addEventListener("keydown", (e) => { if (e.key === "Escape" && lop) dongDH(); });
      }
      const nutBa = taoEl("button", "nut-icon gn-nut-ba", "⋯"); nutBa.type = "button"; nutBa.title = "Thao tác khác"; nutBa.setAttribute("aria-haspopup", "menu"); nutBa.setAttribute("aria-expanded", "false"); dau.append(nutBa);
      const mn = taoEl("div", "gn-menu-dau"); mn.hidden = true; document.body.append(mn);
      for (const [sel, nhan] of [["#chipDL", "Mô hình AI và lượt đã dùng"], ["#nutMoHoSo", "Hồ sơ kênh"], ["#nutGiong", "Giọng nói AI"], ["#nutPhai", "Ẩn / hiện cột công cụ"], ["#nutXoaViec", "Xoá đoạn chat này"]]) {
        const b = q(sel, dau); if (!b) continue;
        const h = taoEl("div", "hang"), c = taoEl("span", "", nhan); h.append(b, c); mn.append(h);
        h.addEventListener("click", (e) => { if (!b.contains(e.target)) b.click(); dongMn(); });
      }
      function dongMn() { mn.hidden = true; nutBa.setAttribute("aria-expanded", "false"); }
      nutBa.addEventListener("click", (e) => {
        e.stopPropagation(); if (!mn.hidden) return dongMn();
        mn.querySelectorAll(".hang").forEach((h) => { h.hidden = !!h.firstElementChild.hidden; });
        mn.hidden = false; nutBa.setAttribute("aria-expanded", "true");
        const r = nutBa.getBoundingClientRect(); mn.style.top = r.bottom + 6 + "px"; mn.style.left = Math.max(8, r.right - mn.offsetWidth) + "px";
      });
      document.addEventListener("click", (e) => { if (!mn.hidden && !mn.contains(e.target)) dongMn(); });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") dongMn(); });
    }
    const vm = q("#nutViecMoi"), dsHS = q("#dsHoSo");
    if (vm && dsHS) {
      const tim = taoEl("input", "gn-tim"); tim.type = "search"; tim.placeholder = "Tìm kênh hoặc video…"; tim.setAttribute("aria-label", "Tìm kênh hoặc video");
      const loi = taoEl("div", "gn-loi-tat", `<button type="button" data-di="kho"><svg viewBox="0 0 24 24"><path d="M4 7.5 12 4l8 3.5-8 3.5z"/><path d="M4 12l8 3.5 8-3.5M4 16.5 12 20l8-3.5"/></svg><span>Kho nhạc, tiếng động, font</span></button><button type="button" data-di="ho-so"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="3.5"/><path d="M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5"/></svg><span>Hồ sơ kênh</span></button>`);
      vm.after(tim, loi);
      loi.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; if (b.dataset.di === "kho") { q("#khung").classList.remove("an-phai"); (q("#nutMoKho") || q('#phaiThe [data-p="kho"]'))?.click(); } else q("#nutMoHoSo")?.click(); });
      // 1.4.2 (V8-5): tìm cả NỘI DUNG chat của mọi kênh (máy chủ /api/tim-viec) — bấm kết quả mở đúng kênh + đoạn chat
      const kqTim = taoEl("div", "gn-tim-kq"); kqTim.hidden = true; tim.after(kqTim);
      let henTim = null, lanTim = 0;
      const loc = () => {
        const k = tim.value.trim().toLowerCase();
        dsHS.querySelectorAll(".viec-hang").forEach((e) => { e.style.display = !k || e.textContent.toLowerCase().includes(k) ? "" : "none"; });
        clearTimeout(henTim);
        if (k.length < 2) { kqTim.hidden = true; kqTim.replaceChildren(); return; }
        henTim = setTimeout(async () => {
          const lan = ++lanTim; let ds = [];
          try { ds = await api(`/api/tim-viec?q=${encodeURIComponent(k)}`); } catch { return; }
          if (lan !== lanTim) return;
          kqTim.replaceChildren(); kqTim.hidden = false;
          if (!ds.length) { kqTim.append(taoEl("p", "gn-tim-rong", "Không thấy đoạn chat nào có chữ này.")); return; }
          for (const v of ds) {
            const b = taoEl("button", "gn-tim-hang"); b.type = "button";
            const t = taoEl("b"); t.textContent = v.ten || "(chưa đặt tên)";
            const h = taoEl("span"); h.textContent = (S.tq?.ho_so || []).find((x) => x.ten === v.ho_so)?.kenh || v.ho_so || "";
            const c = taoEl("small"); c.textContent = v.trich || "";
            b.append(t, h, c);
            b.addEventListener("click", () => { if (v.ho_so && v.ho_so !== S.hs) { S.hs = v.ho_so; nho.dat("hs", v.ho_so); } chonViec(v.id); tim.value = ""; loc(); });
            kqTim.append(b);
          }
        }, 280);
      };
      tim.addEventListener("input", loc);
      const nhan = q(".trai .nhan-muc"), them = taoEl("div", "gn-hs-them"); dsHS.after(them);
      const MAU = ["#38E1FF", "#5BE08A", "#6C9BFF", "#FFB21E", "#B58CFF", "#FF8A6B"];
      const boDau = (x) => x.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
      const chuan = (x) => boDau(x).replace(/[^a-z0-9]/g, "").replace(/(.)\1+/g, "$1");
      const laThu = (ten, ma) => /^(test|demo|thử|thử nghiệm)[\s\d\-_.]*$/i.test(ten.trim()) || (typeof laHoSoMau === "function" && laHoSoMau(ma));   // 1.4.2 (V8-3): + hồ sơ học mẫu / thử
      let moThu = false, khoaHS = "";
      const veHS = () => {
        const tt = [...dsHS.querySelectorAll(".hs-hang")].map((h) => ({ h, ten: (q(".ten", h)?.firstChild?.textContent || "").trim(), ma: q(".phu", h)?.textContent || "", dem: +(q(".dem", h)?.textContent || 0) }));
        if (nhan) nhan.innerHTML = `<span>Kênh của anh chị</span><span>${tt.length || ""}</span>`;
        for (const x of tt) { const o_ = q(".hs-o", x.h); if (o_) { o_.style.background = MAU[[...x.ma].reduce((a, c) => a + c.charCodeAt(0), 0) % MAU.length]; o_.style.color = "#04101E"; } }
        const thu = tt.filter((x) => laThu(x.ten, x.ma) && !x.h.classList.contains("chon") && tt.length > 1);
        for (const x of tt) x.h.style.display = thu.includes(x) && !moThu ? "none" : "";
        let cap = null; const bo = luu.lay("genos_bo_gop", "");
        for (let i = 0; i < tt.length && !cap; i++) for (let j = i + 1; j < tt.length; j++) if (chuan(tt[i].ten).length >= 3 && chuan(tt[i].ten) === chuan(tt[j].ten) && !bo.includes(tt[i].ma + "|" + tt[j].ma)) { cap = [tt[i], tt[j]]; break; }
        const k = tt.map((x) => x.ma + x.dem).join() + "|" + thu.length + moThu + (cap ? cap[0].ma + cap[1].ma : "");
        if (k === khoaHS) return; khoaHS = k;
        them.replaceChildren();
        if (cap) {
          const [a, b] = cap[0].dem >= cap[1].dem ? cap : [cap[1], cap[0]];          // giữ hồ sơ nhiều việc hơn
          const o_ = taoEl("div", "gn-gop", `<b>2 hồ sơ có vẻ trùng nhau</b><p></p><button type="button" data-g="gop">Gộp làm một</button><button type="button" data-g="bo">Bỏ qua</button>`);
          q("p", o_).textContent = `“${a.ten}” và “${b.ten}”`;
          o_.addEventListener("click", async (e) => {
            const n = e.target.closest("[data-g]"); if (!n) return;
            if (n.dataset.g === "bo") { luu.dat("genos_bo_gop", bo + ";" + cap[0].ma + "|" + cap[1].ma); khoaHS = ""; veHS(); return; }
            if (!confirm(`Gộp “${b.ten}” vào “${a.ten}”?\n\n${b.dem} việc của “${b.ten}” chuyển sang “${a.ten}”. Hồ sơ “${b.ten}” được cất vào lưu trữ, không bị xoá.`)) return;
            try { const r = await api("/api/gop-ho-so", { tu: b.ma, vao: a.ma }); if (r.ok === false) bao(r.loi || "Chưa gộp xong", true); else bao(`Đã gộp: ${r.chuyen} việc chuyển sang “${a.ten}”`); } catch (x) { bao(x.message || String(x), true); }
          });
          them.append(o_);
        }
        if (thu.length) {
          const n = taoEl("button", "gn-nhom-thu", `<span class="hs-o">…</span><span>Mẫu đã học &amp; hồ sơ thử</span><span>${thu.length}</span>`); n.type = "button"; n.setAttribute("aria-expanded", String(moThu));
          n.addEventListener("click", () => { moThu = !moThu; khoaHS = ""; veHS(); });
          them.append(n);
        }
      };
      new MutationObserver(veHS).observe(dsHS, { childList: true, subtree: true }); veHS();
      const ht = q("#nutHeThong");
      if (ht) {
        const gon = taoEl("span", "gn-chan-gon", `<i></i><span></span><b>Chi tiết</b>`); ht.append(gon);
        const veChan = () => {
          const xau = ["#chamBQ", "#chamCL", "#chamMay"].map((x) => q(x)).find((e) => e && e.classList.contains("xau")), dO = q("#dongO");
          ht.classList.toggle("gn-co-moi", !!(q("#moiPB") && !q("#moiPB").hidden));
          const loi = dO && !dO.hidden ? q("#chuO")?.textContent : xau ? xau.nextElementSibling?.textContent : "";
          gon.classList.toggle("xau", !!loi);
          q("span", gon).textContent = (loi || "Máy sẵn sàng") + " · bản " + (q("#chuPB")?.textContent || "") + (q("#moiPB") && !q("#moiPB").hidden ? " · có bản mới" : "");
        };
        setInterval(veChan, 2000); veChan();
      }
      new MutationObserver(() => { if (tim.value.trim()) loc(); }).observe(dsHS, { childList: true, subtree: true });
    }
    // thẻ câu hỏi ghim ngay trên ô soạn (câu hỏi đang mở của Claude), nút bấm = bấm đúng nút trong đoạn chat
    const soanF = q("#soan"), dsT = q("#dsTin");
    if (soanF && dsT) {
      const the = taoEl("div", "gn-hoi"); the.hidden = true; soanF.before(the);
      let khoaHoi = "";
      const veHoi = () => {
        const nut = [...dsT.querySelectorAll(".lc button:not(:disabled)")], goc = nut[0]?.closest(".lc")?.parentElement;
        const cau = goc ? (q(".cau", goc)?.textContent || "").trim() : "", k = cau + "|" + nut.map((b) => b.textContent).join("|");
        huyHoi.hidden = !(goc && cau);
        if (!goc || !cau) { the.hidden = true; khoaHoi = ""; return; }
        if (k === khoaHoi) return;
        khoaHoi = k; the.hidden = false;
        the.innerHTML = `<b>Em cần anh chị chốt một việc</b><p></p><div class="gn-hoi-nut"></div>`;
        q("p", the).textContent = cau.length > 260 ? cau.slice(0, 257) + "…" : cau;
        nut.forEach((b, i) => { const n = taoEl("button", i ? "nut nut-phu" : "nut gn-hoi-chinh"); n.type = "button"; n.textContent = b.textContent; n.title = b.textContent; n.addEventListener("click", () => b.click()); q(".gn-hoi-nut", the).append(n); });
      };
      new MutationObserver(veHoi).observe(dsT, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] }); veHoi();
    }
    // tab trên cột trợ lý khi ở Bàn dựng: Trợ lý | Tiến độ | Kho (hai tab sau mở lại cột công cụ bên phải)
    const cuon = q("#cuon");
    if (cuon) {
      const tab = taoEl("div", "gn-tab-phai", `<button type="button" data-t="tro-ly" class="chon">Trợ lý</button><button type="button" data-t="tien-do">Tiến độ</button>`);
      cuon.prepend(tab);
      const pQT = q("#pQuyTrinh"), choCu = pQT?.parentNode, tc = q("#troChuyen");
      const datTab = (t) => {
        const td = t === "tien-do" && !!pQT;
        tab.querySelectorAll("button").forEach((b) => b.classList.toggle("chon", b.dataset.t === (td ? "tien-do" : "tro-ly")));
        cuon.classList.toggle("gn-xem-td", td);
        if (td) { q('#phaiThe [data-p="quy-trinh"]')?.click(); cuon.append(pQT); }
        else if (pQT && pQT.parentNode === cuon) choCu.insertBefore(pQT, q("#pKho"));
      };
      tab.addEventListener("click", (e) => { const b = e.target.closest("[data-t]"); if (b) datTab(b.dataset.t); });
      if (tc) new MutationObserver(() => { if (!tc.classList.contains("gn-ban") && cuon.classList.contains("gn-xem-td")) datTab("tro-ly"); }).observe(tc, { attributes: true, attributeFilter: ["class"] });
    }
  }
})();

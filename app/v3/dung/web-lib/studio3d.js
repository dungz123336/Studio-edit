/* studio3d.js — bộ tay cầm three.js cho lớp web của Studio (không gu: chỉ dựng cảnh, thẻ, video, chữ; AI quyết mọi thứ).
   Máy tự tiêm khi trang có chữ "S3D" (kèm three.min.js). Mọi hàm tất định theo t do veTai(t) truyền vào.
   1.2.23 (I-21): KHÔNG còn mặc định thẩm mỹ (fov/z/đèn/cỡ/đậm/màu). Thiếu tham số gu → ném Error tiếng Việt (máy báo web_loi cho AI);
   vai màu không có → ném Error (trước rơi về #ffffff im lặng).
   S3D.canh({fov, z, den:[{loai:'nen'|'huong'|'diem', mau, manh, vi_tri:[x,y,z]}] | sang:false, nhin:[x,y,z]})
                                       → {renderer, scene, cam, ve()}   (nền trong suốt, kích thước = hộp lớp)
   S3D.the({w, h, mau | anh | tex, day, mauCanh (khi day>0), nham, kim}) → mesh tấm thẻ (ảnh hoặc màu; day > 0 = khối mỏng có cạnh)
   S3D.video(url)                      → {video, tex, sanSang(), tua(t)}  — tua(t) trả Promise (await trong veTai)
   S3D.chu(text, {font, co, mau, dam, dong (khi nhiều dòng), vien, mauVien (khi vien), can, rong})
                                       → mesh chữ (canvas texture, trong suốt), đơn vị 1 = 1/400 px cỡ chữ.
                                         1.2.23 (I-20): vẽ lại khi font Studio nạp xong (mesh.userData.sanSang; máy chờ S3D.cho() trước khung đầu)
   S3D.ease(ten, u)                    → linear|out|in_out|back
   S3D.quay(mesh, {x, y, z})           → đặt góc (độ) */
(function () {
  if (typeof THREE === 'undefined') { console.error('S3D: thiếu THREE (three.min.js chưa nạp) — tay cầm 3D không dùng được'); return; }
  const kep = (u, a = 0, b = 1) => Math.max(a, Math.min(b, u));
  const ease = (ten, u) => { u = kep(u); switch (ten) {
    case 'in': return u * u * u; case 'out': return 1 - Math.pow(1 - u, 3);
    case 'in_out': return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
    case 'back': { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); }
    default: return u; } };
  const VAI = 'nhan | nhan2 | sang | toi hoặc #hex';
  // màu: vai (--mau-<vai> do máy đặt theo kênh) hoặc #hex/rgb(). Thiếu / vai không có → lỗi rõ (không còn #ffffff thay thế)
  const mauCss = (v, cho) => {
    const noi = cho ? 'S3D.' + cho + ': ' : 'S3D.mau: ';
    if (v == null || v === '') throw new Error(noi + 'thiếu màu (' + VAI + ')');
    v = String(v);
    if (v[0] === '#' || /^rgba?\(/i.test(v)) return v;
    const s = getComputedStyle(document.documentElement).getPropertyValue('--mau-' + v).trim();
    if (!s) throw new Error(noi + 'vai màu «' + v + '» không có (' + VAI + ')');
    return s;
  };
  const so = (o, k, cho, mo_ta) => {
    const v = o[k];
    if (v == null || v === '' || !isFinite(+v)) throw new Error('S3D.' + cho + ': thiếu ' + k + ' (' + mo_ta + ') — máy không tự chọn');
    return +v;
  };
  const _cho = [];                                    // Promise vẽ lại chữ khi font nạp xong — web_khung.sanSang chờ S3D.cho()

  function canh(o) {
    o = o || {};
    const fov = so(o, 'fov', 'canh', 'góc nhìn camera, độ'), z = so(o, 'z', 'canh', 'khoảng cách camera');
    if (o.sang !== false && !Array.isArray(o.den))
      throw new Error("S3D.canh: thiếu den (list {loai:'nen'|'huong'|'diem', mau, manh, vi_tri:[x,y,z]}) hoặc sang:false (chỉ vật liệu không cần đèn)");
    const den = o.sang === false ? [] : o.den.map((d, i) => {
      d = d || {};
      const loai = d.loai, mau = new THREE.Color(mauCss(d.mau, 'canh den[' + i + ']')), manh = so(d, 'manh', 'canh den[' + i + ']', 'cường độ');
      if (loai === 'nen') return new THREE.AmbientLight(mau, manh);
      if (loai !== 'huong' && loai !== 'diem') throw new Error("S3D.canh den[" + i + "]: loai «" + loai + "» không có (nen | huong | diem)");
      if (!Array.isArray(d.vi_tri) || d.vi_tri.length !== 3) throw new Error('S3D.canh den[' + i + ']: thiếu vi_tri [x,y,z]');
      const L = loai === 'huong' ? new THREE.DirectionalLight(mau, manh) : new THREE.PointLight(mau, manh);
      L.position.set(+d.vi_tri[0], +d.vi_tri[1], +d.vi_tri[2]);
      return L;
    });
    const W = +(window.KHUNG && KHUNG.w) || innerWidth, H = +(window.KHUNG && KHUNG.h) || innerHeight;
    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
    renderer.setSize(W, H); renderer.setClearColor(0x000000, 0); renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.domElement.style.display = 'block'; document.body.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(fov, W / H, 0.05, 200); cam.position.set(0, 0, z);
    den.forEach((L) => scene.add(L));
    return { renderer, scene, cam, W, H, ve: () => { cam.lookAt(o.nhin ? new THREE.Vector3(...o.nhin) : new THREE.Vector3(0, 0, 0)); renderer.render(scene, cam); } };
  }
  const _tai = new THREE.TextureLoader();
  const vatLieu = (mau, o) => {                       // nham/kim chỉ đặt khi AI ghi (không thì giữ mặc định của chính three.js)
    const t = { color: new THREE.Color(mau) };
    if (o.nham != null) t.roughness = +o.nham;
    if (o.kim != null) t.metalness = +o.kim;
    return new THREE.MeshStandardMaterial(t);
  };
  function the(o) {
    o = o || {};
    const w = so(o, 'w', 'the', 'rộng'), h = so(o, 'h', 'the', 'cao'), day = +o.day || 0;
    let mat;
    if (o.anh) { const t = _tai.load(o.anh); t.colorSpace = THREE.SRGBColorSpace; mat = new THREE.MeshBasicMaterial({ map: t, transparent: true }); }
    else if (o.tex) { mat = new THREE.MeshBasicMaterial({ map: o.tex, transparent: true }); }
    else mat = vatLieu(mauCss(o.mau, 'the mau'), o);
    let geo;
    if (day > 0) geo = new THREE.BoxGeometry(w, h, day); else geo = new THREE.PlaneGeometry(w, h);
    let m;
    if (day > 0) {
      const canhM = vatLieu(mauCss(o.mauCanh, 'the mauCanh (cạnh khối khi day > 0)'), o);
      m = new THREE.Mesh(geo, [canhM, canhM, canhM, canhM, mat, mat]);
    } else m = new THREE.Mesh(geo, mat);
    if (o.x != null || o.y != null || o.z != null) m.position.set(o.x || 0, o.y || 0, o.z || 0);
    return m;
  }
  function video(url) {
    const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.preload = 'auto'; v.src = url; v.style.display = 'none';
    document.body.appendChild(v);
    const san = new Promise((r) => { v.addEventListener('loadeddata', r, { once: true }); v.addEventListener('error', r, { once: true }); });
    const tex = new THREE.VideoTexture(v); tex.minFilter = THREE.LinearFilter; tex.magFilter = THREE.LinearFilter; tex.colorSpace = THREE.SRGBColorSpace;
    async function tua(t) {
      await san;
      t = Math.max(0, Math.min(t, (v.duration || t) - 0.03));
      if (Math.abs(v.currentTime - t) > 0.02) { await new Promise((r) => { v.addEventListener('seeked', r, { once: true }); v.currentTime = t; }); }
      tex.needsUpdate = true;
    }
    return { video: v, tex, sanSang: () => san, tua, ti_le: () => (v.videoWidth && v.videoHeight) ? v.videoWidth / v.videoHeight : 9 / 16 };
  }
  function chu(text, o) {
    o = o || {};
    text = String(text);
    const co = so(o, 'co', 'chu', 'cỡ chữ px'), dam = so(o, 'dam', 'chu', 'độ đậm 100–900');
    if (!o.font) throw new Error("S3D.chu: thiếu font (vai: tieu-de | nhan | phu-de | than | script) — máy không tự chọn");
    const ho = getComputedStyle(document.documentElement).getPropertyValue('--font-' + o.font).trim();
    if (!ho) throw new Error('S3D.chu: font «' + o.font + '» không có (tieu-de | nhan | phu-de | than | script)');
    const dong = text.split('\n');
    // giãn dòng: gu → AI ghi khi nhiều dòng; một dòng thì 1.25 chỉ là khung đo chứa dấu tiếng Việt (không hiện ra)
    const gian = dong.length > 1 ? so(o, 'dong', 'chu', 'giãn dòng, bội số cỡ chữ — chữ nhiều dòng') : 1.25;
    const pad = Math.round(co * 0.3);                  // lề chống cắt dấu chồng (vật lý)
    const fill = mauCss(o.mau, 'chu mau'), net = o.vien ? mauCss(o.mauVien, 'chu mauVien (khi có vien)') : null;
    const font = `${dam} ${co}px ${ho}`;
    const cv = document.createElement('canvas'), c = cv.getContext('2d');
    const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: tex, transparent: true }));
    function ve() {
      c.font = font;
      const rong = Math.max(...dong.map((d) => c.measureText(d).width));
      const w = Math.max(1, Math.ceil(rong + pad * 2)), h = Math.max(1, Math.ceil(co * gian * dong.length + pad * 2));
      const doiCo = cv.width !== w || cv.height !== h;
      cv.width = w; cv.height = h;                     // đặt lại kích thước = xoá canvas
      c.font = font; c.textBaseline = 'top'; c.fillStyle = fill;
      if (net) { c.lineWidth = +o.vien; c.strokeStyle = net; }
      dong.forEach((d, i) => { const x = pad + (o.can === 'giua' ? (rong - c.measureText(d).width) / 2 : 0), y = pad + i * co * gian;
        if (net) c.strokeText(d, x, y); c.fillText(d, x, y); });
      const s = o.rong || (w / 400);
      if (m.geometry) m.geometry.dispose();
      m.geometry = new THREE.PlaneGeometry(s, s * h / w);
      if (doiCo) tex.dispose();                        // kích thước đổi → cấp lại texture trên GPU
      tex.needsUpdate = true;
    }
    ve();
    // I-20: lần vẽ đầu có thể chạy trước khi @font-face Studio tải (font-display:block chỉ tải khi dùng lần đầu) → vẽ lại khi font nạp xong
    if (document.fonts && typeof document.fonts.load === 'function') {
      const p = document.fonts.load(font, text).then(() => {
        ve();
        if (typeof document.fonts.check === 'function' && !document.fonts.check(font, text))
          console.error('S3D.chu: font «' + o.font + '» chưa nạp được cho «' + text.slice(0, 30) + '» — chữ 3D đang vẽ bằng font dự phòng của máy');
      }, (e) => { console.error('S3D.chu: không nạp được font «' + o.font + '»: ' + ((e && e.message) || e)); });
      _cho.push(p);
      m.userData.sanSang = p;
    }
    return m;
  }
  const quay = (m, g) => { if (g.x != null) m.rotation.x = g.x * Math.PI / 180; if (g.y != null) m.rotation.y = g.y * Math.PI / 180; if (g.z != null) m.rotation.z = g.z * Math.PI / 180; return m; };
  const cho = () => Promise.all(_cho.slice());
  window.S3D = { canh, the, video, chu, ease, quay, mau: (v) => mauCss(v), cho };
})();

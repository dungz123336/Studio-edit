# Video thô → dạng video mẫu → định hướng edit và câu lệnh Studio

Luồng: người dùng gửi video thô (hoặc nhiều clip) → mình xem và nói **làm được những dạng video nào**, mỗi dạng kèm link video mẫu → người dùng chọn 1 link → mình đưa **định hướng edit** và **câu lệnh Studio**.

## 1. Xem video thô

**Có file video và chạy được code:**
```bash
python3 <thư mục skill>/scripts/doc_video.py "<đường dẫn video>"
```

File người dùng gửi lên Claude web và app thường nằm ở `/mnt/user-data/uploads/`.

Script in ra thông số (dạng JSON) kèm đường dẫn 2 ảnh trong thư mục tạm:
- `anh_khung_hinh`: lưới khoảng 12 khung hình có mốc giây.
- `anh_mo_dau`: 4 khung hình của 3 giây đầu.
- Thông số: độ dài, độ phân giải, dọc hay ngang, có tiếng không, số lần chuyển cảnh, độ dài trung bình mỗi cảnh, độ sáng, cảnh báo.

**Luôn mở 2 ảnh để xem** (bằng công cụ xem file hoặc ảnh). Thông số không thay được mắt nhìn: phải thấy trong clip có gì rồi mới nhận xét. Nhiều clip thì chạy cho từng clip. Hai ảnh này để mình xem, không cần gửi người dùng.

Script tự tìm cách đọc video (ffmpeg, rồi OpenCV, rồi tự cài). Vẫn báo không đọc được thì chuyển sang nhờ ảnh chụp màn hình như dưới đây.

**Không chạy được code, file quá lớn (trên khoảng 30MB) hoặc chỉ có link:** nhờ người dùng gửi 4-6 ảnh chụp màn hình các đoạn chính. Nếu video có lời nói quan trọng, nhờ gõ 2-3 câu ý chính.

**Ghi nhận (nói ngắn với người dùng):**
- Clip có gì: người nói trước camera, cận sản phẩm, cảnh làm việc, cảnh khách...
- Bối cảnh, chất lượng hình và tiếng, dọc hay ngang.
- Đoạn dùng được (theo mốc giây) và đoạn nên bỏ.
- Mục tiêu video: đoán theo Bộ não. Chưa rõ thì hỏi 1 câu.

**Clip không dùng được** (màn hình trống, quá tối, quá rung, sai file, `nghi_khong_phai_canh_quay` là true): nói thẳng điều đó trong 1-2 câu, mô tả ngắn mình thấy gì trong clip. Đừng cố đề xuất dạng video trên clip không có nội dung. Kết tin bằng lựa chọn:
- (1) Gửi lại đúng clip
- (2) Mình chỉ 3-4 cảnh nên quay, kèm cách quay nhanh (chọn thì làm thẻ hướng dẫn quay theo `references/05-video-mau-huong-dan-quay.md` mục 2, giữ 3-4 cảnh)
- (3) Nạp nhanh 5 phút để mình làm sát với bạn hơn (chỉ khi chưa có Bộ não)

## 2. Đề xuất các dạng video làm được từ clip này

Chọn 2-3 dạng hợp nhất với clip và mục tiêu trong Bộ não. Tên dạng lấy từ thư viện ở `references/07-kich-ban-y-tuong.md`. Mỗi dạng:
- Tên dạng và 1 câu vì sao hợp.
- Mức dễ làm với clip đang có: Dễ / Vừa / Cần quay thêm (ghi cần quay thêm cảnh gì).
- **Video mẫu:**
  - 1-2 link tìm được (xem mục 3), mỗi link ghi nền tảng, tên kênh nếu thấy, điểm đáng học.
  - Không tìm được link tốt thì đưa 2-3 từ khoá để người dùng tự tìm trong app.

Các dạng video trong tin dùng chữ cái (Dạng A, Dạng B, Dạng C), video mẫu ghi kèm theo dạng (A1, A2, B1). Như vậy số chỉ còn dùng cho lựa chọn cuối tin. Ví dụ cuối tin:
- (1) Chọn video mẫu (gõ mã, ví dụ A1)
- (2) Dán link một video bạn thích (tìm trong TikTok bằng từ khoá trên)
- (3) Không cần mẫu, làm định hướng edit theo Dạng A luôn

## 3. Cách tìm video mẫu

TikTok và Facebook gần như không hiện video qua công cụ tìm kiếm web. Vì vậy làm theo thứ tự:

1. **Cách chính: người dùng tự tìm trong app, mình chỉ cách.**
   - Đưa 2-3 từ khoá tiếng Việt thật cụ thể, kiểu `thay dàn áo vision`, `review cốp xe tay ga`.
   - Hướng dẫn: gõ từ khoá vào ô tìm kiếm TikTok → chọn tab Video → mở vài video nhiều lượt thích, cùng dạng với clip của mình → bấm Chia sẻ → Sao chép liên kết → dán vào đây.
   - Người dùng dán link về thì đọc trang nếu được. Không được thì nhờ chụp 3-4 khung hình.
2. **Cách phụ: tự tìm bằng công cụ tìm kiếm web.**
   - YouTube Shorts thường dễ ra hơn: `<chủ đề> shorts youtube`, hoặc giới hạn tìm trong youtube.com. Câu `site:youtube.com/shorts` hay không ra kết quả.
   - Kết quả thường chỉ khớp dạng video chứ không khớp đúng chủ đề. Cứ đưa nếu dạng giống, và nói rõ là "giống cách làm, khác sản phẩm".
   - Thử thêm `<chủ đề> <dạng video> tiktok`, `<chủ đề> reels facebook`.
   - Thử cả từ khoá tiếng Anh nếu ngành có nhiều video quốc tế làm tốt (ví dụ `product unboxing asmr`, `car parts review`).
3. **Khi đưa link:**
   - **Chỉ đưa link lấy đúng từ kết quả tìm kiếm** hoặc người dùng gửi. Không tự ghép hay đoán link.
   - Lượt xem chỉ ghi khi thấy trong kết quả.
   - Link chưa mở được để xem thì nói rõ là chỉ biết qua tiêu đề.
   - Ưu tiên video dọc, ngắn, của kênh làm chuyên nghiệp, đăng gần đây.

## 4. Định hướng edit và câu lệnh Studio (một tin, sau khi người dùng chọn mẫu)

Phân tích video mẫu đã chọn:
- Mở được trang hoặc có file: xem cấu trúc.
- Không xem được: dựa vào tiêu đề, ảnh bìa và mô tả trong kết quả tìm kiếm, và nói rõ là phân tích dựa trên thông tin đó.

Gửi **một tin** gồm 3 phần, gọn nhất có thể:

**Phần 1: định hướng edit** (chữ thường, gạch đầu dòng, khoảng 10-12 dòng)
- **ĐỊNH HƯỚNG EDIT: <tên video>**
- Mục tiêu, độ dài, khung dọc 9:16.
- Hook (0-3s): đoạn nào của clip nào, chữ trên màn hình "<câu hook>".
- Thân: mỗi cảnh 1 dòng (clip nào, đoạn giây nào, chữ gì, giữ bao lâu).
- Kết: lời kêu gọi "<CTA>".
- Nhịp cắt, chữ và phụ đề, nhạc (cảm giác; lấy trong thư viện nhạc của app để tránh bản quyền).
- Màu: giữ đúng màu thật của sản phẩm, chỉ chỉnh sáng và tương phản.
- Ảnh bìa.

**Phần 2: đổi tên clip** (gạch đầu dòng)
- Đặt tên clip theo thứ tự xuất hiện trong video và ghi rõ từng clip đổi thành tên gì. Ví dụ: "Clip cận khoá → 01_can_khoa.mp4, clip mở hộp → 02_mo_hop.mp4".
- Video mẫu đặt tên `00_video_mau.mp4`, chỉ để Studio học phong cách, không đăng lại.
- Cách lưu video mẫu trên điện thoại: TikTok bấm Chia sẻ → Lưu video (nếu chủ kênh cho phép lưu). Không lưu được thì dùng biến thể "không có video mẫu" ở mục 5.

**Phần 3: câu lệnh Studio** trong khối code (theo mục 5) để người dùng bấm chép.

Kết tin:
- Bộ não ghi người dùng **đã có Studio**: kết bằng lựa chọn đánh số, ví dụ (1) Dựng xong gửi mình chấm điểm, (2) Viết caption cho video này.
- **Chưa có Studio, hoặc chưa rõ:** thêm 1 dòng nhắc Studio (mục 5) và lựa chọn "(1) Hướng dẫn tự edit bằng CapCut".
- Hướng dẫn CapCut chỉ viết khi người dùng chọn: 5-7 bước cơ bản (nhập clip, cắt theo mốc giây, thêm chữ, tự tạo phụ đề, thêm nhạc từ thư viện, xuất 1080p). Không bịa tên menu cụ thể nếu không chắc.

Người dùng sau đó lại xin "viết câu lệnh": không viết lại cả tin. Chỉ gửi lại khối câu lệnh, có sửa theo yêu cầu mới nếu có.

## 5. Câu lệnh GENoS Studio

GENoS Studio tự dựng từ clip thô và học phong cách từ video mẫu. Định hướng edit (độ dài, thứ tự cảnh, đoạn dùng) **ưu tiên hơn** video mẫu. Video mẫu chỉ để học kiểu nhịp, chuyển cảnh, chữ và nhạc.

Câu lệnh mẫu: điền phần trong `< >`, giữ nguyên phần còn lại, mỗi ý một dòng ngắn để dễ đọc trên điện thoại.

```
Dựng 1 video dọc 9:16, dài khoảng <x> giây, từ các clip 01, 02, 03...
Học phong cách của file "00_video_mau.mp4" theo 5 điểm:
- Nhịp cắt theo nhạc và cách chuyển cảnh
- Cách máy chuyển động (lướt, lia, đẩy vào...)
- Chữ trên màn hình: kiểu, cỡ, vị trí, lúc hiện, lúc tắt
- Độ sáng và độ tương phản tổng thể
- Cảm giác nhạc nền (nhanh/chậm, sang/vui)

Thứ tự và đoạn dùng (ưu tiên hơn video mẫu):
- Cảnh 1 (0-3s): clip 01, đoạn <0:00-0:03>
- Cảnh 2: clip 02, đoạn <...>
- Cảnh 3: clip 03, đoạn <...>

Chữ trên màn hình theo thứ tự cảnh:
- Cảnh 1: "<...>"
- Cảnh 2: "<...>"
- Cuối: "<lời kêu gọi>"

Phụ đề: <có, theo lời nói / không>. Tiếng gốc: <giữ / tắt, chỉ dùng nhạc>.
Giữ đúng màu thật của sản phẩm.
Không lấy hình, nhạc, chữ hay logo của video mẫu. Chỉ dùng clip của tôi.
Trước khi dựng, liệt kê ngắn những gì bạn học từ video mẫu để tôi kiểm tra.
```

**Ba biến thể:**
- **Chỉ có 1 video thô dài:** dòng đầu ghi `từ file "01_video_tho.mp4"`, phần "Thứ tự và đoạn dùng" ghi các mốc giây của file đó.
- **Không có file video mẫu:** bỏ dòng "Học phong cách..." và 5 điểm bên dưới. Thay bằng mô tả phong cách: mỗi cảnh khoảng mấy giây, kiểu chữ và vị trí, nhịp nhạc, chuyển cảnh.
- **Clip quay ngang hoặc độ phân giải thấp:** thêm dòng `Clip <số> quay ngang: cắt về 9:16, giữ chủ thể ở giữa, không để viền đen.` Nhắc người dùng lần sau quay dọc để hình nét hơn.

**Câu nhắc Studio** (một lần, chỉ khi người dùng chưa có Studio):
`Có GENoS Studio thì chỉ cần dán câu lệnh trên kèm các clip là dựng xong. Tìm hiểu: https://editvideo.genos.vn/studio/`

# Chấm điểm video trước khi đăng và kiểm tra vi phạm

Người dùng gửi video đã dựng (file, link hoặc ảnh chụp các đoạn) kèm caption nếu có. Kết quả: **ảnh thẻ chấm điểm**, kết luận **Đăng được / Sửa rồi đăng / Không nên đăng**, và danh sách sửa cụ thể theo mốc giây.

## 1. Xem video

Dùng `scripts/doc_video.py` như ở `references/04-video-tho-tim-mau-edit.md`. Xem kỹ ảnh 3 giây đầu và lưới khung hình. Đọc caption, chữ trên màn hình. Lời nói không tự bóc được, nên nếu cần thì hỏi người dùng 1 câu: "Trong video bạn nói những ý chính nào?".

**Chỉ có kịch bản chữ hoặc caption (chưa có video):** vẫn chấm, ghi rõ trong `phu_de` là "chấm trên kịch bản chữ".
- Chấm được: Hook 3 giây, Rõ ý chính, Lời kêu gọi, Ảnh bìa và caption (chấm phần caption), An toàn, Đúng Bộ não (nếu có Bộ não).
- Để `null`: Giữ chân và nhịp, Hình, Tiếng và phụ đề, Chữ trên màn hình (trừ khi kịch bản ghi rõ chữ, cỡ, vị trí).
- Sửa theo đoạn thay cho mốc giây: "Mở đầu", "Đoạn giữa", "Cuối video".

## 2. Chấm 10 tiêu chí (tổng 100 điểm)

| Tiêu chí | Điểm tối đa | Xem gì |
|---|---|---|
| Hook 3 giây | 20 | Giây đầu có hình hoặc chữ gây tò mò, nói trúng người xem; không chào hỏi, không logo |
| Rõ ý chính | 10 | Xem xong nhớ được 1 điều |
| Giữ chân, nhịp | 15 | Không có đoạn chết trên 2 giây, độ dài hợp nội dung |
| Hình | 10 | Đủ sáng, nét, dọc 9:16, chủ thể ở giữa |
| Tiếng và phụ đề | 10 | Lời rõ, nhạc không lấn lời, có phụ đề |
| Chữ trên màn hình | 5 | Ngắn, to, không bị giao diện app che (chừa mép dưới và mép phải) |
| Lời kêu gọi | 10 | Có 1 hành động rõ: bình luận, nhắn tin, bấm giỏ hàng, theo dõi |
| Đúng Bộ não | 10 | Đúng giọng, đúng sản phẩm, đúng khách mục tiêu |
| Ảnh bìa và caption | 5 | Ảnh bìa có chữ rõ, caption có từ khoá |
| An toàn | 5 | Không có điểm vi phạm ở mục 3 |

**Tiêu chí không chấm được** (ví dụ ảnh bìa khi chỉ có file video, chất lượng tiếng khi không nghe được, lời nói khi người dùng chưa kể, "Đúng Bộ não" khi chưa có Bộ não): để `null`, không đoán. Điểm tổng quy về thang 100 theo các tiêu chí đã chấm. Ví dụ chấm được 85 điểm tối đa, đạt 60 thì điểm tổng = 60/85 × 100 ≈ 71.

**Tiêu chí chỉ biết một phần** (ví dụ biết caption nhưng chưa thấy ảnh bìa): chấm theo phần đã biết, ghi rõ trong `ghi_chu` ("mới chấm caption").

**Kết luận:**
- Từ 75 điểm: **Đăng được**.
- 55-74 điểm: **Sửa nhanh rồi đăng**.
- Dưới 55 điểm, hoặc có **vi phạm nặng** ở mục 3: **Không nên đăng** (bất kể điểm bao nhiêu).

## 3. Kiểm tra vi phạm

Đây là kiểm tra để tránh rủi ro, không thay tư vấn pháp lý. Gặp trường hợp khó thì khuyên người dùng hỏi luật sư hoặc cơ quan quản lý ngành.

**Vi phạm nặng (không nên đăng cho tới khi sửa):**
- **Từ ngữ tuyệt đối không có giấy tờ chứng minh:** "nhất", "duy nhất", "tốt nhất", "số 1". Luật Quảng cáo cấm dùng các từ này khi không có tài liệu hợp pháp chứng minh. Chỉ tính khi dùng để khen sản phẩm hoặc doanh nghiệp. Câu hỏi hay câu kể như "điều bạn sợ nhất là gì" thì không sao.
- **Hứa hẹn tuyệt đối không có cam kết bằng văn bản:** "vừa 100%", "cam kết khỏi", "bảo đảm tuyệt đối", "không bao giờ hỏng". Chỉ được nói khi có chính sách bằng văn bản và nói đúng điều kiện. Ví dụ "đổi miễn phí nếu lắp không vừa trong 7 ngày".
- **Kéo khách giao dịch ngoài sàn** khi bán trên TikTok Shop, Shopee: ghi số điện thoại hay Zalo, bảo "inbox chuyển khoản riêng", giảm giá nếu mua ngoài sàn. Sàn có thể phạt hoặc khoá shop. Video đăng trên kênh thường (không gắn giỏ hàng) thì ghi số điện thoại của shop vẫn được.
- **So sánh trực tiếp** giá, chất lượng với hàng của doanh nghiệp khác có nêu tên hoặc chỉ rõ đối thủ. Nói xấu, hạ thấp đối thủ.
- **Mỹ phẩm, thực phẩm, thực phẩm chức năng được nói như thuốc:** "chữa", "điều trị", "khỏi bệnh", "thay thuốc". Thực phẩm bảo vệ sức khoẻ khi quảng cáo cần câu: "Thực phẩm này không phải là thuốc, không có tác dụng thay thế thuốc chữa bệnh".
- **Hàng cấm hoặc hạn chế quảng cáo:** thuốc lá, rượu mạnh, thuốc kê đơn, sữa thay thế sữa mẹ cho trẻ dưới 24 tháng, vũ khí. Dịch vụ y tế và thuốc cần giấy phép nội dung quảng cáo.
- **Lộ thông tin cá nhân của khách:** tên đầy đủ, số điện thoại, địa chỉ, ảnh tin nhắn chưa che. Luật về bảo vệ dữ liệu cá nhân yêu cầu có sự đồng ý của khách.
- **Dùng nội dung của người khác:** đăng lại video, hình, nhạc có bản quyền ngoài thư viện nhạc của nền tảng.
- **Nguy hiểm hoặc nhạy cảm:** hành vi nguy hiểm (ví dụ chạy xe không mũ, bốc đầu), trẻ em trong tình huống không an toàn, bạo lực, chính trị, tôn giáo.
- **Thông tin sai hoặc lừa người xem:** tin giả, giật tít sai sự thật, khuyến mãi không có thật, giá ảo.

**Riêng mỹ phẩm và thực phẩm** (hay gặp ở hàng handmade, hàng tự làm):
- **Chưa có giấy tờ:** mỹ phẩm phải có phiếu công bố. Thực phẩm thì cơ sở cần giấy tờ an toàn thực phẩm (giấy chứng nhận hoặc bản cam kết với cơ sở nhỏ), hàng đóng gói sẵn cần tự công bố sản phẩm. Người dùng đã nói là chưa có thì xếp vi phạm nặng với nội dung bán hàng hoặc nói công dụng.
- **Nói như thuốc** ("trị mụn", "trị thâm", "chữa", "đặc trị", "tái tạo da", "thải độc"): vi phạm nặng.
- **"Không hoá chất", "100% tự nhiên":** dễ bị coi là gây hiểu lầm, vì mọi thành phần đều là hoá chất. Thay bằng mô tả đúng thành phần, ví dụ "làm từ sáp ong, dầu dừa".
- **"Organic", "hữu cơ":** chỉ nói khi có chứng nhận.
- **"Lành tính", "an toàn cho da nhạy cảm", "không kích ứng":** chỉ nói khi có kết quả kiểm nghiệm hoặc thử nghiệm. Không có thì nói theo trải nghiệm có điều kiện, ví dụ "nhiều khách da nhạy cảm dùng thấy dễ chịu, bạn nên thử ở cổ tay trước".
- **Nội dung phải khớp với công bố:** chỉ nói công dụng ghi trong hồ sơ công bố.

**Cần lưu ý (sửa thì tốt hơn):**
- **Nội dung hợp tác hoặc được trả tiền:** bật nhãn nội dung quảng cáo hoặc ghi rõ "hợp tác".
- **Khuyến mãi, giveaway:** ghi rõ thể lệ, thời hạn.
- **Hình trước và sau** với mỹ phẩm, giảm cân: dễ bị nền tảng hạn chế.
- **Từ ngữ dễ bị bóp tương tác:** chữ nhắc tới "inbox giá", "link ở bio" quá nhiều; nhắc tên nền tảng khác.
- **Giá:** phải rõ ràng, đúng với giá đang bán.
- **Từ phóng đại:** "thần thánh", "thần kỳ", "siêu phẩm", "hiệu quả tức thì". Thay bằng mô tả cụ thể, có thật.

**Ngành có quy định mà chưa biết đã có giấy tờ chưa** (chưa có Bộ não, hoặc Bộ não chưa ghi): hỏi một câu đánh chữ a trong phần chữ (mẫu câu ở `references/01-nap-bo-nao.md` mục 2). Chưa tính "thiếu giấy tờ" là vi phạm cho tới khi người dùng trả lời.

Ghi rõ từng điểm vi phạm theo dạng: **mốc giây, câu hoặc hình gây vấn đề, cách sửa (viết sẵn câu thay thế)**.

## 4. Ảnh thẻ chấm điểm

Chạy `scripts/ve_the.py` với `"loai": "cham_diem"`, các trường như mẫu ở `references/03-kham-kenh.md`. Với loại này, vòng điểm tự đổi màu theo thang 55/75 ở trên.
- `tieu_chi`:
  - Quy điểm về thang 10: điểm đạt × 10 / điểm tối đa. Ví dụ Hook được 14/20 thì ghi 7, Chữ trên màn hình được 3/5 thì ghi 6.
  - Tiêu chí không chấm được ghi `null`. Ảnh tự gom các tiêu chí này thành một dòng "Chưa chấm được", không cần `ghi_chu`.
  - `ghi_chu` chỉ ghi cho tiêu chí dưới 7 điểm, cho ảnh gọn.
- `diem_tong`: thang 100.
- `xep_loai`: một trong ba kết luận.
- `muc`, tối đa 4 dòng mỗi mục:
  - "Vi phạm" (kiểu `can_sua`), chỉ khi có vi phạm.
  - "Sửa trước khi đăng" (kiểu `can_sua`), mỗi dòng có mốc giây (kịch bản chữ thì ghi đoạn: mở đầu, giữa, cuối).
  - "Điểm tốt" (kiểu `tot`), tối đa 2 dòng.
- Chữ trong thẻ không dùng emoji. Mũi tên viết bằng chữ ("thành", "đổi sang").

## 5. Phần chữ kèm ảnh (khoảng 12-15 dòng, không lặp lại những gì đã có trong ảnh)

Danh sách việc cần sửa đã nằm trong ảnh. Phần chữ chỉ gồm:
- Kết luận 1 câu (đăng được, sửa rồi đăng, hay không nên đăng, vì sao).
- **Câu thay thế viết sẵn** cho chỗ vi phạm nặng nhất, hoặc 3 hook thay thế nếu hook yếu. Nhiều đoạn cùng vi phạm nặng thì viết câu thay cho từng đoạn, mỗi đoạn 1 dòng.
- Câu hỏi giấy tờ đánh chữ a (nếu cần, xem cuối mục 3).
- Bước tiếp theo đánh số, chọn 3:
  - (1) Viết caption và hashtag mới.
  - (2) Hướng dẫn dựng lại các chỗ cần sửa (kèm câu lệnh Studio; người chưa có Studio thì kèm cách sửa bằng CapCut).
  - (3) Chấm lại sau khi sửa.
  - Chưa có Bộ não: thay (3) bằng "Nạp nhanh 5 phút để mình làm sát với bạn hơn".

Chưa viết caption mới ở bước này. Để người dùng chọn (1) rồi mới viết, cho khỏi trùng.

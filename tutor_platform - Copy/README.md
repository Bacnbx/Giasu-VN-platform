# Gia Sư Kết Nối — MVP (bản giao diện cơ bản)

Ứng dụng web hỗ trợ kết nối gia sư – học viên/phụ huynh, có tích hợp AI (Anthropic Claude)
để hỗ trợ đánh giá độ phù hợp, soạn tin nhắn giới thiệu, giải thích lý thuyết và tính học phí.

## 1. Cài đặt

```bash
cd tutor_platform
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Cấu hình biến môi trường

Tạo file `.env` trong thư mục `tutor_platform/`:

```
SECRET_KEY=doi-thanh-chuoi-bi-mat-cua-ban
GOOGLE_API_KEY=AIzaSy-xxxxxxxxxxxxxxxxxxxxxxxxxx
AI_MODEL=gemini-1.5-flash
UNLOCK_CONTACT_FEE=10000
```

Lấy `GOOGLE_API_KEY` miễn phí tại: https://aistudio.google.com/app/apikey

Nếu chưa có `GOOGLE_API_KEY`, ứng dụng vẫn chạy được, chỉ riêng các tính năng AI
sẽ trả về thông báo "AI chưa được cấu hình".

## 3. Khởi tạo database & chạy

```bash
python app.py
```

Lần đầu chạy sẽ tự tạo file SQLite `tutor_platform.db` và toàn bộ bảng cần thiết.
Truy cập: http://127.0.0.1:5000

## 4. Luồng sử dụng chính

**Gia sư:**
1. Đăng ký → khai bằng cấp, mục tiêu, phương thức liên lạc, lịch dạy, học phí.
2. Vào tab "Lớp mới" → xem các bài đăng tìm gia sư đang mở.
3. Với mỗi bài đăng: nhờ AI đánh giá độ phù hợp, hoặc nhắn tin ứng tuyển trực tiếp (AI có thể soạn hộ tin giới thiệu).
4. Trao đổi trong khung chat. Khi thống nhất, cả hai bên bấm "Đồng ý chốt gia sư".
5. Sau khi cả hai xác nhận chốt, mỗi bên hoàn tất bước "mở khoá liên hệ" (mô phỏng phí nhỏ / xem quảng cáo).
6. Khi cả hai đã mở khoá → hệ thống hiện thông tin liên hệ ngoài web + tự tạo **Lớp học đã lên lịch**.
7. Trong lớp học: thêm buổi học (ngày, nội dung, bài tập), gắn link Meet/Zoom, hai bên cùng đánh dấu "đã học",
   học sinh nộp bài tập, gia sư bấm "Thông báo thu học phí" theo định kỳ dựa trên số buổi đã hoàn thành.

**Học viên / Phụ huynh:**
1. Đăng ký → khai phương thức liên lạc, môn học, lớp/cấp học, thời gian mong muốn (tự động tạo 1 tin đăng ban đầu).
2. Có thể đăng thêm tin tìm gia sư mới bất cứ lúc nào.
3. Vào tab "Chọn gia sư" để xem danh sách gia sư, mời gia sư cho một tin đăng cụ thể và nhắn tin trực tiếp.
4. Khi phù hợp, xác nhận chốt học tương tự phía gia sư.
5. Vào lớp học: xem lịch học, nộp bài tập, xác nhận đã học, xác nhận đã thanh toán học phí,
   dùng AI hỏi lý thuyết và tính tổng học phí dự kiến.

## 5. Cấu trúc thư mục

```
tutor_platform/
├── app.py            # Toàn bộ route Flask
├── config.py         # Cấu hình (secret key, DB, AI model, phí mở khoá)
├── models.py         # Models SQLAlchemy
├── ai_helper.py       # Wrapper gọi Google Gemini API
├── requirements.txt
├── templates/         # Giao diện Jinja2 + Bootstrap 5
└── static/style.css
```

## 6. Tính năng đánh giá

Sau khi lớp học có ít nhất 1 buổi được **cả gia sư và học viên cùng xác nhận "Đã học"**,
mỗi bên có thể vào lớp học → bấm "⭐ Đánh giá" để chấm điểm (1-5 sao) + nhận xét cho phía còn lại.
- Gia sư đánh giá học viên/phụ huynh, và ngược lại.
- Có thể sửa lại đánh giá đã gửi (không giới hạn số lần, mỗi lớp chỉ có 1 đánh giá/người, ghi đè khi gửi lại).
- Điểm trung bình hiển thị ở: trang "Chọn gia sư" (điểm của gia sư), trang "Lớp mới" (điểm của phụ huynh/học viên đăng bài), dashboard cá nhân, và trong từng lớp học.

## 7. Hướng phát triển tiếp theo (gợi ý)

- Thay bước "mở khoá liên hệ" bằng cổng thanh toán thật (VNPay/Momo) hoặc SDK quảng cáo thật.
- Thêm thông báo real-time (WebSocket) cho tin nhắn và nhắc lịch học.
- Cho phép nhiều học viên/nhiều gia sư trong 1 lớp (lớp nhóm).
- Thêm đánh giá/review sau mỗi lớp học.
- Phân trang & tìm kiếm/lọc nâng cao ở tab "Lớp mới" và "Chọn gia sư".

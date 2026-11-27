# Traffic Label Web

Chạy từ thư mục gốc tool.

```powershell
python -m pip install -r web/requirements.txt
python -m uvicorn web.server:app --host 127.0.0.1 --port 8765
```

Mở http://127.0.0.1:8765. Thêm ảnh, chọn lớp, tạo mask bằng SAM 3 rồi rà từng instance. Có thể đổi lớp, xóa mask và vẽ polygon bổ sung. Xuất COCO JSON giữ ID 0–10 và RLE cho mask có lỗ hoặc mảnh rời. Các ảnh gốc cần giữ riêng cùng file JSON khi chuyển sang công cụ huấn luyện. Bộ nhớ trình duyệt giữ phiên làm việc hiện tại, hãy xuất trước khi tải lại trang.

Có thể mở bằng `Mo_Traffic_Label_Web.cmd` ở thư mục gốc tool sau khi cài thư viện.

Backend tái sử dụng `src/sam3_concepts.py` và checkpoint `models/sam3`. Các thư viện model dùng chung với bản desktop. Lượt suy luận được tuần tự hóa trên máy chủ. Ảnh upload được xử lý trong bộ nhớ. Frontend hiển thị đề xuất để người dùng review. Các quy tắc người ngồi trên xe, class phương tiện và pixel chồng lấn cần được kiểm tra bằng mắt. Nút vẽ polygon bổ sung hình kín đơn giản, còn sửa biên mask chi tiết có thể tiếp tục trong trình biên tập hỗ trợ COCO.

## Google AI Studio

Trợ lý dùng Gemini để giải thích quy tắc trong guideline. Đặt `GEMINI_API_KEY` và `GEMINI_MODEL` trong môi trường của tiến trình backend hoặc secret manager của hosting. Chọn model có quyền gọi generateContent trong tài khoản của bạn. API key chỉ được đọc phía server. Câu hỏi và nội dung guideline được gửi tới Google khi bấm Hỏi Gemini.

Nhập key trên PowerShell bằng lời nhắc ẩn, rồi khởi động server trong cùng cửa sổ.

```powershell
$trafficKey = Read-Host 'Google AI Studio API key' -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $trafficKey).Password
$env:GEMINI_MODEL = Read-Host 'Tên model Gemini trong tài khoản'
python -m uvicorn web.server:app --host 127.0.0.1 --port 8765
```

Tài liệu API tham khảo https://ai.google.dev/api/generate-content.

## Triển khai cho nhóm

Chạy Python backend trên máy chủ có đủ RAM cho checkpoint SAM 3. Serve cả frontend và API cùng origin qua reverse proxy HTTPS, chuyển tiếp Host và scheme chính xác. Đặt timeout proxy phù hợp thời gian suy luận, giới hạn body upload 13 MB, giới hạn tốc độ request và số kết nối. Chạy một worker vì mỗi worker sẽ nạp riêng model vào RAM.

Đặt `WEB_ACCESS_TOKEN` trong secret manager để bật mã truy cập nhóm. Người dùng nhập mã bằng nút Mã truy cập. Muốn phục vụ công khai quy mô lớn, cần bổ sung tài khoản riêng, quota theo người dùng và hàng đợi tác vụ. Bản này phục vụ phiên gán nhãn độc lập trên mỗi trình duyệt, phù hợp chạy thử và nhóm nhỏ.

Code frontend ở `web/static`, backend ở `web/server.py`. Chưa có tài khoản hosting, domain hoặc secret của bạn trong bản triển khai này.

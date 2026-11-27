# Traffic Label · CVAT web

Website công khai ở https://traffic-label-nam-11classes.lissomevanilla16.chatgpt.site.

Bấm **Kết nối CVAT**, nhập link job dạng `https://cvat.example.com/tasks/123/jobs/456`, chọn loại token và nhập access token. PAT dùng Bearer, token API cũ dùng Token. Organization là slug của tổ chức, để trống cho workspace cá nhân. Chọn tối đa 10 ảnh theo thứ tự ảnh khả dụng trong job.

Token được giữ trong phiên trang và gửi qua backend website để gọi đúng máy chủ CVAT trong link. Tải lại trang hoặc bấm Ngắt kết nối để xóa phiên. Kết nối cần máy chủ HTTPS có tên miền và địa chỉ Internet công khai. CVAT localhost hoặc trong mạng nội bộ dùng CVAT Job Runner trên máy local.

Web tải ảnh cùng nhãn Polygon, Mask hoặc Any của job. Các vùng đã có hiển thị để đối chiếu. Vẽ polygon mới, chọn lớp rồi bấm **Lưu vùng lên CVAT** và xem lại số vùng trong hộp xác nhận. Với label Mask, vùng vừa vẽ được raster hóa thành mask RLE CVAT. Backend đọc lại annotation để xác nhận sau khi lưu và bỏ qua hình trùng khi thử lại.

Các thuộc tính của vùng mới lấy giá trị mặc định từ schema label. Mở CVAT để rà thuộc tính và chỉnh biên chi tiết. Các shape khác và track có thể xem trong trình biên tập CVAT gốc. Xuất COCO JSON trên web gồm các vùng đang hiển thị của nhóm ảnh đã tải.

Frontend trong `assets/`, API proxy trong `api.js`, cấu hình hosting trong `.openai/hosting.json`. Build bằng `python build.py`, kiểm tra API với `node test-cvat.mjs`. Bản hosted phục vụ gán nhãn thủ công và kết nối CVAT.

## Tạo mask Hackathon trên web

1. Cài checkpoint SAM 3 và thư viện theo README của Job Runner. Mở `Mo_SAM3_Hackathon_Cho_Web.cmd` trên máy bạn rồi giữ cửa sổ mở.
2. Mở Traffic Label bằng Chrome hoặc Edge. Bấm **Kết nối SAM 3 Hackathon** và nhập mã hiển thị trong cửa sổ. Nếu trình duyệt hỏi quyền kết nối ứng dụng trên máy, cấp quyền cho trang này.
3. Thêm ảnh hoặc tải job CVAT như trên. Chọn ảnh và các lớp rồi bấm **Tạo đề xuất mask**. Model chạy trên máy của bạn cùng các tối ưu dò ô tô và lọc người trong xe buýt.
4. Rà các đề xuất rồi xuất COCO JSON hoặc **Lưu vùng lên CVAT**. Với ảnh từ job, lớp phải có đúng tên trong bộ Hackathon và kiểu Mask hoặc Any. Việc lưu gửi mask đến CVAT qua API của website.

Mỗi máy dùng chức năng tạo đề xuất cần chạy backend local của chính máy đó. Website công khai vẫn mở được để gán thủ công khi backend local tắt.

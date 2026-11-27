# CVAT Job Runner

CVAT Job Runner là công cụ Windows giúp đề xuất nhãn cho ảnh 2D và point cloud 3D trong job CVAT. Model chạy trên máy của bạn. Bạn xem kết quả trước khi quyết định lưu lên CVAT.

## Traffic Label Web

[Traffic Label](https://traffic-label-nam-11classes.lissomevanilla16.chatgpt.site) hỗ trợ gán tay, xuất COCO JSON, kết nối job CVAT và chạy SAM 3 Hackathon bằng backend trên máy của bạn. Sau khi cài SAM 3 và các thư viện trong `web/requirements.txt`, mở `Mo_SAM3_Hackathon_Cho_Web.cmd`, rồi nhập mã hiện trong cửa sổ vào **Kết nối SAM 3 Hackathon**. [Hướng dẫn web](web/hosted/README.md).

## Chạy cuboid trên CVAT 3D

1. Nhập link job 3D `/tasks/123/jobs/456` hoặc link task `/tasks/123` nếu task có một job annotation. Dùng thông tin đăng nhập của máy chủ CVAT tương ứng rồi bấm **Tải nhãn từ job**. Tool tự chọn **PointPillars 3D (CVAT)**.
2. Chọn hệ tọa độ của file PCD. KITTI có x tiến, y trái. VF có x trái, y sau. LiDAR gốc nuScenes có x phải, y tiến. Chọn các lớp của job cần chạy, đặt ngưỡng score và khoảng tối đa 10 frame.
3. Bấm **Chạy xem trước**. Mở từng frame trong bản review để kiểm tra tâm, kích thước và hướng cuboid từ trên xuống. Khi đạt, bấm **Lưu lên CVAT** và xác nhận số cuboid của nhóm. Sau khi lưu, tải lại job trong CVAT để xem các Shape mới.

Job có các lớp mở rộng dùng checkpoint nuScenes của OpenMMLab. Model đề xuất **Car, Truck, Trailer, Bus, Construction_vehicle, Pedestrian, Two_wheels, Barrier** quanh cảm biến. Tool gộp lớp bicycle và motorcycle thành Two_wheels, bỏ traffic_cone và áp dụng các mốc 50/40/30 m theo guideline. Model nhận từng point cloud, nên kết quả có thể khác benchmark nuScenes dùng nhiều sweep. Ngưỡng mặc định khi tải job tám lớp là 0,30.

Checkpoint nuScenes cần có tại `models/pointpillars-nuscenes/pointpillars-f19d00a3.pth`. [Tải checkpoint chính thức](https://download.openmmlab.com/mmdetection3d/v1.0.0_models/pointpillars/hv_pointpillars_secfpn_sbn-all_4x8_2x_nus-3d/hv_pointpillars_secfpn_sbn-all_4x8_2x_nus-3d_20210826_225857-f19d00a3.pth). Với job KITTI ba lớp và hệ trục KITTI hoặc VF, tool tiếp tục dùng `models/pointpillars-kitti/epoch_160.pth` cho Car, Cyclist và Pedestrian trong vùng phía trước. Task bài nộp Day 13 yêu cầu tự vẽ theo quy định của lab. Nút lưu Job Runner xuất cuboid dạng Shape.

Sau khi clone, lấy checkpoint KITTI `pretrained/epoch_160.pth` từ nguồn khai báo bên dưới và đặt vào `models/pointpillars-kitti/epoch_160.pth`. Để chạy hai mẫu độc lập, đặt các file LiDAR, ảnh và calibration tương ứng vào `models/pointpillars-kitti/samples/val/000134.*` và `models/pointpillars-kitti/samples/test/000002.*`. Có thể tạo lại gói demo bằng `python pointpillars_cvat/build_demo.py`. [Nguồn model và mẫu KITTI](models/pointpillars-kitti/SOURCE.md).

## Chuẩn bị lần đầu

1. Tải repository về máy và mở PowerShell trong thư mục chứa `Mo_CVAT_Job_Runner.cmd`.
2. Cài Python 3.10 trở lên có Tkinter. Cài thư viện bằng lệnh sau.

   ```powershell
   python -m pip install torch "transformers>=5,<6" ultralytics opencv-python numpy Pillow
   ```

3. Chuẩn bị model theo chế độ bạn dùng.

   | Nhu cầu | Model local |
   |---|---|
   | Rectangle, Polygon, Polyline hoặc Mask theo mô tả | SAM 3 trong `models/sam3/` |
   | Skeleton người | `models/yolo11n-pose.pt`. Chế độ HumanPose 17 nhận Skeleton `person` với điểm 1–17 hoặc đủ tên COCO. Chế độ SAM 3 và Pose tiếp tục dùng cấu trúc COCO. |
   | Face Landmark 50 | MediaPipe và `models/face_landmarker.task`. Job dùng 7 Skeleton với Point ID 0–49. |
   | Chỉ Rectangle theo lớp COCO | `models/yolo11n.pt` |

Nếu cần SAM 3, xin quyền truy cập model bằng tài khoản Hugging Face rồi tải checkpoint khoảng 3,44 GB vào thư mục tool. [Trang model SAM 3](https://huggingface.co/facebook/sam3)

```powershell
python -m pip install huggingface_hub
hf auth login
hf download facebook/sam3 --exclude sam3.pt --local-dir models/sam3
```

## Lấy guideline cho job

Với **HumanPose 17 (person)**, chọn chế độ cùng tên, nạp [guideline HumanPose 17](data/Guideline_HumanPose17_CVAT_V2.md), tải nhãn rồi tick `person`. Tool ánh xạ tên điểm 1–17 hoặc các tên COCO và dùng R/L theo phía ảnh trong chế độ này. Ảnh có nhiều người được đưa vào mục cần rà để xác định người lái. Kiểm tra vị trí và Visible/Occluded/Outside của đủ 17 điểm trước khi lưu.

Nếu job có cả `person` và bảy nhóm mặt, chế độ **Face Landmark 50** cho phép chọn hai bộ cùng lượt. Guideline cần khai báo các nhãn bạn muốn chọn.

Với **Face Landmark 50**, chọn chế độ cùng tên, mở [guideline Face Landmark 50](data/Guideline_Face_Landmark50_CVAT_V2.md) và chọn đủ 7 Skeleton. Model chạy local. Khi dùng trên máy khác, cài MediaPipe vào thư mục riêng và tải checkpoint chính thức bằng PowerShell. [Tài liệu MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python)

```powershell
python -m pip install --target models/face50-runtime mediapipe==0.10.32
Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task' -OutFile 'models/face_landmarker.task'
```

Tool tạo đề xuất từ ảnh có một khuôn mặt và đưa ảnh có nhiều mặt vào mục cần rà. Kiểm tra mặt người lái, vị trí và trạng thái từng điểm trên CVAT. Annotation mặt đã có được giữ để bạn chỉnh.

Để hỗ trợ mặt nhỏ, mặt nghiêng và ảnh cabin thiếu sáng, đặt thêm model YuNet trong `models/`. Khi lượt nhận diện toàn ảnh bỏ sót mặt, tool dùng YuNet tìm mắt, mũi, miệng, căn vùng mặt từ ảnh gốc rồi tạo 50 điểm bằng MediaPipe. Tool đối chiếu vị trí hai bộ điểm để loại các kết quả lệch nhiều. Các vùng được khôi phục xuất hiện trong mục cần rà của bản review. Kết quả vẫn cần kiểm tra biên và trạng thái từng điểm, nhất là khi đeo kính hoặc bị che.

```powershell
Invoke-WebRequest 'https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx' -OutFile 'models/face_detection_yunet_2023mar.onnx'
```

Model YuNet chạy local qua OpenCV. Nếu chưa có file này, tool thử phóng các vùng ảnh để tìm lại mặt nhỏ. [Nguồn model và giấy phép YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)

Với ảnh hồng ngoại hoặc mặt bị che một phần, có thể cài thêm runtime LiteRT riêng cho bước khôi phục landmark từ vùng mặt đã xác định.

```powershell
python -m pip install --target models/face50-litert-runtime --no-deps ai-edge-litert==2.3.0
```

Tool dùng lại model landmark trong `face_landmarker.task`. Khi luồng chuẩn bỏ sót mặt, tool kiểm tra các đề xuất ROI qua vị trí mắt, mũi, miệng và độ ổn định giữa ảnh gốc với ảnh tăng tương phản. Đề xuất qua bước này được ghi **độ tin cậy thấp** trong review. Cần rà từng điểm và trạng thái Visible/Occluded/Outside, đặc biệt ở phần bị tay che hoặc phía khuất của mặt nghiêng. Có đề xuất đủ 50 điểm vẫn cần đối chiếu ảnh gốc để kiểm tra độ chính xác. [LiteRT Python](https://developers.google.com/edge/litert/migration)

- **Job đã có guideline:** Xin bản mới nhất từ người giao job hoặc người phụ trách review. Đối chiếu tên nhãn và kiểu shape với mục **Labels** của task hoặc project trên CVAT. Nếu file đã có khối `cvat-guideline` V2, có thể nạp trực tiếp.
- **Job chưa có guideline cho tool:** Tải hoặc sao chép [mẫu Markdown V2](data/Mau_Guideline_Khach_Hang_CVAT.md), lưu thành một file `.md` riêng cho job rồi điền tên nhãn, kiểu shape, mô tả và quy tắc của dự án. Nếu đã có tài liệu Word, lấy nội dung nghiệp vụ từ bản đó để điền vào mẫu. Tool cũng đọc được bảng Word có cột **CVAT shape** và **Class áp dụng**.
- **Muốn xem ví dụ đã điền:** Dùng ví dụ để tham khảo cách viết rồi đối chiếu với nhãn thật của job. [BBox và vạch đường giao thông](data/Guideline_Gan_Nhan_Giao_Thong_CVAT_V2.md) · [Semantic Segmentation](data/Guideline_Semantic_Segmentation_CVAT_V2.md)

## Cấu trúc guideline tổng quát

| Phần | Cần ghi gì |
|---|---|
| Phạm vi | Loại ảnh, đối tượng hoặc vùng cần gán, trường hợp loại trừ. |
| Nhãn và cách vẽ | Tên chính xác trên CVAT, kiểu shape, khi nào gán, cách đặt biên và ví dụ. |
| Ca dễ nhầm và checklist | Dấu hiệu để phân biệt, cách xử lý phần khuất hoặc thiếu bằng chứng, người chốt ca khó. |
| Khối `cvat-guideline` | JSON V2 gồm danh sách nhãn và thông tin model để tool điền sẵn. |

Giữ một khối `cvat-guideline` trong file. Trong `labels`, mỗi khóa là **tên nhãn chính xác trên CVAT** và mỗi nhãn có một `shape`. Các kiểu hợp lệ là `rectangle`, `polygon`, `polyline`, `mask` và `skeleton`. `sam3_prompt` là cụm mô tả đối tượng, thường viết ngắn bằng tiếng Anh. `yolo_class` là tên lớp COCO và chỉ dùng với `rectangle`. Nhãn `skeleton` dùng cấu trúc điểm trên CVAT. Bạn có thể bỏ các ngưỡng để dùng mặc định của tool.

```cvat-guideline
{
  "version": 2,
  "labels": {
    "chai_nhua": {"shape": "rectangle", "yolo_class": "bottle", "sam3_prompt": "plastic bottle"},
    "vung_nuoc_do": {"shape": "polygon", "sam3_prompt": "liquid spill on the floor"}
  }
}
```

Tool đọc cấu hình trong khối JSON. Các mô tả nghiệp vụ và checklist dùng để đối chiếu khi review. Xem cách điền từng phần và ý nghĩa các ngưỡng trong [cấu trúc guideline chi tiết](data/Cau_Truc_Guideline_Gan_Nhan.md).

## Chạy một nhóm ảnh

### Gán tag theo từng ảnh

1. Bấm **Tải nhãn từ job**, đặt **Từ ảnh** và **Đến ảnh** (tối đa 10 ảnh), rồi bấm **Gán tag ảnh**. Có thể gán tag ngay cả khi chỉ làm tag, chưa chọn shape hay model. Tool đọc từ job các nhãn kiểu Tag không có thuộc tính hoặc có một thuộc tính dạng select/radio.
2. Xem ảnh, chọn giá trị tag rồi dùng **Ảnh sau**. Các tag hiện có được điền sẵn. Với tên file đúng mẫu Day 11, tool gợi ý `camera` và `source` còn thiếu. Kiểm tra hai gợi ý này rồi chọn `timeofday` và `weather` theo ảnh. Ô trống được bỏ qua.
3. Bấm **Xem trước tag**, kiểm tra cột **Hiện tại** và **Sẽ lưu**, sau đó bấm **Lưu tag lên CVAT**. Nếu có người vừa sửa cùng một tag sang giá trị khác, mở lại **Gán tag ảnh** để xem dữ liệu mới.

### Chạy với CVAT local

1. Mở CVAT local và sao chép link job, ví dụ `http://localhost:8080/tasks/1/jobs/1`. Tool nhận HTTP/HTTPS, `localhost`, `127.0.0.1`, IPv6 và IP nội bộ như `http://192.168.1.10:8080/tasks/1/jobs/1`. Tham số xem ảnh trong link như `?frame=5` được bỏ qua khi xác định job.
2. Trong **Đăng nhập**, chọn **Tài khoản và mật khẩu** để dùng tài khoản trên CVAT local. Bạn cũng có thể chọn **Personal Access Token** hoặc **Token API (CVAT cũ)** nếu đã có đúng loại token của máy chủ đó. Mật khẩu và token chỉ được dùng trong phiên chạy tool.
3. Để trống **Organization** khi job nằm trong workspace cá nhân. Nếu job thuộc tổ chức, nhập slug của tổ chức trên CVAT local.
4. Bấm **Tải nhãn từ job**, chọn guideline và nhãn, chạy xem trước một ảnh. Kiểm tra bản review rồi bấm **Lưu lên CVAT**. Với máy chủ local/nội bộ, quyền ghi được CVAT kiểm tra theo tài khoản đăng nhập, gồm chủ task và quản trị viên.

Địa chỉ `localhost` trỏ tới máy đang chạy tool. Khi CVAT chạy trên máy khác trong mạng, dùng IP hoặc tên máy đó cùng cổng đã công bố. Máy chủ nội bộ được kết nối trực tiếp. [API đăng nhập CVAT](https://docs.cvat.ai/docs/api_sdk/sdk/reference/apis/auth-api/)

### Chọn nhãn và xem trước

1. Mở [Mo_CVAT_Job_Runner.cmd](Mo_CVAT_Job_Runner.cmd). Dán link job đầy đủ dạng `https://cvat.example.com/tasks/123/jobs/456`. Chọn cách đăng nhập và nhập thông tin của cùng máy chủ. Với workspace cá nhân, để trống **Organization**. Với job của tổ chức, nhập tên ngắn của tổ chức trên CVAT.
2. Chọn chế độ phù hợp — **SAM 3 và Pose**, **Job BBox (YOLO)**, **HumanPose 17 (person)** hoặc **Face Landmark 50**. Bấm **Chọn guideline** nếu có file, rồi bấm **Tải nhãn từ job**.
3. Tick nhãn cần chạy hoặc dùng **Chọn tất cả** để chọn các nhãn đủ cấu hình. Kiểm tra cột **Kiểu xuất** và mô tả SAM 3 hoặc lớp YOLO. Nếu đổi lựa chọn, hãy tạo lại bản xem trước.
4. Đặt **Từ ảnh** và **Đến ảnh**, tính từ 1 theo thứ tự ảnh trong job. Có thể thử `1` đến `1` trước. Mỗi lượt tối đa 10 ảnh. Bấm **Chạy xem trước** và theo dõi nhật ký. Dùng **Mở bản review** nếu trình duyệt chưa tự mở.
5. Kiểm tra nhãn, biên và các mục cần rà. Nếu đạt, bấm **Lưu lên CVAT** rồi **Mở job CVAT** để kiểm tra kết quả. Bản xem trước chỉ nằm trên máy cho đến khi bạn bấm lưu.

Kết quả xem trước nằm trong `runs/`. Giữ token, guideline nội bộ và kết quả chứa ảnh job trên máy hoặc trong nơi lưu trữ mà dự án cho phép.

## Khi gặp lỗi

| Hiện tượng | Cách kiểm tra |
|---|---|
| `401` hoặc `403` | Kiểm tra máy chủ, token, Organization và quyền trên job. Khi lưu, token cần thuộc tài khoản được giao job. |
| Không thấy nhãn hoặc sai kiểu shape | Đối chiếu tên chính xác và kiểu nhãn trong CVAT với `labels` trong guideline. |
| Chạy xem trước bị mờ | Tick ít nhất một nhãn. Điền mô tả hoặc lớp model nếu ô còn trống. |
| Bản xem trước có 0 shape | Xem nhật ký, thử một ảnh có đối tượng rõ và kiểm tra kết quả đã có trên CVAT. |

Nếu dùng biến môi trường, CSV token hoặc dòng lệnh, xem [hướng dẫn CLI](docs/README_CVAT_BBOX_AGENT.md).

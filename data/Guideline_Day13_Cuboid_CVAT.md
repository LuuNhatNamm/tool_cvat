# Guideline Lab 13 · Cuboid 3D trên CVAT

Áp dụng cho lab Day 13. Quy tắc lấy từ `docs/GUIDELINE.md`, `docs/COORDINATES.md`, `GUIDE.md`, `RULES.md` và tên nhãn trong `cvat/labels.json` của lab.

## 1. Sử dụng với tool hiện tại

File này có thể mở bằng **Chọn guideline** để tham khảo nội dung. Để chạy thử model 3D, mở **PointPillars 3D…** ở đầu cửa sổ Job Runner. Cửa sổ này dùng các lựa chọn riêng của nó.

1. Chọn **KITTI 000134** hoặc **KITTI 000002**.
2. Để **Ngưỡng score = 0.50**, giá trị khởi đầu đang có trong tool.
3. Bấm **Chạy PointPillars**, chờ model chạy trên CPU rồi xem kết quả tự mở. Dùng **Mở kết quả** để mở lại.
4. Đối chiếu số trên hộp với bảng tham số và hình nhìn từ trên. Bảng dùng hệ tọa độ VF, đơn vị mét và yaw theo độ.

Score là độ tin cậy dự đoán. Ngưỡng 0.50 chỉ phục vụ lượt xem thử. Tiêu chí chất lượng cuboid của lab nằm ở các mục tiếp theo.

Với task 3D được phép dùng đề xuất tự động, dán link job, bấm **Tải nhãn từ job** để chuyển sang **PointPillars 3D (CVAT)**, chọn hệ tọa độ của point cloud, rồi **Chạy xem trước**. Tool đọc point cloud PCD của job, tìm ba lớp `Car`, `Cyclist`, `Pedestrian` và cho lưu nhóm cuboid sau khi bạn xác nhận. Model dùng taxonomy trên CVAT và hệ trục đã chọn. File guideline này dùng để tra quy tắc khi rà.

Theo `RULES.md` của lab, cuboid trong task bài nộp do học viên tự vẽ. Dùng mẫu KITTI để tìm hiểu đầu ra model. Với task Day 13, thực hiện phần vẽ và kiểm tra dưới đây trên CVAT local.

## 2. Phạm vi và tên nhãn

Gán trên 10 frame rời được giao, trong phạm vi **50 m**, ưu tiên vật rõ trong **30 m**. Quan sát cả phía trước, hai bên và phía sau. Bỏ xe thu dữ liệu.

Tạo **Cuboid → Shape** riêng cho từng vật trên từng frame. Giữ đúng chữ hoa, chữ thường của năm tên nhãn.

| Nhãn CVAT | Đối tượng thuộc nhãn | Ca cần phân biệt |
|---|---|---|
| `Car` | Sedan, hatchback, wagon, SUV, jeep, van hoặc minivan chở người; taxi, xe cảnh sát và cấp cứu thân xe con. | Xếp bán tải và van chở hàng vào `Truck`. |
| `Truck` | Bán tải, xe tải, xe ben, đầu kéo, van chở hàng, xe công trình, rơ-moóc. | Vẽ rơ-moóc thành cuboid riêng, tách khỏi đầu kéo. |
| `Bus` | Xe buýt, xe buýt nối toa, xe khách lớn, minibus chở khách. | Phân theo chức năng chở khách. |
| `Pedestrian` | Người đi bộ mọi tư thế, gồm người đang dắt xe đạp hoặc xe máy. | Loại người trong xe, mannequin, tượng. |
| `Cyclist` | Xe đạp, xe điện, xe máy, xe tay ga hoặc xe ba bánh có người lái. Hộp bao cả người và phương tiện. | Bỏ xe hai bánh dựng bên đường khi không có người. |

## 3. Hệ tọa độ và hướng cuboid

Gốc ở tâm LiDAR trên nóc xe, đơn vị **mét**.

| Thành phần | Quy ước VF |
|---|---|
| `+x` | Sang trái xe thu dữ liệu. |
| `+y` | Ra sau xe. Phía trước là `−y`. |
| `+z` | Lên trên. Mặt đường quanh `z = −1.7 m`. |
| Tâm | `cx, cy, cz` là tâm hình học cuboid. |
| Kích thước | `l, w, h` là dài theo hướng yaw, rộng, cao. |
| Yaw | Quay quanh z, đo từ +x, ngược chiều kim đồng hồ khi nhìn từ trên. |
| Xe cùng chiều | Yaw gần **270°** khi xe hướng thẳng về phía trước. |
| Xe ngược chiều | Yaw gần **90°** khi xe hướng thẳng về phía sau. |

Căn vạch đỏ ngắn, tức **+X cục bộ của cuboid**, theo hướng di chuyển hoặc về đầu xe khi đứng yên. Với người đi bộ, dùng hướng đi hoặc hướng mặt khi đứng yên. Kiểm tra đầu, đuôi bằng ảnh camera.

## 4. Trình tự vẽ một vật

1. Tìm cụm điểm của vật trong khung 3D toàn cảnh. Đối chiếu camera để xác định nhãn và hướng.
2. Chọn đúng nhãn, vẽ **Cuboid dạng Shape**.
3. Trong **Top**, chỉnh tâm, dài, rộng và xoay yaw để hộp bám theo vật.
4. Trong **Side** và **Front**, chỉnh vị trí đứng và chiều cao. Giữ hộp đứng thẳng, chỉ xoay yaw ở Top.
5. Bao trọn điểm của vật, gồm phần chìa ra như gương, thùng và phần khuất có đủ căn cứ suy luận. Kiểm sáu mặt để tránh bao dư nền hoặc cắt mất vật.
6. Đặt đáy sát mặt đường cục bộ. Dùng `z_bottom = cz − h/2` để đọc số kiểm tra.
7. Bật **Occluded** khi có vật khác che một phần. Tiếp tục bao phần khuất suy luận được.
8. Kiểm lại Top, Side, Front và ảnh camera, rồi **Ctrl+S**.

Sai số cho phép theo guideline lab là **±5%** với Car, Bus, Truck và **±10%** với Pedestrian, Cyclist trên ba view.

## 5. Camera để đối chiếu

| Camera | Hướng nhìn |
|---|---|
| cam01, cam03 | Phía trước, cam03 là camera tele. |
| cam06 | Trước-trái. |
| cam07 | Trước-phải. |
| cam05 | Sau-trái. |
| cam08 | Sau-phải. |
| cam09 | Phía sau. |

Chọn camera theo vị trí vật trong point cloud. Vật bên cạnh và phía sau cần được đối chiếu bằng camera tương ứng.

## 6. Kích thước tham chiếu

Dùng các khoảng sau từ bảng 4.3 của lab để kiểm tra tính hợp lý. Căn hộp theo cụm điểm và hình ảnh thực tế.

| Loại | Nhãn | Dài × rộng × cao, mét |
|---|---|---|
| Sedan, hatchback | Car | 3.8–5.0 × 1.70–1.90 × 1.40–1.60 |
| SUV, minivan, van chở người | Car | 4.4–5.3 × 1.80–2.10 × 1.65–2.10 |
| Bán tải | Truck | 5.2–6.2 × 1.85–2.10 × 1.80–2.00 |
| Xe tải hộp, xe tải nhẹ | Truck | 5.5–9.0 × 2.00–2.55 × 2.40–3.50 |
| Xe tải nặng, đầu kéo | Truck | 6.0–12.0 × 2.40–2.60 × 3.00–4.00 |
| Rơ-moóc sau đầu kéo | Truck | 8.0–16.0 × 2.50–2.60 × 3.50–4.10 |
| Xe buýt thường | Bus | 10.0–12.5 × 2.50–2.60 × 3.00–3.50 |
| Người lớn | Pedestrian | 0.4–0.9 × 0.5–0.9 × 1.50–1.95 |
| Xe đạp có người | Cyclist | 1.6–1.9 × 0.50–0.70 × 1.60–1.90 |
| Xe máy có người | Cyclist | 1.8–2.3 × 0.70–0.95 × 1.40–1.80 |

## 7. Vật thưa điểm và ca chưa chắc

Theo guideline, khi thấy khoảng **15–20% thể tích cuboid**, vẽ theo bằng chứng quan sát được. Nếu ít hơn, chỉ vẽ khi ảnh camera rõ hoặc hình dạng cho phép suy luận đủ chắc. Trường hợp thiếu căn cứ, bỏ qua và ghi lại frame, vị trí, lý do để hỏi coach.

Ghi loại nghi vấn phù hợp trong báo cáo, gồm `UNCERTAIN_CLASS`, `UNCERTAIN_SCOPE`, `ATTRIBUTE_CHECK` hoặc `LOW_VISIBILITY`. Với bóng che, điểm thưa ở xa, phản xạ thấp và điểm lạ, ghi rõ phần quan sát được và giả thuyết nguyên nhân.

## 8. Tự kiểm và xuất số liệu

- [ ] Frame đầu có ít nhất 8 cuboid, mục tiêu khoảng 10. Mỗi frame còn lại có ít nhất 5, mục tiêu khoảng 6.
- [ ] Mọi cuboid có đúng một trong năm nhãn, dạng Shape, bám cụm điểm và hướng đúng.
- [ ] Đã kiểm các vật gần ở cả hai bên và phía sau.
- [ ] Car có chiều dài hợp lý và lớn hơn chiều rộng. Xe cùng chiều hướng thẳng có yaw gần 270°.
- [ ] Đáy theo mặt đường cục bộ. Giá trị quanh −1.7 m là mốc tham khảo để tìm hộp cần xem lại.
- [ ] Đã Save trên CVAT. Từ thư mục gốc lab, chạy `python scripts/lab.py sync` để cập nhật Bảng A và phiếu tự kiểm.
- [ ] Muốn xem hộp đã vẽ trên ảnh camera, chạy `python scripts/lab.py preview`.
- [ ] Đã xem từng cảnh báo selfcheck trên point cloud. Cập nhật số liệu bằng cách sửa cuboid, Save và chạy lại sync.

Theo quy định dữ liệu của lab, giữ dữ liệu VF và ảnh trên máy local, đưa ảnh chụp vào gói nộp LMS. Báo cáo dùng các ghi nhận do bạn tự quan sát và số liệu xuất từ cuboid của bạn.

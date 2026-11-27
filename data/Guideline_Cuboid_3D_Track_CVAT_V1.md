# Guideline gán nhãn Cuboid Track 3D trên CVAT

Áp dụng cho chuỗi LiDAR 32 tia và 6 camera đồng bộ tại Boston và Singapore. Mỗi chuỗi có 20 hoặc 40 frame cách nhau 0,5 giây. Kết quả bàn giao dùng **Cuboid → Track** và đúng 8 tên nhãn dưới đây.

## 1. Chọn lớp và kiểm phạm vi

| Tên nhãn CVAT | Phạm vi | Cách phân biệt |
|---|---:|---|
| `Car` | ≤ 50 m | Xe chủ yếu chở người, gồm sedan, hatchback, wagon, SUV, jeep, van chở khách, minivan, taxi, xe cảnh sát hoặc cấp cứu thân xe con. |
| `Truck` | ≤ 50 m | Xe tải, xe ben chở vật liệu, bán tải, đầu kéo và van chở hàng. Đầu kéo dùng một cuboid riêng. |
| `Trailer` | ≤ 50 m | Rơ-moóc hoặc sơ-mi rơ-moóc được kéo, kể cả rơ-moóc sau xe con. Vẽ cuboid riêng cho phần kéo theo. |
| `Bus` | ≤ 50 m | Xe buýt thường, xe buýt nối toa và xe khách lớn. |
| `Construction_vehicle` | ≤ 50 m | Máy xúc, máy ủi, xe lu, xe khoan, cần cẩu và xe chuyên dùng cho công trình. Xe tải chở đất đá vẫn là `Truck`. |
| `Pedestrian` | ≤ 40 m | Người ở mọi tư thế, gồm trẻ em và người làm việc trên đường. Bỏ người trong xe, người đang ngồi trên xe hai bánh, tượng và mannequin. |
| `Two_wheels` | ≤ 40 m | Xe máy, xe tay ga, xe đạp và xe đạp điện, kể cả xe dựng. Khi có người ngồi trên xe, một cuboid bao cả xe và người. |
| `Barrier` | ≤ 30 m | Rào tạm bằng bê tông, kim loại hoặc nhựa có nước, dùng để chuyển hướng xe hoặc người. Đặt hướng theo bề ngang rào. |

Giữ nguyên tên và chữ hoa, chữ thường. Đối chiếu camera khi cần phân biệt van chở người với van chở hàng, đầu kéo với rơ-moóc, xe tải với xe công trình hoặc rào tạm với vật cố định.

## 2. Vẽ ở keyframe rõ nhất

1. Tua cả chuỗi để tìm frame vật gần LiDAR, dày điểm và ít bị che. Tạo **Cuboid → Track** và chọn nhãn.
2. Dùng **Top** để đặt tâm ngang, chiều dài, chiều rộng và yaw. Hướng mũi tên đỏ theo hướng chuyển động hoặc về đầu xe khi đứng yên. Với Barrier, căn hướng theo bề ngang rào.
3. Dùng **Side** và **Front** để chỉnh chiều cao và đặt đáy sát mặt đường. Rà sáu mặt hộp để bao điểm LiDAR, phần chìa ra và phần khuất suy luận được.
4. Đối chiếu với camera để xác nhận lớp, đầu và đuôi. Nếu CVAT có chức năng chiếu cuboid lên camera, bật để kiểm hộp từ góc nhìn ảnh.
5. Kiểm sai số ở cả ba góc nhìn. Nhóm xe cho phép **±5%**. `Pedestrian`, `Two_wheels` và `Barrier` cho phép **±10%** so với kích thước đúng.

Khi thấy khoảng **15–20% thể tích** của vật, vẽ theo điểm, ảnh và frame lân cận. Khi thấy ít hơn, chỉ vẽ nếu các frame lân cận cung cấp đủ căn cứ để đặt cuboid và giữ đúng danh tính.

## 3. Nội suy và xử lý che khuất

- Đặt keyframe tại lúc xuất hiện, bắt đầu rẽ, giữa khúc rẽ, rẽ xong, dừng hoặc chạy lại, trước và sau đoạn khuất, và khi vật rời phạm vi.
- Dùng kích thước ở keyframe chuẩn. Trong một track, chiều dài, rộng và cao dao động tối đa **±5% mỗi chiều**. Chỉ điều chỉnh lớn hơn khi hình dạng thực tế thay đổi, chẳng hạn xe mở cửa, hạ sàn, người cúi xuống hoặc lên xe.
- Tua qua các frame nội suy. Nếu tâm trượt khỏi cụm điểm, đáy lệch hoặc yaw đổi gấp, thêm keyframe thủ công. So quỹ đạo với khoảng thời gian **0,5 giây mỗi frame**.
- Bật **Occluded** khi vật bị che nhưng vẫn nằm trong cảnh. Giữ ID và kích thước, nội suy vị trí trong đoạn che ngắn nếu vật xuất hiện lại đúng quỹ đạo.
- Bật **Outside** khi vật rời phạm vi, ra khỏi vùng quan sát hoặc không còn đủ căn cứ để theo dõi. Kết thúc track và tạo ID mới nếu vật xuất hiện lại sau đó. Chỉ chọn một trong hai trạng thái khi áp dụng.
- Tài liệu gốc ghi hai cách xử lý tại đúng **6 keyframe** bị che. Một chỗ cho giữ track đến 6 keyframe, bảng quyết định lại ghi kết thúc từ 6 frame. Ghi issue `UNCERTAIN_TRACK` để mentor chốt tại mốc này. Dưới mốc đó có thể giữ track khi chắc danh tính. Trên mốc đó, kết thúc track theo tài liệu.

## 4. Kích thước tham chiếu

Dùng bảng để kiểm tra tính hợp lý. Căn cuboid theo cụm LiDAR và ảnh camera của vật thực tế.

| Loại | Dài × rộng × cao (m) |
|---|---|
| Sedan, hatchback | 3,8–5,0 × 1,70–1,90 × 1,40–1,60 |
| SUV, minivan, van chở người | 4,4–5,3 × 1,80–2,10 × 1,65–2,10 |
| Bán tải | 5,2–6,2 × 1,85–2,10 × 1,80–2,00 |
| Xe tải nhẹ, xe tải hộp | 5,5–9,0 × 2,00–2,55 × 2,40–3,50 |
| Xe tải nặng, đầu kéo | 6,0–12,0 × 2,40–2,60 × 3,00–4,00 |
| Rơ-moóc sau đầu kéo | 8,0–16,0 × 2,50–2,60 × 3,50–4,10 |
| Rơ-moóc nhỏ | 2,0–5,0 × 1,50–2,20 × 0,80–2,50 |
| Xe buýt thường | 10,0–12,5 × 2,50–2,60 × 3,00–3,50 |
| Xe buýt nối toa | 17,0–18,5 × 2,50–2,60 × 3,00–3,40 |
| Máy xúc, cần cẩu, xe lu | 4,0–12,0 × 2,00–3,20 × 2,50–4,00 |
| Người lớn | 0,4–0,9 × 0,5–0,9 × 1,50–1,95 |
| Trẻ em | 0,3–0,6 × 0,3–0,6 × 0,90–1,40 |
| Xe đạp có người | 1,6–1,9 × 0,50–0,70 × 1,60–1,90 |
| Xe máy có người | 1,8–2,3 × 0,70–0,95 × 1,40–1,80 |
| Xe máy hoặc xe đạp dựng | 1,6–2,2 × 0,50–0,90 × 1,00–1,30 |
| Rào bê tông hoặc rào nước | 1,0–3,0 × 0,40–0,70 × 0,80–1,10 |

## 5. Xem đề xuất trong CVAT Job Runner

1. Dán link job 3D rồi bấm **Tải nhãn từ job**. Mở file Markdown này cạnh bản xem trước để tra quy tắc. Job Runner lấy tên nhãn từ job.
2. Kiểm hệ trục của file PCD. Chọn **nuScenes** cho hệ LiDAR gốc có x sang phải và y hướng tới trước. Chọn **KITTI** nếu x hướng tới trước, y sang trái, hoặc **VF** nếu x sang trái, y hướng về sau. Chọn theo file PCD mà task thực sự dùng.
3. Chọn 1–10 frame rồi bấm **Chạy xem trước**. Với job tám lớp, tool dùng checkpoint nuScenes, ánh xạ bicycle và motorcycle thành `Two_wheels` và lọc theo phạm vi từng lớp. Kiểm lại các xe thưa điểm hoặc bị che, người trên xe và hướng ngang của Barrier trước khi dùng đề xuất.
4. Với task theo tài liệu này, dùng bản xem trước để xác định vị trí cần kiểm tra rồi tạo và nội suy **Cuboid Track** trong CVAT. Nút **Lưu lên CVAT** của Job Runner hiện tạo **Shape theo từng frame**, dành cho job cho phép dùng Shape.

## 6. Tự kiểm trước khi bàn giao

- [ ] Rà lượt một theo frame. Kiểm đủ đối tượng trong phạm vi, đúng 8 tên lớp, biên sáu mặt, đáy sát đường và mũi tên đỏ đúng hướng.
- [ ] Rà lượt hai theo track. Kiểm tâm và yaw đổi mượt, kích thước ổn định, đúng ID và trạng thái.
- [ ] Ghi ca chưa chắc kèm frame, vị trí vật và câu hỏi cụ thể. Dùng `UNCERTAIN_CLASS`, `UNCERTAIN_SCOPE`, `ATTRIBUTE_CHECK`, `UNCERTAIN_TRACK` hoặc `LOW_VISIBILITY`. Đối chiếu trong nhóm rồi gửi mentor các ca cần chốt.
- [ ] Lưu trên CVAT sau khi kiểm đủ hai lượt.

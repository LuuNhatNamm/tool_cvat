# Gán nhãn phần tử đường trên CVAT · Day 11 · Road v1.0

Trong CVAT Job Runner, chọn **SAM 3 và Pose → Chọn guideline**, mở file này rồi bấm **Tải nhãn từ job**. Đặt khoảng ảnh và bấm **Gán tag ảnh** để điền bốn tag. Kiểm tra gợi ý `camera`, `source` theo tên file và chọn `timeofday`, `weather` theo ảnh. Bấm **Xem trước tag → Lưu tag lên CVAT**. Khi gán hình, chỉ tick các nhóm nhãn được giao trong bảng kế hoạch Task 1 hoặc Task 2. Rà hình đề xuất và kiểm tra thuộc tính của từng hình trong **Details** trên CVAT.

## 1. Đặt bốn tag cho từng ảnh

Mỗi tag xuất hiện đúng một lần và có thuộc tính tên `value`. Đặt `camera` trước vì hướng camera quyết định cách gán vị trí làn.

| Tag | Cách chọn `value` |
|---|---|
| `camera` | Ảnh A dùng `front`. Ảnh B đọc hậu tố tên file: `FV` → `fisheye_front`, `RV` → `fisheye_rear`, `MVL` → `fisheye_left`, `MVR` → `fisheye_right`. |
| `timeofday` | `day` ban ngày, `dusk` bình minh hoặc chạng vạng, `night` ban đêm. |
| `weather` | `clear` khi trời quang hoặc ít mây, đường khô. `overcast` khi nhiều mây, âm u nhưng khô. `rain` khi đang mưa hoặc đường ướt rõ do mưa. `fog` khi sương hoặc khói bụi hạn chế tầm nhìn. Trường hợp khác chọn `other` và ghi vào bảng ca khó. |
| `source` | Chọn `real` cho ảnh chụp BDD100K và WoodScape của lab. Giá trị `simulated` dành cho ảnh mô phỏng. |

## 2. Vẽ theo nhóm nhãn được giao

| Nhãn và hình | Quy tắc vẽ và thuộc tính |
|---|---|
| `lane` · Polyline | Vẽ từ điểm gần xe nhất còn thấy, theo tâm vệt sơn đến điểm xa nhất còn thấy. Độ lệch tối đa **5 px**. Một vạch đứt dùng một đường liên tục. Qua đoạn che ngắn, nối hai phần của cùng vạch và bật cờ **Occluded**. |
| `road_curb` · Polyline | Lần theo mép tiếp giáp giữa mặt đường và bó vỉa hoặc lề ở nơi không có vạch sơn. Vẽ từ gần ra xa. Mép ngoài có vạch sơn thì gán vạch đó là `lane`. |
| `drivable` · Polygon | Vẽ một vùng `area_type=direct` cho làn xe mình đang đi. Nếu có làn liền kề **cùng chiều** trong phạm vi được giao, vẽ polygon riêng và đặt `area_type=alternative`. Xét mặt đường khi trống nên giữ liền vùng qua xe khác, không khoét lỗ. Loại lề, vỉa hè, thân xe mình và phần phía sau cọc. Loại dải đỗ xe sát lề khỏi `direct`, kể cả khi đang trống. |
| `crosswalk` · Polygon | Vẽ **một polygon cho cả vùng sang đường**, bao từ sọc đầu đến sọc cuối và gồm cả khoảng trống giữa các sọc. |
| `traffic_light` · Rectangle | Mỗi cụm đèn cao **từ 8 px** cần một hộp sát toàn bộ vỏ, bỏ cần treo. Đặt `color` theo màu đang sáng (`red`, `yellow`, `green`), dùng `off` khi xác định đèn tắt và `unknown` khi không xác định được. Chọn `type` là `vehicle`, `pedestrian` hoặc `beacon`. |
| `traffic_sign` · Rectangle | Mỗi tấm biển cao **từ 8 px** cần một hộp sát mép tấm, bỏ cột đỡ. Tách biển phụ dưới biển chính thành hộp riêng với `group=supplementary`. Bỏ hình biển in trên xe và ảnh phản chiếu. |

**Vị trí và thuộc tính làn.** Trên camera trước hoặc sau, xác định hai vạch giới hạn làn xe mình trước: `L1` bên trái, `R1` bên phải. Hai vạch kế tiếp phía ngoài lần lượt là `L2` và `R2`. Các vị trí khác dùng `other`. Với từng vạch, điền đủ `position`, `style` (`solid` / `dashed`), `color` (`white` / `yellow` / `other`) và `kind` (`single` / `double`). Nếu vạch đôi gồm một nét liền và một nét đứt, ghi vào bảng ca khó nét đã dùng để chọn `style`.

**Hướng đèn và biển.** Đặt `facing=front` khi mặt đèn hoặc mặt biển hướng về camera, `side` khi nhìn ngang, `back` khi thấy mặt sau. Rà riêng màu của mọi đèn `front`. Cả hai loại hộp đều có ô `edge_zone`, chỉ bật cho trường hợp fisheye ở mục 3.

**Nhóm biển.** Phân theo chức năng. Trong lab, STOP, Yield và Speed Limit thuộc `prohibitory`; One Way và Keep Right thuộc `mandatory`; biển cảnh báo đường cong hoặc công trường thuộc `warning`; biển chỉ lối ra hoặc dịch vụ thuộc `information`. Dùng `supplementary` cho tấm phụ. Nếu còn phân vân, chọn nhóm gần nhất và ghi lý do; chỉ dùng `other` khi không xếp được nhóm.

## 3. Riêng cho ảnh fisheye

- Vẽ trực tiếp trên ảnh gốc. Thêm điểm ở đoạn cong, nhất là gần viền ảnh, để polyline bám theo cung trong sai số **5 px**.
- Với `fisheye_left` và `fisheye_right`, **mọi** `lane` đều mang `position=other`. Với `fisheye_front` và `fisheye_rear`, dùng vị trí theo làn đang đi khi nhận ra được.
- Loại thân xe mình và vùng viền tối khỏi phần gán nhãn. Bỏ các vạch ô đỗ khi gán `lane`.
- Giữ hộp đèn và biển thẳng theo trục ảnh, ôm sát vật thể dù các góc hộp có nền. Bật `edge_zone` khi **tâm hộp** cách tâm vòng ảnh **hơn 80% bán kính**.

## 4. Rà trước khi kết thúc ảnh

Kiểm đủ bốn tag và đúng camera. Nếu ảnh yêu cầu vẽ làn, rà đủ L1/R1 khi nhìn thấy và khi hướng camera cho phép. Kiểm chiều polyline, đoạn che, vùng direct/alternative và các biển phụ. Phóng to để tìm đèn hoặc biển cao từ 8 px bị bỏ sót trong bản xem trước. Mở **Details** sửa giá trị mặc định theo từng đối tượng, sau đó lưu bằng **Ctrl+S** trên CVAT.

## Cấu hình nạp vào Job Runner

```cvat-guideline
{
  "version": 2,
  "labels": {
    "lane": {"shape": "polyline", "sam3_prompt": "painted lane marking"},
    "road_curb": {"shape": "polyline", "sam3_prompt": "unpainted curb edge along the roadway"},
    "crosswalk": {"shape": "polygon", "sam3_prompt": "entire striped pedestrian crosswalk"},
    "drivable": {"shape": "polygon", "sam3_prompt": "drivable road surface"},
    "traffic_light": {"shape": "rectangle", "yolo_class": "traffic light", "sam3_prompt": "traffic light housing"},
    "traffic_sign": {"shape": "rectangle", "sam3_prompt": "traffic sign panel"}
  }
}
```

Quy tắc gốc nằm trong Guideline Road v1.0 trong repo lab Day 11.

## Chạy bản đã hiệu chỉnh theo task A trên CVAT local

Trong job A extra (23), B (24) hoặc B-extra (25), mở AI Tools → Detectors, chọn **Road Day 11 - A-extra & Fisheye (draft)**, giữ ánh xạ các nhãn và thuộc tính cùng tên, rồi chạy trên toàn ảnh đang mở. Rà hình và bốn tag trước khi lưu. Với ảnh đã gán, kiểm tra đề xuất trùng trước khi chấp nhận.

Trong CVAT Job Runner, chọn **SAM 3 và Pose**, nạp chính file guideline này, chọn các nhãn cần xem rồi bấm **Chạy xem trước**. Dùng **Gán tag ảnh** để rà bốn tag. Tool chỉ áp dụng gợi ý đã biên soạn khi tên và dữ liệu ảnh gốc khớp bộ Day 11.

Bản này dùng các polyline và hộp của task 22 để học đặc trưng màu sơn và gợi ý thuộc tính hộp. SAM 3 dò đèn, biển và vùng sang đường. Các đường dẫn và biên vùng được đặt theo từng cảnh trên ảnh gốc, kể cả biên thân xe fisheye. Detector trong CVAT trả lại bản nháp đã tính cho 16 ảnh này. Mỗi khi muốn tận dụng nhãn mới sửa ở task A, chạy lại hai bước compile và install trong thư mục src/road_day11.

Ở B02, rà các cụm đèn gần nhau và hướng/màu đèn. Ở B06 và B08, cần xác định có vạch dọc phân làn thực sự hay chỉ có vạch qua đường. Ở B09, kiểm tra thủ công biển hoặc đèn nhỏ. Ở B11, bỏ các đường bao ô đỗ. Rà lại vùng direct/alternative, điểm dừng của làn, cờ Occluded và dung sai 5 px.

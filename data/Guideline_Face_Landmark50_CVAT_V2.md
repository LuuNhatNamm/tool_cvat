# Guideline CVAT Face Landmark 50

## Phạm vi

Ảnh rời 1280 × 720 trong cabin. Chỉ gán khuôn mặt người lái. Nếu thấy thêm hành khách hoặc phản chiếu, vẫn chọn mặt người lái. Nếu không có mặt người lái thì để ảnh trống. Rà đủ 150 ảnh của nhóm, gồm 50 ảnh có nhãn sẵn và 100 ảnh gốc. Kiểm tra trạng thái từng điểm kể cả khi vị trí nhãn sẵn đã đúng.

## Tên Skeleton và cách đặt điểm

Trái và phải tính theo khuôn mặt nhìn trên ảnh, kể cả khi ảnh có hiệu ứng gương. Giữ nguyên tên Skeleton và Point ID 0–49 liên tục qua cả bảy nhóm. Các vòng kín đi theo chiều kim đồng hồ, bắt đầu từ điểm trái nhất.

| Skeleton | Point ID | Đường | Cách đặt |
|---|---|---|---|
| `longmaytrai` | 0–4 | Hở | Năm điểm trên bờ trên lông mày, chia đều từ đuôi ngoài (0) đến đầu trong (4). |
| `longmayphai` | 5–9 | Hở | Năm điểm trên bờ trên lông mày, chia đều từ đầu trong (5) đến đuôi ngoài (9). |
| `songmui` | 10–13 | Hở | Bốn điểm chia đều dọc sống mũi. Điểm 10 ở chỗ lõm giữa hai mắt, ngang khoé mắt trong. Điểm 13 ở chân sống mũi phía trên lỗ mũi, trước chóp mũi. |
| `mattrai` | 14–21 | Kín | 14 là khoé ngoài, 18 là khoé trong. 15–17 chạy theo mí trên từ trái sang phải. 19–21 vòng về theo mí dưới. |
| `matphai` | 22–29 | Kín | 22 là khoé trong, 26 là khoé ngoài. 23–25 chạy theo mí trên từ trái sang phải. 27–29 vòng về theo mí dưới. |
| `moingoai` | 30–41 | Kín | 30 và 36 là hai khoé. 31–35 đi theo bờ trên từ trái sang phải tại các tỷ lệ 0,18 · 0,36 · 0,50 · 0,66 · 0,84. 37–41 đi ngược lại theo bờ dưới, chia đều. 33 và 39 là hai mốc giữa. |
| `moitrong` | 42–49 | Kín | 42 và 46 là hai khoé. 43–45 theo mép trong môi trên, 47–49 vòng về theo mép trong môi dưới. Chia ở các mốc 1/4, 1/2, 3/4. 44 và 48 là hai điểm giữa. Giữ contour trong contour môi ngoài. |

Với mỗi mắt, ba điểm giữa hai khoé trên mỗi mí nằm ở vị trí 1/4, 1/2 và 3/4 chiều rộng mắt. Bám bờ mi sát ranh giới da mi và nhãn cầu. Với môi, bám ranh giới môi đỏ và da cho vòng ngoài, mép môi và khoang miệng cho vòng trong.

## Trạng thái và ngưỡng che khuất

| Trạng thái | Thuộc tính CVAT | Khi dùng |
|---|---|---|
| Visible | `Outside=0`, `Occluded=0` | Thấy trực tiếp. Sai số cho phép ±5 px. |
| Occluded | `Outside=0`, `Occluded=1` | Điểm bị che trong ảnh nhưng còn suy ra được vị trí. Sai số cho phép ±20 px. |
| Outside | `Outside=1` | Điểm ngoài ảnh hoặc không còn căn cứ để định vị. |

Dùng các thuộc tính sẵn có của điểm. `Hidden` chỉ ẩn hiển thị.

| Nhóm | Số điểm thấy để đặt đủ contour |
|---|---|
| Mỗi lông mày | Từ 3/5 |
| Sống mũi | Từ 2/4 |
| Mỗi mắt | Từ 4/8 |
| Môi ngoài | Từ 6/12 |
| Môi trong | Từ 4/8 |

Khi đạt ngưỡng, đặt đủ điểm và đánh Occluded cho phần bị che. Dưới ngưỡng, chỉ đặt đủ khi có đủ dấu hiệu để suy ra vị trí. Nếu thiếu căn cứ, đặt Outside cho cả nhóm.

## Ca khó và kiểm tra

- **Mặt nghiêng:** Rà mắt và mày phía xa. Kéo các điểm nhãn sẵn về đúng biên khi còn căn cứ. Nếu không suy ra được, đặt Outside cho nhóm đó.
- **Mắt nhắm:** Giữ đủ tám điểm và hai khoé. Các cặp mí trên và dưới có thể trùng trên khe mí. Nếu nhìn thấy khe mí, dùng Visible.
- **Miệng đóng:** Giữ tám điểm môi trong dọc đường khép môi. Các cặp 43–49, 44–48 và 45–47 có thể trùng hoặc gần trùng. Khi miệng mở, đặt 44 và 48 trước rồi chia các điểm còn lại dọc mép môi.
- **Kính, tay hoặc vô-lăng che mặt:** Dùng Visible khi vẫn thấy điểm, Occluded khi còn căn cứ ước lượng và Outside khi không thể định vị.
- **Thiếu sáng, mờ hoặc không rõ ai là người lái:** Ghi frame, nhóm điểm, vị trí và lý do vào Issue. Dùng `LOW_VISIBILITY`, `UNCERTAIN_SCOPE`, `UNCERTAIN_CLASS`, `UNCERTAIN_BOUNDARY` hoặc `ATTRIBUTE_CHECK` tùy lỗi. Thống nhất trong nhóm trước khi gửi mentor ca chưa chốt.

Rà hai lượt trước khi lưu. Với ảnh có mặt người lái, kiểm tra đủ bảy nhóm, 50 điểm có trạng thái, không nhầm trái phải, không có cạnh bắt chéo và vòng môi trong nằm trong vòng ngoài.

## Cấu hình Job Runner

Trong Job Runner, chọn **Face Landmark 50**, nạp file này, tải nhãn và bấm **Chọn tất cả**. CVAT cần đủ bảy Skeleton với Point ID 0–49 theo bảng và cạnh đã cấu hình. Tool nhận tên điểm như `0`, `point_0` hoặc `p0`.

Tool dùng MediaPipe để đề xuất vị trí và nội suy dọc đường viền. Kết quả cần kiểm tra với ảnh gốc, nhất là mặt nghiêng, mắt nhắm, miệng đóng và phần bị che. Tool đánh Outside khi điểm nằm ngoài ảnh. Trạng thái Visible, Occluded và Outside theo guideline cần người dùng rà. Nếu model nhận ra nhiều khuôn mặt, chọn người lái trên CVAT. Với frame có Skeleton mặt đã gán, ưu tiên chỉnh nhãn sẵn trên CVAT.

```cvat-guideline
{
  "version": 2,
  "labels": {
    "longmaytrai": {"shape": "skeleton"},
    "longmayphai": {"shape": "skeleton"},
    "songmui": {"shape": "skeleton"},
    "mattrai": {"shape": "skeleton"},
    "matphai": {"shape": "skeleton"},
    "moingoai": {"shape": "skeleton"},
    "moitrong": {"shape": "skeleton"}
  }
}
```

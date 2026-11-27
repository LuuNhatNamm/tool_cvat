# Guideline CVAT HumanPose 17

## Phạm vi

Ảnh rời 960 × 540 trong cabin. Với ảnh có người lái, gán một Skeleton `person_vf17` với 17 điểm con đã cấu hình trên CVAT. Bỏ qua hành khách. Để ảnh trống nếu không có người lái. Rà toàn bộ ảnh của job, kể cả ảnh có nhãn sẵn và ảnh chưa có nhãn.

## Tên nhãn và quy tắc trái phải

Nhãn cha trên job này là `person_vf17`, kiểu Skeleton. Giữ nguyên tên nhãn và các điểm con đã cấu hình trên CVAT.

Giữ nguyên `person_vf17` và 17 sublabel của job. **R nằm bên phải ảnh và L nằm bên trái ảnh**, kể cả khi người lái vặn mình, quay lưng hoặc ảnh xoay 90°. Các số chẵn 2–16 là R và các số lẻ 3–17 là L. Quy ước dựa vào phía trên ảnh.

| Điểm | ID R / L | Vị trí |
|---|---|---|
| Nose | 1 | Chóp mũi, kể cả khi mặt nghiêng. |
| Eye | 2 / 3 | Tâm đồng tử. Mắt nhắm dùng tâm khe mí. |
| Ear | 4 / 5 | Vị trí ống tai. Nếu tóc che, đánh Occluded khi còn căn cứ. |
| Shoulder | 6 / 7 | Tâm khớp vai tại điểm xoay cánh tay. |
| Elbow | 8 / 9 | Tâm khớp khuỷu. |
| Wrist | 10 / 11 | Tâm khớp ở nếp gấp cổ tay, kể cả khi tay đặt trên vô-lăng. |
| Hip | 12 / 13 | Tâm khớp háng. Dựa vào khớp thay vì đường viền hông hoặc cạp quần. |
| Knee | 14 / 15 | Tâm khớp gối ở giữa xương bánh chè. |
| Ankle | 16 / 17 | Tâm khớp cổ chân ngang mắt cá. |

## Trạng thái từng khớp

| Trạng thái | Thuộc tính CVAT | Khi dùng |
|---|---|---|
| Visible | `Outside=0`, `Occluded=0` | Nhìn thấy trực tiếp. Sai số cho phép ±5 px. |
| Occluded | `Outside=0`, `Occluded=1` | Khớp bị che nhưng còn trong ảnh và có thể ước lượng từ các khớp kề, tư thế và tỷ lệ cơ thể. Sai số cho phép ±20 px. |
| Outside | `Outside=1` | Khớp ngoài ảnh hoặc không đủ căn cứ để định vị. |

Dùng các thuộc tính sẵn có của điểm. `Hidden` chỉ ẩn hiển thị.

## Ca khó và kiểm tra

- **Nhãn sẵn bị lệch:** Chỉnh vị trí từng khớp rồi rà lại trạng thái. Hai khớp Visible trùng tọa độ cần tách hoặc đổi trạng thái nếu một điểm thực tế bị che.
- **Ghế, dây an toàn, vô-lăng hoặc chính cơ thể che khớp:** Xem chuỗi khớp kề. Chỉ ước lượng khi còn dấu hiệu đủ rõ.
- **Người lái quay lưng hoặc vặn mình:** Áp dụng R/L theo ảnh. Rà chuỗi vai–khuỷu–cổ tay và hông–gối–cổ chân của từng phía.
- **Không rõ vị trí, trạng thái hoặc ai đang lái:** Ghi frame, khớp, vị trí và lý do vào Issue. Dùng `UNCERTAIN_CLASS`, `UNCERTAIN_BOUNDARY`, `UNCERTAIN_SCOPE`, `ATTRIBUTE_CHECK` hoặc `LOW_VISIBILITY`. Thống nhất trong nhóm trước khi đưa ca chưa chốt cho mentor.

Rà hai lượt trước khi lưu. Kiểm tra đúng một Skeleton cho người lái, đủ 17 điểm, mỗi điểm có trạng thái, R/L đúng phía ảnh và các chuỗi khớp không bị nối sang phía kia.

## Cấu hình Job Runner

Chọn chế độ **HumanPose 17 (person)**, nạp file này, tải nhãn từ job và tick Skeleton `person_vf17`. Tool dùng YOLO Pose local để tạo đủ 17 điểm. Điểm con của job có thể mang tên `1`–`17`, `point_1`–`point_17`, `kp_1`–`kp_17` hoặc đủ 17 tên COCO như `nose`, `left_shoulder`. Tool ánh xạ theo tên điểm và giữ ID cùng cạnh sẵn có trên CVAT.

Trong chế độ này, R/L được sắp theo phía ảnh. Điểm số chẵn là R, điểm số lẻ từ 3 là L. Với tên COCO, `right_*` được dùng cho phía phải ảnh và `left_*` cho phía trái ảnh. Rà kỹ chuỗi khớp khi người vặn mình, tay chân bắt chéo hoặc ảnh xoay.

Tool tạo đề xuất khi model tìm thấy một người. Ảnh có nhiều người được ghi vào mục cần rà để bạn xác định người lái. Khi chưa phát hiện người, kiểm tra ảnh gốc. Điểm có độ tin cậy dưới 0,5 hoặc ngoài ảnh được để Outside. Bạn cần rà lại Visible, Occluded, Outside và nội suy điểm khuất theo guideline. Skeleton `person_vf17` đã có trên frame được ưu tiên để bạn chỉnh.

Nếu một job có cả mặt 50 điểm và `person_vf17`, chế độ **Face Landmark 50** có thể chạy hai bộ khi bạn chọn đủ bảy nhóm mặt cùng `person_vf17`. Guideline dùng cho lượt đó cần khai báo đủ các nhãn được chọn trong khối V2.

```cvat-guideline
{
  "version": 2,
  "labels": {
    "person_vf17": {"shape": "skeleton"}
  }
}
```

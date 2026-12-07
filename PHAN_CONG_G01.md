# Phân công nhóm G01 · Day 21 DMS

| Thành viên | Phần việc | Tệp bàn giao |
| --- | --- | --- |
| **Hòa** | Gom bản xuất, chạy script QC, xem lại flag, phân xử bất đồng và viết báo cáo. | Báo cáo `before` và `after`, `review_log.csv`, `agreement.json`, phiếu và quyết định QC, `report.md`. |
| **Phúc** | Gán trạng thái và sự kiện cho video `c1`, gán 50 điểm trên 4 ảnh của `c1`. | 2 ZIP `before` và 2 ZIP `after`. |
| **Phách** | Gán trạng thái và sự kiện cho video `c2`, gán 50 điểm trên 4 ảnh của `c2`. | 2 ZIP `before` và 2 ZIP `after`. |
| **Mạnh** | Gán trạng thái và sự kiện cho video `c3`, gán 50 điểm trên 4 ảnh của `c3`. | 2 ZIP `before` và 2 ZIP `after`. |
| **Vượng** | Gán độc lập video `c1` và 3 ảnh mô phỏng của `c1`. Tạo bản gán bằng `--clips c1 --replica 2`. | 2 ZIP `overlap` có tên task đuôi `-r2`. |

## Thứ tự làm việc

1. **Tạo task và gán nhãn.** Phúc, Phách và Mạnh mỗi người tạo một task video và một task landmark cho clip của mình. Mỗi task landmark chính có 3 ảnh mô phỏng và 1 ảnh LaPa. Vượng làm trên bản `-r2` và giữ kết quả độc lập đến khi Hòa đo đồng thuận.
2. **Bàn giao lượt đầu.** Phúc, Phách và Mạnh xuất mỗi người 2 ZIP chỉ chứa nhãn, giữ tên theo task. Hòa gom đủ 6 ZIP vào `exports/before/`, chạy `normalize` và `check`, rồi ghi quyết định và bằng chứng cho ít nhất 3 flag vào `qc/review_log.csv`.
3. **Sửa và xuất lại.** Hòa gửi flag theo clip, frame hoặc tên ảnh. Người phụ trách xem lại trên CVAT, sửa lỗi đã xác nhận và gửi 2 ZIP mới. Hòa gom đủ 6 ZIP vào `exports/after/` rồi chạy lại `normalize` và `check`.
4. **Đo đồng thuận và chốt QC.** Vượng gửi 2 ZIP `-r2`. Hòa chuẩn hóa bản overlap và chạy `compare --intersect`. Sau khi đo, Phúc và Vượng cùng giải thích các điểm bất đồng để Hòa phân xử, điền phiếu QC và ghi quyết định **Release / Hold / Rework** trong báo cáo.

[Hướng dẫn lab và các lệnh QC](STUDENT_LAB.md) · [Danh sách tệp cần nộp](SUBMISSION.md)

# Bonus Extensions — Bonus A (Geometry) & Bonus C (Eye Signal)

Hai checker **chỉ đọc** tuân thủ giao diện [`dms_lab.student_extensions.protocol.Extension`](../../dms_lab/student_extensions/protocol.py), sử dụng tiền tố luật `X_*` và không tự động sửa nhãn.

---

## 1. Tài liệu kỹ thuật tham khảo

1. **Soukupová, T., & Čech, J. (2016).** *Real-Time Eye Blink Detection using Facial Landmarks.* CVWW 2016. — Cơ sở công thức Eye Aspect Ratio (EAR) 6 điểm bất biến tỷ lệ và ngưỡng phân biệt trạng thái mở/nhắm mắt (dùng đúng ánh xạ `config/skeleton50.yaml → ear`).
2. **PERCLOS Review (2023).** *PMC10108649* (trích dẫn tại `STUDENT_LAB.md` §9). — Quy định chặt mẫu số quan sát hợp lệ và cảnh báo giới hạn cửa sổ thời gian (clip 16 giây không thể suy diễn thành chuẩn PERCLOS 60 giây P80).
3. **Computational Geometry (O'Rourke / de Berg et al.).** — Giao cắt đoạn thẳng thực sự (*strictly proper segment intersection*) qua tích có hướng để phân biệt cạnh cắt chéo (T07) với cạnh trùng thẳng hàng / chạm đỉnh khi nhắm mắt hoặc khép môi (T06); kiểm tra điểm nằm trong đa giác (*ray-casting* + khoảng cách tới biên chuẩn hóa theo kích thước môi).
4. **CVAT Skeletons & Schema `bai3-v1+lab-v1.1`** (`config/skeleton50.yaml`, `STUDENT_LAB.md` §4.3).

---

## 2. Thiết kế & Luật kiểm tra (`X_*`)

### Bonus A · `submission/bonus/geometry_checker.py` (`bonus_a_geometry`)
Toàn bộ ngưỡng đều chuẩn hóa theo đường chéo face box hoặc biên độ cụm (tuyệt đối **không** dùng ngưỡng pixel cố định), và bỏ qua điểm `visibility == "outside"` hoặc tọa độ rỗng:

- `X_GEO_SELF_INTERSECT` (`error`): Kiểm tra mọi cặp cạnh không kề nhau trong 4 cụm khép kín (`mattrai`, `matphai`, `moingoai`, `moitrong`). Chỉ bắt giao cắt thực sự (`min(|cross|) > 1e-5 * span^2`), cho phép trùng đoạn thẳng hàng và chạm đỉnh khi mắt nhắm / môi khép (T06).
- `X_GEO_ID_ORDER` (`error`): Chiếu tọa độ lên vector đơn vị từ điểm đầu tới điểm cuối của từng chuỗi mở/nửa viền để phát hiện đảo ID ngay cả khi các điểm nằm thẳng hàng (ví dụ mắt nhắm nhưng đảo p15 ↔ p17); kiểm tra chiều trái→phải / trên→dưới của chuỗi và phát hiện đổi chỗ trái/phải giữa `mattrai`–`matphai` hoặc `longmaytrai`–`longmayphai`.
- `X_GEO_INNER_OUTSIDE_OUTER` (`error`): Khi đủ 12 điểm `moingoai` (30–41) hợp lệ, kiểm tra từng điểm `moitrong` (42–49) với vùng dung sai biên `0.025 * lip_span` (bảo vệ môi khép dẹt) kết hợp *ray-casting* và kiểm tra đa giác suy biến (T08).

### Bonus C · `submission/bonus/eye_signal_checker.py` (`bonus_c_eye_signal`)
- `compute_eye_ear(...) -> float | None`: Tính EAR 6 điểm theo `cfg.skeleton_raw["ear"]`. Trả về `None` (không hợp lệ) khi thiếu điểm, có điểm `occluded`/`outside` (T18), hoặc khoảng cách hai khóe mắt suy biến (`w <= 1e-6` hoặc `< 3%` đường chéo mặt).
- `compute_perclos_proxy(...) -> dict`: Chỉ tính trên các frame quan sát được (`visible_track == "1"` và `eye in {open, half, closed}`). Khi `coverage < 80%` trả về `status="insufficient"`, `perclos_proxy=None` (T19), luôn kèm cảnh báo cửa sổ 16s không tương đương PERCLOS 60s.
- Luật phát cờ (`severity = review`):
  - `X_EYE_EAR_MISMATCH`: Mâu thuẫn rõ giữa EAR hợp lệ và nhãn (`closed` với `EAR >= 0.28`, hoặc `open` với `EAR <= 0.12`).
  - `X_EYE_PERCLOS_INSUFFICIENT`: Coverage mắt quan sát được của clip `< 80%`.
  - `X_EYE_PERCLOS_CONFLICT`: Có event `eyes_closed` đã xác nhận nhưng `closed_frames == 0`, hoặc `perclos_proxy >= 0.15` có đoạn nhắm liên tục $\ge 16$ frame mà không có event `eyes_closed`.

---

## 3. Lệnh chạy lại & Kiểm thử

```powershell
# Chạy unit test cho Bonus A & C
.venv\Scripts\python.exe -m pytest submission/bonus/tests -q

# Chạy benchmark đối chứng valid vs invalid + kiểm tra trên fixtures/demo của repo
.venv\Scripts\python.exe submission/bonus/run_experiments.py

# Chạy qua runner chuẩn của dms_lab (trên dữ liệu nhóm sau bước normalize)
.venv\Scripts\python.exe -m dms_lab.student_extensions.run --module submission.bonus.geometry_checker --input work/after --out reports/x_geo_after
.venv\Scripts\python.exe -m dms_lab.student_extensions.run --module submission.bonus.eye_signal_checker --input work/after --out reports/x_eye_after
```

---

## 4. Kết quả thực nghiệm (đo thực tế)

Kết quả chi tiết được lưu tự động tại [benchmark_report.md](results/benchmark_report.md) và [benchmark_summary.json](results/benchmark_summary.json):

- **Unit tests (`pytest submission/bonus/tests -q`):** `18 passed in 0.15s`.
- **Tập đối chứng có kiểm soát (Controlled Benchmark):**
  - `bonus_a_geometry`: **16** ca (8 ca hợp lệ khó gồm T05/T06/0.5x/3.0x/nghiêng 20° + 8 ca lỗi T07/T08/đảo ID/đảo trái-phải) → `TP=8, FP=0, FN=0, TN=8` (**Precision = 1.000, Recall = 1.000, F1 = 1.000**, `5.54 ms`).
  - `bonus_c_eye_signal`: **13** ca (7 ca hợp lệ gồm `half`, `occluded` T18, mẫu số suy biến T18, coverage 85%, chớp mắt ngắn + 6 ca lỗi EAR/coverage/PERCLOS) → `TP=6, FP=0, FN=0, TN=7` (**Precision = 1.000, Recall = 1.000, F1 = 1.000**, `0.74 ms`).
- **Đánh giá trên dữ liệu sẵn có của repo (`fixtures/public/{clean,corrupt}`, `demo/offline/{before,after}`):** `0` cờ trên cả 4 tập (các lỗi trong `fixtures/public/corrupt` là thiếu điểm/NaN đã do luật nền `MISSING_POINT_ID` / `INVALID_COORD` xử lý, không trùng lặp hoặc báo nhầm sang Bonus A/C).
- **Đánh giá thực tế trên dữ liệu hoàn chỉnh của nhóm G01 (`submission/normalized`: `1440` frames, `600` landmarks, `12` ảnh):**
  - `geometry_checker` (`submission.bonus.geometry_checker`): **`0` cờ** trên toàn bộ 12 ảnh (gồm cả 3 ảnh LaPa quay nghiêng/kính râm/biểu cảm và `g01-c3_f00170.png` có 8 điểm `mattrai` `occluded`).
  - `eye_signal_checker` (`submission.bonus.eye_signal_checker`): **`0` cờ** trên 3 clip và 12 ảnh; bỏ qua đúng các mắt bị che (`EAR = None` trên `g01-c3_f00170` mắt trái, `g01-c3_f00217` hai mắt, `g01-c1r` mắt phải, `g01-c2r` hai mắt) và tính PERCLOS proxy đạt coverage hợp lệ `>= 80%` (`g01-c1`: `9.96%`, cov `98.33%`; `g01-c2`: `0.85%`, cov `98.33%`; `g01-c3`: `3.44%`, cov `90.83%`).

---

## 5. Phân tích False Positive / False Negative & Giới hạn

- **Nguồn False Positive (FP) tiềm ẩn:**
  - *Bonus A:* Góc quay đầu rất gắt (yaw lớn làm cung môi trên che khuất góc miệng, hoặc roll > 90° làm đảo hướng trục ảnh), hoặc sai lệch tay đặt điểm môi trong vượt `0.025 * lip_span` khi môi mím rất mảnh.
  - *Bonus C:* Đặc điểm giải phẫu mắt tự nhiên hẹp hoặc góc camera chúc xuống khiến `open` có EAR xấp xỉ `0.12`. Trong quá trình xây dựng benchmark thực tế, ca thử `eye_valid_degenerate_corner_skip_T18` ban đầu từng phát sinh `FP` do chỉ làm suy biến một bên mắt và thiếu event `eyes_closed` đi kèm — nhắc nhở rằng `X_EYE_EAR_MISMATCH` và `X_EYE_PERCLOS_CONFLICT` kiểm tra độc lập từng mắt và từng tầng dữ liệu.
- **Nguồn False Negative (FN) tiềm ẩn:**
  - *Bonus A:* Lỗi đặt sai vị trí nhỏ không làm đảo thứ tự chiếu theo trục và không cắt chéo cạnh vẫn lọt qua kiểm tra hình học (cần kiểm bằng đối chiếu nhãn / khoảng dung sai ±5 px).
  - *Bonus C:* Vùng xám `0.12 < EAR < 0.28` và trạng thái `half` cố ý không gắn cờ mâu thuẫn để tránh FP; các điểm `occluded`/`outside` bắt buộc trả `EAR = None` nên không thể phát hiện lỗi state bằng EAR khi mắt bị che.
- **Giới hạn:** Kết quả đối chứng trên bộ tổng hợp đạt Precision/Recall = 1.0 chỉ phản ánh bộ ca kiểm thử thiết kế sẵn; hiệu năng trên dữ liệu gán tay thực tế của nhóm (đặc biệt 3 ảnh LaPa quay nghiêng/biểu cảm mạnh) sẽ được ghi nhận bổ sung sau khi nhóm xuất ZIP hoàn chỉnh.

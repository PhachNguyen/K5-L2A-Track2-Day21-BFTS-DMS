# Báo cáo QC & Phân xử Nhóm G01 — Day 21 DMS

**Phiên bản:** `CVAT 2.75.0, dms_lab 1.1.0, guideline dms-lab-v1.1` · **Mã nhóm:** `day21-g01` (`driver_id = drv-g01`)

---

## 1. Phạm vi dữ liệu & Đảm bảo quyền riêng tư

Gói `day21-g01` gồm 3 video tổng hợp 16 giây chuẩn CFR 30 fps (`480` frame/clip) và 12 ảnh landmark (`9` ảnh tổng hợp ca khó + `3` ảnh mặt người thật từ tập công khai LaPa):

| Clip / Ảnh | Modality | Kịch bản | Quy mô gán nhãn | Ghi chú kiểm định |
|---|---|---|---|---|
| `g01-c1` | `synthetic_rgb` | `fatigue` | `480` frames + `3` ảnh (`f00024, f00143, f00292`) | Có bản gán độc lập `-r2` bởi Vượng |
| `g01-c2` | `simulated_gray` | `distraction` | `480` frames (`472` visible, `8` outside) + `3` ảnh | Ảnh xám mô phỏng, **không phải** cảm biến NIR |
| `g01-c3` | `synthetic_rgb` | `occlusion` | `480` frames + `3` ảnh (`f00095, f00170, f00217`) | Nhiều pha che tay, khẩu trang, kính râm |
| `g01-c1r / c2r / c3r` | `rgb` (LaPa) | `pose` / `occlusion` / `expression` | `3` ảnh thật (`150` điểm) | Gán đúng tâm mặt chỉ định; không commit ảnh |

Trước khi chuẩn hóa, toàn bộ 14 ZIP (`6 before + 6 after + 2 overlap`) được kiểm tra bằng `qc/g01_workflow.py sanitize-zips`: không chứa ảnh/video, và đã xóa sạch `<username>` cùng `<email>` trong `<owner>` của 4 ZIP (2 `before` + 2 `after`) xuất từ máy Mạnh.

---

## 2. Số liệu kiểm định Before / After (Mẫu số tách riêng từng tầng)

Theo quy tắc §7.2 (`dms_lab/qc.py`), mẫu số từng tầng được tính độc lập (không cộng gộp frame, điểm landmark và event):

| Tầng kiểm định | Mẫu số Before (`n`) | Lỗi xác nhận Before | Tỷ lệ Before | Mẫu số After (`n`) | Lỗi xác nhận After | Tỷ lệ After |
|---|---:|---:|---:|---:|---:|---:|
| Tầng A — State frames (`A_state_frames`) | `1432` | `0` | `0.00%` | `1432` | `0` | `0.00%` |
| Tầng A — Landmark points (`A_landmark_points`) | `600` | `27` | `4.50%` | `600` | `0` | `0.00%` |
| Tầng B — Events (`B_events`) | `5` | `1` | `20.00%` | `4` | `0` | `0.00%` |

* **Chuyển biến cờ tự động (`dms_lab check`):**
  * **Before (`reports/before/summary.json`):** `8` flags (`0 blocker, 1 error, 7 review`: `EVENT_DURATION` 2, `OUTSIDE_REASON` 3, `VISIBILITY_MIN` 3).
  * **After (`reports/after/summary.json`):** `2` flags (`0 blocker, 0 error, 2 review`), giảm 6/8 cờ nhờ sửa đúng nguyên nhân gốc.
* **Tổng hợp phân xử 8 flag trong `qc/review_log.csv`:**
  1. `EVENT_DURATION-61211d4d34` (`g01-c3` `f15..29`, **fixed**): Mạnh kiểm tra `f14` và `f30` đều là `eye=half`, đoạn nhắm chỉ `15` frame (`< 16`), đã sửa `eyes_closed_event=false` ở `after` (số event từ `5` → `4`).
  2. `OUTSIDE_REASON-00d54476b4` (`g01-c3_f00170.png` `mattrai`, **fixed**): Tay che mắt trái nhưng đặt `outside` + `none`; Mạnh ước lượng tọa độ chuyển sang `8 occluded + visibility_reason=hand` (cùng `moingoai p30 -> hand`).
  3. `OUTSIDE_REASON-30e1423135`, `OUTSIDE_REASON-878705b284` và hai cờ hệ quả `VISIBILITY_MIN-d59c4836c1`, `VISIBILITY_MIN-e11b08682f` (`g01-c3_f00217.png`, **fixed**): Cụm `mattrai` và `matphai` sau kính râm đặt `outside` nhưng thiếu lý do; bổ sung `visibility_reason=sunglasses` làm cả 4 cờ tự hết (chỉ đếm 2 cụm lỗi gốc = 16 điểm).
  4. `EVENT_DURATION-af1e991e14` (`g01-c1` `f468..479`, **false_positive**): 12 frame `closed` chạm biên kết thúc clip (`partial_end=1`), đã đặt `true + review_reason=partial_event + can_review=true` đúng §4.2 nên công cụ ghi `pending` hợp lệ.
  5. `VISIBILITY_MIN-bac52473f4` (`g01-c3_f00170.png` `mattrai`, **false_positive**): Sau khi Mạnh chuyển sang `8 occluded + visibility_reason=hand`, ước lượng theo đối xứng khuôn mặt là hợp lệ theo §4.3.
  * *(Sửa bổ sung ngoài cờ tự động)*: Trên ảnh LaPa `g01-c1r`, Phúc cập nhật `visibility_reason` từ `none` → `pose` cho `p4` (`longmaytrai`) và `p9` (`longmayphai`).

---

## 3. Các ca khó & Quy chuẩn xử lý

* **Bất đối xứng mắt & trường `unknown`:** Trên `g01-c1` `f140..147` (`eye_left=closed`, `eye_right=open`), đặt `eye=unknown`, `review_reason=asymmetric`, `can_review=true` thay vì đoán.
* **Bẫy ngưỡng sự kiện 15/16 và 29/30 frame:** `g01-c1` (`yawn` 29f `f331..359`), `g01-c2` (`phone` 29f `f267..295`), và `g01-c3` (`eyes_closed` 15f `f15..29` sau khi sửa) đều giữ event `false` vì chưa đủ ngưỡng `>= 30f` / `>= 16f` ở 30 fps.
* **Track ra ngoài khung hình & ảnh LaPa:** `g01-c2` `f118..125` đặt `outside` không kéo nhãn qua; 3 ảnh LaPa đều chọn đúng mặt theo bảng tâm chỉ định (sai lệch tâm box: `c1r` `15.8 px`, `c2r` `42.4 px`, `c3r` `7.4 px`).

---

## 4. Đồng thuận độc lập (`g01-c1` vs `g01-c1-r2`) & Phân xử

Số liệu từ `qc/agreement.json` (`compare --intersect` giữa `work/after` của Phúc và `work/overlap` của Vượng) đo **độ đồng thuận giữa hai người gán**, **không phải độ chính xác (accuracy)** so với đáp án gốc:

* **Events:** `TP = 2, FP = 0, FN = 0, F1 = 1.0`, `boundary_violations = 0` (`18..33` và `278..293` đều đạt `tIoU = 1.0`; `468..479` được loại trừ dưới dạng `pending` ở cả hai bên).
* **States (`480` frames):** `frame_error_rate = 0.01875` (`471/480` frame khớp hoàn toàn trên 9 trường chính; `eye` `cohen_kappa = 0.9929`).
* **Landmarks (`150` điểm trên 3 ảnh mô phỏng `c1`):** `missing = 0, status_errors = 0`, `148/150` điểm trong dung sai ±5 px (`point_error_rate = 0.0133`, `NME = 0.00777`).

**Quyết định phân xử của Hòa (Reviewer/Adjudicator):**
1. **Frames `140..147` (`eyes_closed_event`: Phúc `unknown` vs Vượng `false`):** Giữ bản **`unknown`** của Phúc làm chuẩn theo câu chữ §4.2 (khi trường tổng hợp `eye=unknown` thì không xác nhận event), đồng thời ghi nhận lập luận hợp lý của Vượng (mắt phải đang `open` và chuỗi chỉ 8 frame).
2. **Frame `36` (`eye`: Phúc `open` vs Vượng `half`) và `f278..293` (`can_review`: Phúc `false` vs Vượng `true`):** Giữ bản Phúc (`f36` là khung chuyển tiếp sau khi kết thúc event `18..33`; `f278..293` rõ mắt nhắm 16f không cần gắn `can_review`).
3. **Hai điểm landmark lệch nhẹ (`f00143 p22` `dx = 6.63 px`; `f00024 p7` `dy = 5.07 px`):** Chấp nhận vị trí góc mắt trong/lông mày của bản chuẩn `c1` (`NME < 0.008`, sai lệch ranh giới cận 5 px trên ảnh 640×480).

---

## 5. Quyết định QC cuối cùng (`qc/qc_summary.json`)

* **Before:** **`Rework (batch)`** — tầng `B_events` có tỷ lệ lỗi xác nhận `1/5 = 20.0% > 10%` (tầng `A_landmark_points` `4.5%`, `A_state_frames` `0.0%`).
* **After:** **`Release`** — cả 3 tầng đạt `0.0% <= 5%` (`A_state_frames: 0/1432`, `A_landmark_points: 0/600`, `B_events: 0/4`), đủ 6/6 ZIP sạch PII, 0 blocker/error, đã hoàn tất `review_log.csv` (8/8 flag), `qc_form.csv` (54/54 mục) và phân xử `c1` vs `c1-r2`.
* **Giới hạn kết luận:** Quyết định `Release` chỉ có giá trị trên mẫu kiểm tra của nhóm G01 theo `dms-lab-v1.1`, **không phải** chứng nhận đạt chuẩn sản phẩm hay Euro NCAP.

---

## 6. Hạn chế & Kết quả Bonus A / C trên dữ liệu thật của nhóm

* **Hạn chế:** Dữ liệu video tổng hợp không phản ánh nhiễu quang học/hồng ngoại của camera NIR thật; clip `16s` quá ngắn để đánh giá PERCLOS 60s P80; checker cơ sở không chấm accuracy với gold (trừ đối chiếu sau khi nộp).
* **Kết quả chạy Bonus A & C trên trọn bộ `submission/normalized` (`1440` frames, `600` points):**
  * `geometry_checker` & `eye_signal_checker` đều trả **`0 flags`**, xác nhận không có lỗi cắt chéo/đảo ID/môi trong ngoài môi ngoài và không có mâu thuẫn EAR–nhãn mắt.
  * Khi `eye_left`/`eye_right` bị che (`g01-c3_f00170.png` `left=None`, `g01-c3_f00217.png` `left=None, right=None`, `g01-c1r`/`g01-c2r`), `compute_eye_ear` trả `None` đúng quy tắc T18 thay vì ép tính sai. Các chỉ số PERCLOS proxy (`c1: 9.96%` cov `98.33%`; `c2: 0.85%` cov `98.33%`; `c3: 3.44%` cov `90.83%`) đều đạt coverage `>= 80%`. Chi tiết xem [bonus/README.md](bonus/README.md).

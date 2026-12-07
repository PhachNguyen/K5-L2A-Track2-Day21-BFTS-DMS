# Day 21 · DMS Annotation & QC Submission — Nhóm G01

## Phiên bản công cụ & quy chuẩn

- `CVAT 2.75.0, dms_lab 1.1.0, guideline dms-lab-v1.1`
- Python `3.11.9` (Windows PowerShell, FFmpeg/FFprobe `9.1`)
- Mã tài xế gói nhóm `day21-g01`: `driver_id = drv-g01`

## Lệnh tái lập toàn bộ kết quả

```powershell
# 1. Chuẩn hóa & kiểm tra lượt before (6 ZIP annotations-only đã làm sạch PII trong submission/exports/before/)
python -m dms_lab normalize --input submission/exports/before --manifest submission/manifest --out work/before
python -m dms_lab check --input work/before --out reports/before

# 2. Chuẩn hóa & kiểm tra lượt after (6 ZIP trong submission/exports/after/)
python -m dms_lab normalize --input submission/exports/after --manifest submission/manifest --out work/after
python -m dms_lab check --input work/after --out reports/after

# 3. Chuẩn hóa bản gán độc lập (-r2) và đo đồng thuận trên phần giao với g01-c1
python -m dms_lab normalize --input submission/exports/overlap --manifest submission/manifest --out work/overlap
python -m dms_lab compare --ref work/after --pred work/overlap --intersect --out submission/qc/agreement.json

# 4. Tính quyết định QC trước/sau theo từng tầng riêng biệt
python -m dms_lab qc --input qc/qc_input_after.yaml --before qc/qc_input_before.yaml --out submission/qc/qc_summary.json

# 5. Chạy 2 checker mở rộng (Bonus A & C) và bộ kiểm thử
python -m dms_lab.student_extensions.run --module submission.bonus.geometry_checker --input submission/normalized --out reports/x_geo_after
python -m dms_lab.student_extensions.run --module submission.bonus.eye_signal_checker --input submission/normalized --out reports/x_eye_after
python -m pytest submission/bonus/tests -q
python submission/bonus/run_experiments.py
```

## Bảng đóng góp thành viên (Nhóm G01)

| Thành viên | Vai trò | Đóng góp |
|---|---|---|
| **Hòa** | Data Engineer, Reviewer, Adjudicator & Report Lead | Gom 14 ZIP (`before`/`after`/`overlap`), lọc PII `<owner>` trong 2 ZIP `c3`, chạy `normalize`/`check`/`compare`/`qc`, review toàn bộ 8 flag vào `qc/review_log.csv`, phân xử bất đồng `c1` vs `c1-r2`, điền `qc/qc_form.csv` (54 dòng), viết `report.md`, xây dựng Bonus A & C và kiểm định gói nộp `submission/`. |
| **Phúc** | Annotator A (`g01-c1`) | Tạo task `day21-g01-state-g01-c1` và `day21-g01-landmark-g01-c1`, gán 480 frame (`fatigue`), 2 event `eyes_closed` (`18..33`, `278..293`) + 1 đoạn `partial_event` (`468..479`), 200 điểm trên 4 ảnh; bổ sung `visibility_reason=pose` cho `p4`, `p9` trên `g01-c1r` ở lượt `after` và tham gia đối chiếu phân xử với Vượng. |
| **Phách** | Annotator B (`g01-c2`) | Tạo task `day21-g01-state-g01-c2` và `day21-g01-landmark-g01-c2`, gán 480 frame (`distraction`, `simulated_gray`) gồm `outside` (`118..125`), `ambiguous_target` (`376..399`), bẫy 29 frame `phone` (`267..295`), và 200 điểm trên 4 ảnh (`sunglasses` trên `g01-c2r`) đạt 0 flag từ lượt đầu. |
| **Mạnh** | Annotator C (`g01-c3`) | Tạo task `day21-g01-state-g01-c3` và `day21-g01-landmark-g01-c3`, gán 480 frame (`occlusion`), 1 event `yawn` (`282..311`), 200 điểm trên 4 ảnh; ở lượt `after` đã sửa `eyes_closed_event=false` cho đoạn 15 frame (`15..29`), ước lượng `8 occluded + hand` cho `mattrai` (`f00170`), `hand` cho `moingoai p30`, và `sunglasses` cho `mattrai`/`matphai` (`f00217`). |
| **Vượng** | Annotator độc lập (`g01-c1-r2`) | Tạo task `--clips c1 --replica 2`, gán độc lập 480 frame `g01-c1` và 150 điểm trên 3 ảnh mô phỏng (`f00024`, `f00143`, `f00292`), giữ kín kết quả tới khi chạy `compare --intersect` và giải trình các frame bất đồng (`f36`, `f140..147`, `p7`, `p22`) cùng Phúc và Hòa. |

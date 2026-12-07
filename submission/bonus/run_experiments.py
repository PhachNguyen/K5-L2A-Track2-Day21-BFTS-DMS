"""Controlled benchmark + real-fixture evaluation for Bonus A (Geometry) and Bonus C (Eye Signal).

Outputs:
  - submission/bonus/results/benchmark_summary.json
  - submission/bonus/results/benchmark_report.md
"""
from __future__ import annotations

import csv
import json
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dms_lab.config import load_config
from dms_lab.normalize import run_normalize
from dms_lab.student_extensions.protocol import ExtensionContext
from submission.bonus.eye_signal_checker import EXTENSION as EYE_EXT
from submission.bonus.geometry_checker import EXTENSION as GEO_EXT
from submission.bonus.tests.test_bonus_checkers import (
    MASK_FACE,
    _base_landmark_rows,
    _ctx,
    _state_seq,
    _swap_coords,
)

CFG = load_config()
RESULTS_DIR = Path(__file__).resolve().parent / "results"


def _eval_cases(ext, cases: list[tuple[str, bool, ExtensionContext, str]]) -> dict:
    """Evaluate (case_id, expected_flag_bool, ctx, category) and return confusion + metrics."""
    tp = fp = fn = tn = 0
    records = []
    t0 = time.perf_counter()
    for cid, expect_flag, ctx, category in cases:
        issues = ext.run(ctx)
        got_flag = len(issues) > 0
        if expect_flag and got_flag:
            outcome = "TP"
            tp += 1
        elif (not expect_flag) and got_flag:
            outcome = "FP"
            fp += 1
        elif expect_flag and (not got_flag):
            outcome = "FN"
            fn += 1
        else:
            outcome = "TN"
            tn += 1
        records.append(
            {
                "case_id": cid,
                "category": category,
                "expected_flag": expect_flag,
                "observed_flags": len(issues),
                "rules_emitted": sorted({i.rule_id for i in issues}),
                "outcome": outcome,
            }
        )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (2 * precision * recall / (precision + recall)) if (precision and recall) else None
    return {
        "extension": ext.name,
        "cases_total": len(cases),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "elapsed_ms": round(elapsed_ms, 3),
        "cases": records,
    }


def build_geometry_suite() -> list[tuple[str, bool, ExtensionContext, str]]:
    cases: list[tuple[str, bool, ExtensionContext, str]] = []
    # Valid baseline & hard cases (expect 0 flags)
    for cid, kw in (
        ("geo_valid_open", {}),
        ("geo_valid_closed_eyes_T06", {"close_eyes": True}),
        ("geo_valid_closed_lips_T06", {"close_lips": True}),
        ("geo_valid_closed_both", {"close_eyes": True, "close_lips": True}),
        ("geo_valid_masked_T05", {"face": MASK_FACE}),
        ("geo_valid_scale_0.5x", {"scale": 0.5}),
        ("geo_valid_scale_3.0x", {"scale": 3.0}),
        ("geo_valid_roll_20deg", {"rotate_deg": 20.0}),
    ):
        lm, f = _base_landmark_rows(**kw)
        cases.append((cid, False, _ctx(landmarks=lm, faces=f), "valid_hard_case"))

    # Invalid cases (expect >=1 flag)
    lm, f = _base_landmark_rows()
    _swap_coords(lm, 15, 20)
    cases.append(("geo_err_eye_crossing_T07", True, _ctx(landmarks=lm, faces=f), "self_intersect"))

    lm, f = _base_landmark_rows()
    _swap_coords(lm, 31, 41)
    cases.append(("geo_err_lip_crossing_T07", True, _ctx(landmarks=lm, faces=f), "self_intersect"))

    lm, f = _base_landmark_rows(close_eyes=True)
    _swap_coords(lm, 15, 17)
    cases.append(("geo_err_collinear_eye_id_swap", True, _ctx(landmarks=lm, faces=f), "id_order"))

    lm, f = _base_landmark_rows()
    _swap_coords(lm, 0, 4)
    _swap_coords(lm, 1, 3)
    cases.append(("geo_err_reversed_brow", True, _ctx(landmarks=lm, faces=f), "id_order"))

    lm, f = _base_landmark_rows()
    _swap_coords(lm, 10, 13)
    _swap_coords(lm, 11, 12)
    cases.append(("geo_err_reversed_nose", True, _ctx(landmarks=lm, faces=f), "id_order"))

    lm, f = _base_landmark_rows()
    for l_id, r_id in zip(range(14, 22), range(22, 30)):
        _swap_coords(lm, l_id, r_id)
    cases.append(("geo_err_lr_eye_swap", True, _ctx(landmarks=lm, faces=f), "lr_swap"))

    lm, f = _base_landmark_rows()
    p33 = next(r for r in lm if int(r["point_id"]) == 33)
    next(r for r in lm if int(r["point_id"]) == 44)["y"] = f"{float(p33['y']) - 20.0:.2f}"
    cases.append(("geo_err_inner_outside_outer_T08", True, _ctx(landmarks=lm, faces=f), "lip_contain"))

    lm, f = _base_landmark_rows()
    mid_y = float(next(r for r in lm if int(r["point_id"]) == 30)["y"])
    for pid in range(30, 42):
        next(r for r in lm if int(r["point_id"]) == pid)["y"] = f"{mid_y:.2f}"
    next(r for r in lm if int(r["point_id"]) == 48)["y"] = f"{mid_y + 18.0:.2f}"
    cases.append(("geo_err_inner_outside_flat_lip_T08", True, _ctx(landmarks=lm, faces=f), "lip_contain"))
    return cases


def build_eye_suite() -> list[tuple[str, bool, ExtensionContext, str]]:
    cases: list[tuple[str, bool, ExtensionContext, str]] = []

    # Valid cases
    lm_o, f_o = _base_landmark_rows(frame=10)
    cases.append(("eye_valid_open_ear", False, _ctx(landmarks=lm_o, faces=f_o, states=_state_seq(30, eye="open")), "valid_ear"))

    lm_c, f_c = _base_landmark_rows(frame=10, close_eyes=True)
    ev_c = [{"clip_id": "c1", "driver_id": "drv-g01", "event": "eyes_closed", "start": "0", "end": "29", "status": "confirmed"}]
    cases.append(("eye_valid_closed_ear", False, _ctx(landmarks=lm_c, faces=f_c, states=_state_seq(30, eye="closed"), events=ev_c), "valid_ear"))

    lm_h, f_h = _base_landmark_rows(frame=10)
    cases.append(("eye_valid_half_grayzone", False, _ctx(landmarks=lm_h, faces=f_h, states=_state_seq(30, eye="half")), "valid_ear"))

    lm_occ, f_occ = _base_landmark_rows(frame=10, override={15: {"visibility": "occluded", "visibility_reason": "hand"}})
    st_occ = _state_seq(30, eye="open")
    st_occ[10].update({"eye_left": "closed", "eye": "unknown", "review_reason": "occlusion", "can_review": "true"})
    cases.append(("eye_valid_occluded_skip_T18", False, _ctx(landmarks=lm_occ, faces=f_occ, states=st_occ), "valid_T18"))

    lm_deg, f_deg = _base_landmark_rows(frame=10)
    for c0_id, c1_id in ((14, 18), (22, 26)):
        pc0 = next(r for r in lm_deg if int(r["point_id"]) == c0_id)
        pc1 = next(r for r in lm_deg if int(r["point_id"]) == c1_id)
        pc1["x"], pc1["y"] = pc0["x"], pc0["y"]
    cases.append((
        "eye_valid_degenerate_corner_skip_T18",
        False,
        _ctx(landmarks=lm_deg, faces=f_deg, states=_state_seq(30, eye="closed"), events=ev_c),
        "valid_T18",
    ))

    st_cov85 = _state_seq(100, eye="open")
    for i in range(15):
        st_cov85[i]["eye"] = "unknown"
    cases.append(("eye_valid_coverage_85pct", False, _ctx(states=st_cov85), "valid_perclos"))

    st_blink = _state_seq(100, eye="open")
    for i in range(20, 26):
        st_blink[i].update({"eye_left": "closed", "eye_right": "closed", "eye": "closed"})
    cases.append(("eye_valid_short_blink_no_event", False, _ctx(states=st_blink), "valid_perclos"))

    # Invalid / review-worthy cases
    cases.append(("eye_err_open_ear_labeled_closed", True, _ctx(landmarks=lm_o, faces=f_o, states=_state_seq(30, eye="closed"), events=ev_c), "ear_mismatch"))
    cases.append(("eye_err_closed_ear_labeled_open", True, _ctx(landmarks=lm_c, faces=f_c, states=_state_seq(30, eye="open")), "ear_mismatch"))

    st_low75 = _state_seq(100, eye="open")
    for i in range(25):
        st_low75[i]["eye"] = "unknown"
    cases.append(("eye_err_low_coverage_75pct_T19", True, _ctx(states=st_low75), "perclos_coverage"))

    st_outside = _state_seq(100, eye="open")
    for i in range(30):
        st_outside[i]["visible_track"] = "0"
    cases.append(("eye_err_low_coverage_outside_T19", True, _ctx(states=st_outside), "perclos_coverage"))

    st_miss_ev = _state_seq(100, eye="open")
    for i in range(10, 35):
        st_miss_ev[i].update({"eye_left": "closed", "eye_right": "closed", "eye": "closed"})
    cases.append(("eye_err_high_perclos_missing_event", True, _ctx(states=st_miss_ev, events=[]), "perclos_conflict"))

    ev_ghost = [{"clip_id": "c1", "driver_id": "drv-g01", "event": "eyes_closed", "start": "10", "end": "30", "status": "confirmed"}]
    cases.append(("eye_err_confirmed_event_zero_closed", True, _ctx(states=_state_seq(100, eye="open"), events=ev_ghost), "perclos_conflict"))

    return cases


def _read_csv(p: Path) -> list[dict]:
    with p.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _load_work_ctx(work_dir: Path, cfg) -> ExtensionContext:
    return ExtensionContext(
        work_dir=work_dir,
        cfg=cfg,
        states=_read_csv(work_dir / "states.csv"),
        landmarks=_read_csv(work_dir / "landmarks.csv"),
        faces=_read_csv(work_dir / "faces.csv"),
        events=_read_csv(work_dir / "events.csv"),
    )


def evaluate_existing_datasets() -> dict[str, dict]:
    out: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        fx_clean = td_path / "fx_clean"
        fx_corrupt = td_path / "fx_corrupt"
        demo_before = td_path / "demo_before"
        demo_after = td_path / "demo_after"

        run_normalize(REPO_ROOT / "fixtures/public/clean", fx_clean, CFG, manifest_dir=REPO_ROOT / "fixtures/public/manifest")
        run_normalize(REPO_ROOT / "fixtures/public/corrupt", fx_corrupt, CFG, manifest_dir=REPO_ROOT / "fixtures/public/manifest")

        demo_cfg = load_config(REPO_ROOT / "demo/config/demo.yaml")
        run_normalize(REPO_ROOT / "demo/offline/exports/before", demo_before, demo_cfg, manifest_dir=REPO_ROOT / "demo/manifests")
        run_normalize(REPO_ROOT / "demo/offline/exports/after", demo_after, demo_cfg, manifest_dir=REPO_ROOT / "demo/manifests")

        datasets = [
            ("fixtures_public_clean", fx_clean, CFG),
            ("fixtures_public_corrupt", fx_corrupt, CFG),
            ("demo_offline_before", demo_before, demo_cfg),
            ("demo_offline_after", demo_after, demo_cfg),
        ]
        for label, wdir, dcfg in datasets:
            ctx = _load_work_ctx(wdir, dcfg)
            geo_issues = GEO_EXT.run(ctx)
            eye_issues = EYE_EXT.run(ctx)
            out[label] = {
                "geometry_flags": len(geo_issues),
                "geometry_rules": [i.rule_id for i in geo_issues],
                "eye_signal_flags": len(eye_issues),
                "eye_signal_rules": [i.rule_id for i in eye_issues],
                "eye_signal_details": [i.observed for i in eye_issues],
            }
    return out


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    geo_res = _eval_cases(GEO_EXT, build_geometry_suite())
    eye_res = _eval_cases(EYE_EXT, build_eye_suite())
    ds_res = evaluate_existing_datasets()

    summary = {
        "bonus_a_geometry": geo_res,
        "bonus_c_eye_signal": eye_res,
        "repository_datasets": ds_res,
    }
    (RESULTS_DIR / "benchmark_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    md_lines = [
        "# Bonus A & Bonus C — Benchmark Results",
        "",
        "## 1. Controlled Valid vs Invalid Suite",
        "",
        "| Extension | Cases | TP | FP | FN | TN | Precision | Recall | F1 | Elapsed (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in (geo_res, eye_res):
        p_str = f"{r['precision']:.3f}" if r["precision"] is not None else "n/a"
        r_str = f"{r['recall']:.3f}" if r["recall"] is not None else "n/a"
        f_str = f"{r['f1']:.3f}" if r["f1"] is not None else "n/a"
        md_lines.append(
            f"| `{r['extension']}` | {r['cases_total']} | {r['tp']} | {r['fp']} | {r['fn']} | {r['tn']} | {p_str} | {r_str} | {f_str} | {r['elapsed_ms']:.2f} |"
        )
    md_lines += [
        "",
        "## 2. Evaluation on Repository Public Fixtures & Demo Offline",
        "",
        "| Dataset | Geometry flags | Eye signal flags | Notes |",
        "|---|---:|---:|---|",
    ]
    for ds_name, info in ds_res.items():
        note = "; ".join(info["eye_signal_details"] or info["geometry_rules"] or ["clean — 0 flags"])
        md_lines.append(
            f"| `{ds_name}` | {info['geometry_flags']} | {info['eye_signal_flags']} | {note} |"
        )
    (RESULTS_DIR / "benchmark_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "cases"} for k, v in summary.items() if k != "repository_datasets"}, indent=2))
    print("repository_datasets:", json.dumps(ds_res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

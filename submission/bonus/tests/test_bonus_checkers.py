"""Tests for Bonus A (Geometry) and Bonus C (Eye Signal) student extensions."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from dms_lab.config import load_config
from dms_lab.student_extensions.protocol import Extension, ExtensionContext
from submission.bonus.eye_signal_checker import (
    EXTENSION as EYE_EXT,
    compute_eye_ear,
    compute_perclos_proxy,
)
from submission.bonus.geometry_checker import EXTENSION as GEO_EXT

CFG = load_config()
FACE_DATA = json.loads(Path("tests/data/face_truths.json").read_text(encoding="utf-8"))["faces"]
BASE_FACE = FACE_DATA[""]
MASK_FACE = FACE_DATA["mask=True"]


def _base_landmark_rows(
    face: dict | None = None,
    *,
    clip_id: str = "c1",
    frame: int = 10,
    scale: float = 1.0,
    close_eyes: bool = False,
    close_lips: bool = False,
    rotate_deg: float = 0.0,
    override: dict[int, dict] | None = None,
) -> tuple[list[dict], list[dict]]:
    import math

    face = copy.deepcopy(face or BASE_FACE)
    pts: dict[int, list] = {int(k): list(v) for k, v in face["landmarks"].items()}

    if close_eyes:
        # Collapse upper and lower eyelids onto corner-to-corner midline (collinear/touching T06)
        for c0, c1, uppers, lowers in (
            (14, 18, (15, 16, 17), (21, 20, 19)),
            (22, 26, (23, 24, 25), (29, 28, 27)),
        ):
            mid_y = 0.5 * (float(pts[c0][1]) + float(pts[c1][1]))
            for u, l in zip(uppers, lowers):
                pts[u][1] = mid_y
                pts[l][1] = mid_y

    if close_lips:
        mid_y = 0.5 * (float(pts[30][1]) + float(pts[36][1]))
        for u, l in zip((43, 44, 45), (49, 48, 47)):
            pts[u][1] = mid_y
            pts[l][1] = mid_y
        pts[42][1] = mid_y
        pts[46][1] = mid_y

    bx1, by1, bx2, by2 = [float(v) for v in face["box"]]
    cx, cy = 0.5 * (bx1 + bx2), 0.5 * (by1 + by2)
    rad = math.radians(rotate_deg)
    cos_a, sin_a = math.cos(rad), math.sin(rad)

    def xform(x: float, y: float) -> tuple[float, float]:
        dx, dy = (x - cx) * scale, (y - cy) * scale
        return cx + dx * cos_a - dy * sin_a, cy + dx * sin_a + dy * cos_a

    # Scale face box around center
    f_x1, f_y1 = cx + (bx1 - cx) * scale, cy + (by1 - cy) * scale
    f_x2, f_y2 = cx + (bx2 - cx) * scale, cy + (by2 - cy) * scale
    faces = [
        {
            "clip_id": clip_id,
            "source_frame": str(frame),
            "image_name": f"{clip_id}_f{frame:05d}.png",
            "face_uid": f"{clip_id}-drv",
            "role": "driver",
            "group_id": "1",
            "x1": f"{f_x1:.2f}",
            "y1": f"{f_y1:.2f}",
            "x2": f"{f_x2:.2f}",
            "y2": f"{f_y2:.2f}",
            "width": "1920",
            "height": "1440",
            "n_boxes": "1",
            "task_id": "1",
            "source_object_id": "0:0",
        }
    ]
    rows: list[dict] = []
    p2s = CFG.point_to_skeleton
    ov = override or {}
    for pid in range(50):
        raw_x, raw_y, vis, reason = pts[pid]
        px, py = xform(float(raw_x), float(raw_y))
        if pid in ov:
            if "x" in ov[pid]:
                px = ov[pid]["x"]
            if "y" in ov[pid]:
                py = ov[pid]["y"]
            vis = ov[pid].get("visibility", vis)
            reason = ov[pid].get("visibility_reason", reason)
        rows.append(
            {
                "clip_id": clip_id,
                "source_frame": str(frame),
                "face_uid": f"{clip_id}-drv",
                "role": "driver",
                "group_id": "1",
                "skeleton": p2s[pid],
                "point_id": str(pid),
                "x": "" if vis == "outside" or px is None else f"{px:.2f}",
                "y": "" if vis == "outside" or py is None else f"{py:.2f}",
                "visibility": vis,
                "visibility_reason": reason,
                "source_object_id": "0:1",
                "image_name": f"{clip_id}_f{frame:05d}.png",
                "task_id": "1",
                "width": "1920",
                "height": "1440",
            }
        )
    return rows, faces


def _swap_coords(rows: list[dict], pid_a: int, pid_b: int) -> None:
    ra = next(r for r in rows if int(r["point_id"]) == pid_a)
    rb = next(r for r in rows if int(r["point_id"]) == pid_b)
    ra["x"], rb["x"] = rb["x"], ra["x"]
    ra["y"], rb["y"] = rb["y"], ra["y"]


def _ctx(
    *,
    landmarks: list[dict] | None = None,
    faces: list[dict] | None = None,
    states: list[dict] | None = None,
    events: list[dict] | None = None,
) -> ExtensionContext:
    return ExtensionContext(
        work_dir=Path("."),
        cfg=CFG,
        states=states or [],
        landmarks=landmarks or [],
        faces=faces or [],
        events=events or [],
    )


def _state_seq(n: int, *, clip_id: str = "c1", eye: str = "open", eye_lr: str | None = None) -> list[dict]:
    elr = eye_lr or eye
    return [
        {
            "clip_id": clip_id,
            "driver_id": "drv-g01",
            "task_frame": str(i),
            "source_frame": str(i),
            "visible_track": "1",
            "eye_left": elr,
            "eye_right": elr,
            "eye": eye,
            "mouth": "closed",
            "head": "front",
            "gaze": "road",
            "review_reason": "none",
            "can_review": "false",
            "yawn_event": "false",
            "eyes_closed_event": "false",
            "phone_event": "false",
        }
        for i in range(n)
    ]


# ---------------------------------------------------------------------- Protocol checks
def test_extensions_implement_protocol():
    assert isinstance(GEO_EXT, Extension)
    assert isinstance(EYE_EXT, Extension)
    assert all(r.startswith("X_") for r in GEO_EXT.rule_ids)
    assert all(r.startswith("X_") for r in EYE_EXT.rule_ids)


# ---------------------------------------------------------------------- Bonus A: Geometry
@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"close_eyes": True},                       # T06 closed eyes (collinear overlap)
        {"close_lips": True},                       # T06 closed lips (collinear/touching)
        {"close_eyes": True, "close_lips": True},
        {"face": MASK_FACE},                        # masked lips outside
        {"scale": 0.5},                             # small face
        {"scale": 3.0},                             # large face
        {"rotate_deg": 20.0},                       # moderate head roll
    ],
)
def test_geometry_valid_cases_no_false_positives(kwargs):
    lm, faces = _base_landmark_rows(**kwargs)
    issues = GEO_EXT.run(_ctx(landmarks=lm, faces=faces))
    assert issues == []


def test_geometry_T07_detects_self_intersection_crossing():
    lm, faces = _base_landmark_rows()
    # Swap upper-inner p15 and lower-outer p20 on open eye -> diagonal crossing edges
    _swap_coords(lm, 15, 20)
    issues = GEO_EXT.run(_ctx(landmarks=lm, faces=faces))
    rules = {i.rule_id for i in issues}
    assert "X_GEO_SELF_INTERSECT" in rules


def test_geometry_detects_collinear_id_swap_and_chain_reversals():
    # Even when eyes are closed (collinear), swapping p15 <-> p17 violates monotonic ID order
    lm, faces = _base_landmark_rows(close_eyes=True)
    _swap_coords(lm, 15, 17)
    issues = GEO_EXT.run(_ctx(landmarks=lm, faces=faces))
    assert any(i.rule_id == "X_GEO_ID_ORDER" and i.field == "mattrai" for i in issues)

    # Reverse whole eyebrow 0..4 and nose 10..13
    lm2, faces2 = _base_landmark_rows()
    _swap_coords(lm2, 0, 4)
    _swap_coords(lm2, 1, 3)
    _swap_coords(lm2, 10, 13)
    _swap_coords(lm2, 11, 12)
    issues2 = GEO_EXT.run(_ctx(landmarks=lm2, faces=faces2))
    fields = {i.field for i in issues2 if i.rule_id == "X_GEO_ID_ORDER"}
    assert {"longmaytrai", "songmui"} <= fields


def test_geometry_detects_left_right_eye_swap():
    lm, faces = _base_landmark_rows()
    for l_id, r_id in zip(range(14, 22), range(22, 30)):
        _swap_coords(lm, l_id, r_id)
    issues = GEO_EXT.run(_ctx(landmarks=lm, faces=faces))
    assert any(i.rule_id == "X_GEO_ID_ORDER" and "mattrai/matphai" in i.field for i in issues)


def test_geometry_T08_detects_inner_lip_outside_outer_lip():
    lm, faces = _base_landmark_rows()
    # Move p44 (upper inner lip) way above outer lip top p33
    p33 = next(r for r in lm if int(r["point_id"]) == 33)
    p44 = next(r for r in lm if int(r["point_id"]) == 44)
    p44["y"] = f"{float(p33['y']) - 20.0:.2f}"
    issues = GEO_EXT.run(_ctx(landmarks=lm, faces=faces))
    assert any(i.rule_id == "X_GEO_INNER_OUTSIDE_OUTER" and i.point_id == 44 for i in issues)

    # Also test when outer lip is completely flat/degenerate and inner lip jumps outside
    lm_flat, faces_flat = _base_landmark_rows()
    mid_y = float(next(r for r in lm_flat if int(r["point_id"]) == 30)["y"])
    for pid in range(30, 42):
        next(r for r in lm_flat if int(r["point_id"]) == pid)["y"] = f"{mid_y:.2f}"
    next(r for r in lm_flat if int(r["point_id"]) == 48)["y"] = f"{mid_y + 18.0:.2f}"
    issues_flat = GEO_EXT.run(_ctx(landmarks=lm_flat, faces=faces_flat))
    assert any(i.rule_id == "X_GEO_INNER_OUTSIDE_OUTER" and i.point_id == 48 for i in issues_flat)


# ---------------------------------------------------------------------- Bonus C: Eye Signal
def test_eye_T18_ear_invalid_on_occluded_outside_or_degenerate_denominator():
    lm, _ = _base_landmark_rows()
    pts = {int(r["point_id"]): r for r in lm}
    spec_l = CFG.skeleton_raw["ear"]["left"]

    ear_ok = compute_eye_ear(pts, spec_l, face_diag=380.0)
    assert ear_ok is not None and ear_ok > 0.25

    # Occluded point => None
    pts_occ = copy.deepcopy(pts)
    pts_occ[15]["visibility"] = "occluded"
    assert compute_eye_ear(pts_occ, spec_l, face_diag=380.0) is None

    # Outside point => None
    pts_out = copy.deepcopy(pts)
    pts_out[18]["visibility"] = "outside"
    assert compute_eye_ear(pts_out, spec_l, face_diag=380.0) is None

    # Degenerate zero horizontal denominator (p14 == p18) => None
    pts_deg = copy.deepcopy(pts)
    pts_deg[18]["x"], pts_deg[18]["y"] = pts_deg[14]["x"], pts_deg[14]["y"]
    assert compute_eye_ear(pts_deg, spec_l, face_diag=380.0) is None


def test_eye_valid_open_closed_half_and_occluded_produce_zero_flags():
    lm_open, f_open = _base_landmark_rows(frame=10)
    lm_closed, f_closed = _base_landmark_rows(frame=50, close_eyes=True)
    lm_occ, f_occ = _base_landmark_rows(frame=90, override={15: {"visibility": "occluded", "visibility_reason": "hand"}})

    st = _state_seq(120, eye="open")
    # Closed run 40..60 (21 frames >= 16) matching confirmed event
    for i in range(40, 61):
        st[i].update({"eye_left": "closed", "eye_right": "closed", "eye": "closed", "eyes_closed_event": "true"})
    # Half eye at frame 10 with open landmarks shouldn't fire contradiction
    st[90].update({"eye_left": "closed", "eye": "occluded", "review_reason": "occlusion", "can_review": "true"})
    ev = [{"clip_id": "c1", "driver_id": "drv-g01", "event": "eyes_closed", "start": "40", "end": "60", "status": "confirmed"}]

    issues = EYE_EXT.run(_ctx(landmarks=lm_open + lm_closed + lm_occ, faces=f_open + f_closed + f_occ, states=st, events=ev))
    assert issues == []


def test_eye_detects_ear_state_contradictions():
    # Open eyes (EAR > 0.28) labeled as closed
    lm1, f1 = _base_landmark_rows(frame=10)
    st1 = _state_seq(30, eye="closed")
    issues1 = EYE_EXT.run(_ctx(landmarks=lm1, faces=f1, states=st1))
    assert any(i.rule_id == "X_EYE_EAR_MISMATCH" and i.field == "eye_left" for i in issues1)

    # Closed eyes (EAR = 0.0) labeled as open
    lm2, f2 = _base_landmark_rows(frame=10, close_eyes=True)
    st2 = _state_seq(30, eye="open")
    issues2 = EYE_EXT.run(_ctx(landmarks=lm2, faces=f2, states=st2))
    assert any(i.rule_id == "X_EYE_EAR_MISMATCH" and i.field == "eye_right" for i in issues2)


def test_eye_T19_perclos_insufficient_when_coverage_below_80_pct():
    st = _state_seq(100, eye="open")
    for i in range(25):
        st[i]["eye"] = "unknown"  # only 75% observable < 80%
    p = compute_perclos_proxy(st)
    assert p["status"] == "insufficient" and p["perclos_proxy"] is None
    assert "60s" in p["caveat"]

    issues = EYE_EXT.run(_ctx(states=st))
    assert [i.rule_id for i in issues] == ["X_EYE_PERCLOS_INSUFFICIENT"]


def test_eye_detects_perclos_event_conflict():
    # High PERCLOS (25%) with continuous >=16f closed run, but missing event
    st = _state_seq(100, eye="open")
    for i in range(20, 45):
        st[i].update({"eye_left": "closed", "eye_right": "closed", "eye": "closed"})
    issues = EYE_EXT.run(_ctx(states=st, events=[]))
    assert [i.rule_id for i in issues] == ["X_EYE_PERCLOS_CONFLICT"]

    # Confirmed eyes_closed event while closed_frames == 0
    st2 = _state_seq(100, eye="open")
    ev2 = [{"clip_id": "c1", "driver_id": "drv-g01", "event": "eyes_closed", "start": "10", "end": "30", "status": "confirmed"}]
    issues2 = EYE_EXT.run(_ctx(states=st2, events=ev2))
    assert [i.rule_id for i in issues2] == ["X_EYE_PERCLOS_CONFLICT"]

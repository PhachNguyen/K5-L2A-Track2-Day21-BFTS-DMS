"""Bonus C — Read-only eye signal checker (EAR 6-point geometry + PERCLOS proxy).

Implements ``dms_lab.student_extensions.protocol.Extension`` with ``X_*`` rules:
  - X_EYE_EAR_MISMATCH: clear contradiction between 6-point EAR and eye_left/eye_right state.
  - X_EYE_PERCLOS_INSUFFICIENT: clip observable eye coverage < 80% (proxy reported as insufficient).
  - X_EYE_PERCLOS_CONFLICT: clip-level PERCLOS proxy contradicts confirmed eyes_closed events.

Caveat: A 16-second clip proxy (480 frames @ 30 fps) is NOT equivalent to standard 60-second
P80 PERCLOS; valid denominators require visible landmarks (for EAR) and observable frames (for PERCLOS).
"""
from __future__ import annotations

import math
from collections import defaultdict

from dms_lab.events import evidence_runs
from dms_lab.report import Issue
from dms_lab.student_extensions.protocol import ExtensionContext

EAR_OPEN_MIN_FOR_CONTRADICTION = 0.28    # eye labeled 'closed' but EAR >= 0.28
EAR_CLOSED_MAX_FOR_CONTRADICTION = 0.12  # eye labeled 'open' but EAR <= 0.12
PERCLOS_MIN_COVERAGE = 0.80


def _visible_xy(row: dict | None) -> tuple[float, float] | None:
    if not row or row.get("visibility") != "visible":
        return None
    xs, ys = row.get("x", ""), row.get("y", "")
    if xs in ("", None) or ys in ("", None):
        return None
    try:
        x, y = float(xs), float(ys)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    return x, y


def compute_eye_ear(
    points_by_id: dict[int, dict],
    ear_spec: dict,
    face_diag: float | None = None,
) -> float | None:
    """Compute Soukupova & Cech (2016) 6-point Eye Aspect Ratio or None when invalid.

    Returns None when any required point is missing, not visible (occluded/outside),
    non-finite, or when the horizontal corner span is degenerate.
    """
    c0_id, c1_id = ear_spec["corners"]
    (p1a_id, p1b_id), (p2a_id, p2b_id) = ear_spec["pairs"]
    pts = {
        pid: _visible_xy(points_by_id.get(pid))
        for pid in (c0_id, c1_id, p1a_id, p1b_id, p2a_id, p2b_id)
    }
    if any(v is None for v in pts.values()):
        return None
    c0, c1 = pts[c0_id], pts[c1_id]
    p1a, p1b = pts[p1a_id], pts[p1b_id]
    p2a, p2b = pts[p2a_id], pts[p2b_id]
    w = math.hypot(c1[0] - c0[0], c1[1] - c0[1])
    if w <= 1e-6:
        return None
    if face_diag is not None and face_diag > 0 and w < 0.03 * face_diag:
        return None
    v1 = math.hypot(p1b[0] - p1a[0], p1b[1] - p1a[1])
    v2 = math.hypot(p2b[0] - p2a[0], p2b[1] - p2a[1])
    return (v1 + v2) / (2.0 * w)


def compute_perclos_proxy(
    clip_states: list[dict],
    *,
    min_coverage: float = PERCLOS_MIN_COVERAGE,
    fps: float = 30.0,
) -> dict:
    """Compute clip-level PERCLOS proxy (proportion of observable frames with eye='closed').

    Observable frames have visible_track == '1' and eye in {'open', 'half', 'closed'}.
    When total == 0 or coverage < min_coverage, returns status='insufficient' and perclos_proxy=None.
    """
    total = len(clip_states)
    observable = 0
    closed = 0
    for r in clip_states:
        if r.get("visible_track") != "1":
            continue
        eye = r.get("eye", "")
        if eye in ("open", "half", "closed"):
            observable += 1
            if eye == "closed":
                closed += 1
    coverage = (observable / total) if total > 0 else 0.0
    window_s = (total / fps) if fps > 0 else 0.0
    caveat = f"{window_s:.1f}s clip proxy only; NOT equivalent to standard 60s P80 PERCLOS"
    if total == 0 or observable == 0 or coverage < min_coverage:
        return {
            "status": "insufficient",
            "perclos_proxy": None,
            "coverage": coverage,
            "valid_frames": observable,
            "closed_frames": closed,
            "total_frames": total,
            "window_s": window_s,
            "caveat": caveat,
        }
    return {
        "status": "ok",
        "perclos_proxy": closed / observable,
        "coverage": coverage,
        "valid_frames": observable,
        "closed_frames": closed,
        "total_frames": total,
        "window_s": window_s,
        "caveat": caveat,
    }


class EyeSignalExtension:
    """Read-only Bonus C checker cross-checking 6-point EAR and PERCLOS proxy."""

    name = "bonus_c_eye_signal"
    rule_ids = (
        "X_EYE_EAR_MISMATCH",
        "X_EYE_PERCLOS_INSUFFICIENT",
        "X_EYE_PERCLOS_CONFLICT",
    )

    def run(self, ctx: ExtensionContext) -> list[Issue]:
        ear_cfg = ctx.cfg.skeleton_raw.get("ear", {})
        states_by_clip: dict[str, list[dict]] = defaultdict(list)
        state_lookup: dict[tuple[str, str], dict] = {}
        for r in ctx.states:
            states_by_clip[r["clip_id"]].append(r)
            state_lookup[(r["clip_id"], str(r["source_frame"]))] = r
        for rows in states_by_clip.values():
            rows.sort(key=lambda r: int(r["task_frame"]))

        face_diag_map: dict[tuple[str, str, str, str], float] = {}
        for f in ctx.faces:
            try:
                d = math.hypot(float(f["x2"]) - float(f["x1"]), float(f["y2"]) - float(f["y1"]))
            except (KeyError, TypeError, ValueError):
                continue
            face_diag_map[(f["clip_id"], str(f["source_frame"]), f["image_name"], f["group_id"])] = d

        lm_groups: dict[tuple[str, str, str, str], dict[int, dict]] = defaultdict(dict)
        for r in ctx.landmarks:
            if str(r.get("point_id", "")).isdigit():
                key = (r["clip_id"], str(r["source_frame"]), r["image_name"], r["group_id"])
                lm_groups[key][int(r["point_id"])] = r

        issues: list[Issue] = []

        # 1. Anchor-level EAR vs eye_left / eye_right check
        for key in sorted(lm_groups):
            clip_id, sf, img_name, gid = key
            st = state_lookup.get((clip_id, sf))
            if not st or st.get("visible_track") != "1":
                continue
            pts = lm_groups[key]
            face_uid = next(iter(pts.values())).get("face_uid", "")
            fdiag = face_diag_map.get(key)
            for side, state_field in (("left", "eye_left"), ("right", "eye_right")):
                spec = ear_cfg.get(side)
                if not spec:
                    continue
                ear = compute_eye_ear(pts, spec, face_diag=fdiag)
                if ear is None:
                    continue  # occluded/outside/degenerate denominator -> invalid, never force mismatch
                label = st.get(state_field, "")
                if label == "closed" and ear >= EAR_OPEN_MIN_FOR_CONTRADICTION:
                    issues.append(
                        Issue(
                            "X_EYE_EAR_MISMATCH",
                            "review",
                            clip_id=clip_id,
                            source_frame_start=int(sf),
                            source_frame_end=int(sf),
                            face_uid=face_uid,
                            field=state_field,
                            observed=f"{state_field}=closed but 6-pt EAR={ear:.3f} (>= {EAR_OPEN_MIN_FOR_CONTRADICTION:.2f})",
                            expected="eye state consistent with EAR or review visibility/eyelid placement",
                            evidence_ref=f"{img_name} group {gid}",
                        )
                    )
                elif label == "open" and ear <= EAR_CLOSED_MAX_FOR_CONTRADICTION:
                    issues.append(
                        Issue(
                            "X_EYE_EAR_MISMATCH",
                            "review",
                            clip_id=clip_id,
                            source_frame_start=int(sf),
                            source_frame_end=int(sf),
                            face_uid=face_uid,
                            field=state_field,
                            observed=f"{state_field}=open but 6-pt EAR={ear:.3f} (<= {EAR_CLOSED_MAX_FOR_CONTRADICTION:.2f})",
                            expected="eye state consistent with EAR or review visibility/eyelid placement",
                            evidence_ref=f"{img_name} group {gid}",
                        )
                    )

        # 2. Clip-level PERCLOS proxy check & cross-check with eyes_closed events
        events_by_clip: dict[str, list[dict]] = defaultdict(list)
        for ev in ctx.events:
            if ev.get("event") == "eyes_closed":
                events_by_clip[ev["clip_id"]].append(ev)

        fps = float(ctx.cfg.fps_num) / float(ctx.cfg.fps_den)
        for clip_id in sorted(states_by_clip):
            rows = states_by_clip[clip_id]
            proxy = compute_perclos_proxy(rows, min_coverage=PERCLOS_MIN_COVERAGE, fps=fps)
            last_sf = int(rows[-1]["source_frame"]) if rows else 0
            first_sf = int(rows[0]["source_frame"]) if rows else 0
            if proxy["status"] == "insufficient":
                issues.append(
                    Issue(
                        "X_EYE_PERCLOS_INSUFFICIENT",
                        "review",
                        clip_id=clip_id,
                        source_frame_start=first_sf,
                        source_frame_end=last_sf,
                        field="eye",
                        observed=f"observable eye coverage {proxy['coverage']:.1%} ({proxy['valid_frames']}/{proxy['total_frames']}) < 80%",
                        expected=f"PERCLOS proxy invalid/insufficient when coverage < 80% ({proxy['caveat']})",
                        evidence_ref=f"states.csv {clip_id} ({proxy['valid_frames']}/{proxy['total_frames']})",
                    )
                )
                continue

            evs = events_by_clip.get(clip_id, [])
            confirmed_evs = [e for e in evs if e.get("status") == "confirmed"]
            if confirmed_evs and proxy["closed_frames"] == 0:
                issues.append(
                    Issue(
                        "X_EYE_PERCLOS_CONFLICT",
                        "review",
                        clip_id=clip_id,
                        source_frame_start=first_sf,
                        source_frame_end=last_sf,
                        field="eyes_closed_event",
                        observed=f"{len(confirmed_evs)} confirmed eyes_closed event(s) while PERCLOS closed_frames=0",
                        expected="consistent closed-eye frames and eyes_closed event labels",
                        evidence_ref=f"events.csv {clip_id}",
                    )
                )
            elif proxy["perclos_proxy"] >= 0.15 and not evs:
                st_vis = [r if r.get("visible_track") == "1" else None for r in rows]
                long_runs = [(s, e) for s, e in evidence_runs(st_vis, "eye", "closed") if e - s + 1 >= 16]
                if long_runs:
                    issues.append(
                        Issue(
                            "X_EYE_PERCLOS_CONFLICT",
                            "review",
                            clip_id=clip_id,
                            source_frame_start=int(rows[long_runs[0][0]]["source_frame"]),
                            source_frame_end=int(rows[long_runs[0][1]]["source_frame"]),
                            field="eyes_closed_event",
                            observed=f"PERCLOS proxy={proxy['perclos_proxy']:.2%} with >=16f closed run but 0 eyes_closed events",
                            expected=f"eyes_closed event present for qualifying >=16f run ({proxy['caveat']})",
                            evidence_ref=f"states.csv {clip_id}",
                        )
                    )
        return issues


EXTENSION = EyeSignalExtension()

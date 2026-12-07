"""Bonus A — Read-only geometric sanity checker for 50-point facial landmarks.

Implements ``dms_lab.student_extensions.protocol.Extension`` with ``X_*`` rules:
  - X_GEO_SELF_INTERSECT: proper crossing of non-adjacent edges in closed clusters.
  - X_GEO_ID_ORDER: reversed or swapped point ID ordering along skeleton chains / L-R clusters.
  - X_GEO_INNER_OUTSIDE_OUTER: inner-lip points (42..49) placed outside outer-lip polygon (30..41).

All geometric tolerances are normalized by face-box diagonal or cluster span (never fixed pixels).
Closed eyes and closed lips with collinear/touching edges are explicitly valid and not flagged.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable

from dms_lab.report import Issue
from dms_lab.student_extensions.protocol import ExtensionContext

CLOSED_CLUSTERS = ("mattrai", "matphai", "moingoai", "moitrong")

# Ordered point chains expected to advance monotonically from start -> end endpoint.
CHAINS: tuple[tuple[str, tuple[int, ...], str], ...] = (
    ("longmaytrai", (0, 1, 2, 3, 4), "x"),
    ("longmayphai", (5, 6, 7, 8, 9), "x"),
    ("songmui", (10, 11, 12, 13), "y"),
    ("mattrai_upper", (14, 15, 16, 17, 18), "x"),
    ("mattrai_lower", (14, 21, 20, 19, 18), "x"),
    ("matphai_upper", (22, 23, 24, 25, 26), "x"),
    ("matphai_lower", (22, 29, 28, 27, 26), "x"),
    ("moingoai_upper", (30, 31, 32, 33, 34, 35, 36), "x"),
    ("moingoai_lower", (30, 41, 40, 39, 38, 37, 36), "x"),
    ("moitrong_upper", (42, 43, 44, 45, 46), "x"),
    ("moitrong_lower", (42, 49, 48, 47, 46), "x"),
)

CHAIN_TO_CLUSTER = {
    "longmaytrai": "longmaytrai",
    "longmayphai": "longmayphai",
    "songmui": "songmui",
    "mattrai_upper": "mattrai",
    "mattrai_lower": "mattrai",
    "matphai_upper": "matphai",
    "matphai_lower": "matphai",
    "moingoai_upper": "moingoai",
    "moingoai_lower": "moingoai",
    "moitrong_upper": "moitrong",
    "moitrong_lower": "moitrong",
}


def _finite_point(row: dict) -> tuple[float, float] | None:
    if row.get("visibility") == "outside":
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


def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def _proper_segment_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
    area_eps: float,
) -> bool:
    """Return True iff open segments (a,b) and (c,d) strictly cross (collinear/touching => False)."""
    abx, aby = b[0] - a[0], b[1] - a[1]
    cdx, cdy = d[0] - c[0], d[1] - c[1]
    o1 = _cross(abx, aby, c[0] - a[0], c[1] - a[1])
    o2 = _cross(abx, aby, d[0] - a[0], d[1] - a[1])
    o3 = _cross(cdx, cdy, a[0] - c[0], a[1] - c[1])
    o4 = _cross(cdx, cdy, b[0] - c[0], b[1] - c[1])
    if (o1 * o2 < 0.0) and (o3 * o4 < 0.0):
        return min(abs(o1), abs(o2), abs(o3), abs(o4)) > area_eps
    return False


def _point_to_segment_dist(
    p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]
) -> float:
    vx, vy = b[0] - a[0], b[1] - a[1]
    wx, wy = p[0] - a[0], p[1] - a[1]
    seg_len2 = vx * vx + vy * vy
    if seg_len2 <= 1e-12:
        return math.hypot(wx, wy)
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg_len2))
    proj_x, proj_y = a[0] + t * vx, a[1] + t * vy
    return math.hypot(p[0] - proj_x, p[1] - proj_y)


def _polygon_area(poly: list[tuple[float, float]]) -> float:
    n = len(poly)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def _point_in_polygon(p: tuple[float, float], poly: list[tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon for points strictly away from boundary."""
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            x_int = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_int:
                inside = not inside
    return inside


def _cluster_span(pts: Iterable[tuple[float, float]]) -> float:
    pts_list = list(pts)
    if len(pts_list) < 2:
        return 0.0
    xs = [p[0] for p in pts_list]
    ys = [p[1] for p in pts_list]
    return math.hypot(max(xs) - min(xs), max(ys) - min(ys))


def _face_scale(face_row: dict | None, coords: dict[int, tuple[float, float]]) -> float:
    if face_row:
        try:
            d = math.hypot(
                float(face_row["x2"]) - float(face_row["x1"]),
                float(face_row["y2"]) - float(face_row["y1"]),
            )
            if math.isfinite(d) and d > 1e-6:
                return d
        except (KeyError, TypeError, ValueError):
            pass
    span = _cluster_span(coords.values())
    return span if span > 1e-6 else 100.0


class GeometryExtension:
    """Read-only Bonus A checker validating topology, ID order, and lip containment."""

    name = "bonus_a_geometry"
    rule_ids = (
        "X_GEO_SELF_INTERSECT",
        "X_GEO_ID_ORDER",
        "X_GEO_INNER_OUTSIDE_OUTER",
    )

    def run(self, ctx: ExtensionContext) -> list[Issue]:
        faces_by_key: dict[tuple[str, str, str, str], dict] = {}
        for f in ctx.faces:
            key = (f["clip_id"], f["source_frame"], f["image_name"], f["group_id"])
            faces_by_key.setdefault(key, f)

        groups: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
        for r in ctx.landmarks:
            groups[(r["clip_id"], r["source_frame"], r["image_name"], r["group_id"])].append(r)

        issues: list[Issue] = []
        for key in sorted(groups):
            rows = groups[key]
            clip_id, sf, image_name, gid = key
            face_uid = rows[0].get("face_uid", "")
            face_row = faces_by_key.get(key)
            coords: dict[int, tuple[float, float]] = {}
            for r in rows:
                pid_str = str(r.get("point_id", ""))
                if not pid_str.isdigit():
                    continue
                pt = _finite_point(r)
                if pt is not None:
                    coords[int(pid_str)] = pt

            scale = _face_scale(face_row, coords)
            meta = dict(
                clip_id=clip_id,
                source_frame_start=int(sf) if str(sf).isdigit() else sf,
                source_frame_end=int(sf) if str(sf).isdigit() else sf,
                face_uid=face_uid,
                evidence_ref=f"{image_name} group {gid}",
            )

            # 1. Self-intersecting non-adjacent edges inside closed clusters
            for cname in CLOSED_CLUSTERS:
                sk = ctx.cfg.skeletons.get(cname)
                if not sk or any(pid not in coords for pid in sk.ids):
                    continue
                poly = [coords[pid] for pid in sk.ids]
                cspan = max(_cluster_span(poly), 0.1 * scale)
                area_eps = 1e-5 * cspan * cspan
                n = len(sk.ids)
                hit_pair: tuple[tuple[int, int], tuple[int, int]] | None = None
                for i in range(n):
                    i_next = (i + 1) % n
                    for j in range(i + 2, n):
                        if i == 0 and j == n - 1:
                            continue
                        j_next = (j + 1) % n
                        if _proper_segment_intersect(poly[i], poly[i_next], poly[j], poly[j_next], area_eps):
                            hit_pair = ((sk.ids[i], sk.ids[i_next]), (sk.ids[j], sk.ids[j_next]))
                            break
                    if hit_pair is not None:
                        break
                if hit_pair is not None:
                    e1, e2 = hit_pair
                    issues.append(
                        Issue(
                            "X_GEO_SELF_INTERSECT",
                            "error",
                            field=cname,
                            observed=f"edges p{e1[0]}-p{e1[1]} and p{e2[0]}-p{e2[1]} cross properly",
                            expected="simple non-self-intersecting closed contour (touching/collinear closed lids allowed)",
                            **meta,
                        )
                    )

            # 2. Monotonic ID order along chains + chain direction + L/R cluster swap
            flagged_clusters: set[str] = set()
            for chain_name, pids, axis in CHAINS:
                cluster = CHAIN_TO_CLUSTER[chain_name]
                if cluster in flagged_clusters or any(pid not in coords for pid in pids):
                    continue
                p_start, p_end = coords[pids[0]], coords[pids[-1]]
                dx, dy = p_end[0] - p_start[0], p_end[1] - p_start[1]
                span = math.hypot(dx, dy)
                if span <= 0.01 * scale:
                    continue
                ux, uy = dx / span, dy / span
                projs = [(coords[pid][0] - p_start[0]) * ux + (coords[pid][1] - p_start[1]) * uy for pid in pids]
                min_step = min(projs[k + 1] - projs[k] for k in range(len(projs) - 1))
                if min_step < -0.08 * span:
                    flagged_clusters.add(cluster)
                    issues.append(
                        Issue(
                            "X_GEO_ID_ORDER",
                            "error",
                            field=cluster,
                            observed=f"{chain_name} reversed step {min_step / span:.2f}x span",
                            expected=f"monotonic point order {pids[0]}..{pids[-1]}",
                            **meta,
                        )
                    )
                    continue
                # Orientation check: horizontal chains advance +x (image left->right); nose advances +y (top->tip)
                if axis == "x" and dx < -0.10 * span:
                    flagged_clusters.add(cluster)
                    issues.append(
                        Issue(
                            "X_GEO_ID_ORDER",
                            "error",
                            field=cluster,
                            observed=f"{chain_name} reversed horizontally (p{pids[-1]}.x < p{pids[0]}.x)",
                            expected=f"image left->right ordering p{pids[0]} -> p{pids[-1]}",
                            **meta,
                        )
                    )
                elif axis == "y" and dy < -0.10 * span:
                    flagged_clusters.add(cluster)
                    issues.append(
                        Issue(
                            "X_GEO_ID_ORDER",
                            "error",
                            field=cluster,
                            observed=f"{chain_name} reversed vertically (p{pids[-1]}.y < p{pids[0]}.y)",
                            expected="top-to-tip nose ordering p10 -> p13",
                            **meta,
                        )
                    )

            for left_name, right_name in (("mattrai", "matphai"), ("longmaytrai", "longmayphai")):
                l_pts = [coords[p] for p in ctx.cfg.skeletons[left_name].ids if p in coords]
                r_pts = [coords[p] for p in ctx.cfg.skeletons[right_name].ids if p in coords]
                if l_pts and r_pts:
                    lx = sum(p[0] for p in l_pts) / len(l_pts)
                    rx = sum(p[0] for p in r_pts) / len(r_pts)
                    if lx - rx > 0.10 * scale:
                        issues.append(
                            Issue(
                                "X_GEO_ID_ORDER",
                                "error",
                                field=f"{left_name}/{right_name}",
                                observed=f"{left_name} cx={lx:.1f} is right of {right_name} cx={rx:.1f}",
                                expected="image-left cluster stays left of image-right cluster",
                                **meta,
                            )
                        )

            # 3. Inner lip contained within outer lip polygon (boundary-tolerant for closed lips)
            outer_ids = ctx.cfg.skeletons["moingoai"].ids
            inner_ids = ctx.cfg.skeletons["moitrong"].ids
            if all(pid in coords for pid in outer_ids):
                outer_poly = [coords[pid] for pid in outer_ids]
                lip_span = max(_cluster_span(outer_poly), 0.1 * scale)
                boundary_tol = 0.025 * lip_span
                area = _polygon_area(outer_poly)
                degenerate = area <= 1e-3 * lip_span * lip_span
                for pid in inner_ids:
                    if pid not in coords:
                        continue
                    pt = coords[pid]
                    min_dist = min(
                        _point_to_segment_dist(pt, outer_poly[i], outer_poly[(i + 1) % len(outer_poly)])
                        for i in range(len(outer_poly))
                    )
                    if min_dist <= boundary_tol:
                        continue
                    if degenerate or not _point_in_polygon(pt, outer_poly):
                        issues.append(
                            Issue(
                                "X_GEO_INNER_OUTSIDE_OUTER",
                                "error",
                                point_id=pid,
                                field="moitrong",
                                observed=f"inner lip p{pid} outside moingoai (dist={min_dist / lip_span:.3f}x lip span)",
                                expected="inner lip points inside or on outer lip contour",
                                **meta,
                            )
                        )
        return issues


EXTENSION = GeometryExtension()

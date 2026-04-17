# -*- coding: utf-8 -*-
import math

from smartfixture.core.geom_utils import (
    vec_to_tuple,
    normalize,
    principal_axis_name_from_vector,
    project_bbox_length_to_axis,
    radial_lengths_from_bbox_by_axis,
)
from smartfixture.core.section_sampler import (
    sample_section_diameters,
    smooth_diameters,
    merge_diameter_segments,
    rank_clamp_candidates,
)


def _safe_surface(face):
    try:
        return face.Surface
    except Exception:
        return None


def _surface_type_name(surface):
    if surface is None:
        return ""
    try:
        return surface.__class__.__name__
    except Exception:
        return str(type(surface))


def _is_cylindrical_surface(surface):
    name = _surface_type_name(surface).lower()
    return "cylinder" in name


def _is_planar_surface(surface):
    name = _surface_type_name(surface).lower()
    return "plane" in name


def _get_cylinder_axis_and_radius(surface):
    axis = None
    radius = None

    try:
        axis = surface.Axis
    except Exception:
        axis = None

    try:
        radius = float(surface.Radius)
    except Exception:
        radius = None

    return axis, radius


def _face_has_circle_edges(face):
    circle_radii = []
    for edge in face.Edges:
        try:
            curve = edge.Curve
            cname = curve.__class__.__name__.lower()
            if "circle" in cname:
                circle_radii.append(float(curve.Radius))
        except Exception:
            continue

    if not circle_radii:
        return False, None

    return True, max(circle_radii)


def _collect_cylindrical_faces(shape):
    cyl_faces = []

    for i, face in enumerate(shape.Faces):
        surface = _safe_surface(face)
        if not surface or not _is_cylindrical_surface(surface):
            continue

        axis, radius = _get_cylinder_axis_and_radius(surface)
        if axis is None:
            continue

        axis_vec = normalize(vec_to_tuple(axis))
        axis_name = principal_axis_name_from_vector(vec_to_tuple(axis))

        cyl_faces.append({
            "index": i,
            "face": face,
            "surface": surface,
            "axis_vec": axis_vec,
            "axis_name": axis_name,
            "radius": float(radius) if radius is not None else 0.0,
            "diameter": float(radius * 2.0) if radius is not None else 0.0,
            "area": float(face.Area),
            "bbox": face.BoundBox,
        })

    return cyl_faces


def _collect_circular_planar_faces(shape):
    planar_faces = []

    for i, face in enumerate(shape.Faces):
        surface = _safe_surface(face)
        if not surface or not _is_planar_surface(surface):
            continue

        ok, circle_r = _face_has_circle_edges(face)
        if not ok:
            continue

        normal_vec = None
        try:
            normal_vec = surface.Axis
        except Exception:
            try:
                normal_vec = surface.Position.Axis
            except Exception:
                normal_vec = None

        if normal_vec is None:
            continue

        planar_faces.append({
            "index": i,
            "face": face,
            "surface": surface,
            "normal_vec": normalize(vec_to_tuple(normal_vec)),
            "axis_name": principal_axis_name_from_vector(vec_to_tuple(normal_vec)),
            "ref_radius": float(circle_r),
            "area": float(face.Area),
            "bbox": face.BoundBox,
        })

    return planar_faces


def _bbox_axis_center(bbox, axis_name):
    if axis_name == "X":
        return 0.5 * (bbox.XMin + bbox.XMax)
    elif axis_name == "Y":
        return 0.5 * (bbox.YMin + bbox.YMax)
    elif axis_name == "Z":
        return 0.5 * (bbox.ZMin + bbox.ZMax)
    raise ValueError(f"未知轴向: {axis_name}")


def _group_cylindrical_faces(cyl_faces, radius_tol=0.8, center_tol=2.0):
    """
    将 STEP 拆分后的圆柱面按：
    - 主轴方向一致
    - 半径接近
    - 位置中心接近
    合并成语义上的“圆柱组”
    """
    groups = []

    for item in cyl_faces:
        axis_name = item["axis_name"]
        radius = item["radius"]
        center = _bbox_axis_center(item["bbox"], axis_name)

        matched = False
        for g in groups:
            if g["axis_name"] != axis_name:
                continue
            if abs(g["radius"] - radius) > radius_tol:
                continue
            if abs(g["axis_center"] - center) > center_tol:
                continue

            g["faces"].append(item)
            g["area"] += item["area"]
            g["count"] += 1
            matched = True
            break

        if not matched:
            groups.append({
                "axis_name": axis_name,
                "radius": radius,
                "diameter": radius * 2.0,
                "axis_center": center,
                "area": item["area"],
                "count": 1,
                "faces": [item],
            })

    groups.sort(key=lambda g: (g["axis_name"], -g["area"], g["radius"]))
    return groups


def _vote_main_axis(cyl_faces, planar_faces, bbox):
    votes = {"X": 0.0, "Y": 0.0, "Z": 0.0}

    for item in cyl_faces:
        votes[item["axis_name"]] += item["area"] * 2.0

    for item in planar_faces:
        votes[item["axis_name"]] += item["area"] * 1.0

    total_vote = votes["X"] + votes["Y"] + votes["Z"]

    if total_vote > 1e-9:
        vote_ratio = {
            "X": 100.0 * votes["X"] / total_vote,
            "Y": 100.0 * votes["Y"] / total_vote,
            "Z": 100.0 * votes["Z"] / total_vote,
        }
        return max(votes, key=votes.get), votes, vote_ratio

    dims = {"X": bbox.XLength, "Y": bbox.YLength, "Z": bbox.ZLength}
    main_axis = max(dims, key=dims.get)
    vote_ratio = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    return main_axis, votes, vote_ratio


def analyze_rotational_shape(obj, tol_ratio=0.12):
    if not hasattr(obj, "Shape") or obj.Shape.isNull():
        raise ValueError(f"对象 {obj.Name} 不包含有效 Shape")

    shape = obj.Shape
    if len(shape.Faces) == 0 or shape.Volume <= 1e-6:
        raise ValueError(f"对象 {obj.Label} 不是可分析的实体零件")

    bbox = shape.BoundBox

    cyl_faces = _collect_cylindrical_faces(shape)
    planar_faces = _collect_circular_planar_faces(shape)
    cyl_groups = _group_cylindrical_faces(cyl_faces)

    main_axis, axis_votes_raw, axis_votes_ratio = _vote_main_axis(cyl_faces, planar_faces, bbox)

    length = project_bbox_length_to_axis(bbox, main_axis)
    r1, r2 = radial_lengths_from_bbox_by_axis(bbox, main_axis)
    est_diameter = max(r1, r2)

    radial_diff_ratio = 0.0
    if max(r1, r2) > 1e-9:
        radial_diff_ratio = abs(r1 - r2) / max(r1, r2)

    slender_ratio = 0.0
    if est_diameter > 1e-9:
        slender_ratio = length / est_diameter

    has_cylindrical_face = len(cyl_faces) > 0
    is_rotational_like = has_cylindrical_face or (radial_diff_ratio <= tol_ratio)

    has_inner_hole_hint = len(planar_faces) >= 2

    part_type = "unknown"
    if is_rotational_like:
        if slender_ratio >= 2.5:
            part_type = "shaft_like"
        elif slender_ratio <= 0.6:
            part_type = "disk_like"
        else:
            part_type = "general_rotational"

    if has_inner_hole_hint and part_type == "general_rotational":
        part_type = "sleeve_like_candidate"

    max_cyl_radius = 0.0
    if cyl_faces:
        max_cyl_radius = max(item["radius"] for item in cyl_faces)

    raw_samples = sample_section_diameters(obj, main_axis, sample_count=100)
    smooth_samples = smooth_diameters(raw_samples, window=2)
    segments = merge_diameter_segments(smooth_samples, tol_abs=1.5, min_len_ratio=0.03)
    clamp_candidates = rank_clamp_candidates(segments)

    result = {
        "name": obj.Name,
        "label": obj.Label,
        "main_axis": main_axis,
        "length": float(length),
        "estimated_max_diameter": float(est_diameter),
        "bbox_radial_lengths": (float(r1), float(r2)),
        "radial_diff_ratio": float(radial_diff_ratio),
        "slender_ratio": float(slender_ratio),
        "is_rotational_like": bool(is_rotational_like),
        "part_type": part_type,
        "volume": float(shape.Volume),

        "raw_cylindrical_face_count": len(cyl_faces),
        "merged_cylindrical_group_count": len(cyl_groups),
        "circular_planar_face_count": len(planar_faces),
        "max_cylindrical_radius": float(max_cyl_radius),

        "axis_votes_raw": axis_votes_raw,
        "axis_votes_ratio": axis_votes_ratio,
        "cylindrical_groups": [
            {
                "axis_name": g["axis_name"],
                "diameter": float(g["diameter"]),
                "radius": float(g["radius"]),
                "face_count": g["count"],
                "area": float(g["area"]),
                "axis_center": float(g["axis_center"]),
            }
            for g in cyl_groups
        ],

        "section_samples": smooth_samples,
        "segments": segments,
        "clamp_candidates": clamp_candidates[:3],

        "bbox": {
            "X": float(bbox.XLength),
            "Y": float(bbox.YLength),
            "Z": float(bbox.ZLength),
        },
    }
    return result


def format_rotational_result(result: dict) -> str:
    r1, r2 = result["bbox_radial_lengths"]
    vr = result["axis_votes_ratio"]

    lines = [
        f"对象: {result['label']} ({result['name']})",
        f"主轴方向: {result['main_axis']}",
        f"总长度: {result['length']:.3f} mm",
        f"估计最大外径: {result['estimated_max_diameter']:.3f} mm",
        f"径向包围尺寸: {r1:.3f} mm, {r2:.3f} mm",
        f"径向差异比: {result['radial_diff_ratio']:.4f}",
        f"长径比: {result['slender_ratio']:.4f}",
        f"原始圆柱面数量: {result['raw_cylindrical_face_count']}",
        f"合并后圆柱组数量: {result['merged_cylindrical_group_count']}",
        f"圆形平面端面数量: {result['circular_planar_face_count']}",
        f"最大圆柱半径: {result['max_cylindrical_radius']:.3f} mm",
        f"轴投票占比: X={vr['X']:.1f}%, Y={vr['Y']:.1f}%, Z={vr['Z']:.1f}%",
        f"是否近似回转体: {'是' if result['is_rotational_like'] else '否'}",
        f"初步类别: {result['part_type']}",
    ]

    cyl_groups = result.get("cylindrical_groups", [])
    if cyl_groups:
        lines.append("圆柱组:")
        for i, g in enumerate(cyl_groups[:6], 1):
            lines.append(
                f"  {i}. axis={g['axis_name']}, D={g['diameter']:.1f} mm, "
                f"faces={g['face_count']}, area={g['area']:.1f}"
            )

    segments = result.get("segments", [])
    if segments:
        lines.append("阶梯段:")
        for i, seg in enumerate(segments[:6], 1):
            lines.append(
                f"  {i}. [{seg['s0']:.1f}, {seg['s1']:.1f}] "
                f"L={seg['length']:.1f} mm, D={seg['diameter']:.1f} mm"
            )

    cands = result.get("clamp_candidates", [])
    if cands:
        lines.append("候选夹持段:")
        for i, seg in enumerate(cands[:3], 1):
            lines.append(
                f"  {i}. [{seg['s0']:.1f}, {seg['s1']:.1f}] "
                f"L={seg['length']:.1f} mm, D={seg['diameter']:.1f} mm, "
                f"score={seg['score']:.3f}"
            )

    return "\n".join(lines)
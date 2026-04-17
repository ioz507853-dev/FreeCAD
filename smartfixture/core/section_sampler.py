# -*- coding: utf-8 -*-
import math
import FreeCAD as App
import Part


def _axis_to_dir(axis_name: str):
    if axis_name == "X":
        return App.Vector(1, 0, 0)
    elif axis_name == "Y":
        return App.Vector(0, 1, 0)
    elif axis_name == "Z":
        return App.Vector(0, 0, 1)
    else:
        raise ValueError(f"未知轴向: {axis_name}")


def _axis_bounds_from_bbox(bbox, axis_name: str):
    if axis_name == "X":
        return bbox.XMin, bbox.XMax
    elif axis_name == "Y":
        return bbox.YMin, bbox.YMax
    elif axis_name == "Z":
        return bbox.ZMin, bbox.ZMax
    else:
        raise ValueError(f"未知轴向: {axis_name}")


def _make_plane_point(axis_name: str, s: float):
    if axis_name == "X":
        return App.Vector(s, 0, 0)
    elif axis_name == "Y":
        return App.Vector(0, s, 0)
    elif axis_name == "Z":
        return App.Vector(0, 0, s)
    else:
        raise ValueError(f"未知轴向: {axis_name}")


def _bbox_diameter_of_section(section_shape, axis_name: str):
    """
    用截面线框的包围盒估计截面外径
    对主轴为X/Y/Z的情况，取另外两个方向的最大包络尺寸
    """
    if section_shape.isNull():
        return 0.0

    bbox = section_shape.BoundBox
    if axis_name == "X":
        return max(bbox.YLength, bbox.ZLength)
    elif axis_name == "Y":
        return max(bbox.XLength, bbox.ZLength)
    elif axis_name == "Z":
        return max(bbox.XLength, bbox.YLength)
    else:
        raise ValueError(f"未知轴向: {axis_name}")


def sample_section_diameters(obj, axis_name: str, sample_count: int = 80):
    """
    沿主轴做平面切片，估计各位置截面直径
    返回:
    [
        {"s": 12.3, "diameter": 40.0},
        ...
    ]
    """
    if not hasattr(obj, "Shape") or obj.Shape.isNull():
        raise ValueError(f"对象 {obj.Name} 不包含有效 Shape")

    shape = obj.Shape
    bbox = shape.BoundBox
    smin, smax = _axis_bounds_from_bbox(bbox, axis_name)

    if smax - smin <= 1e-9:
        return []

    normal = _axis_to_dir(axis_name)
    samples = []

    # 避免切到最边界导致截面不稳定，留一点边距
    margin = (smax - smin) * 0.01
    start = smin + margin
    end = smax - margin

    if end <= start:
        start = smin
        end = smax

    for i in range(sample_count):
        t = i / max(sample_count - 1, 1)
        s = start + (end - start) * t
        p = _make_plane_point(axis_name, s)

        try:
            section = shape.section(Part.Plane(p, normal).toShape())
            d = _bbox_diameter_of_section(section, axis_name)
        except Exception:
            d = 0.0

        samples.append({
            "s": float(s),
            "diameter": float(d),
        })

    return samples


def smooth_diameters(samples, window: int = 2):
    """
    简单滑动平均，减少数值抖动
    """
    if not samples:
        return []

    ds = [item["diameter"] for item in samples]
    smoothed = []

    n = len(ds)
    for i in range(n):
        lo = max(0, i - window)
        hi = min(n, i + window + 1)
        val = sum(ds[lo:hi]) / (hi - lo)
        smoothed.append({
            "s": samples[i]["s"],
            "diameter": float(val),
        })

    return smoothed


def merge_diameter_segments(samples, tol_abs: float = 1.0, min_len_ratio: float = 0.03):
    """
    将相近直径的连续采样点合并为阶梯段
    tol_abs: 直径绝对容差(mm)
    """
    if not samples:
        return []

    segments = []
    cur = {
        "s0": samples[0]["s"],
        "s1": samples[0]["s"],
        "diameters": [samples[0]["diameter"]],
    }

    for item in samples[1:]:
        d = item["diameter"]
        cur_mean = sum(cur["diameters"]) / len(cur["diameters"])

        if abs(d - cur_mean) <= tol_abs:
            cur["s1"] = item["s"]
            cur["diameters"].append(d)
        else:
            segments.append(cur)
            cur = {
                "s0": item["s"],
                "s1": item["s"],
                "diameters": [d],
            }

    segments.append(cur)

    # 转成标准输出
    result = []
    total_len = samples[-1]["s"] - samples[0]["s"]
    min_seg_len = max(total_len * min_len_ratio, 0.5)

    for seg in segments:
        seg_len = seg["s1"] - seg["s0"]
        mean_d = sum(seg["diameters"]) / len(seg["diameters"])
        if seg_len >= min_seg_len and mean_d > 1e-6:
            result.append({
                "s0": float(seg["s0"]),
                "s1": float(seg["s1"]),
                "length": float(seg_len),
                "diameter": float(mean_d),
            })

    return result


def rank_clamp_candidates(segments):
    """
    简单规则：
    - 优先较长的圆柱段
    - 直径不能太小
    - 中间段优先于端部过短段
    """
    if not segments:
        return []

    max_len = max(seg["length"] for seg in segments)
    max_d = max(seg["diameter"] for seg in segments)

    ranked = []
    total_start = min(seg["s0"] for seg in segments)
    total_end = max(seg["s1"] for seg in segments)
    total_len = total_end - total_start if total_end > total_start else 1.0

    for seg in segments:
        center = 0.5 * (seg["s0"] + seg["s1"])
        center_norm = (center - total_start) / total_len

        # 离中间越近越好
        center_score = 1.0 - abs(center_norm - 0.5) * 2.0
        center_score = max(0.0, center_score)

        length_score = seg["length"] / max_len if max_len > 1e-9 else 0.0
        diameter_score = seg["diameter"] / max_d if max_d > 1e-9 else 0.0

        score = 0.5 * length_score + 0.3 * diameter_score + 0.2 * center_score

        ranked.append({
            "s0": seg["s0"],
            "s1": seg["s1"],
            "length": seg["length"],
            "diameter": seg["diameter"],
            "score": float(score),
        })

    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked
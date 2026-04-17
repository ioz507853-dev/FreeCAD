# -*- coding: utf-8 -*-
import math


def vec_to_tuple(v):
    return (float(v.x), float(v.y), float(v.z))


def norm(v):
    return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)


def normalize(v):
    n = norm(v)
    if n < 1e-12:
        return (0.0, 0.0, 0.0)
    return (v[0] / n, v[1] / n, v[2] / n)


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def abs_dot(a, b):
    return abs(dot(a, b))


def principal_axis_name_from_vector(v):
    """
    将任意方向向量归并到 X/Y/Z 三个主方向中
    """
    x, y, z = [abs(i) for i in normalize(v)]
    if x >= y and x >= z:
        return "X"
    elif y >= x and y >= z:
        return "Y"
    else:
        return "Z"


def project_bbox_length_to_axis(bbox, axis_name):
    if axis_name == "X":
        return bbox.XLength
    elif axis_name == "Y":
        return bbox.YLength
    elif axis_name == "Z":
        return bbox.ZLength
    else:
        raise ValueError(f"未知轴向: {axis_name}")


def radial_lengths_from_bbox_by_axis(bbox, axis_name):
    if axis_name == "X":
        return bbox.YLength, bbox.ZLength
    elif axis_name == "Y":
        return bbox.XLength, bbox.ZLength
    elif axis_name == "Z":
        return bbox.XLength, bbox.YLength
    else:
        raise ValueError(f"未知轴向: {axis_name}")
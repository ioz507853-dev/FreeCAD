# -*- coding: utf-8 -*-
import FreeCAD as App


def has_valid_shape(obj) -> bool:
    if not hasattr(obj, "Shape"):
        return False

    shape = obj.Shape
    if shape is None or shape.isNull():
        return False

    return True


def is_solid_like_object(obj) -> bool:
    if not has_valid_shape(obj):
        return False

    # 排除自动生成的夹具对象
    name = getattr(obj, "Name", "")
    label = getattr(obj, "Label", "")

    excluded_prefixes = ("ChuckBody", "Jaw_", "Tailstock")
    if name.startswith(excluded_prefixes) or label.startswith(excluded_prefixes):
        return False

    shape = obj.Shape

    try:
        if len(shape.Faces) == 0:
            return False
    except Exception:
        return False

    try:
        if shape.Volume <= 1e-6:
            return False
    except Exception:
        return False

    return True


def get_shape_basic_info(obj):
    if not has_valid_shape(obj):
        raise ValueError(f"对象 {obj.Name} 不包含有效 Shape")

    shape = obj.Shape
    bbox = shape.BoundBox
    com = shape.CenterOfMass

    info = {
        "name": obj.Name,
        "label": obj.Label,
        "volume": shape.Volume,
        "area": shape.Area,
        "center_of_mass": (com.x, com.y, com.z),
        "bbox": {
            "xmin": bbox.XMin,
            "ymin": bbox.YMin,
            "zmin": bbox.ZMin,
            "xmax": bbox.XMax,
            "ymax": bbox.YMax,
            "zmax": bbox.ZMax,
            "xlen": bbox.XLength,
            "ylen": bbox.YLength,
            "zlen": bbox.ZLength,
        },
    }
    return info


def format_shape_info(info: dict) -> str:
    bbox = info["bbox"]
    com = info["center_of_mass"]

    return (
        f"对象: {info['label']} ({info['name']})\n"
        f"体积: {info['volume']:.3f} mm^3\n"
        f"表面积: {info['area']:.3f} mm^2\n"
        f"质心: ({com[0]:.3f}, {com[1]:.3f}, {com[2]:.3f})\n"
        f"包围盒尺寸: X={bbox['xlen']:.3f}, Y={bbox['ylen']:.3f}, Z={bbox['zlen']:.3f} mm"
    )


def print_shape_info(info: dict):
    App.Console.PrintMessage(format_shape_info(info) + "\n")
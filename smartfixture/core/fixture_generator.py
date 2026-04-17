# -*- coding: utf-8 -*-
import math
import FreeCAD as App
import Part

# 可选: "auto" / "min" / "max"
# - auto: 自动选择更靠近推荐夹持段的一端
# - min : 强制卡盘放在主轴最小坐标端
# - max : 强制卡盘放在主轴最大坐标端
CHUCK_SIDE = "auto"


def _axis_unit_vector(axis_name: str):
    if axis_name == "X":
        return App.Vector(1, 0, 0)
    elif axis_name == "Y":
        return App.Vector(0, 1, 0)
    elif axis_name == "Z":
        return App.Vector(0, 0, 1)
    raise ValueError(f"未知轴向: {axis_name}")


def _make_rotation_from_z(axis_name: str):
    if axis_name == "X":
        return App.Rotation(App.Vector(0, 1, 0), -90)
    elif axis_name == "Y":
        return App.Rotation(App.Vector(1, 0, 0), 90)
    elif axis_name == "Z":
        return App.Rotation()
    raise ValueError(f"未知轴向: {axis_name}")


def _axis_bounds(shape, axis_name: str):
    bbox = shape.BoundBox
    if axis_name == "X":
        return bbox.XMin, bbox.XMax
    elif axis_name == "Y":
        return bbox.YMin, bbox.YMax
    elif axis_name == "Z":
        return bbox.ZMin, bbox.ZMax
    raise ValueError(f"未知轴向: {axis_name}")


def _is_segment_near_min_end(part_obj, axis_name: str, seg):
    shape = part_obj.Shape
    smin, smax = _axis_bounds(shape, axis_name)
    seg_center = 0.5 * (seg["s0"] + seg["s1"])
    return abs(seg_center - smin) <= abs(seg_center - smax)


def _resolve_near_min_end(part_obj, axis_name: str, seg):
    auto_near_min_end = _is_segment_near_min_end(part_obj, axis_name, seg)
    if CHUCK_SIDE == "min":
        return True
    if CHUCK_SIDE == "max":
        return False
    return auto_near_min_end


def _axis_end_center_point(part_obj, axis_name: str, use_min_end: bool):
    shape = part_obj.Shape
    bbox = shape.BoundBox
    center = shape.CenterOfMass

    if axis_name == "X":
        s = bbox.XMin if use_min_end else bbox.XMax
        return App.Vector(s, center.y, center.z)
    elif axis_name == "Y":
        s = bbox.YMin if use_min_end else bbox.YMax
        return App.Vector(center.x, s, center.z)
    elif axis_name == "Z":
        s = bbox.ZMin if use_min_end else bbox.ZMax
        return App.Vector(center.x, center.y, s)
    else:
        raise ValueError(f"未知轴向: {axis_name}")


def _segment_offset_from_end(part_obj, axis_name: str, seg, near_min_end: bool):
    shape = part_obj.Shape
    smin, smax = _axis_bounds(shape, axis_name)

    if near_min_end:
        return max(seg["s0"] - smin, 0.0)
    else:
        return max(smax - seg["s1"], 0.0)


def _make_chuck_body(
    doc,
    axis_name: str,
    chuck_front_center,
    chuck_outer_diameter: float,
    chuck_inner_diameter: float,
    chuck_length: float,
    grow_negative_axis: bool,
):
    outer = Part.makeCylinder(chuck_outer_diameter / 2.0, chuck_length)
    inner = Part.makeCylinder(chuck_inner_diameter / 2.0, chuck_length)

    if grow_negative_axis:
        outer.translate(App.Vector(0, 0, -chuck_length))
        inner.translate(App.Vector(0, 0, -chuck_length))
    # else: 前端面在 z=0，本体朝 +Z 生长

    body_shape = outer.cut(inner)

    obj = doc.addObject("Part::Feature", "ChuckBody")
    obj.Shape = body_shape

    rot = _make_rotation_from_z(axis_name)
    obj.Placement = App.Placement(chuck_front_center, rot)
    return obj


def _make_local_prism(length_x: float, width_y: float, height_z: float):
    return Part.makeBox(length_x, width_y, height_z)


def _make_local_base(
    angle_deg: float,
    inner_r: float,
    tangential_width: float,
    z0: float,
):
    angle_rad = math.radians(angle_deg)

    ux = math.cos(angle_rad)
    uy = math.sin(angle_rad)

    tx = -math.sin(angle_rad)
    ty = math.cos(angle_rad)

    return App.Vector(
        ux * inner_r + tx * (-tangential_width / 2.0),
        uy * inner_r + ty * (-tangential_width / 2.0),
        z0
    )


def _place_local_shape(doc, shape, name: str, axis_name: str, angle_deg: float, base_point, local_base):
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape

    local_rot = App.Rotation(App.Vector(0, 0, 1), angle_deg)
    main_rot = _make_rotation_from_z(axis_name)
    final_rot = main_rot.multiply(local_rot)

    final_base = base_point.add(main_rot.multVec(local_base))
    obj.Placement = App.Placement(final_base, final_rot)
    return obj


def _make_single_jaw_block(
    doc,
    axis_name: str,
    chuck_front_plane_point,
    jaw_radial_length: float,
    jaw_tangential_width: float,
    jaw_axial_height: float,
    clamp_radius: float,
    angle_deg: float,
    grow_positive_axis: bool,
    axial_offset: float,
    clearance: float = 0.5,
):
    shape = _make_local_prism(jaw_radial_length, jaw_tangential_width, jaw_axial_height)

    inner_r = clamp_radius + clearance
    if grow_positive_axis:
        z0 = axial_offset
    else:
        z0 = -axial_offset - jaw_axial_height

    local_base = _make_local_base(
        angle_deg=angle_deg,
        inner_r=inner_r,
        tangential_width=jaw_tangential_width,
        z0=z0,
    )

    return _place_local_shape(
        doc=doc,
        shape=shape,
        name=f"Jaw_{int(angle_deg)}",
        axis_name=axis_name,
        angle_deg=angle_deg,
        base_point=chuck_front_plane_point,
        local_base=local_base,
    )


def _make_single_jaw_slide(
    doc,
    axis_name: str,
    chuck_front_plane_point,
    slide_radial_length: float,
    slide_tangential_width: float,
    slide_axial_height: float,
    clamp_radius: float,
    angle_deg: float,
    grow_positive_axis: bool,
    clearance: float = 0.5,
):
    if slide_axial_height <= 1e-6:
        return None

    shape = _make_local_prism(slide_radial_length, slide_tangential_width, slide_axial_height)

    # 滑块比夹持块更靠外一点，看起来更像“爪座/导轨”
    inner_r = clamp_radius + clearance + max(0.5, slide_radial_length * 0.15)
    z0 = 0.0 if grow_positive_axis else -slide_axial_height

    local_base = _make_local_base(
        angle_deg=angle_deg,
        inner_r=inner_r,
        tangential_width=slide_tangential_width,
        z0=z0,
    )

    return _place_local_shape(
        doc=doc,
        shape=shape,
        name=f"JawSlide_{int(angle_deg)}",
        axis_name=axis_name,
        angle_deg=angle_deg,
        base_point=chuck_front_plane_point,
        local_base=local_base,
    )


def create_simplified_three_jaw_fixture(doc, part_obj, analysis: dict, params: dict):
    axis_name = analysis["main_axis"]
    axis_vec = _axis_unit_vector(axis_name)
    seg = params["recommended_segment"]

    clamp_d = float(params["target_clamp_diameter"])
    clamp_depth = float(params["recommended_clamp_depth"])
    jaw_width = float(params["jaw_width"])
    recommended_chuck_size = float(params["recommended_chuck_size"])
    part_length = float(analysis["length"])

    near_min_end = _resolve_near_min_end(part_obj, axis_name, seg)

    # ===== 统一基准：工件被夹持端端面 =====
    part_end_center = _axis_end_center_point(part_obj, axis_name, use_min_end=near_min_end)
    segment_offset = _segment_offset_from_end(part_obj, axis_name, seg, near_min_end)

    small_shaft_mode = clamp_d < 35.0

    # ===== 卡盘尺寸 =====
    if small_shaft_mode:
        chuck_outer_diameter = max(clamp_d * 2.0, 34.0)
        chuck_outer_diameter = min(chuck_outer_diameter, max(part_length * 0.40, clamp_d * 1.8), recommended_chuck_size)

        chuck_inner_diameter = clamp_d + max(2.0, clamp_d * 0.10)

        chuck_length = max(clamp_depth * 1.0, 8.0)
        chuck_length = min(chuck_length, max(part_length * 0.14, 8.0), recommended_chuck_size * 0.16)

        jaw_radial_length = max(clamp_d * 0.30, 5.0)
        jaw_tangential_width = max(min(jaw_width, clamp_d * 0.45), 5.0)
        jaw_axial_height = max(min(seg["length"] * 0.45, clamp_depth * 0.9), 4.0)

        slide_radial_length = max(jaw_radial_length * 0.55, 3.0)
        slide_tangential_width = max(jaw_tangential_width * 0.55, 3.0)
    else:
        chuck_outer_diameter = max(recommended_chuck_size, clamp_d * 1.8)
        chuck_inner_diameter = clamp_d + 8.0
        chuck_length = max(recommended_chuck_size * 0.45, clamp_depth * 2.0)

        jaw_radial_length = max(clamp_depth * 0.75, 10.0)
        jaw_tangential_width = max(min(jaw_width, clamp_d * 0.65), 8.0)
        jaw_axial_height = max(min(seg["length"] * 0.60, clamp_depth * 1.00), 8.0)

        slide_radial_length = max(jaw_radial_length * 0.50, 5.0)
        slide_tangential_width = max(jaw_tangential_width * 0.55, 4.0)

    # ===== 卡盘始终按端面放 =====
    end_gap = 0.5

    if near_min_end:
        chuck_front_center = part_end_center.add(axis_vec.multiply(-end_gap))
        jaws_grow_positive_axis = True
        chuck_grow_negative_axis = True
    else:
        chuck_front_center = part_end_center.add(axis_vec.multiply(+end_gap))
        jaws_grow_positive_axis = False
        chuck_grow_negative_axis = False

    # ===== 夹爪块放在推荐夹持段附近 =====
    # 只让夹持块覆盖有效接触区，不再让整个夹爪无限拉长
    effective_contact_depth = min(seg["length"], max(clamp_depth * 0.8, seg["length"] * 0.45))
    jaw_axial_height = min(jaw_axial_height, effective_contact_depth)

    # 夹持块起始位置 = 夹持段起始偏移
    jaw_block_offset = segment_offset

    # 滑块长度 = 从卡盘前端面接到夹持块背面
    slide_axial_height = max(jaw_block_offset - 0.5, 0.0)

    clamp_radius = clamp_d / 2.0

    created = []

    chuck = _make_chuck_body(
        doc=doc,
        axis_name=axis_name,
        chuck_front_center=chuck_front_center,
        chuck_outer_diameter=chuck_outer_diameter,
        chuck_inner_diameter=chuck_inner_diameter,
        chuck_length=chuck_length,
        grow_negative_axis=chuck_grow_negative_axis,
    )
    created.append(chuck)

    for ang in (0, 120, 240):
        slide = _make_single_jaw_slide(
            doc=doc,
            axis_name=axis_name,
            chuck_front_plane_point=chuck_front_center,
            slide_radial_length=slide_radial_length,
            slide_tangential_width=slide_tangential_width,
            slide_axial_height=slide_axial_height,
            clamp_radius=clamp_radius,
            angle_deg=ang,
            grow_positive_axis=jaws_grow_positive_axis,
            clearance=0.5,
        )
        if slide is not None:
            created.append(slide)

        jaw = _make_single_jaw_block(
            doc=doc,
            axis_name=axis_name,
            chuck_front_plane_point=chuck_front_center,
            jaw_radial_length=jaw_radial_length,
            jaw_tangential_width=jaw_tangential_width,
            jaw_axial_height=jaw_axial_height,
            clamp_radius=clamp_radius,
            angle_deg=ang,
            grow_positive_axis=jaws_grow_positive_axis,
            axial_offset=jaw_block_offset,
            clearance=0.5,
        )
        created.append(jaw)

    return created

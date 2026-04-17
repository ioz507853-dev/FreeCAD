# -*- coding: utf-8 -*-


def _pick_chuck_size(clamp_diameter: float) -> int:
    """
    根据夹持直径粗略推荐卡盘公称规格
    """
    if clamp_diameter <= 50:
        return 125
    elif clamp_diameter <= 80:
        return 160
    elif clamp_diameter <= 120:
        return 200
    elif clamp_diameter <= 180:
        return 250
    else:
        return 315


def _solve_three_jaw_params(analysis: dict, case_result: dict):
    seg = case_result.get("recommended_segment")
    if not seg:
        raise ValueError("缺少推荐夹持段，无法计算夹具参数")

    clamp_diameter = float(seg["diameter"])
    clamp_length = float(seg["length"])
    part_length = float(analysis.get("length", 0.0))
    slender_ratio = float(analysis.get("slender_ratio", 0.0))

    chuck_size = _pick_chuck_size(clamp_diameter)

    # 第一版经验规则
    clamp_depth = min(max(clamp_diameter * 0.35, 12.0), clamp_length * 0.8)
    jaw_width = max(clamp_diameter * 0.30, 18.0)
    jaw_height = max(clamp_diameter * 0.45, 20.0)
    jaw_count = 3
    gripping_mode = "external_clamping"

    need_tailstock = False
    if slender_ratio >= 6.0 or part_length > clamp_diameter * 6.0:
        need_tailstock = True

    return {
        "fixture_type": case_result["fixture_type"],
        "fixture_template": case_result["fixture_template"],
        "recommended_chuck_size": float(chuck_size),
        "jaw_count": jaw_count,
        "gripping_mode": gripping_mode,
        "target_clamp_diameter": clamp_diameter,
        "recommended_clamp_length": clamp_length,
        "recommended_clamp_depth": float(clamp_depth),
        "jaw_width": float(jaw_width),
        "jaw_height": float(jaw_height),
        "need_tailstock": need_tailstock,
        "recommended_segment": seg,
        "notes": [
            "优先采用推荐夹持段进行外圆夹持",
            "夹持深度按夹持直径和夹持段长度综合确定",
            "爪宽、爪高采用经验比例估算",
        ]
    }


def _solve_chuck_with_tailstock_params(analysis: dict, case_result: dict):
    result = _solve_three_jaw_params(analysis, case_result)
    result["fixture_type"] = "chuck_with_tailstock"
    result["need_tailstock"] = True
    result["tailstock_type"] = "live_center"
    result["notes"].append("该零件长径比较大，建议尾座辅助支撑")
    return result


def solve_fixture_parameters(analysis: dict, case_result: dict):
    if not case_result:
        raise ValueError("缺少案例匹配结果")

    fixture_type = case_result.get("fixture_type", "")

    if fixture_type == "three_jaw_chuck":
        return _solve_three_jaw_params(analysis, case_result)
    elif fixture_type == "chuck_with_tailstock":
        return _solve_chuck_with_tailstock_params(analysis, case_result)
    else:
        raise NotImplementedError(f"暂未支持的夹具类型: {fixture_type}")


def format_fixture_params(params: dict) -> str:
    seg = params["recommended_segment"]

    lines = [
        f"夹具类型: {params['fixture_type']}",
        f"模板名称: {params['fixture_template']}",
        f"推荐卡盘规格: {params['recommended_chuck_size']:.0f} mm",
        f"夹持方式: {params['gripping_mode']}",
        f"爪数: {params['jaw_count']}",
        f"目标夹持直径: {params['target_clamp_diameter']:.3f} mm",
        f"推荐夹持段: [{seg['s0']:.1f}, {seg['s1']:.1f}] "
        f"L={seg['length']:.1f} mm, D={seg['diameter']:.1f} mm",
        f"推荐夹持深度: {params['recommended_clamp_depth']:.3f} mm",
        f"爪宽: {params['jaw_width']:.3f} mm",
        f"爪高: {params['jaw_height']:.3f} mm",
        f"是否需要尾座: {'是' if params['need_tailstock'] else '否'}",
    ]

    if params.get("tailstock_type"):
        lines.append(f"尾座类型: {params['tailstock_type']}")

    notes = params.get("notes", [])
    if notes:
        lines.append("设计说明:")
        for i, n in enumerate(notes, 1):
            lines.append(f"  {i}. {n}")

    return "\n".join(lines)
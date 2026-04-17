# -*- coding: utf-8 -*-
from smartfixture.core.case_base import load_cases


def _score_case(case, analysis):
    score = 0.0
    reasons = []

    part_type = analysis.get("part_type", "unknown")
    length = analysis.get("length", 0.0)
    diameter = analysis.get("estimated_max_diameter", 0.0)
    slender_ratio = analysis.get("slender_ratio", 0.0)

    if case["part_type"] == part_type:
        score += 0.35
        reasons.append(f"零件类别匹配: {part_type}")
    elif case["part_type"] == "sleeve_like_candidate" and part_type == "general_rotational":
        score += 0.10
        reasons.append("类别部分相近")
    else:
        return -1.0, ["零件类别不匹配"]

    if case["min_diameter"] <= diameter <= case["max_diameter"]:
        score += 0.20
        reasons.append("直径范围匹配")
    else:
        return -1.0, ["直径范围不匹配"]

    if case["min_length"] <= length <= case["max_length"]:
        score += 0.15
        reasons.append("长度范围匹配")
    else:
        return -1.0, ["长度范围不匹配"]

    if case["min_slender_ratio"] <= slender_ratio <= case["max_slender_ratio"]:
        score += 0.20
        reasons.append("长径比范围匹配")
    else:
        score += 0.05
        reasons.append("长径比接近但不完全匹配")

    score += 0.10 * case.get("priority", 0.5)
    reasons.append(f"案例优先级加权: {case.get('priority', 0.5)}")

    return score, reasons


def select_recommended_segment(analysis):
    candidates = analysis.get("clamp_candidates", [])
    if candidates:
        return candidates[0]

    segments = analysis.get("segments", [])
    if segments:
        segments = sorted(segments, key=lambda x: (x["length"], x["diameter"]), reverse=True)
        return segments[0]

    return None


def match_fixture_case(analysis):
    cases = load_cases()
    matched = []

    for case in cases:
        score, reasons = _score_case(case, analysis)
        if score < 0:
            continue

        matched.append({
            "case": case,
            "score": float(score),
            "reasons": reasons,
        })

    if not matched:
        return None

    matched.sort(key=lambda x: x["score"], reverse=True)
    best = matched[0]
    segment = select_recommended_segment(analysis)

    return {
        "case_id": best["case"]["id"],
        "case_name": best["case"]["name"],
        "fixture_type": best["case"]["fixture_type"],
        "fixture_template": best["case"]["fixture_template"],
        "score": best["score"],
        "reasons": best["reasons"] + best["case"].get("rules", []),
        "recommended_segment": segment,
        "all_matches": matched[:5],
    }


def format_case_match_result(result: dict) -> str:
    if not result:
        return "未找到合适的夹具案例。"

    lines = [
        f"推荐案例: {result['case_name']} ({result['case_id']})",
        f"夹具类型: {result['fixture_type']}",
        f"模板名称: {result['fixture_template']}",
        f"匹配得分: {result['score']:.3f}",
    ]

    seg = result.get("recommended_segment")
    if seg:
        lines.append(
            f"推荐夹持段: [{seg['s0']:.1f}, {seg['s1']:.1f}] "
            f"L={seg['length']:.1f} mm, D={seg['diameter']:.1f} mm"
        )

    reasons = result.get("reasons", [])
    if reasons:
        lines.append("匹配依据:")
        for i, r in enumerate(reasons, 1):
            lines.append(f"  {i}. {r}")

    return "\n".join(lines)
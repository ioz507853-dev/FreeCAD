# -*- coding: utf-8 -*-
import FreeCAD as App

from smartfixture.core.fixture_generator import create_simplified_three_jaw_fixture


def remove_old_fixture_objects(doc):
    prefixes = ("ChuckBody", "Jaw_")
    to_remove = []

    for obj in doc.Objects:
        if obj.Name.startswith(prefixes) or obj.Label.startswith(prefixes):
            to_remove.append(obj.Name)

    for name in to_remove:
        try:
            doc.removeObject(name)
        except Exception:
            pass


def auto_assemble_fixture(doc, part_obj, analysis: dict, case_result: dict, params: dict):
    fixture_type = params.get("fixture_type", "")

    remove_old_fixture_objects(doc)

    if fixture_type in ("three_jaw_chuck", "chuck_with_tailstock"):
        objs = create_simplified_three_jaw_fixture(doc, part_obj, analysis, params)
    else:
        raise NotImplementedError(f"暂未支持的装配类型: {fixture_type}")

    doc.recompute()
    return objs
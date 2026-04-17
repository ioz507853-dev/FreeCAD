# -*- coding: utf-8 -*-
import os
import json
import FreeCAD as App


def get_case_library_path():
    return os.path.join(
        App.getUserAppDataDir(),
        "Mod",
        "SmartFixtureWB",
        "smartfixture",
        "library",
        "cases",
        "cases.json",
    )


def load_cases():
    path = get_case_library_path()
    if not os.path.exists(path):
        raise FileNotFoundError(f"案例库不存在: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("案例库格式错误，根节点应为列表")

    return data
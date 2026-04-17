# -*- coding: utf-8 -*-
import os
import FreeCAD as App
import ImportGui


def ensure_document():
    doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument("SmartFixtureDoc")
    return doc


def get_doc_object_names(doc):
    return [obj.Name for obj in doc.Objects]


def import_step_file(filepath: str):
    """
    导入 STEP 文件，并返回新导入的对象列表
    """
    if not filepath:
        raise ValueError("未提供文件路径")

    if not os.path.exists(filepath):
        raise FileNotFoundError(f"文件不存在: {filepath}")

    ext = os.path.splitext(filepath)[1].lower()
    if ext not in [".step", ".stp"]:
        raise ValueError("当前仅支持 STEP/STP 文件")

    doc = ensure_document()
    before_names = set(get_doc_object_names(doc))

    ImportGui.insert(filepath, doc.Name)
    doc.recompute()

    after_objs = doc.Objects
    new_objects = [obj for obj in after_objs if obj.Name not in before_names]

    return doc, new_objects
# -*- coding: utf-8 -*-
from PySide import QtGui
import FreeCAD as App
import FreeCADGui as Gui

from smartfixture.core.logger import info, error
from smartfixture.core.part_inspector import is_solid_like_object
from smartfixture.core.rotational_analyzer import (
    analyze_rotational_shape,
    format_rotational_result,
)


class AnalyzePartCommand:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": "识别零件",
            "ToolTip": "识别回转类零件的关键尺寸与特征",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        if doc is None:
            QtGui.QMessageBox.warning(None, "Smart Fixture", "当前没有打开的文档。")
            return

        # 先看当前选择
        try:
            selection = Gui.Selection.getSelection()
        except Exception:
            selection = []

        solid_selection = [obj for obj in selection if is_solid_like_object(obj)]

        if solid_selection:
            obj = solid_selection[0]
        else:
            # 如果用户没选中实体，就从文档里找第一个实体对象
            solid_objs = [obj for obj in doc.Objects if is_solid_like_object(obj)]

            if not solid_objs:
                QtGui.QMessageBox.warning(None, "Smart Fixture", "没有找到可分析的实体零件对象。")
                return

            obj = solid_objs[0]

        try:
            result = analyze_rotational_shape(obj)
            msg = format_rotational_result(result)

            App.Console.PrintMessage(msg + "\n\n")
            QtGui.QMessageBox.information(None, "Smart Fixture - 识别结果", msg)

            info(f"完成回转类识别: {obj.Label}")
        except Exception as e:
            error(str(e))
            QtGui.QMessageBox.critical(None, "Smart Fixture - 识别失败", str(e))
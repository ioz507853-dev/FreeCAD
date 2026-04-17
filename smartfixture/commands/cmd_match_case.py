# -*- coding: utf-8 -*-
from PySide import QtGui
import FreeCAD as App
import FreeCADGui as Gui

from smartfixture.core.logger import info, error
from smartfixture.core.part_inspector import is_solid_like_object
from smartfixture.core.rotational_analyzer import analyze_rotational_shape
from smartfixture.core.case_matcher import match_fixture_case, format_case_match_result


class MatchCaseCommand:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": "匹配案例",
            "ToolTip": "根据零件特征检索夹具案例",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        if doc is None:
            QtGui.QMessageBox.warning(None, "Smart Fixture", "当前没有打开的文档。")
            return

        try:
            selection = Gui.Selection.getSelection()
        except Exception:
            selection = []

        solid_selection = [obj for obj in selection if is_solid_like_object(obj)]

        if solid_selection:
            obj = solid_selection[0]
        else:
            solid_objs = [obj for obj in doc.Objects if is_solid_like_object(obj)]
            if not solid_objs:
                QtGui.QMessageBox.warning(None, "Smart Fixture", "没有找到可分析的实体零件对象。")
                return
            obj = solid_objs[0]

        try:
            analysis = analyze_rotational_shape(obj)
            result = match_fixture_case(analysis)
            msg = format_case_match_result(result)

            App.Console.PrintMessage(msg + "\n\n")
            QtGui.QMessageBox.information(None, "Smart Fixture - 案例匹配结果", msg)

            info(f"完成案例匹配: {obj.Label}")
        except Exception as e:
            error(str(e))
            QtGui.QMessageBox.critical(None, "Smart Fixture - 案例匹配失败", str(e))
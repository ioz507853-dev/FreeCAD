# -*- coding: utf-8 -*-
from PySide import QtGui
import FreeCAD as App
import FreeCADGui as Gui

from smartfixture.core.logger import info, error
from smartfixture.core.part_inspector import is_solid_like_object
from smartfixture.core.rotational_analyzer import analyze_rotational_shape
from smartfixture.core.case_matcher import match_fixture_case
from smartfixture.core.param_solver import solve_fixture_parameters, format_fixture_params
from smartfixture.core.assembler import auto_assemble_fixture


class AutoAssembleCommand:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": "自动装配",
            "ToolTip": "自动生成简化夹具并完成装配",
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
            case_result = match_fixture_case(analysis)
            params = solve_fixture_parameters(analysis, case_result)

            created = auto_assemble_fixture(doc, obj, analysis, case_result, params)

            msg = (
                format_fixture_params(params)
                + "\n\n"
                + f"已生成夹具对象数量: {len(created)}"
            )

            App.Console.PrintMessage(msg + "\n\n")
            QtGui.QMessageBox.information(None, "Smart Fixture - 自动装配结果", msg)

            if Gui.ActiveDocument is not None:
                Gui.ActiveDocument.ActiveView.viewAxonometric()
                Gui.SendMsgToActiveView("ViewFit")

            info(f"完成自动装配: {obj.Label}")
        except Exception as e:
            error(str(e))
            QtGui.QMessageBox.critical(None, "Smart Fixture - 自动装配失败", str(e))
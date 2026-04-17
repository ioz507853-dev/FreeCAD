# -*- coding: utf-8 -*-
from PySide import QtGui
import FreeCAD as App

from smartfixture.core.logger import info, error
from smartfixture.core.part_loader import import_step_file
from smartfixture.core.part_inspector import (
    has_valid_shape,
    get_shape_basic_info,
    format_shape_info,
)


class ImportPartCommand:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": "导入零件",
            "ToolTip": "导入 STEP 回转类零件模型",
        }

    def IsActive(self):
        return True

    def Activated(self):
        import FreeCADGui as Gui
        filepath, _ = QtGui.QFileDialog.getOpenFileName(
            None,
            "选择 STEP 零件文件",
            "",
            "STEP Files (*.step *.stp)"
        )

        if not filepath:
            info("用户取消了文件选择")
            return

        try:
            doc, new_objects = import_step_file(filepath)

            if not new_objects:
                QtGui.QMessageBox.warning(
                    None,
                    "Smart Fixture",
                    "文件已导入，但未检测到新对象。"
                )
                return

            shape_infos = []
            for obj in new_objects:
                if has_valid_shape(obj):
                    data = get_shape_basic_info(obj)
                    shape_infos.append(data)
                    App.Console.PrintMessage(format_shape_info(data) + "\n\n")

            if not shape_infos:
                QtGui.QMessageBox.warning(
                    None,
                    "Smart Fixture",
                    "已导入对象，但没有找到可分析的 Shape。"
                )
                return

            msg = "\n\n".join(format_shape_info(item) for item in shape_infos[:3])

            QtGui.QMessageBox.information(
                None,
                "Smart Fixture - 导入成功",
                msg
            )

            info(f"成功导入文件: {filepath}")
            doc.recompute()
            Gui.SendMsgToActiveView("ViewFit")

        except Exception as e:
            error(str(e))
            QtGui.QMessageBox.critical(
                None,
                "Smart Fixture - 导入失败",
                str(e)
            )
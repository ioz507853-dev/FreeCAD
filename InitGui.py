# -*- coding: utf-8 -*-
import os
import FreeCAD as App
import FreeCADGui as Gui


class SmartFixtureWorkbench(Gui.Workbench):
    MenuText = "Smart Fixture"
    ToolTip = "回转类零件智能夹具设计平台"
    Icon = os.path.join(
        App.getUserAppDataDir(),
        "Mod",
        "SmartFixtureWB",
        "Resources",
        "icons",
        "smartfixture.svg"
    )

    def Initialize(self):
        from smartfixture.commands.cmd_import_part import ImportPartCommand
        from smartfixture.commands.cmd_analyze_part import AnalyzePartCommand
        from smartfixture.commands.cmd_match_case import MatchCaseCommand
        from smartfixture.commands.cmd_auto_assemble import AutoAssembleCommand

        Gui.addCommand("SF_ImportPart", ImportPartCommand())
        Gui.addCommand("SF_AnalyzePart", AnalyzePartCommand())
        Gui.addCommand("SF_MatchCase", MatchCaseCommand())
        Gui.addCommand("SF_AutoAssemble", AutoAssembleCommand())

        self.command_list = [
            "SF_ImportPart",
            "SF_AnalyzePart",
            "SF_MatchCase",
            "SF_AutoAssemble",
        ]

        self.appendToolbar("Smart Fixture Tools", self.command_list)
        self.appendMenu("Smart Fixture", self.command_list)

        App.Console.PrintMessage("SmartFixtureWorkbench initialized.\n")

    def Activated(self):
        App.Console.PrintMessage("Smart Fixture workbench activated.\n")

    def Deactivated(self):
        App.Console.PrintMessage("Smart Fixture workbench deactivated.\n")

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(SmartFixtureWorkbench())
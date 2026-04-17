# Logger module
# -*- coding: utf-8 -*-
import FreeCAD as App


def info(msg: str):
    App.Console.PrintMessage(f"[SmartFixture] {msg}\n")


def warn(msg: str):
    App.Console.PrintWarning(f"[SmartFixture] {msg}\n")


def error(msg: str):
    App.Console.PrintError(f"[SmartFixture] {msg}\n")
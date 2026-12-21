# -*- coding: utf-8 -*-
def launch():
    from pyrevit import revit
    from bktavler import workflow
    return workflow.launch(revit.doc,revit.uidoc)

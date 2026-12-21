# -*- coding: utf-8 -*-
def loaded_links(doc):
    from Autodesk.Revit.DB import FilteredElementCollector,RevitLinkInstance
    return [link for link in FilteredElementCollector(doc).OfClass(RevitLinkInstance) if link.GetLinkDocument() is not None]

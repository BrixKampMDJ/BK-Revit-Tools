# -*- coding: utf-8 -*-
"""Controlled shared parameter binding to Generic Models; project or standard definitions."""
from Autodesk.Revit.DB import BuiltInCategory,Transaction,BuiltInParameterGroup

def bind(doc,definition):
    app=doc.Application
    # Verify matching existing name/GUID before adding anything.
    for e in __import__('Autodesk').Revit.DB.FilteredElementCollector(doc).OfClass(__import__('Autodesk').Revit.DB.ParameterElement):
        if e.GetDefinition().Name==definition.Name:
            from Autodesk.Revit.DB import SharedParameterElement
            if isinstance(e,SharedParameterElement) and str(e.GuidValue).lower()==str(definition.GUID).lower():return False
            raise ValueError('Parameter name already exists with a different GUID: '+definition.Name)
    cats=app.Create.NewCategorySet();cats.Insert(doc.Settings.Categories.get_Item(BuiltInCategory.OST_GenericModel))
    binding=app.Create.NewInstanceBinding(cats)
    tx=Transaction(doc,'B&K - Tilføj Shared Parameter');tx.Start()
    try:
        ok=doc.ParameterBindings.Insert(definition,binding,BuiltInParameterGroup.PG_DATA)
        if not ok:raise ValueError('Revit rejected binding')
        tx.Commit();return True
    except:
        tx.RollBack();raise

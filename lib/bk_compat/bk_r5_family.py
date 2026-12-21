# -*- coding: utf-8 -*-
"""B&K DørProxy R5. Create RFA with actual Shared Instance Parameters.
Revit 2025 / pyRevit, must execute inside Revit. No silent overwrite.
"""
import os
from Autodesk.Revit.DB import (Transaction,SaveAsOptions,CurveArray,CurveArrArray,
 Line,XYZ,Plane,SketchPlane,GroupTypeId,FilteredElementCollector,FamilySymbol,BuiltInCategory)
from bk_compat.bk_r4_setup import catalog,IDENTITY

FAMILY_NAME='BK_DørProxy'

def create(doc,template_path,output_path,standard_path,project_path,extra_names=None):
    if os.path.exists(output_path):
        raise ValueError('Family eksisterer allerede. Ingen overskrivning: '+output_path)
    if not os.path.isfile(template_path):raise ValueError('Family-skabelon mangler')
    definitions=catalog(doc,standard_path,project_path)
    names=list(IDENTITY)
    for name in (extra_names or []):
        if name not in names:names.append(name)
    missing=[name for name in names if name not in definitions]
    if missing:raise ValueError('Shared Parameter-definitioner mangler: '+', '.join(missing))
    family_doc=doc.Application.NewFamilyDocument(template_path)
    try:
        if family_doc.OwnerFamily.FamilyCategory.Id.IntegerValue != int(BuiltInCategory.OST_GenericModel):
            raise ValueError('Vælg en Generic Model .rft-skabelon')
        tx=Transaction(family_doc,'B&K - Opret DørProxy geometri og Shared Parameters');tx.Start()
        try:
            manager=family_doc.FamilyManager
            existing={p.Definition.Name:p for p in manager.Parameters}
            for name in names:
                definition=definitions[name]
                if name in existing:
                    p=existing[name]
                    if not p.IsShared or str(p.GUID).lower()!=str(definition.GUID).lower():
                        raise ValueError('GUID-konflikt i family: '+name)
                    if not p.IsInstance:raise ValueError('Parameter skal være Instance: '+name)
                else:
                    manager.AddParameter(definition,GroupTypeId.Data,True)
            # 100 mm cube: control object, not a door jamb solid.
            q=100.0/304.8
            pts=[XYZ(-q/2,-q/2,0),XYZ(q/2,-q/2,0),XYZ(q/2,q/2,0),XYZ(-q/2,q/2,0)]
            loop=CurveArray()
            for i in range(4):loop.Append(Line.CreateBound(pts[i],pts[(i+1)%4]))
            loops=CurveArrArray();loops.Append(loop)
            plane=SketchPlane.Create(family_doc,Plane.CreateByNormalAndOrigin(XYZ.BasisZ,XYZ.Zero))
            family_doc.FamilyCreate.NewExtrusion(True,loops,plane,q)
            tx.Commit()
        except:
            tx.RollBack();raise
        options=SaveAsOptions();options.OverwriteExistingFile=False
        family_doc.SaveAs(output_path,options)
    finally:
        family_doc.Close(False)
    return names

def loaded(doc):
    for symbol in FilteredElementCollector(doc).OfClass(FamilySymbol,BuiltInCategory):
        if symbol.Family.Name==FAMILY_NAME:return symbol
    return None

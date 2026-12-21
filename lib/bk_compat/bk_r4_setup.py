# -*- coding: utf-8 -*-
"""Revit 2025: read two shared parameter files, preserve GUIDs, bind proxy parameters."""
import os
from Autodesk.Revit.DB import (FilteredElementCollector,ParameterElement,SharedParameterElement,
 BuiltInCategory,Transaction,InstanceBinding,GroupTypeId)

IDENTITY=['BK_DørARKUniqueId','BK_DørARKLinkId','BK_DørNummer']

def definitions(app,path):
    if not path or not os.path.isfile(path):return {}
    previous=app.SharedParametersFilename
    try:
        app.SharedParametersFilename=path
        f=app.OpenSharedParameterFile()
        if f is None:raise ValueError('Shared Parameter-fil kan ikke åbnes: '+path)
        found={}
        for group in f.Groups:
            for definition in group.Definitions:
                if definition.Name in found and str(found[definition.Name].GUID)!=str(definition.GUID):
                    raise ValueError('Dubletnavn i samme fil: '+definition.Name)
                found[definition.Name]=definition
        return found
    finally:app.SharedParametersFilename=previous

def catalog(doc,standard_path,project_path):
    a=definitions(doc.Application,standard_path);b=definitions(doc.Application,project_path)
    for name in set(a)&set(b):
        if str(a[name].GUID).lower()!=str(b[name].GUID).lower():
            raise ValueError('GUID-konflikt mellem standard/projekt: '+name)
    combined=dict(b);combined.update(a)
    return combined

def ensure_bindings(doc,defs,names):
    current={}
    for e in FilteredElementCollector(doc).OfClass(ParameterElement):
        current.setdefault(e.GetDefinition().Name,[]).append(e)
    app=doc.Application
    missing=[]
    for name in names:
        if name not in defs:raise ValueError('Mangler Shared Parameter-definition: '+name)
        matches=current.get(name,[])
        if matches:
            if len(matches)!=1 or not isinstance(matches[0],SharedParameterElement) or str(matches[0].GuidValue).lower()!=str(defs[name].GUID).lower():
                raise ValueError('Eksisterende parameter har forkert GUID eller dublet: '+name)
        else:missing.append(name)
    if not missing:return 0
    tx=Transaction(doc,'B&K - Opret dørproxy projektbindinger');tx.Start()
    try:
        cats=app.Create.NewCategorySet();cats.Insert(doc.Settings.Categories.get_Item(BuiltInCategory.OST_GenericModel))
        for name in missing:
            binding=app.Create.NewInstanceBinding(cats)
            if not doc.ParameterBindings.Insert(defs[name],binding,GroupTypeId.Data):
                raise ValueError('Revit afviste binding: '+name)
        tx.Commit()
    except:
        tx.RollBack();raise
    return len(missing)

def setup(doc,standard_path,project_path):
    defs=catalog(doc,standard_path,project_path)
    return ensure_bindings(doc,defs,IDENTITY)

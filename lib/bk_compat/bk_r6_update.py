# -*- coding: utf-8 -*-
"""Update existing BK_DørProxy family with missing Shared Instance Parameters.
No existing GUID, type/instance, geometry, or values are replaced.
"""
from Autodesk.Revit.DB import (FilteredElementCollector,Family,Transaction,GroupTypeId,IFamilyLoadOptions,FamilySource)
from bk_compat.bk_r4_setup import catalog,IDENTITY

class KeepExisting(IFamilyLoadOptions):
    def OnFamilyFound(self,familyInUse,overwriteParameterValues):
        overwriteParameterValues.Value=False
        return True
    def OnSharedFamilyFound(self,sharedFamily,familyInUse,source,overwriteParameterValues):
        source.Value=FamilySource.Family
        overwriteParameterValues.Value=False
        return True

def update(doc,standard_path,project_path,extras=None):
    families=[f for f in FilteredElementCollector(doc).OfClass(Family) if f.Name=='BK_DørProxy']
    if len(families)!=1:raise ValueError('Der skal findes præcis én indlæst BK_DørProxy-family')
    defs=catalog(doc,standard_path,project_path)
    names=list(IDENTITY)
    for n in (extras or []):
        if n not in names:names.append(n)
    missing=[n for n in names if n not in defs]
    if missing:raise ValueError('Mangler Shared Parameter-definitioner: '+', '.join(missing))
    family_doc=doc.EditFamily(families[0])
    try:
        fm=family_doc.FamilyManager
        existing={p.Definition.Name:p for p in fm.Parameters}
        to_add=[]
        for n in names:
            if n in existing:
                p=existing[n]
                if not p.IsShared or str(p.GUID).lower()!=str(defs[n].GUID).lower() or not p.IsInstance:
                    raise ValueError('Eksisterende familyparameter har forkert GUID eller binding: '+n)
            else:to_add.append(n)
        if not to_add:return 0
        tx=Transaction(family_doc,'B&K - Opdater DørProxy Shared Parameters');tx.Start()
        try:
            for n in to_add:fm.AddParameter(defs[n],GroupTypeId.Data,True)
            tx.Commit()
        except:
            tx.RollBack();raise
        # Loading a family is a document mutation; preserve existing parameter values.
        family_doc.LoadFamily(doc,KeepExisting())
        return len(to_add)
    finally:
        family_doc.Close(False)

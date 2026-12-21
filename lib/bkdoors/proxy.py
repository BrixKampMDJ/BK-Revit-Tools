# -*- coding: utf-8 -*-
"""Revit 2025 linked-door proxy placement with identity and position check."""
from Autodesk.Revit.DB import (FilteredElementCollector,RevitLinkInstance,Family,FamilySymbol,FamilyInstance,LocationPoint,Transaction,XYZ,ElementId)
from Autodesk.Revit.DB.Structure import StructuralType

def target(doc,key):
    link_uid,door_uid=key.split('|',1)
    link=doc.GetElement(link_uid)
    if not isinstance(link,RevitLinkInstance):raise ValueError('Arkitektlink findes ikke')
    ld=link.GetLinkDocument()
    if ld is None:raise ValueError('Arkitektlink er ikke indlæst')
    door=ld.GetElement(door_uid)
    if door is None:raise ValueError('Døren findes ikke i linket')
    loc=door.Location
    if not isinstance(loc,LocationPoint):raise ValueError('Døren har ikke punktplacering')
    point=link.GetTotalTransform().OfPoint(loc.Point)
    return link,door,point

def family_symbol(doc):
    for sym in FilteredElementCollector(doc).OfClass(FamilySymbol):
        if sym.Family.Name=='BK_DørProxy':return sym
    raise ValueError('Indlæs BK_DørProxy.rfa i modellen først')

def place(doc,key,record):
    link,door,point=target(doc,key)
    if record.get('proxyUid'):
        existing=doc.GetElement(record['proxyUid'])
        if existing is not None:raise ValueError('Proxy findes allerede; ingen dublet oprettes')
    symbol=family_symbol(doc)
    tx=Transaction(doc,'B&K Døre - Indsæt proxy ved linked dør');tx.Start()
    try:
        if not symbol.IsActive:symbol.Activate();doc.Regenerate()
        instance=doc.Create.NewFamilyInstance(point,symbol,StructuralType.NonStructural)
        # Write identity only when actual shared instance parameters exist.
        values={'BK_DørARKUniqueId':door.UniqueId,'BK_DørARKLinkId':link.UniqueId,'BK_DørNummer':record.get('architect',{}).get('doorNumber','')}
        for name,value in values.items():
            p=instance.LookupParameter(name)
            if p is None or p.IsReadOnly:raise ValueError('Proxy mangler obligatorisk parameter: '+name)
            p.Set(value or '')
        tx.Commit()
    except:
        tx.RollBack();raise
    record['proxyUid']=instance.UniqueId
    return instance.UniqueId

def validate(doc,key,record,tolerance_mm=150):
    link,door,point=target(doc,key)
    uid=record.get('proxyUid')
    proxy=doc.GetElement(uid) if uid else None
    if proxy is None:return 'MANGLER_PROXY'
    if not isinstance(proxy.Location,LocationPoint):return 'UGYLDIG_PROXY'
    for name,expected in [('BK_DørARKUniqueId',door.UniqueId),('BK_DørARKLinkId',link.UniqueId)]:
        p=proxy.LookupParameter(name)
        if p is None or p.AsString()!=expected:return 'IDENTITETSKONFLIKT'
    p=proxy.LookupParameter('BK_DørNummer')
    if p is None or (p.AsString() or '')!=record.get('architect',{}).get('doorNumber',''):return 'DØRNUMMERKONFLIKT'
    if proxy.Location.Point.DistanceTo(point)>tolerance_mm/304.8:return 'PLACERINGSKONFLIKT'
    # This checks point-to-door origin, NOT actual solid intersection with the jamb.
    return 'POSITION_OG_IDENTITET_OK_GEOMETRI_IKKE_VERIFICERET'

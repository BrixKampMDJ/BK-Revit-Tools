# -*- coding: utf-8 -*-
"""Conservative linked-door transform, handedness and proxy-position audit.
No claim of true jamb solid intersection: family geometry varies by architect.
"""
from Autodesk.Revit.DB import (XYZ,LocationPoint,FilteredElementCollector,RevitLinkInstance,
 FamilyInstance,Options,Solid,GeometryInstance,Transform)
from bkdoors.proxy import target

def orientation(doc,key,offset_mm=100):
    link,door,center=target(doc,key)
    transform=link.GetTotalTransform()
    facing=transform.OfVector(door.FacingOrientation).Normalize()
    hand=transform.OfVector(door.HandOrientation).Normalize()
    mirrored=bool(door.Mirrored)
    # A configurable proxy offset towards hinge-side is only a heuristic.
    side=-1 if mirrored else 1
    point=center.Add(hand.Multiply(side*offset_mm/304.8))
    return {'point':point,'origin':center,'facing':facing,'hand':hand,
            'mirrored':mirrored,'hingeHeuristic':True}

def audit(doc,key,record,tolerance_mm=150):
    from bkdoors.proxy import validate
    basic=validate(doc,key,record,tolerance_mm)
    if basic!='POSITION_OG_IDENTITET_OK_GEOMETRI_IKKE_VERIFICERET':return basic
    info=orientation(doc,key)
    proxy=doc.GetElement(record['proxyUid'])
    if proxy is None or not isinstance(proxy.Location,LocationPoint):return 'MANGLER_PROXY'
    # Separate point/identity check from physical solid collision.
    return 'IDENTITET_OK_KARMGEOMETRI_IKKE_VERIFICERET'

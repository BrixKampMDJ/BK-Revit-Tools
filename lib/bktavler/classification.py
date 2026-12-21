# -*- coding: utf-8 -*-
"""BK-REVIT-04H.9 DEV, classification-aware assignment for approved 04H.8 R5.
Loads existing R5 modules; never changes existing group or model JSON schema.
"""
import clr
clr.AddReference('RevitAPI')
from Autodesk.Revit.DB import OverrideGraphicSettings, Color as RevitColor, FilteredElementCollector
from Autodesk.Revit.Exceptions import OperationCanceledException
from pyrevit import revit, forms
import bktavler.registry as R
import bktavler.window as core
import bktavler.adapter as adapter

NEUTRAL = 'INGEN'
_INSTALLED = False
_ORIGINAL_COLOR_ASSIGNMENT = adapter.assignment_with_colors
_ORIGINAL_CORE_EXECUTE = adapter._original_execute


def classification(doc, e, data):
    kind = (R.group_type(doc, e) or '').strip()
    if kind == NEUTRAL:
        if R.text(e,'BK_Tavle') or R.text(e,'BK_Gruppe'):
            return 'neutral_conflict'
        return 'neutral'
    if not kind:
        return 'missing'
    if kind not in R.group_types(data):
        return 'unknown'
    details = data.get('settings',{}).get('groupTypeDetails',{}).get(kind,{})
    if not details.get('active',True):
        return 'inactive'
    return 'valid'


def audit(doc, data):
    counts = dict(valid=0,neutral=0,missing=0,unknown=0,inactive=0,neutral_conflict=0)
    for e in R.fixtures(doc):
        counts[classification(doc,e,data)] += 1
    return counts


def preflight(ui):
    data = R.read(ui.doc)
    counts = audit(ui.doc,data)
    problems = sum(counts[k] for k in ('missing','unknown','inactive','neutral_conflict'))
    if not problems:
        return True
    text = ('Modelkontrol foer gruppetildeling:\n\n'
            'Uden gruppetype: {missing}\n'
            'Ukendt gruppetype: {unknown}\n'
            'Deaktiveret gruppetype: {inactive}\n'
            'INGEN med gruppetildeling: {neutral_conflict}\n\n'
            'Gyldige: {valid} | INGEN: {neutral}\n\n'
            'Vil du fortsaette? Vaelg Nej for at afbryde og gaa til Opsaetning > Family Types.').format(**counts)
    return bool(forms.alert(text,yes=True,no=True,title='B&K Tavler - modelkontrol'))


def assign_filtered(ui,gid):
    doc,uidoc=ui.doc,ui.uidoc
    board,group=core.find_group(doc,gid)
    group_kind=(group.get('groupType','') or '').strip()
    if not group_kind or group_kind==NEUTRAL:
        raise ValueError('Vaelg en gruppe med en aktiv, gyldig gruppetype')
    data=R.read(doc)
    if group_kind not in R.group_types(data):
        raise ValueError('Gruppetype findes ikke i projektets JSON')
    if not data.get('settings',{}).get('groupTypeDetails',{}).get(group_kind,{}).get('active',True):
        raise ValueError('Gruppetype er deaktiveret')
    if not preflight(ui):
        ui.get('Status').Text='Tildeling annulleret efter modelkontrol'
        return
    view=doc.ActiveView
    original={}
    colors=R.colors(data)
    def color(e, rgb):
        eid=e.Id
        ident=eid.IntegerValue
        if ident not in original:
            original[ident]=(eid,OverrideGraphicSettings(view.GetElementOverrides(eid)))
        o=OverrideGraphicSettings(view.GetElementOverrides(eid))
        c=RevitColor(int(rgb[0]),int(rgb[1]),int(rgb[2]))
        o.SetProjectionLineColor(c)
        o.SetCutLineColor(c)
        view.SetElementOverrides(eid,o)
    try:
        visible=set(e.Id.IntegerValue for e in FilteredElementCollector(doc,view.Id).WhereElementIsNotElementType().ToElements())
        relevant=[]
        for e in R.fixtures(doc):
            if e.Id.IntegerValue not in visible:continue
            if classification(doc,e,data)!='valid':continue
            if R.group_type(doc,e)!=group_kind:continue
            relevant.append(e)
        with revit.Transaction('BK - Midlertidige gruppetypefarver'):
            for e in relevant:
                panel=R.text(e,'BK_Tavle');number=R.text(e,'BK_Gruppe')
                active=(panel==board.get('panel','') and number==group['groupNumber'])
                color(e,colors['active' if active else 'other' if panel and number else 'missing'])
        uidoc.RefreshActiveView()
        # Reuse the R5 transaction and live counter. It rejects wrong types,
        # invalid loads and capacity overflow before modifying parameters.
        # Newly assigned elements use the existing R5 immediate-color callback.
        ui._bk_r4_color_state=(view,original,colors['active'])
        ui._bk_mark_assigned=lambda element:adapter.mark_newly_assigned(ui,element)
        _ORIGINAL_CORE_EXECUTE(ui,'assign',gid)
    finally:
        ui._bk_mark_assigned=None
        ui._bk_r4_color_state=None
        if original:
            with revit.Transaction('BK - Gendan tegningsgrafik'):
                for eid,settings in original.values():
                    if doc.GetElement(eid):view.SetElementOverrides(eid,settings)
            uidoc.RefreshActiveView()


def patched_execute(ui,name,value):
    if name=='assign':
        return assign_filtered(ui,value)
    return adapter.execute(ui,name,value)


def launch(doc,uidoc):
    global _INSTALLED
    # Adapter.launch reinstalls its own handler, so patch AFTER launch.
    ui = adapter.launch(doc,uidoc)
    core.execute = patched_execute
    _INSTALLED = True
    return ui

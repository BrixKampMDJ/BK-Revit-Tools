# -*- coding: utf-8 -*-
"""Type audit and conservative floor/group-type demand calculations."""
import math
from pyrevit import forms, revit, script
from Autodesk.Revit.DB import BuiltInParameter
import bktavler.registry as R
import bktavler.capacity as CAP


def family_types(doc):
    items = {}
    for e in R.fixtures(doc):
        key = e.GetTypeId().IntegerValue
        if key not in items:
            items[key] = {'type': doc.GetElement(e.GetTypeId()), 'elements': []}
        items[key]['elements'].append(e)
    return items


def type_name(t):
    p = t.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM)
    return (p.AsString() or '?') if p else '?'


def audit(doc, allow_edit=True):
    data = R.read(doc)
    allowed = R.group_types(data)
    found = family_types(doc)
    output = script.get_output()
    rows = []
    issues = {}
    for key, item in sorted(found.items()):
        t = item['type']
        pmax = t.LookupParameter('BK_GruppeBelastning')
        pgroup = t.LookupParameter('BK_GruppeType')
        maximum = pmax.AsInteger() if pmax else 0
        gt = (pgroup.AsString() or '').strip() if pgroup else ''
        problem = []
        if not pmax or maximum <= 0: problem.append('LOAD MISSING')
        if not pgroup or not gt: problem.append('TYPE MISSING')
        elif allowed and gt not in allowed: problem.append('UNKNOWN GROUP TYPE')
        name = '{} / {}'.format(t.FamilyName, type_name(t))
        rows.append([name, len(item['elements']), gt or '-', maximum,
                     ', '.join(problem) if problem else 'OK'])
        if problem: issues[name + ' [id {}]'.format(key)] = (t, maximum, gt)
    output.print_md('# BK - Family Type kontrol')
    output.print_md('**Types checked:** {} | **Types needing attention:** {}'.format(len(found), len(issues)))
    if rows:
        output.print_table(table_data=rows,
                           columns=['Family / Type', 'Instances', 'BK_GruppeType', 'BK_GruppeBelastning', 'Status'])
    output.print_md('**999** = no practical limit; **0** = not yet classified.')
    output.show()
    if not allow_edit or not issues:
        return
    if not forms.alert('Edit a Family Type with missing/invalid values now?',
                       title='BK EL', yes=True, no=True): return
    chosen = forms.SelectFromList.show(sorted(issues), title='Choose Family Type to correct', button_name='Edit')
    if not chosen: return
    typ, old_max, old_group = issues[chosen]
    new_group = forms.SelectFromList.show(allowed, title='Choose BK_GruppeType', button_name='Continue')
    if not new_group: return
    value = forms.ask_for_string(default=str(old_max), prompt='BK_MaksPrGruppe: 1-998 or 999', title='BK EL')
    if value is None: return
    try:
        maximum = int(value)
        if maximum < 1 or maximum > 999: raise ValueError()
    except Exception:
        forms.alert('Enter an integer from 1 to 999.', title='BK EL')
        return
    pmax = typ.LookupParameter('BK_GruppeBelastning')
    pgroup = typ.LookupParameter('BK_GruppeType')
    if not pmax or not pgroup or pmax.IsReadOnly or pgroup.IsReadOnly:
        forms.alert('Type parameters missing/read-only. Add BK_GruppeType as Shared Project Type Parameter.', title='BK EL')
        return
    with revit.Transaction('BK - Set group type and maximum'):
        pmax.Set(maximum)
        pgroup.Set(new_group)
    forms.alert('Family Type updated. Rerun the report to verify.', title='BK EL')


def level_name(doc, e):
    # Element.LevelId first, then standard schedule level parameter.
    try:
        lvl = doc.GetElement(e.LevelId)
        if lvl: return lvl.Name
    except Exception:
        pass
    p = e.get_Parameter(BuiltInParameter.FAMILY_LEVEL_PARAM)
    if p:
        try:
            lvl = doc.GetElement(p.AsElementId())
            if lvl: return lvl.Name
        except Exception:
            pass
    return '(No level)'


def demand(doc):
    data=R.read(doc);buckets={};invalid=0
    for e in R.fixtures(doc):
        kind=R.group_type(doc,e)
        try:weight=CAP.fixture_weight(doc,e);maximum=CAP.config(data,kind)
        except Exception:invalid+=1;continue
        buckets.setdefault((level_name(doc,e),kind),[]).append((e,weight,maximum))
    rows=[]
    for (floor,kind),items in sorted(buckets.items()):
        load=sum(w for e,w,m in items);maximum=items[0][2]
        required=int(math.ceil(float(load)/maximum))
        assigned=set((R.text(e,'BK_Tavle'),R.text(e,'BK_Gruppe')) for e,w,m in items if R.text(e,'BK_Tavle') and R.text(e,'BK_Gruppe'))
        rows.append([floor,kind,len(items),load,maximum,required,len(assigned)])
    output=script.get_output();output.print_md('# BK - Gruppebehov (belastning)')
    output.print_md('**Fixtures with missing weight/type/limit:** {}'.format(invalid))
    if rows:output.print_table(table_data=rows,columns=['Level','Group type','Fixtures','Load units','Max per group','Required groups','Groups used'])
    output.show()

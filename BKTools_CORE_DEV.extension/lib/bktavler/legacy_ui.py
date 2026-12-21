# -*- coding: utf-8 -*-
"""BK UI for 04G.4, Revit 2025 IronPython."""
import uuid
from pyrevit import forms, script, revit
from Autodesk.Revit.DB import (BuiltInCategory, BuiltInParameter, Color,
                               OverrideGraphicSettings, FilteredElementCollector)
from Autodesk.Revit.UI.Selection import ISelectionFilter, ObjectType
from Autodesk.Revit.Exceptions import OperationCanceledException
import bktavler.registry as R
import bktavler.capacity as CAP


def alert(s):
    forms.alert(s, title='BK EL')


def pick_group(doc):
    data = R.read(doc)
    options = {}
    for g in data['groups']:
        b = R.board_by_uid(data, g['boardUid'])
        if b:
            label = '{} | {} | {} | {}'.format(b.get('panel', ''), g.get('section', '') or '-',
                    g['groupNumber'], g.get('description', '') or '(no description)')
            options[label] = (b, g)
    if not options:
        alert('No groups in shared JSON. Register a board and create a group first.')
        return None
    choice = forms.SelectFromList.show(sorted(options), title='BK - Choose group', button_name='Continue')
    return options.get(choice) if choice else None


def pick_board(doc):
    data = R.read(doc)
    options = {}
    for b in data['boards']:
        options['{} | {}'.format(b.get('panel', ''), b['revitUniqueId'][-12:])] = b
    if not options:
        alert('Register a board first.')
        return None
    choice = forms.SelectFromList.show(sorted(options), title='BK - Choose board', button_name='Continue')
    return options.get(choice) if choice else None


class BoardFilter(ISelectionFilter):
    def AllowElement(self, e):
        return e.Category is not None and e.Category.Id.IntegerValue == int(BuiltInCategory.OST_ElectricalEquipment)
    def AllowReference(self, ref, point):
        return False


class FixtureFilter(ISelectionFilter):
    def AllowElement(self, e):
        return e.Category is not None and e.Category.Id.IntegerValue in [int(x) for x in R.CATS]
    def AllowReference(self, ref, point):
        return False


def add_boards(doc, uidoc):
    alert('Click Electrical Equipment boards; ESC finishes. Type Comments is the technical name.')
    added = 0
    while True:
        try:
            ref = uidoc.Selection.PickObject(ObjectType.Element, BoardFilter(), 'Click board; ESC to finish')
        except OperationCanceledException:
            break
        e = doc.GetElement(ref.ElementId)
        name = R.board_number(doc, e)
        if not name:
            alert('Type Comments is empty. Fill it before registration.')
            continue
        data = R.read(doc)
        if R.board_by_uid(data, e.UniqueId):
            alert('Already registered. Use Sync board names to check for renames.')
            continue
        if any(b.get('panel') == name for b in data['boards']):
            alert('Another board already has this technical name.')
            continue
        if not forms.alert('Register board {}?'.format(name), title='BK EL', yes=True, no=True):
            continue
        def update(d):
            if R.board_by_uid(d, e.UniqueId) or any(b.get('panel') == name for b in d['boards']):
                raise ValueError('Duplicate board, possibly created by another editor')
            d['boards'].append({'revitUniqueId': e.UniqueId, 'panel': name})
        R.mutate(doc, update)
        added += 1
    alert('{} boards registered.'.format(added))


def create_group(doc):
    b = pick_board(doc)
    if not b: return
    group = forms.ask_for_string(prompt='Group number (e.g. F202)', title='BK EL')
    if not group or not group.strip(): return
    group = group.strip()
    section = forms.ask_for_string(prompt='Section (optional)', default='', title='BK EL')
    if section is None: return
    desc = forms.ask_for_string(prompt='Description', default='', title='BK EL')
    if desc is None: return
    def update(d):
        if not R.board_by_uid(d, b['revitUniqueId']):
            raise ValueError('Board no longer registered')
        if any(g['boardUid'] == b['revitUniqueId'] and g['groupNumber'] == group for g in d['groups']):
            raise ValueError('Group already exists')
        d['groups'].append({'groupId': str(uuid.uuid4()), 'boardUid': b['revitUniqueId'],
                            'groupNumber': group, 'section': section.strip(),
                            'description': desc.strip(), 'active': True, 'maxCount': 0})
    R.mutate(doc, update)
    alert('Group {} created.'.format(group))


def edit_group(doc):
    picked = pick_group(doc)
    if not picked: return
    b, g = picked
    section = forms.ask_for_string(prompt='Section', default=g.get('section', ''), title='BK EL')
    if section is None: return
    desc = forms.ask_for_string(prompt='Description', default=g.get('description', ''), title='BK EL')
    if desc is None: return
    def update(d):
        target = R.group_by_id(d, g['groupId'])
        if not target: raise ValueError('Group removed')
        if target.get('section', '') != g.get('section', '') or target.get('description', '') != g.get('description', ''):
            raise ValueError('Group changed by another editor; reopen it')
        target['section'] = section.strip()
        target['description'] = desc.strip()
    R.mutate(doc, update)
    alert('Group updated.')


def overview(doc):
    data = R.read(doc)
    output = script.get_output()
    output.print_md('# BK - Tavleoversigt')
    output.print_md('**Project:** {} | **Boards:** {} | **Groups:** {}'.format(
        R.number(doc), len(data['boards']), len(data['groups'])))
    rows = []
    for g in data['groups']:
        b = R.board_by_uid(data, g['boardUid'])
        if not b: continue
        m = R.members(doc, b.get('panel', ''), g['groupNumber'])
        try:load,cap = CAP.group_capacity(doc,data,b,g,m)
        except Exception:load,cap = '?','?'
        rows.append([b.get('panel', ''), g.get('section', ''), g['groupNumber'],
                     g.get('description', ''), '{} fixtures | {} / {}'.format(len(m),load,cap)])
    if rows:
        output.print_table(table_data=rows,
            columns=['Panel', 'Section', 'Group', 'Description', 'Count / max'])
    else:
        output.print_md('No groups yet.')
    output.show()


def color_settings(doc):
    data = R.read(doc)
    current = R.colors(data)
    choice = forms.SelectFromList.show(['active', 'other', 'missing'],
                title='Choose color to change', button_name='Continue')
    if not choice: return
    default = ','.join(str(n) for n in current[choice])
    answer = forms.ask_for_string(default=default, prompt='RGB values 0-255 (R,G,B)', title='BK - Colors')
    if answer is None: return
    try:
        rgb = [int(x.strip()) for x in answer.split(',')]
        if len(rgb) != 3 or any(x < 0 or x > 255 for x in rgb): raise ValueError()
    except Exception:
        alert('Enter exactly three integers between 0 and 255.')
        return
    def update(d):
        settings = d.setdefault('settings', {})
        settings.setdefault('colors', {})[choice] = rgb
    R.mutate(doc, update)
    alert('Color saved in shared JSON.')


def group_type_settings(doc):
    data = R.read(doc)
    existing = R.group_types(data)
    answer = forms.ask_for_string(default=', '.join(existing),
        prompt='Allowed group types, comma-separated (e.g. IBI, ADK, Disponible, STIK, BEL)',
        title='BK - Group types')
    if answer is None: return
    values = [x.strip() for x in answer.split(',') if x.strip()]
    if not values or len(set(x.lower() for x in values)) != len(values):
        alert('At least one unique group type is required.')
        return
    def update(d):
        d.setdefault('settings', {})['groupTypes'] = values
    R.mutate(doc, update)
    alert('Group types saved. Family Type parameters are not changed automatically.')


def sync_board_names(doc):
    """Plan/validate first, then one model transaction and one JSON update.
    A JSON write failure triggers rollback of the Revit TransactionGroup.
    """
    data = R.read(doc)
    changes = []
    for b in data['boards']:
        e = doc.GetElement(b['revitUniqueId'])
        if e is None:
            alert('Registered board not found: {}. Skipping.'.format(b.get('panel', '')))
            continue
        new = R.board_number(doc, e)
        old = b.get('panel', '')
        if new != old:
            changes.append((b['revitUniqueId'], old, new))
    if not changes:
        alert('No board name changes found.')
        return
    if len(changes) > 1:
        alert('Multiple renames found. Process one at a time. No changes made.')
        return
    uid, old, new = changes[0]
    if not new or not old:
        alert('Empty old/new Type Comments cannot be migrated automatically.')
        return
    if any(b.get('panel') == new and b.get('revitUniqueId') != uid for b in data['boards']):
        alert('New name already exists on another board.')
        return
    if any(R.text(e, 'BK_Tavle') == new for e in R.fixtures(doc)):
        alert('Some fixtures already reference the new name. Resolve manually first.')
        return
    items = [e for e in R.fixtures(doc) if R.text(e, 'BK_Tavle') == old]
    for e in items:
        p = e.LookupParameter('BK_Tavle')
        if not p or p.IsReadOnly:
            alert('Read-only/missing BK_Tavle detected. No changes made.')
            return
    if not forms.alert('Rename {} to {}?\nUpdate {} fixture assignments and JSON board label?'.format(
            old, new, len(items)), title='BK EL', yes=True, no=True): return
    from Autodesk.Revit.DB import TransactionGroup
    tg = TransactionGroup(doc, 'BK - Controlled board rename')
    tg.Start()
    try:
        with revit.Transaction('BK - Update fixture board names'):
            for e in items: e.LookupParameter('BK_Tavle').Set(new)
        def update(d):
            target = R.board_by_uid(d, uid)
            if not target or target.get('panel') != old:
                raise ValueError('Board changed in JSON. Retry.')
            if any(b.get('panel') == new and b.get('revitUniqueId') != uid for b in d['boards']):
                raise ValueError('New board name already exists')
            target['panel'] = new
        R.mutate(doc, update)
        tg.Assimilate()
        alert('Board renamed. Save/Sync the Revit model promptly.')
    except Exception as ex:
        tg.RollBack()
        alert('Rename stopped. Revit changes rolled back.\n{}'.format(ex))


def assign(doc, uidoc):
    picked=pick_group(doc)
    if not picked:return
    board,group=picked;panel=board.get('panel','');number=group['groupNumber']
    while True:
        data=R.read(doc);current=R.group_by_id(data,group['groupId']);b=R.board_by_uid(data,board['revitUniqueId'])
        if not current or not b:raise ValueError('Group/board missing')
        load,maximum=CAP.group_capacity(doc,data,b,current)
        try:ref=uidoc.Selection.PickObject(ObjectType.Element,FixtureFilter(),'{} / {} | load {}/{} | ESC'.format(panel,number,load,maximum))
        except OperationCanceledException:break
        e=doc.GetElement(ref.ElementId)
        try:result=CAP.check_assignment(doc,data,b,current,e)
        except Exception as ex:alert('Assignment rejected: '+str(ex));continue
        if result['already']:continue
        oldp,oldg=R.text(e,'BK_Tavle'),R.text(e,'BK_Gruppe')
        if oldp and oldg and not forms.alert('Move from {} / {}?'.format(oldp,oldg),yes=True,no=True):continue
        result=CAP.check_assignment(doc,R.read(doc),b,current,e)
        with revit.Transaction('BK - Assign group'):
            e.LookupParameter('BK_Tavle').Set(panel)
            e.LookupParameter('BK_Gruppe').Set(number)
        alert('Assigned. Load {}/{}'.format(result['load'],result['maximum']))

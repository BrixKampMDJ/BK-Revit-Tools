# -*- coding: utf-8 -*-
"""BK EL JSON registry, Revit 2025 / pyRevit IronPython.
The 04G.4 schema is additive: legacy 1.0 registers remain readable.
"""
import os
import json
import time
import uuid
from System import Guid, String
from System.IO import File
from Autodesk.Revit.DB import BuiltInParameter, BuiltInCategory, FilteredElementCollector
from Autodesk.Revit.DB.ExtensibleStorage import Schema

SCHEMA_GUID = Guid('8e31bd61-83e5-44cc-84fb-fdf189ae4391')
FIELD = 'RegisterPath'
CATS = (BuiltInCategory.OST_ElectricalFixtures, BuiltInCategory.OST_LightingFixtures)
DEFAULT_COLORS = {'active': [220, 0, 220], 'other': [45, 115, 225], 'missing': [230, 145, 0]}


def text(e, name):
    p = e.LookupParameter(name)
    return (p.AsString() or '').strip() if p else ''


def number(doc):
    p = doc.ProjectInformation.get_Parameter(BuiltInParameter.PROJECT_NUMBER)
    return (p.AsString() or '').strip() if p else ''


def model_id(doc):
    return doc.ProjectInformation.UniqueId


def path(doc):
    schema = Schema.Lookup(SCHEMA_GUID)
    if schema is None:
        raise ValueError('No JSON link. Run JSON Register first.')
    ent = doc.ProjectInformation.GetEntity(schema)
    if not ent.IsValid():
        raise ValueError('No JSON link. Run JSON Register first.')
    value = (ent.Get[String](schema.GetField(FIELD)) or '').strip()
    if not value:
        raise ValueError('Empty JSON register path')
    return value


def check(doc, data):
    if data.get('schemaVersion') != '1.0':
        raise ValueError('Unsupported registry schema version')
    if data.get('projectNumber') != number(doc) or data.get('revitModelKey') != model_id(doc):
        raise ValueError('Registry is linked to another model/project')
    if not isinstance(data.get('boards'), list) or not isinstance(data.get('groups'), list):
        raise ValueError('Invalid boards/groups')
    for b in data['boards']:
        if not isinstance(b, dict) or not b.get('revitUniqueId'):
            raise ValueError('Invalid board entry')
    for g in data['groups']:
        if not isinstance(g, dict) or not g.get('groupId') or not g.get('boardUid'):
            raise ValueError('Invalid group entry')
    ids = [g['groupId'] for g in data['groups']]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate groupId')


def read(doc):
    with open(path(doc), 'rb') as f:
        raw = f.read(25 * 1024 * 1024 + 1)
    if len(raw) > 25 * 1024 * 1024:
        raise ValueError('JSON register too large')
    data = json.loads(raw.decode('utf-8-sig'))
    check(doc, data)
    return data


def mutate(doc, change):
    filename = path(doc)
    lock = filename + '.bklock'
    end = time.time() + 8
    while time.time() < end:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, ('user={} time={}'.format(os.environ.get('USERNAME', '?'), time.time())).encode('ascii'))
            os.close(fd)
            break
        except OSError:
            time.sleep(0.2)
    else:
        raise IOError('JSON is locked. Contact the other editor before clearing stale locks.')
    tmp = filename + '.' + uuid.uuid4().hex + '.tmp'
    try:
        data = read(doc)
        change(data)
        check(doc, data)
        raw = json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8')
        with open(tmp, 'wb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        File.Replace(tmp, filename, filename + '.bak')
        return data
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
        if os.path.exists(lock):
            os.remove(lock)


def fixtures(doc):
    out = []
    for cat in CATS:
        out.extend(FilteredElementCollector(doc).OfCategory(cat)
                   .WhereElementIsNotElementType().ToElements())
    return out


def max_per_group(doc, e):
    typ = doc.GetElement(e.GetTypeId())
    p = typ.LookupParameter('BK_MaksPrGruppe') if typ else None
    return p.AsInteger() if p else 0


def group_type(doc, e):
    typ = doc.GetElement(e.GetTypeId())
    return text(typ, 'BK_GruppeType') if typ else ''


def board_number(doc, e):
    typ = doc.GetElement(e.GetTypeId())
    p = typ.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_COMMENTS) if typ else None
    return (p.AsString() or '').strip() if p else ''


def members(doc, panel, group):
    return [e for e in fixtures(doc) if text(e, 'BK_Tavle') == panel and text(e, 'BK_Gruppe') == group]


def capacity(doc, items, group_limit=0):
    values = [max_per_group(doc, e) for e in items]
    if items and any(x <= 0 for x in values):
        return None
    if group_limit and group_limit > 0:
        values.append(int(group_limit))
    return min(values) if values else None


def board_by_uid(data, uid):
    return next((b for b in data['boards'] if b.get('revitUniqueId') == uid), None)


def group_by_id(data, gid):
    return next((g for g in data['groups'] if g.get('groupId') == gid), None)


def colors(data):
    config = data.get('settings', {}).get('colors', {})
    result = {}
    for key, default in DEFAULT_COLORS.items():
        value = config.get(key, default)
        if not isinstance(value, list) or len(value) != 3 or any(
                not isinstance(n, int) or n < 0 or n > 255 for n in value):
            value = default
        result[key] = value
    return result


def group_types(data):
    values = data.get('settings', {}).get('groupTypes', ['IBI', 'ADK', 'Disponible', 'STIK', 'BEL'])
    return values if isinstance(values, list) else []

# 04H.8: group loading is independent of legacy BK_MaksPrGruppe.
def group_load(doc, items):
    import bktavler.capacity as C
    return C.group_load(doc, items)

def type_limit(data, code):
    import bktavler.capacity as C
    return C.config(data, code)

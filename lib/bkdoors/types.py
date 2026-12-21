# -*- coding: utf-8 -*-
"""B&K Dørtyper: validation, lifecycle and propagation. JSON only."""
import copy,datetime

def valid_name(value):
    value=(value or '').strip()
    if not value or len(value)>100 or any(x in value for x in ('|','\n','\r')):
        raise ValueError('Ugyldigt navn eller typekode')
    return value

def valid_parameter(value):
    value=valid_name(value)
    if not value.startswith('BK_'):raise ValueError('Parameter skal begynde med BK_')
    return value

def event(data,action,code,details=None):
    data.setdefault('history',[]).append({'source':'DOOR_TYPE','event':action,'code':code,
        'details':details or {},'at':datetime.datetime.utcnow().isoformat()+'Z'})

def create(data,code):
    code=valid_name(code)
    if code in data['types']:raise ValueError('Dørtype findes allerede')
    data['types'][code]={};event(data,'CREATE',code)

def set_field(data,code,name,value):
    name=valid_parameter(name)
    if code not in data['types']:raise ValueError('Dørtype findes ikke')
    previous=data['types'][code].get(name)
    if previous==value:return 0
    data['types'][code][name]=value
    updated=0
    for key,door in data['doors'].items():
        if door.get('bkType')==code and name not in door.get('overrides',{}):
            door.setdefault('technical',{})[name]=value;updated+=1
    event(data,'SET_FIELD',code,{'field':name,'old':previous,'new':value,'doorsUpdated':updated})
    return updated

def remove_field(data,code,name):
    if code not in data['types'] or name not in data['types'][code]:raise ValueError('Felt findes ikke')
    old=data['types'][code].pop(name);affected=0
    for door in data['doors'].values():
        if door.get('bkType')==code and name not in door.get('overrides',{}):
            door.get('technical',{}).pop(name,None);affected+=1
    event(data,'REMOVE_FIELD',code,{'field':name,'old':old,'doorsUpdated':affected})
    return affected

def rename(data,old,new):
    new=valid_name(new)
    if old not in data['types'] or new in data['types']:raise ValueError('Ukendt kilde eller eksisterende måltype')
    data['types'][new]=data['types'].pop(old)
    for door in data['doors'].values():
        if door.get('bkType')==old:door['bkType']=new
    event(data,'RENAME',new,{'previous':old})

def remove(data,code):
    if code not in data['types']:raise ValueError('Ukendt type')
    assigned=[k for k,v in data['doors'].items() if v.get('bkType')==code]
    if assigned:raise ValueError('Dørtypen er anvendt på {} døre. Omfordel dem først.'.format(len(assigned)))
    old=data['types'].pop(code);event(data,'DELETE',code,{'old':copy.deepcopy(old)})

def assign(data,key,code):
    if key not in data['doors'] or code not in data['types']:raise ValueError('Ukendt dør eller dørtype')
    door=data['doors'][key];old=door.get('bkType')
    if old==code:return
    # Remove only inherited values from old type, never overrides.
    for field,value in data['types'].get(old,{}).items():
        if field not in door.get('overrides',{}) and door.get('technical',{}).get(field)==value:
            door['technical'].pop(field,None)
    door['bkType']=code
    for field,value in data['types'][code].items():
        if field not in door.get('overrides',{}):door.setdefault('technical',{})[field]=value
    event(data,'ASSIGN',code,{'door':key,'previous':old})

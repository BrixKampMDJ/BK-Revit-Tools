# -*- coding: utf-8 -*-
"""Structured ARK delta audit with missing door and changed mark/type flags."""
import datetime,copy

def reconcile(data,current):
    now=datetime.datetime.utcnow().isoformat()+'Z'
    events=[]
    for key,record in current.items():
        if key not in data['doors']:
            data['doors'][key]={'architect':copy.deepcopy(record),'technical':{},'overrides':{},'status':'NY'}
            events.append({'door':key,'event':'ARK_NEW','time':now})
            continue
        old=data['doors'][key].get('architect',{})
        for field in ('doorNumber','typeId','linkId','doorId'):
            if old.get(field)!=record.get(field):
                events.append({'door':key,'event':'ARK_CHANGED','field':field,'old':old.get(field),'new':record.get(field),'time':now})
        data['doors'][key]['architect']=copy.deepcopy(record)
        if any(e['door']==key for e in events):data['doors'][key]['status']='ARK_KONTROL'
    for key,item in data['doors'].items():
        if key not in current and item.get('status')!='MANGLER_I_LINK':
            item['status']='MANGLER_I_LINK';events.append({'door':key,'event':'ARK_MISSING','time':now})
    data.setdefault('history',[]).extend(events)
    return events

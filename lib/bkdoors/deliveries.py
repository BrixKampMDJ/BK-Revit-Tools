# -*- coding: utf-8 -*-
"""Immutable delivery snapshots in JSON; requires explicit human confirmation."""
import datetime,hashlib,json,copy,os

def snapshot(data):
    return {k:copy.deepcopy(v.get('technical',{})) for k,v in data.get('doors',{}).items()}
def register(data,export_path,recipient,reference):
    if not os.path.isfile(export_path):raise ValueError('Eksportfil findes ikke')
    if not recipient or not reference:raise ValueError('Modtager og afsendelsesreference er påkrævet')
    with open(export_path,'rb') as f:digest=hashlib.sha256(f.read()).hexdigest()
    snap=snapshot(data)
    event={'timestamp':datetime.datetime.utcnow().isoformat()+'Z','recipient':recipient,
           'reference':reference,'file':os.path.basename(export_path),'sha256':digest,
           'snapshot':snap}
    data.setdefault('deliveries',[]).append(event)
    data['lastSentSnapshot']=copy.deepcopy(snap)
    return event

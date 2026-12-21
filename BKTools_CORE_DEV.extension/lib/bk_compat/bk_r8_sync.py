# -*- coding: utf-8 -*-
"""Strict JSON -> Revit proxy sync. No implicit creation of parameters."""
from Autodesk.Revit.DB import Transaction,StorageType

def convert(p,value):
    if p.StorageType==StorageType.String:return str(value)
    if p.StorageType==StorageType.Integer:
        if isinstance(value,bool):return 1 if value else 0
        text=str(value).strip().lower()
        if text in ('ja','true','yes'):return 1
        if text in ('nej','false','no'):return 0
        return int(text)
    if p.StorageType==StorageType.Double:return float(str(value).replace(',','.'))
    raise ValueError('Unsupported storage type for '+p.Definition.Name)

def sync(doc,data):
    changes=[];issues=[]
    for key,record in data.get('doors',{}).items():
        uid=record.get('proxyUid')
        if not uid:continue
        proxy=doc.GetElement(uid)
        if proxy is None:
            issues.append(key+': proxy mangler');continue
        for name,value in record.get('technical',{}).items():
            p=proxy.LookupParameter(name)
            if p is None or p.IsReadOnly:
                issues.append(key+': mangler/låst '+name);continue
            try:
                new=convert(p,value)
                old=p.AsString() if p.StorageType==StorageType.String else (p.AsInteger() if p.StorageType==StorageType.Integer else p.AsDouble())
                if old!=new:changes.append((proxy.UniqueId,name,new))
            except Exception as ex:issues.append(key+': '+name+': '+str(ex))
    if issues:return 0,issues
    if not changes:return 0,[]
    tx=Transaction(doc,'B&K Døre - Synkroniser tekniske proxyparametre');tx.Start()
    try:
        for uid,name,value in changes:
            p=doc.GetElement(uid).LookupParameter(name)
            if p is None or p.IsReadOnly:raise ValueError('Parameter ændret: '+name)
            p.Set(value)
        tx.Commit()
    except:
        tx.RollBack();raise
    return len(changes),[]

# -*- coding: utf-8 -*-
import bktavler.registry as R

def fixture_weight(doc,e):
    typ=doc.GetElement(e.GetTypeId());p=typ.LookupParameter('BK_GruppeBelastning') if typ else None
    if not p or p.AsInteger()<1:raise ValueError('BK_GruppeBelastning mangler eller er 0')
    return p.AsInteger()

def config(data,code):
    if code not in R.group_types(data):raise ValueError('Ukendt gruppetype: '+str(code))
    info=data.get('settings',{}).get('groupTypeDetails',{}).get(code,{})
    if not info.get('active',True):raise ValueError('Gruppetype er inaktiv')
    n=info.get('maxPerGroup',0)
    if isinstance(n,bool) or not isinstance(n,int) or n<1:raise ValueError('Maksimum mangler for '+code)
    return n

def group_load(doc,items):return sum(fixture_weight(doc,e) for e in items)

def group_capacity(doc,data,board,group,fixtures=None):
    code=group.get('groupType','')
    maximum=config(data,code)
    items=fixtures if fixtures is not None else R.members(doc,board.get('panel',''),group['groupNumber'])
    for e in items:
        if R.group_type(doc,e)!=code:raise ValueError('Forkert gruppetype i eksisterende gruppe')
    return group_load(doc,items),maximum

def check_assignment(doc,data,board,group,fixture):
    panel=board.get('panel','');number=group['groupNumber']
    if (R.text(fixture,'BK_Tavle'),R.text(fixture,'BK_Gruppe'))==(panel,number):
        return {'already':True}
    load,maximum=group_capacity(doc,data,board,group)
    if R.group_type(doc,fixture)!=group.get('groupType',''):raise ValueError('Gruppetype passer ikke')
    weight=fixture_weight(doc,fixture)
    if load+weight>maximum:raise ValueError('Kapacitet overskredet: {} + {} > {}'.format(load,weight,maximum))
    p=fixture.LookupParameter('BK_Tavle');q=fixture.LookupParameter('BK_Gruppe')
    if not p or not q or p.IsReadOnly or q.IsReadOnly:raise ValueError('BK_Tavle/BK_Gruppe er ikke skrivbare')
    return {'already':False,'load':load+weight,'maximum':maximum,'weight':weight}

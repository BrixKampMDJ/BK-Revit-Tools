# -*- coding: utf-8 -*-
"""B&K PDS 05.1 DEV. Independent per-model JSON and Revit assignment."""
import os,json,uuid,shutil,datetime
from pyrevit import revit,forms
from Autodesk.Revit.DB import (FilteredElementCollector,BuiltInCategory,Transaction,StorageType)
from Autodesk.Revit.UI.Selection import ObjectType

SCHEMA=1
CATS=(BuiltInCategory.OST_DataDevices,BuiltInCategory.OST_CommunicationDevices)

def param(e,name):
    return e.LookupParameter(name)

def text(e,name):
    p=param(e,name)
    return (p.AsString() or '').strip() if p else ''

def typetext(doc,e,name):
    t=doc.GetElement(e.GetTypeId())
    return text(t,name) if t else ''

def fixtures(doc):
    out=[]
    for c in CATS:
        out.extend(list(FilteredElementCollector(doc).OfCategory(c).WhereElementIsNotElementType()))
    return out

def fresh():
    return {'schema':SCHEMA,'crossfields':[],'types':{'DATA':{},'DAS':{},'WIFI':{},'CCTV':{},'ADK':{},'IBI':{}},'assignments':{}}

def read(path):
    with open(path,'r') as f:d=json.load(f)
    if d.get('schema')!=SCHEMA:raise ValueError('Ukendt PDS JSON schema')
    return d

def write(path,data):
    parent=os.path.dirname(path)
    if not os.path.isdir(parent):raise ValueError('JSON mappe findes ikke')
    if os.path.exists(path):
        shutil.copy2(path,path+'.bak')
    temp=path+'.tmp'
    with open(temp,'w') as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
        f.flush();os.fsync(f.fileno())
    # IronPython 2.7 has no os.replace. Use .NET on the same volume.
    from System.IO import File
    if os.path.exists(path):
        File.Replace(temp,path,None)
    else:
        File.Move(temp,path)

def panel(data,kf,panel):
    for x in data['crossfields']:
        if x['code']==kf:
            for p in x['panels']:
                if p['code']==panel:return p
    raise ValueError('Krydsfelt eller patchpanel findes ikke')

def ports_used(data,kf,panel):
    used=set()
    for a in data['assignments'].values():
        if a['crossfield']==kf and a['panel']==panel:
            used.update(a['ports'])
    return used

def assign(doc,path,element,kf,pcode):
    data=read(path)
    p=panel(data,kf,pcode)
    kind=typetext(doc,element,'BK_PDSType').upper()
    count=typetext(doc,element,'BK_PDS_AntalPorte')
    if not kind or kind not in data['types']:raise ValueError('Manglende/ukendt BK_PDSType')
    if kind not in p['allowedTypes']:raise ValueError('PDS-type er ikke tilladt i patchpanel')
    try:n=int(count)
    except:raise ValueError('BK_PDS_AntalPorte skal være heltal')
    if n<1 or n>48:raise ValueError('Antal porte skal være 1-48')
    uid=element.UniqueId
    previous=data['assignments'].pop(uid,None)
    used=ports_used(data,kf,pcode)
    available=[i for i in range(1,p['portCount']+1) if i not in used]
    if len(available)<n:raise ValueError('Ikke nok ledige porte')
    selected=available[:n]
    values={'BK_PDS_Krydsfelt':kf,'BK_PDS_Patchpanel':pcode,'BK_PDS_Portnumre':', '.join('%02d'%i for i in selected)}
    pars={}
    for key,val in values.items():
        x=param(element,key)
        if x is None or x.IsReadOnly or x.StorageType!=StorageType.String:
            raise ValueError('Manglende eller låst tekst Instance-parameter: '+key)
        pars[key]=x
    old_values=dict((key,pars[key].AsString() or '') for key in values)
    t=Transaction(doc,'B&K PDS - Tildel porte');t.Start()
    try:
        for key,val in values.items():pars[key].Set(val)
        t.Commit()
    except:
        t.RollBack();raise
    data['assignments'][uid]={'crossfield':kf,'panel':pcode,'ports':selected,'type':kind}
    try:write(path,data)
    except:
        # Revit has already committed; restore previous values in a compensating transaction.
        back=Transaction(doc,'B&K PDS - Fortryd ved JSON fejl');back.Start()
        try:
            for key in values:
                pars[key].Set(old_values[key])
            back.Commit()
        except:back.RollBack()
        raise
    return selected

def run():
    doc=revit.doc;uidoc=revit.uidoc
    if doc is None:raise ValueError('Åbn en Revit-model først')
    path=forms.pick_file(file_ext='json',title='Vælg sagens BK_PDS.json (annuller for at oprette)')
    if not path:
        folder=forms.pick_folder(title='Vælg sagens modelmappe til BK_PDS.json')
        if not folder:return
        path=os.path.join(folder,'BK_PDS.json')
        if not os.path.exists(path):write(path,fresh())
    while True:
        d=read(path)
        choice=forms.CommandSwitchWindow.show(['Krydsfelt','Patchpanel','PDS-typer','Tildel på tegning','Portoversigt','Afslut'],message='B&K PDS | '+os.path.basename(path))
        if not choice or choice=='Afslut':return
        try:
            if choice=='Krydsfelt':
                code=forms.ask_for_string(prompt='Krydsfeltkode, fx KF01')
                if not code:continue
                code=code.strip().upper()
                if any(x['code']==code for x in d['crossfields']):raise ValueError('Krydsfelt findes allerede')
                d['crossfields'].append({'code':code,'panels':[]});write(path,d)
            elif choice=='Patchpanel':
                kf=forms.SelectFromList.show([x['code'] for x in d['crossfields']],title='Vælg krydsfelt')
                if not kf:continue
                code=forms.ask_for_string(prompt='Patchpanelkode, fx PP01')
                if not code:continue
                code=code.strip().upper()
                if any(x['code']==code for x in next(x for x in d['crossfields'] if x['code']==kf)['panels']):raise ValueError('Patchpanel findes allerede')
                n=forms.ask_for_string(default='24',prompt='Antal porte, 1-48')
                if not n:continue
                n=int(n)
                if n<1 or n>48:raise ValueError('Ugyldigt portantal')
                kinds=forms.SelectFromList.show(sorted(d['types']),multiselect=True,title='Tilladte PDS-typer')
                if not kinds:continue
                next(x for x in d['crossfields'] if x['code']==kf)['panels'].append({'code':code,'portCount':n,'allowedTypes':kinds});write(path,d)
            elif choice=='PDS-typer':
                code=forms.ask_for_string(prompt='Ny PDS-typekode (DATA, DAS osv.)')
                if code:
                    d['types'][code.strip().upper()]={};write(path,d)
            elif choice=='Tildel på tegning':
                choices=['{} / {}'.format(k['code'],p['code']) for k in d['crossfields'] for p in k['panels']]
                chosen=forms.SelectFromList.show(choices,title='Vælg patchpanel')
                if not chosen:continue
                kf,pc=chosen.split(' / ')
                while True:
                    try:
                        ref=uidoc.Selection.PickObject(ObjectType.Element,'Vælg PDS-udtag; ESC afslutter')
                        e=doc.GetElement(ref.ElementId)
                        if e.Category.Id.IntegerValue not in [int(c) for c in CATS]:
                            forms.alert('Vælg Data Devices eller Communication Devices');continue
                        selected=assign(doc,path,e,kf,pc)
                        forms.alert('Tildelt: '+', '.join(str(x) for x in selected))
                    except Exception as ex:
                        if ex.__class__.__name__=='OperationCanceledException':break
                        forms.alert(str(ex),title='B&K PDS')
            elif choice=='Portoversigt':
                rows=[]
                for k in d['crossfields']:
                    for p in k['panels']:
                        used=ports_used(d,k['code'],p['code'])
                        rows.append('{} / {}: {}/{} porte optaget'.format(k['code'],p['code'],len(used),p['portCount']))
                forms.alert('\n'.join(rows) if rows else 'Ingen patchpaneler')
        except Exception as ex:forms.alert(str(ex),title='B&K PDS fejl')

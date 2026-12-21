# -*- coding: utf-8 -*-
"""B&K Døre: linked door inventory, safe registry, optional proxy family creation."""
import os,json,shutil,datetime
from pyrevit import revit,forms
from Autodesk.Revit.DB import (FilteredElementCollector,RevitLinkInstance,BuiltInCategory,BuiltInParameter,Transaction,FamilySymbol,XYZ)

def stamp():return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def scan(doc):
    result={}
    for link in FilteredElementCollector(doc).OfClass(RevitLinkInstance):
        ld=link.GetLinkDocument()
        if ld is None:continue
        for door in FilteredElementCollector(ld).OfCategory(BuiltInCategory.OST_Doors).WhereElementIsNotElementType():
            key=link.UniqueId+'|'+door.UniqueId
            p=door.get_Parameter(BuiltInParameter.ALL_MODEL_MARK)
            result[key]={'doorNumber':p.AsString() if p else '', 'linkId':link.UniqueId,'doorId':door.UniqueId,'typeId':str(door.GetTypeId())}
    return result

def registry(path):
    if os.path.isfile(path):
        with open(path,'r') as f:return json.load(f)
    return {'schema':1,'doors':{},'types':{},'history':[],'deliveries':[]}
def save(path,d):
    if os.path.isfile(path):shutil.copy2(path,path+'.bak')
    temp=path+'.tmp'
    with open(temp,'w') as f:
        json.dump(d,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
    os.rename(temp,path) if not os.path.isfile(path) else _replace_file(temp,path)
def sync(doc,d):
    current=scan(doc);changes=0
    for key,value in current.items():
        if key not in d['doors']:
            d['doors'][key]={'architect':value,'technical':{},'overrides':{},'status':'NY'};changes+=1
        elif d['doors'][key]['architect']!=value:
            old=d['doors'][key]['architect'];d['doors'][key]['architect']=value
            d['doors'][key]['lastARK']=stamp();d['doors'][key]['status']='ARK_KONTROL'
            d['history'].append({'door':key,'source':'ARK','old':old,'new':value,'at':stamp()});changes+=1
    for key in d['doors']:
        if key not in current:d['doors'][key]['status']='MANGLER_I_LINK'
    return changes

def set_value(d,key,name,value):
    item=d['doors'][key];old=item['technical'].get(name)
    if old==value:return
    item['technical'][name]=value;item['lastING']=stamp()
    d['history'].append({'door':key,'source':'ING','field':name,'old':old,'new':value,'at':stamp()})

def create_family_from_template(doc,template_path,destination):
    """Creates a reusable minimal Generic Model RFA; never overwrites existing file."""
    if os.path.isfile(destination):return destination
    if not os.path.isfile(template_path):raise ValueError('Vælg en eksisterende Metric Generic Model.rft')
    app=doc.Application
    family_doc=app.NewFamilyDocument(template_path)
    try:
        if family_doc.OwnerFamily.FamilyCategory.Name not in ('Generic Models','Generiske modeller'):
            raise ValueError('Template must be Generic Model')
        from Autodesk.Revit.DB import SaveAsOptions
        options=SaveAsOptions();options.OverwriteExistingFile=False
        from Autodesk.Revit.DB import CurveArray, CurveArrArray, Line, XYZ, Plane, SketchPlane, Transaction
        t=Transaction(family_doc,'BK - Proxy kontrolgeometri');t.Start()
        try:
            # 100 x 100 mm reference solid, 100 mm high; internal units feet.
            q=100.0/304.8
            pts=[XYZ(-q/2,-q/2,0),XYZ(q/2,-q/2,0),XYZ(q/2,q/2,0),XYZ(-q/2,q/2,0)]
            loop=CurveArray()
            for i in range(4):loop.Append(Line.CreateBound(pts[i],pts[(i+1)%4]))
            loops=CurveArrArray();loops.Append(loop)
            plane=SketchPlane.Create(family_doc,Plane.CreateByNormalAndOrigin(XYZ.BasisZ,XYZ.Zero))
            family_doc.FamilyCreate.NewExtrusion(True,loops,plane,q)
            t.Commit()
        except:
            t.RollBack();raise
        family_doc.SaveAs(destination,options)
    finally:family_doc.Close(False)
    return destination

def run():
    doc=revit.doc
    if doc is None:raise ValueError('Åbn Revit-model')
    folder=forms.pick_folder(title='Vælg projektmappe til BK_Døre.json')
    if not folder:return
    path=os.path.join(folder,'BK_Døre.json');d=registry(path)
    while True:
        choice=forms.CommandSwitchWindow.show(['Scan linked døre','Vælg dør og registrér krav','Opret teknisk dørtype','Anvend teknisk dørtype','Opret BK_DørProxy.rfa fra skabelon','Afslut'],message='B&K Døre 07 - DEV')
        if not choice or choice=='Afslut':break
        try:
            if choice=='Scan linked døre':
                n=sync(doc,d);save(path,d);forms.alert('{} nye eller ændrede døre'.format(n))
            elif choice=='Vælg dør og registrér krav':
                options=['{} | {}'.format(v['architect'].get('doorNumber',''),k) for k,v in d['doors'].items()]
                chosen=forms.SelectFromList.show(options,title='Vælg linked dør')
                if not chosen:continue
                key=chosen.split(' | ',1)[1]
                field=forms.ask_for_string(prompt='Shared Parameter-navn, fx BK_ADK')
                if not field:continue
                value=forms.ask_for_string(prompt='Værdi for '+field)
                if value is None:continue
                set_value(d,key,field,value);save(path,d)
            elif choice=='Opret teknisk dørtype':
                code=forms.ask_for_string(prompt='Typekode fx DT-01')
                if not code:continue
                field=forms.ask_for_string(prompt='Parameter fx BK_ADK')
                if not field:continue
                value=forms.ask_for_string(prompt='Standardværdi')
                if value is None:continue
                d['types'].setdefault(code,{})[field]=value;save(path,d)
            elif choice=='Anvend teknisk dørtype':
                code=forms.SelectFromList.show(sorted(d['types']),title='Vælg type')
                if not code:continue
                options=['{} | {}'.format(v['architect'].get('doorNumber',''),k) for k,v in d['doors'].items()]
                selected=forms.SelectFromList.show(options,multiselect=True,title='Vælg døre')
                if not selected:continue
                for selected_door in selected:
                    key=selected_door.split(' | ',1)[1]
                    d['doors'][key]['bkType']=code
                    for field,value in d['types'][code].items():
                        if field not in d['doors'][key].get('overrides',{}):set_value(d,key,field,value)
                save(path,d)
            elif choice=='Opret BK_DørProxy.rfa fra skabelon':
                template=forms.pick_file(file_ext='rft',title='Vælg Metric Generic Model.rft')
                if template:
                    target=os.path.join(folder,'BK_DørProxy.rfa')
                    create_family_from_template(doc,template,target)
                    forms.alert('Ældre grundfamily oprettet uden Shared Parameters: '+target+'\nBrug i stedet R5-funktionen Opret komplet BK_DørProxy.rfa.')
        except Exception as ex:forms.alert(str(ex),title='B&K Døre - fejl')


def _replace_file(temp,path):
    from System.IO import File
    if File.Exists(path):File.Replace(temp,path,None)
    else:File.Move(temp,path)

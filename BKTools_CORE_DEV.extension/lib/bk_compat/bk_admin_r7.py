# -*- coding: utf-8 -*-
"""B&K ADMIN-01 R7: guarded catalog, family audit, migration preview and apply."""
import os,json,csv,datetime,shutil
from pyrevit import revit,forms
from Autodesk.Revit.DB import (FilteredElementCollector,ParameterElement,SharedParameterElement,
 Family,FamilyInstance,Transaction,StorageType,ElementId,FamilySymbol)
import bk_compat.bk_admin01 as A
import bk_compat.bk_r4_setup as S
import bk_r1_wpf as W
import bkdoors.access as Access

def json_file(path):
    if not path or not os.path.isfile(path):return {}
    with open(path,'r') as f:return json.load(f)
def descriptions(data):
    if isinstance(data,list):return {str(x.get('name','')):x for x in data if isinstance(x,dict)}
    if isinstance(data,dict):
        values=data.get('parameters',data)
        if isinstance(values,list):return descriptions(values)
        if isinstance(values,dict):return values
    return {}
def catalog_rows(standard,project,standard_json,project_json):
    a=A.shared_file(standard);b=A.shared_file(project)
    aj=descriptions(json_file(standard_json));bj=descriptions(json_file(project_json))
    rows=[]
    for source,items,meta in [('B&K-standard',a,aj),('Projekt',b,bj)]:
        for name,definitions in sorted(items.items()):
            for item in definitions:
                desc=meta.get(name,{})
                if isinstance(desc,str):desc={'description':desc}
                rows.append({'Navn':name,'GUID':item['guid'],'Datatype':item['type'],'Kilde':source,
                             'Beskrivelse':desc.get('description',desc.get('beskrivelse','')) if isinstance(desc,dict) else ''})
    return rows

def family_audit(doc):
    rows=[]
    for family in FilteredElementCollector(doc).OfClass(Family):
        if not family.IsEditable:continue
        try:fd=doc.EditFamily(family)
        except Exception:continue
        try:
            for p in fd.FamilyManager.Parameters:
                rows.append({'Family':family.Name,'Parameter':p.Definition.Name,
                             'GUID':str(p.GUID) if p.IsShared else '',
                             'Binding':'Instance' if p.IsInstance else 'Type',
                             'Shared':'Ja' if p.IsShared else 'Nej'})
        finally:fd.Close(False)
    return rows

def all_elements(doc):
    return FilteredElementCollector(doc).WhereElementIsNotElementType()

def value(p):
    if p.StorageType==StorageType.String:return p.AsString()
    if p.StorageType==StorageType.Integer:return p.AsInteger()
    if p.StorageType==StorageType.Double:return p.AsDouble()
    if p.StorageType==StorageType.ElementId:return p.AsElementId().IntegerValue
    return None

def plan(doc,source_guid,target_guid):
    from System import Guid
    source_guid=Guid(source_guid);target_guid=Guid(target_guid)
    if source_guid==target_guid:raise ValueError('Kilde og mål er identiske')
    rows=[];pairs=[]
    for element in all_elements(doc):
        source=element.get_Parameter(source_guid)
        if source is None or not source.HasValue:continue
        target=element.get_Parameter(target_guid)
        status='OK'
        if target is None:status='MANGLER_MÅLPARAMETER'
        elif target.IsReadOnly:status='MÅL_ER_LÅST'
        elif source.StorageType!=target.StorageType:status='DATATYPEKONFLIKT'
        elif target.HasValue and value(target)!=value(source):status='VÆRDIKONFLIKT'
        elif target.HasValue:status='ALLEREDE_KOPIERET'
        elif source.StorageType not in (StorageType.String,StorageType.Integer,StorageType.Double,StorageType.ElementId):status='IKKE_UNDERSTØTTET'
        rows.append({'ElementId':element.Id.IntegerValue,'Kilde':str(value(source)),'Mål':str(value(target)) if target and target.HasValue else '', 'Status':status})
        if status=='OK':pairs.append((element.Id.IntegerValue,value(source)))
    return rows,pairs

def apply(doc,source_guid,target_guid,rows,pairs):
    # All-or-nothing: abort if ANY source value is not safely transferable.
    blockers=[r for r in rows if r['Status'] not in ('OK','ALLEREDE_KOPIERET')]
    if blockers:raise ValueError('Migration afvist: {} konflikter. Ingen data ændret.'.format(len(blockers)))
    from System import Guid
    guid=Guid(target_guid)
    tx=Transaction(doc,'B&K ADMIN - Migrér Shared Parameter-værdier');tx.Start()
    try:
        for id_,val in pairs:
            element=doc.GetElement(ElementId(int(id_)))
            p=element.get_Parameter(guid)
            if p is None or p.IsReadOnly or p.HasValue:raise ValueError('Mål ændret under migration')
            if p.StorageType==StorageType.ElementId:p.Set(ElementId(int(val)))
            else:p.Set(val)
        tx.Commit()
    except:
        tx.RollBack();raise
    return len(pairs)

def csv_report(path,rows):
    if not rows:return
    keys=sorted(set(k for row in rows for k in row))
    with open(path,'wb') as f:
        w=csv.writer(f,delimiter=';');w.writerow([k.encode('utf-8') for k in keys])
        for row in rows:w.writerow([str(row.get(k,'')).encode('utf-8') for k in keys])

def run():
    doc=revit.doc
    # Standard TXT write permission is enforced by the file system, not an app allowlist.
    standard=forms.pick_file(file_ext='txt',title='B&K standard Shared Parameters')
    if not standard:return
    project=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters (valgfri)')
    sj=forms.pick_file(file_ext='json',title='B&K standardbeskrivelser JSON (valgfri)')
    pj=forms.pick_file(file_ext='json',title='Projektbeskrivelser JSON (valgfri)')
    while True:
        action=forms.CommandSwitchWindow.show(['Parameterbibliotek','Modelparametre og dubletter','Family-parametre','Redigér JSON-beskrivelser','Migrér værdier (GUID til GUID)','Afslut'],message='B&K ADMIN-01 | R7')
        if not action or action=='Afslut':return
        if action=='Parameterbibliotek':W.show('B&K + projektparameterbibliotek',catalog_rows(standard,project,sj,pj))
        elif action=='Modelparametre og dubletter':W.show('Modelparametre',A.scan(doc,standard,project))
        elif action=='Family-parametre':W.show('Indlæste family-parametre',family_audit(doc))
        elif action=='Redigér JSON-beskrivelser':
            import bk_compat.bk_r8_admin_editor
            chosen=forms.SelectFromList.show([x for x in [sj,pj] if x],title='Vælg JSON til redigering')
            if chosen:bk_r8_admin_editor.edit(chosen)
        else:
            src=forms.ask_for_string(prompt='Kilde Shared Parameter GUID (fuld GUID)')
            if not src:continue
            dest=forms.ask_for_string(prompt='Mål Shared Parameter GUID (fuld GUID)')
            if not dest:continue
            rows,pairs=plan(doc,src,dest)
            W.show('Migreringsplan, alle berørte elementer',rows)
            folder=forms.pick_folder(title='Gem migreringsrapport før eventuel ændring')
            if not folder:continue
            csv_report(os.path.join(folder,'BK_Migreringsplan.csv'),rows)
            if not pairs:continue
            if not forms.alert('Migrér {} værdier? Kun hvis ALLE rækker er uden konflikter. Gem RVT-backup først.'.format(len(pairs)),yes=True,no=True):continue
            n=apply(doc,src,dest,rows,pairs)
            after,_=plan(doc,src,dest)
            if any(r['Status']!='ALLEREDE_KOPIERET' for r in after):
                forms.alert('Verifikation kræver manuel kontrol. Ingen sletning er foretaget.')
            csv_report(os.path.join(folder,'BK_MigreringEfter.csv'),after)
            forms.alert('{} værdier migreret. Kildeparameter er IKKE slettet.'.format(n))

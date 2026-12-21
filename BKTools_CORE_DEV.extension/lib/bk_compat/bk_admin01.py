# -*- coding: utf-8 -*-
"""B&K Admin 01 - safe inventory and GUID conflict detection, Revit 2025."""
import os,json,csv,datetime
from pyrevit import revit,forms
from Autodesk.Revit.DB import FilteredElementCollector,SharedParameterElement,ParameterElement,FamilyInstance,Transaction

def shared_file(path):
    result={}
    if not path or not os.path.isfile(path):return result
    for line in open(path,'r'):
        if line.startswith('PARAM\t'):
            c=line.rstrip('\r\n').split('\t')
            if len(c)>3:result.setdefault(c[2],[]).append({'guid':c[1],'type':c[3]})
    return result

def scan(doc,standard,project):
    a=shared_file(standard);b=shared_file(project);rows=[]
    for e in FilteredElementCollector(doc).OfClass(ParameterElement):
        definition=e.GetDefinition();name=definition.Name
        guid=str(e.GuidValue) if isinstance(e,SharedParameterElement) else ''
        sources=[]
        for label,source in [('B&K',a),('Projekt',b)]:
            for item in source.get(name,[]):
                if guid and guid.lower()==item['guid'].lower():sources.append(label)
        status='/'.join(sources) if sources else ('Ukendt shared' if guid else 'Projektparameter uden GUID')
        rows.append({'name':name,'guid':guid,'source':status,'elementId':str(e.Id)})
    grouped={}
    for r in rows:grouped.setdefault(r['name'],set()).add(r['guid'])
    for r in rows:r['duplicate']='JA' if len(grouped[r['name']])>1 else ''
    return rows

def delete_binding(doc, element_id, expected_name):
    # Explicitly destructive; only on user-confirmed, selected parameter.
    from Autodesk.Revit.DB import ElementId
    e=doc.GetElement(ElementId(int(element_id)))
    if not isinstance(e,ParameterElement) or e.GetDefinition().Name!=expected_name:
        raise ValueError('Parameter changed since scan. Rescan first.')
    if not forms.alert('Slet projektparameter {} (ElementId {})?\nVÆRDIER KAN GÅ TABT. Brug kun backup/testmodel.'.format(expected_name,element_id),yes=True,no=True,title='Bekræft destruktiv sletning'):
        return False
    tx=Transaction(doc,'B&K Admin - Slet parameter');tx.Start()
    try:
        doc.Delete(e.Id);tx.Commit();return True
    except:
        tx.RollBack();raise

def run():
    doc=revit.doc
    if doc is None:raise ValueError('Åbn en Revit-model')
    standard=forms.pick_file(file_ext='txt',title='Vælg låst B&K Shared Parameter-fil')
    if not standard:return
    project=forms.pick_file(file_ext='txt',title='Vælg projektets Shared Parameter-fil (Annuller hvis ingen)')
    rows=scan(doc,standard,project)
    folder=forms.pick_folder(title='Vælg mappe til analyserapport')
    if not folder:return
    path=os.path.join(folder,'BK_ParameterAnalyse.csv')
    with open(path,'wb') as f:
        w=csv.writer(f,delimiter=';');w.writerow(['Navn','GUID','Kilde','Revit ElementId','Dublet'])
        for r in rows:w.writerow([r[k].encode('utf-8') for k in ('name','guid','source','elementId','duplicate')])
    duplicates=len([r for r in rows if r['duplicate']])
    forms.alert('Analyse gemt: {}\n{} parametre, {} rækker markeret dublet.\nIngen parametre er ændret eller slettet.'.format(path,len(rows),duplicates),title='B&K Parameter Manager')


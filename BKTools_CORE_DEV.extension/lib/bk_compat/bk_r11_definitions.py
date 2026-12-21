# -*- coding: utf-8 -*-
"""Shared parameter definitions: guarded create, preserve GUIDs and original TXT."""
import os,shutil,datetime,json
from Autodesk.Revit.DB import ExternalDefinitionCreationOptions,SpecTypeId
from bk_compat.bk_r4_setup import definitions

TYPES={'Tekst':lambda:SpecTypeId.String.Text,'Ja/Nej':lambda:SpecTypeId.Boolean.YesNo,
       'Heltal':lambda:SpecTypeId.Int.Integer,'Tal':lambda:SpecTypeId.Number,
       'Længde':lambda:SpecTypeId.Length}

def create(app,standard_path,target_path,name,group,kind,description=''):
    name=(name or '').strip();group=(group or '').strip()
    if not name or not group or any(c in name for c in '\r\n\t'):
        raise ValueError('Navn og gruppe er påkrævet')
    if kind not in TYPES:raise ValueError('Ukendt datatype')
    if not target_path or not os.path.isfile(target_path):raise ValueError('Målfilen skal eksistere')
    if name in definitions(app,standard_path) or name in definitions(app,target_path):
        raise ValueError('Parameternavnet findes allerede i standard eller projekt')
    old=app.SharedParametersFilename
    backup=target_path+'.bak-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    shutil.copy2(target_path,backup)
    try:
        app.SharedParametersFilename=target_path
        shared=app.OpenSharedParameterFile()
        if shared is None:raise ValueError('Kan ikke åbne Shared Parameter TXT')
        grp=shared.Groups.get_Item(group)
        if grp is None:grp=shared.Groups.Create(group)
        options=ExternalDefinitionCreationOptions(name,TYPES[kind]())
        options.Description=description or ''
        definition=grp.Definitions.Create(options)
        if definition is None:raise ValueError('Revit kunne ikke oprette parameter')
        return str(definition.GUID),backup
    finally:
        app.SharedParametersFilename=old

def mark_status(path,name,status,description=None):
    if not path:raise ValueError('Vælg metadata JSON')
    if status not in ('ACTIVE','DEPRECATED'):raise ValueError('Ugyldig status')
    original={}
    if os.path.isfile(path):
        with open(path,'r') as f:original=json.load(f)
    if not isinstance(original,dict):raise ValueError('Metadata skal være JSON-object')
    entries=original.setdefault('parameters',{})
    if not isinstance(entries,dict):raise ValueError('parameters skal være JSON-object')
    item=entries.setdefault(name,{})
    if not isinstance(item,dict):raise ValueError('Ugyldige metadata')
    item['status']=status
    if description is not None:item['description']=description
    if os.path.exists(path):shutil.copy2(path,path+'.bak')
    tmp=path+'.tmp'
    with open(tmp,'w') as f:json.dump(original,f,ensure_ascii=False,indent=2)
    _replace_file(tmp,path)


def _replace_file(temp,path):
    from System.IO import File
    if File.Exists(path):File.Replace(temp,path,None)
    else:File.Move(temp,path)


def create_empty_project_file(path):
    if not path or os.path.exists(path):raise ValueError('Vælg en ny filsti; eksisterende filer overskrives ikke')
    folder=os.path.dirname(path)
    if not os.path.isdir(folder):raise ValueError('Mappen findes ikke')
    text='# This is a Revit shared parameter file.\n*META\tVERSION\tMINVERSION\nMETA\t2\t1\n*GROUP\tID\tNAME\n*PARAM\tGUID\tNAME\tDATATYPE\tDATACATEGORY\tGROUP\tVISIBLE\tDESCRIPTION\tUSERMODIFIABLE\tHIDEWHENNOVALUE\nGROUP\t1\tBK_Projekt\n'
    from System.IO import FileStream,FileMode,FileAccess
    from System.Text import UTF8Encoding
    stream=FileStream(path,FileMode.CreateNew,FileAccess.Write)
    try:
        payload=UTF8Encoding(False).GetBytes(text)
        stream.Write(payload,0,payload.Length)
    finally:stream.Close()
    return path

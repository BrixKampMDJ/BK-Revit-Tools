# -*- coding: utf-8 -*-
"""R11.4 shared parameter paths. Standard: per-user AppData; project: Revit Extensible Storage."""
import os,json,uuid
from System import Guid,String
from Autodesk.Revit.DB import Transaction
from Autodesk.Revit.DB.ExtensibleStorage import Schema,SchemaBuilder,Entity,AccessLevel
from pyrevit import revit,forms
SCHEMA_ID=Guid('7bd40f60-3d1b-45c9-a4f1-68d7408a1962')
FIELD='ProjectSharedParameterPath'

def config_file():
    root=os.environ.get('APPDATA') or os.path.expanduser('~')
    folder=os.path.join(root,'BK-RevitTools')
    if not os.path.isdir(folder):os.makedirs(folder)
    return os.path.join(folder,'parameter_paths.json')

def standard_path():
    path=config_file()
    if not os.path.isfile(path):return None
    with open(path,'r') as f:return json.load(f).get('standard')

def save_standard(path):
    if not path or not os.path.isfile(path):raise ValueError('Standardfilen findes ikke')
    file=config_file()
    with open(file,'w') as f:json.dump({'standard':path},f)

def schema():
    existing=Schema.Lookup(SCHEMA_ID)
    if existing:return existing
    b=SchemaBuilder(SCHEMA_ID)
    b.SetSchemaName('BKSharedParameterProjectPath')
    b.SetReadAccessLevel(AccessLevel.Public)
    b.SetWriteAccessLevel(AccessLevel.Public)
    b.AddSimpleField(FIELD,String)
    return b.Finish()

def project_path(doc):
    sc=Schema.Lookup(SCHEMA_ID)
    if sc is None:return None
    entity=doc.ProjectInformation.GetEntity(sc)
    if not entity.IsValid():return None
    result=entity.Get[String](sc.GetField(FIELD))
    return str(result) if result else None

def save_project(doc,path):
    if not path or not os.path.isfile(path):raise ValueError('Projektfilen findes ikke')
    sc=schema();entity=Entity(sc);entity.Set[String](sc.GetField(FIELD),path)
    tx=Transaction(doc,'B&K - Gem projektparameterfilsti');tx.Start()
    try:
        doc.ProjectInformation.SetEntity(entity)
        tx.Commit()
    except:
        tx.RollBack();raise

def choose_standard():
    current=standard_path()
    if current and os.path.isfile(current):return current
    if current:forms.alert('Den gemte B&K-standardfil er utilgaengelig. Vaelg den igen.')
    path=forms.pick_file(file_ext='txt',title='Vaelg B&K-standard Shared Parameters')
    if path:save_standard(path)
    return path

def choose_project(doc,create_callback=None):
    current=project_path(doc)
    if current and os.path.isfile(current):return current
    if current:forms.alert('Projektets gemte Shared Parameter-fil er utilgaengelig. Vaelg den igen.')
    path=forms.pick_file(file_ext='txt',title='Vaelg projektets Shared Parameters (Annuller for ny)')
    if not path and create_callback:path=create_callback()
    if path:save_project(doc,path)
    return path

def settings(doc,create_callback=None):
    while True:
        action=forms.CommandSwitchWindow.show(['Vis filstier','Skift B&K-standardfil','Skift projektfil','Afslut'],message='B&K Parameterfil-indstillinger')
        if not action or action=='Afslut':return
        if action=='Vis filstier':forms.alert('Standard: {}\nProjekt: {}'.format(standard_path() or '(ikke valgt)',project_path(doc) or '(ikke valgt)'))
        elif action=='Skift B&K-standardfil':
            path=forms.pick_file(file_ext='txt',title='Ny B&K-standardfil')
            if path:save_standard(path)
        else:
            path=forms.pick_file(file_ext='txt',title='Ny projektfil (Annuller for at oprette)')
            if not path and create_callback:path=create_callback()
            if path:save_project(doc,path)

# -*- coding: utf-8 -*-
"""Separate shared parameter editors. Standard editor never deletes GUIDs."""
from pyrevit import revit,forms
from Autodesk.Revit.DB import BuiltInParameter
import re
import bk_compat.bk_r11_definitions as D
import bk_compat.bk_parameter_manager_user as M


def project_filename():
    doc=revit.doc
    if doc is None or doc.ProjectInformation is None:
        raise ValueError('Åbn en Revit-projektmodel først')
    param=doc.ProjectInformation.get_Parameter(BuiltInParameter.PROJECT_NUMBER)
    number=(param.AsString() or '').strip() if param else ''
    if not number:raise ValueError('Udfyld Projektoplysninger > Projektnummer i Revit først')
    if re.search(r'[\\/:*?"<>|]',number):raise ValueError('Revit-projektnummer indeholder ugyldige filnavnstegn')
    return 'BK_{}_SharedParameters.txt'.format(number)

def ask_new(standard,target):
    name=forms.ask_for_string(prompt='Nyt Shared Parameter-navn')
    if not name:return
    group=forms.ask_for_string(default='B&K',prompt='Parametergruppe')
    if not group:return
    kind=forms.CommandSwitchWindow.show(sorted(D.TYPES),message='Vælg datatype')
    if not kind:return
    description=forms.ask_for_string(default='',prompt='Beskrivelse (valgfri)')
    if description is None:return
    if not forms.alert('Opret {} som {} i valgt Shared Parameter TXT?'.format(name,kind),yes=True,no=True):return
    guid,backup=D.create(revit.doc.Application,standard,target,name,group,kind,description)
    forms.alert('Oprettet: {}\nGUID: {}\nBackup: {}'.format(name,guid,backup))

def run_user():
    standard=forms.pick_file(file_ext='txt',title='B&K standard Shared Parameters (kun læsning)')
    if not standard:return
    project=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters TXT')
    if not project:
        if not forms.alert('Ingen projektfil valgt. Opret en ny?',yes=True,no=True):return
        project=forms.save_file(file_ext='txt',default_name=project_filename())
        if not project:return
        D.create_empty_project_file(project)
    while True:
        choice=forms.CommandSwitchWindow.show(['Vis parameterbibliotek','Opret projektparameter','Afslut'],message='B&K Parameter Manager')
        if not choice or choice=='Afslut':return
        if choice=='Vis parameterbibliotek':M.display(standard,project)
        elif choice=='Opret projektparameter':ask_new(standard,project)

def run_owner():
    standard=forms.pick_file(file_ext='txt',title='B&K STANDARD Shared Parameters')
    if not standard:return
    project=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters (valgfri)')
    if not project and forms.alert('Opret en ny projektspecifik Shared Parameter-fil?',yes=True,no=True):
        project=forms.save_file(file_ext='txt',default_name=project_filename())
        if project:D.create_empty_project_file(project)
    while True:
        choice=forms.CommandSwitchWindow.show(['Vis standardbibliotek','Opret standardparameter','Redigér beskrivelse/status','Analyse og migration','Afslut'],message='B&K Parameter Administration')
        if not choice or choice=='Afslut':return
        if choice=='Vis standardbibliotek':M.display(standard,project)
        elif choice=='Opret standardparameter':ask_new(standard,standard)
        elif choice=='Redigér beskrivelse/status':
            name=M.select(standard,None)
            if not name:continue
            metadata=forms.pick_file(file_ext='json',title='Standardparameter metadata JSON (Annuller for at oprette)')
            if not metadata:
                metadata=forms.save_file(file_ext='json',default_name='BK_StandardParameter_Metadata.json')
            if not metadata:continue
            status=forms.CommandSwitchWindow.show(['ACTIVE','DEPRECATED'],message='Parameterstatus')
            if not status:continue
            desc=forms.ask_for_string(default='',prompt='Beskrivelse')
            if desc is None:continue
            D.mark_status(metadata,name,status,desc)
            forms.alert('Metadata gemt. Shared Parameter GUID og TXT-definition er bevaret.')
        else:
            import bk_compat.bk_admin_r7
            bk_admin_r7.run()


def run_user_r12():
    from bk_compat import bk_r12_wpf
    return bk_r12_wpf.launch(False)

def run_owner_r12():
    from bk_compat import bk_r12_wpf
    return bk_r12_wpf.launch(True)

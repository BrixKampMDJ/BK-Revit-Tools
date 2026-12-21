# -*- coding: utf-8 -*-
"""User-facing catalog selector; no standard TXT mutation."""
from pyrevit import forms
import bk_compat.bk_parameter_catalog_r10 as C

def select(standard,project,exclude=None):
    data=C.catalog(standard,project)
    excluded=set(exclude or [])
    choices=['{} | {} | {}'.format(name,item.get('source','B&K'),item['dataType']) for name,item in sorted(data.items()) if name not in excluded]
    choice=forms.SelectFromList.show(choices,title='Vælg eksisterende Shared Parameter')
    if not choice:return None
    return choice.split(' | ',1)[0]

def display(standard,project):
    data=C.catalog(standard,project)
    from bk_r1_wpf import show
    show('B&K Parameter Manager',[{'Navn':n,'GUID':v['guid'],'Datatype':v['dataType'],'Kilde':v.get('source','B&K')} for n,v in sorted(data.items())])

def run():
    standard=forms.pick_file(file_ext='txt',title='B&K standard Shared Parameters (læseadgang)')
    if not standard:return
    project=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters (valgfri)')
    data=C.catalog(standard,project)
    from bk_r1_wpf import show
    show('B&K Parameter Manager - fælles og projekt',[
        {'Navn':n,'GUID':v['guid'],'Datatype':v['dataType'],'Kilde':v.get('source','B&K')} for n,v in sorted(data.items())])

import clr
clr.AddReference('System.Data')
# -*- coding: utf-8 -*-
"""Editable WPF metadata editor, preserves standard GUID and TXT definitions."""
import os,json,shutil
from pyrevit import forms
from System.Data import DataTable,DataRowState
from bk_r1_wpf import XAML
from System.IO import StringReader
from System.Xml import XmlReader
from System.Windows.Markup import XamlReader

def edit(path):
    if not path or not os.path.isfile(path):raise ValueError('JSON-fil mangler')
    with open(path,'r') as f:original=json.load(f)
    entries=original.get('parameters',original) if isinstance(original,dict) else original
    if not isinstance(entries,dict):raise ValueError('Editor kræver JSON-object med parameter-navne som nøgler')
    t=DataTable()
    for c in ('Navn','Beskrivelse','Status'):t.Columns.Add(c)
    for name,meta in sorted(entries.items()):
        if not isinstance(meta,dict):continue
        row=t.NewRow();row['Navn']=name;row['Beskrivelse']=meta.get('description','');row['Status']=meta.get('status','ACTIVE');t.Rows.Add(row)
    t.AcceptChanges()
    reader=XmlReader.Create(StringReader(XAML))
    try:win=XamlReader.Load(reader)
    finally:reader.Close()
    win.Title='B&K ADMIN | JSON beskrivelser'
    win.FindName('Title').Text='Redigér beskrivelser og status. GUID er låst.'
    grid=win.FindName('GridData');grid.ItemsSource=t.DefaultView;grid.IsReadOnly=False
    def close(sender,args):
        grid.CommitEdit();grid.CommitEdit()
        changes=[]
        for row in t.Rows:
            if row.RowState==DataRowState.Modified:
                name=str(row['Navn'])
                if name not in entries:forms.alert('Navn må ikke ændres');return
                changes.append((name,str(row['Beskrivelse']),str(row['Status'])))
        if changes and forms.alert('Gem {} ændringer i JSON?'.format(len(changes)),yes=True,no=True):
            shutil.copy2(path,path+'.bak')
            for name,description,status in changes:
                entries[name]['description']=description;entries[name]['status']=status
            temp=path+'.tmp'
            with open(temp,'w') as f:json.dump(original,f,ensure_ascii=False,indent=2)
            _replace_file(temp,path)
        win.Close()
    win.FindName('Close').Content='Gem / Luk'
    win.FindName('Close').Click+=close
    win.ShowDialog()


def _replace_file(temp,path):
    from System.IO import File
    if File.Exists(path):File.Replace(temp,path,None)
    else:File.Move(temp,path)

# -*- coding: utf-8 -*-
import clr
clr.AddReference('System.Data')
clr.AddReference('PresentationFramework');clr.AddReference('PresentationCore');clr.AddReference('WindowsBase');clr.AddReference('System.Xml')
from System.IO import StringReader
from System.Xml import XmlReader
from System.Windows.Markup import XamlReader
from System.Data import DataTable
XAML='''<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" Title="B&amp;K Døre | R12 DEV" Width="1200" Height="760" MinWidth="700" MinHeight="440" WindowStartupLocation="CenterScreen" Background="#F6F7F9" FontFamily="Segoe UI"><Grid Margin="12"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><Border Background="#24272B" Padding="14"><TextBlock Text="B&amp;K DØRE | PROJEKTARBEJDSFLADE" Foreground="White" FontSize="21" FontWeight="Bold"/></Border><TabControl x:Name="Tabs" Grid.Row="1" Margin="0,12,0,0"><TabItem Header="Dørregister"><DataGrid x:Name="Doors" IsReadOnly="True" AutoGenerateColumns="True"/></TabItem><TabItem Header="Tekniske krav"><DataGrid x:Name="Technical" IsReadOnly="False" AutoGenerateColumns="True"/></TabItem><TabItem Header="Dørtyper"><DataGrid x:Name="Types" IsReadOnly="False" AutoGenerateColumns="True"/></TabItem><TabItem Header="Proxyer"><DataGrid x:Name="Proxies" IsReadOnly="True" AutoGenerateColumns="True"/></TabItem><TabItem Header="Ændringer"><DataGrid x:Name="Changes" IsReadOnly="True" AutoGenerateColumns="True"/></TabItem><TabItem Header="Leverancer"><DataGrid x:Name="Deliveries" IsReadOnly="True" AutoGenerateColumns="True"/></TabItem></TabControl><StackPanel Grid.Row="2" Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,10,0,0"><Button x:Name="Save" Content="Gem tabelændringer" Background="#AE2440" Foreground="White" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="ManageTypes" Content="Administrér dørtyper" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="AddType" Content="Ny dørtype" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="Edit" Content="Redigér valgt dør" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="Type" Content="Tildel dørtype" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="Refresh" Content="Opdatér" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="Close" Content="Luk" Padding="20,8"/></StackPanel></Grid></Window>'''
def table(rows):
    t=DataTable();keys=sorted(set(k for row in rows for k in row)) if rows else ['Ingen data']
    for k in keys:t.Columns.Add(k)
    for row in rows:
        r=t.NewRow()
        for k in keys:r[k]=str(row.get(k,''))
        t.Rows.Add(r)
    t.AcceptChanges()
    return t

def show(data,proxy_rows,save_callback=None):
    from pyrevit import forms
    import bkdoors.door_registry as D
    import bkdoors.types as T
    import bk_compat.bk_parameter_manager_user as PM
    reader=XmlReader.Create(StringReader(XAML))
    try:win=XamlReader.Load(reader)
    finally:reader.Close()
    keys=[]
    tables={}
    def refresh():
        doors=[];tech=[]
        keys[:]=[]
        for key,v in sorted(data.get('doors',{}).items()):
            keys.append(key)
            doors.append({'Dør':v.get('architect',{}).get('doorNumber',''),'Reference':key,'Status':v.get('status',''),'B&K-type':v.get('bkType','')})
            for name,value in sorted(v.get('technical',{}).items()):tech.append({'Dør':key,'Parameter':name,'Værdi':value})
        types=[{'Typekode':code,'Parameter':name,'Værdi':value} for code,values in sorted(data.get('types',{}).items()) for name,value in sorted(values.items())]
        for control,rows in [('Doors',doors),('Technical',tech),('Types',types),('Proxies',proxy_rows),('Changes',data.get('history',[])),('Deliveries',[{'Tid':x.get('timestamp',''),'Modtager':x.get('recipient',''),'Reference':x.get('reference',''),'Fil':x.get('file','')} for x in data.get('deliveries',[])])]:
            t=table(rows);tables[control]=t;win.FindName(control).ItemsSource=t.DefaultView
    def selected_key():
        view=win.FindName('Doors').SelectedItem
        if view is None:return None
        return str(view['Reference'])
    def edit(sender,args):
        key=selected_key()
        if not key:forms.alert('Vælg først en dør i Dørregister.');return
        field=forms.ask_for_string(prompt='Teknisk Shared Parameter-navn (BK_...)')
        if not field:return
        if not field.startswith('BK_'):forms.alert('Kun BK_-parametre kan redigeres her.');return
        old=data['doors'][key].get('technical',{}).get(field,'')
        value=forms.ask_for_string(default=str(old),prompt='Ny værdi for '+field)
        if value is None:return
        D.set_value(data,key,field,value)
        data['doors'][key].setdefault('overrides',{})[field]=value
        if save_callback:save_callback()
        refresh()
    def apply_type(sender,args):
        key=selected_key()
        if not key:forms.alert('Vælg først en dør.');return
        code=forms.SelectFromList.show(sorted(data.get('types',{})),title='Vælg B&K-dørtype')
        if not code:return
        T.assign(data,key,code)
        if save_callback:save_callback()
        refresh()
    def save_tables(sender,args):
        from System.Data import DataRowState
        # Commit the active WPF cell before reading the DataTable.
        for control in ('Technical','Types'):
            grid=win.FindName(control)
            grid.CommitEdit();grid.CommitEdit()
        pending=[]
        for row in tables['Technical'].Rows:
            if row.RowState==DataRowState.Modified:
                key=str(row['Dør']);field=str(row['Parameter']);val=str(row['Værdi'])
                if key not in data['doors'] or not field.startswith('BK_'):
                    forms.alert('Ugyldig dør/parameter. Ingen ændringer gemt.');return
                pending.append(('door',key,field,val))
        for row in tables['Types'].Rows:
            if row.RowState==DataRowState.Modified:
                code=str(row['Typekode']);field=str(row['Parameter']);val=str(row['Værdi'])
                if code not in data['types'] or not field.startswith('BK_'):
                    forms.alert('Ugyldig dørtype/parameter. Ingen ændringer gemt.');return
                pending.append(('type',code,field,val))
        if not pending:return
        for kind,key,field,val in pending:
            if kind=='door':
                D.set_value(data,key,field,val)
                data['doors'][key].setdefault('overrides',{})[field]=val
            else:
                T.set_field(data,key,field,val)
        if save_callback:save_callback()
        refresh()
    def add_type(sender,args):
        code=forms.ask_for_string(prompt='Ny B&K dørtypekode')
        if not code:return
        if code in data['types']:forms.alert('Dørtype findes allerede.');return
        standard=forms.pick_file(file_ext='txt',title='B&K standard Shared Parameters')
        if not standard:return
        project=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters (valgfri)')
        name=PM.select(standard,project)
        if not name:return
        value=forms.ask_for_string(prompt='Standardværdi')
        if value is None:return
        T.create(data,code)
        T.set_field(data,code,name,value)
        if save_callback:save_callback()
        refresh()
    def manage_types(sender,args):
        action=forms.CommandSwitchWindow.show(['Tilføj parameter','Slet parameter','Omdøb dørtype','Slet ubrugt dørtype'],message='B&K Dørtypeadministration')
        if not action:return
        code=forms.SelectFromList.show(sorted(data.get('types',{})),title='Vælg dørtype')
        if not code:return
        try:
            if action=='Tilføj parameter':
                standard=forms.pick_file(file_ext='txt',title='B&K standard Shared Parameters')
                if not standard:return
                project=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters (valgfri)')
                name=PM.select(standard,project,data['types'][code].keys())
                if not name:return
                val=forms.ask_for_string(prompt='Standardværdi')
                if val is None:return
                T.set_field(data,code,name,val)
            elif action=='Slet parameter':
                name=forms.SelectFromList.show(sorted(data['types'][code]),title='Vælg felt')
                if not name:return
                if not forms.alert('Fjern {} fra {} og nedarvede dørværdier?'.format(name,code),yes=True,no=True):return
                T.remove_field(data,code,name)
            elif action=='Omdøb dørtype':
                new=forms.ask_for_string(prompt='Ny typekode')
                if not new:return
                T.rename(data,code,new)
            elif action=='Slet ubrugt dørtype':
                if not forms.alert('Slet dørtype {}? Kun hvis ingen døre bruger den.'.format(code),yes=True,no=True):return
                T.remove(data,code)
            if save_callback:save_callback()
            refresh()
        except Exception as ex:forms.alert(str(ex),title='Dørtypeadministration')
    win.FindName('ManageTypes').Click+=manage_types
    win.FindName('Save').Click+=save_tables
    win.FindName('AddType').Click+=add_type
    win.FindName('Edit').Click+=edit
    win.FindName('Type').Click+=apply_type
    win.FindName('Refresh').Click+=lambda sender,args:refresh()
    win.FindName('Close').Click+=lambda sender,args:win.Close()
    refresh();win.ShowDialog()

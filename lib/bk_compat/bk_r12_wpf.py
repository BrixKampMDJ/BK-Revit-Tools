# -*- coding: utf-8 -*-
"""R12 shared WPF surface. Modal by design: Revit API work stays in valid command context."""
import clr
for assembly in ('PresentationFramework','PresentationCore','WindowsBase','System.Xml'):
    clr.AddReference(assembly)
from System.IO import StringReader
from System.Xml import XmlReader
from System.Windows.Markup import XamlReader
from System.Windows import MessageBox, Visibility
from pyrevit import forms,revit
import bk_compat.bk_parameter_manager_user as M
import bk_compat.bk_r11_ui as U
import bk_compat.bk_r114_paths as Paths
XAML = '<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" Title="B&amp;K Parametre | R12 DEV" Width="1120" Height="730" MinWidth="850" MinHeight="550" WindowStartupLocation="CenterScreen" Background="#F6F7F9" FontFamily="Segoe UI"><Grid Margin="12"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><Border Background="#24272B" Padding="14"><DockPanel LastChildFill="False"><TextBlock x:Name="Heading" Text="B&amp;K PARAMETRE" Foreground="White" FontSize="21" FontWeight="Bold"/><TextBlock x:Name="Subtitle" Foreground="#DDDDDD" Margin="22,5,0,0"/></DockPanel></Border><TabControl Grid.Row="1" Margin="0,10,0,0"><TabItem Header="Parameterbibliotek"><Grid Margin="8"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><StackPanel Orientation="Horizontal" Margin="0,0,0,10"><TextBlock Text="Søg" VerticalAlignment="Center" Margin="0,0,10,0"/><TextBox x:Name="Search" Width="300" Padding="7"/><TextBlock Text="Kilde" VerticalAlignment="Center" Margin="18,0,8,0"/><ComboBox x:Name="Source" Width="160"/><TextBlock Text="Gruppe" VerticalAlignment="Center" Margin="18,0,8,0"/><ComboBox x:Name="GroupFilter" Width="190"/></StackPanel><DataGrid x:Name="Parameters" Grid.Row="1" AutoGenerateColumns="False" IsReadOnly="True" CanUserAddRows="False" SelectionMode="Single"><DataGrid.Columns><DataGridTextColumn Header="Navn" Binding="{Binding Name}" Width="2*"/><DataGridTextColumn Header="Gruppe" Binding="{Binding Group}" Width="*"/><DataGridTextColumn Header="Kilde" Binding="{Binding Source}" Width="100"/><DataGridTextColumn Header="GUID" Binding="{Binding Guid}" Width="2*"/><DataGridTextColumn Header="Datatype" Binding="{Binding DataType}" Width="2*"/></DataGrid.Columns></DataGrid><WrapPanel Grid.Row="2" Margin="0,10,0,0"><Button x:Name="Reload" Content="Opdater" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="CreateProject" Content="+ Projektparameter" Padding="14,8" Margin="0,0,8,0" Background="#AE2440" Foreground="White"/><Button x:Name="CreateStandard" Content="+ Standardparameter" Padding="14,8" Margin="0,0,8,0"/><Button x:Name="EditMetadata" Content="Beskrivelse / status" Padding="14,8"/></WrapPanel></Grid></TabItem><TabItem Header="Indstillinger"><StackPanel Margin="18"><TextBlock Text="B&amp;K standard Shared Parameters" FontWeight="Bold"/><TextBlock x:Name="StandardPath" TextWrapping="Wrap" Margin="0,6,0,8"/><Button x:Name="ChangeStandard" Content="Skift standardfil" Width="190" HorizontalAlignment="Left" Padding="12,7"/><TextBlock Text="Projektets Shared Parameters" FontWeight="Bold" Margin="0,20,0,0"/><TextBlock x:Name="ProjectPath" TextWrapping="Wrap" Margin="0,6,0,8"/><Button x:Name="ChangeProject" Content="Skift / opret projektfil" Width="210" HorizontalAlignment="Left" Padding="12,7"/></StackPanel></TabItem></TabControl><DockPanel LastChildFill="False" Grid.Row="2" Margin="0,10,0,0"><TextBlock x:Name="Status" Text="Klar" VerticalAlignment="Center" TextWrapping="Wrap"/><Button x:Name="Close" DockPanel.Dock="Right" Content="Luk" Width="100" Padding="14,7"/></DockPanel></Grid></Window>'
class Row(object):
    def __init__(self,**kwargs):self.__dict__.update(kwargs)

def load():
    reader=XmlReader.Create(StringReader(XAML))
    try:return XamlReader.Load(reader)
    finally:reader.Close()

def _create_project_file():
    import os
    from pyrevit import forms
    import bk_compat.bk_r11_definitions as D
    # A save dialog can return an existing file. Never overwrite it.
    while True:
        path=forms.save_file(file_ext='txt',default_name=U.project_filename())
        if not path:return None
        if os.path.exists(path):
            forms.alert('Filen findes allerede og bliver ikke overskrevet.\nVælg et andet filnavn, eller vælg den eksisterende fil via Skift projektfil.',title='B&K Shared Parameters')
            return None
        D.create_empty_project_file(path)
        return path

def launch(admin=False):
    doc=revit.doc
    if doc is None:raise ValueError('Åbn en Revit-projektmodel først')
    standard=Paths.choose_standard()
    if not standard:return
    project=Paths.choose_project(doc,lambda: U._new_project_file() if hasattr(U,'_new_project_file') else _create_project_file())
    win=load();get=win.FindName
    get('Heading').Text='B&K PARAMETER ADMINISTRATION' if admin else 'B&K PARAMETER MANAGER'
    get('Subtitle').Text='Standardbibliotek' if admin else 'Projektparametre'
    get('CreateStandard').Visibility=Visibility.Visible if admin else Visibility.Collapsed
    get('EditMetadata').Visibility=get('CreateStandard').Visibility
    get('Source').ItemsSource=['Alle','B&K','Projekt'];get('Source').SelectedIndex=0
    get('GroupFilter').ItemsSource=['Alle'];get('GroupFilter').SelectedIndex=0
    state={'standard':standard,'project':project,'all':[]}
    def status(text):get('Status').Text=str(text)
    def update_paths():
        get('StandardPath').Text=state['standard'] or '(ikke valgt)'
        get('ProjectPath').Text=state['project'] or '(ikke valgt)'
    def filter_rows(sender=None,args=None):
        term=get('Search').Text.strip().lower();source=str(get('Source').SelectedItem or 'Alle');group=str(get('GroupFilter').SelectedItem or 'Alle')
        get('Parameters').ItemsSource=[r for r in state['all'] if (not term or term in r.Name.lower() or term in r.Guid.lower()) and (source=='Alle' or r.Source==source) and (group=='Alle' or r.Group==group)]
    def refresh(sender=None,args=None):
        try:
            from bk_compat.bk_parameter_catalog_r10 import catalog
            data=catalog(state['standard'],state['project'])
            state['all']=[Row(Name=n,Source=v.get('source','B&K'),DataType=v.get('dataType',''),Group=v.get('group',''),Guid=v.get('guid','')) for n,v in sorted(data.items())]
            groups=sorted(set(r.Group for r in state['all'] if r.Group))
            selected=str(get('GroupFilter').SelectedItem or 'Alle')
            get('GroupFilter').ItemsSource=['Alle']+groups
            get('GroupFilter').SelectedItem=selected if selected in groups else 'Alle'
            filter_rows();status('{} parametre indlæst'.format(len(state['all'])))
        except Exception as ex:status('Fejl: '+str(ex));forms.alert(str(ex),title='B&K Parameterbibliotek')
    def create_project(sender,args):
        if not state['project']:state['project']=Paths.choose_project(doc,lambda: U._new_project_file() if hasattr(U,'_new_project_file') else _create_project_file())
        if state['project']:U.ask_new(state['standard'],state['project']);refresh()
    def create_standard(sender,args):U.ask_new(state['standard'],state['standard']);refresh()
    def metadata(sender,args):
        # Preserve existing owner implementation rather than reimplementing destructive edits.
        forms.alert('Beskrivelse og status håndteres i den eksisterende administrationsfunktion. Luk WPF og vælg den funktion i R11.4, indtil den er migreret.')
    def change_standard(sender,args):
        path=forms.pick_file(file_ext='txt',title='B&K standard Shared Parameters')
        if path:Paths.save_standard(path);state['standard']=path;update_paths();refresh()
    def change_project(sender,args):
        path=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters (Annuller for ny)')
        if not path and forms.alert('Opret ny projektfil?',yes=True,no=True):path=U._new_project_file() if hasattr(U,'_new_project_file') else _create_project_file()
        if path:Paths.save_project(doc,path);state['project']=path;update_paths();refresh()
    get('Reload').Click+=refresh
    get('CreateProject').Click+=create_project
    get('CreateStandard').Click+=create_standard
    get('EditMetadata').Click+=metadata
    get('ChangeStandard').Click+=change_standard
    get('ChangeProject').Click+=change_project
    get('Search').TextChanged+=filter_rows
    get('Source').SelectionChanged+=filter_rows
    get('GroupFilter').SelectionChanged+=filter_rows
    get('Close').Click+=lambda sender,args:win.Close()
    update_paths();refresh();win.ShowDialog()

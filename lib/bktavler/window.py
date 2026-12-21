# -*- coding: utf-8 -*-
"""B&K Tavler 04H.7 DEV: modeless UI, single dialogs, per-click progress.
Requires existing approved 04G bktavler.registry, bktavler.legacy_ui and bktavler.analysis modules.
"""
import clr, math, uuid
from System import Action
from System.Windows.Threading import DispatcherPriority
for a in ('PresentationFramework','PresentationCore','WindowsBase','System.Xml','System.Windows.Forms','System.Drawing'):
    clr.AddReference(a)
from System.IO import StringReader
from System.Xml import XmlReader
from System.Windows.Markup import XamlReader
from System.Windows import MessageBox
from System.Windows.Media import SolidColorBrush, Color as MediaColor
from System.Windows.Forms import ColorDialog, DialogResult
from System.Drawing import Color as DrawingColor
from Autodesk.Revit.UI import ExternalEvent, IExternalEventHandler
from Autodesk.Revit.UI.Selection import ISelectionFilter, ObjectType
from Autodesk.Revit.Exceptions import OperationCanceledException
from Autodesk.Revit.DB import BuiltInParameter, BuiltInCategory
from pyrevit import revit, forms
import bktavler.registry as R
import bktavler.capacity as CAP
import bktavler.legacy_ui as U

XAML='''<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" Title="B&amp;K Tavler | CORE DEV" Width="1160" Height="730" MinWidth="850" MinHeight="550" WindowStartupLocation="CenterScreen" Background="#F6F7F9" FontFamily="Segoe UI"><Grid Margin="12"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><Border Background="#24272B" Padding="14"><DockPanel><TextBlock Text="B&amp;K TAVLER" Foreground="White" FontSize="21" FontWeight="Bold"/><TextBlock x:Name="Project" Foreground="#DDD" HorizontalAlignment="Right"/><Button x:Name="Refresh" Content="Opdater" Width="100" MaxWidth="100" HorizontalAlignment="Right" Padding="12,5" Margin="12,0,0,0"/></DockPanel></Border><TabControl x:Name="MainTabs" Grid.Row="1" Margin="0,10,0,0"><TabItem Header="Tavler"><Grid Margin="7"><Grid.ColumnDefinitions><ColumnDefinition Width="245"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions><StackPanel Grid.Column="0" Margin="0,0,12,0"><TextBlock Text="TAVLER" FontWeight="Bold"/><ListBox x:Name="Boards" DisplayMemberPath="Label" Margin="0,8,0,8"/><Button x:Name="AddBoard" Content="+ Tavle fra tegning" Padding="12,7"/><TextBlock x:Name="BoardSummary" TextWrapping="Wrap" Margin="0,12,0,0"/></StackPanel><TabControl x:Name="BoardTabs" Grid.Column="1"><TabItem Header="Grupper"><Grid Margin="8"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><StackPanel Orientation="Horizontal" Margin="0,0,0,8"><TextBlock Text="Sektion" VerticalAlignment="Center" Margin="0,0,8,0"/><ComboBox x:Name="SectionFilter" Width="155"/><TextBlock x:Name="GroupSummary" Margin="18,0,0,0" VerticalAlignment="Center"/></StackPanel><DataGrid Grid.Row="1" x:Name="Groups" AutoGenerateColumns="False" IsReadOnly="True" CanUserAddRows="False"><DataGrid.Columns><DataGridTextColumn Header="Gruppe" Binding="{Binding Code}" Width="80"/><DataGridTextColumn Header="Sektion" Binding="{Binding Section}" Width="85"/><DataGridTextColumn Header="Type" Binding="{Binding Kind}" Width="80"/><DataGridTextColumn Header="Beskrivelse" Binding="{Binding Description}" Width="*"/><DataGridTextColumn Header="Antal/maks" Binding="{Binding Capacity}" Width="100"/></DataGrid.Columns></DataGrid><WrapPanel Grid.Row="2" Margin="0,10,0,0"><Button x:Name="AddGroup" Content="+ Ny gruppe" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="EditGroup" Content="Rediger" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="Assign" Content="Tildel på tegning" Padding="12,7" Margin="0,0,7,0" Background="#AE2440" Foreground="White"/><Button x:Name="ShowGroup" Content="Vis installationer" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="MoveGroup" Content="Flyt til sektion" Padding="12,7"/></WrapPanel></Grid></TabItem><TabItem Header="Sektioner"><Grid Margin="8"><Grid.RowDefinitions><RowDefinition Height="*"/><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><DataGrid x:Name="Sections" AutoGenerateColumns="False" IsReadOnly="True" CanUserAddRows="False"><DataGrid.Columns><DataGridTextColumn Header="Sektion" Binding="{Binding Code}" Width="100"/><DataGridTextColumn Header="Beskrivelse" Binding="{Binding Description}" Width="*"/><DataGridTextColumn Header="Sektionsbryder" Binding="{Binding Breaker}" Width="140"/><DataGridTextColumn Header="Grupper" Binding="{Binding Groups}" Width="80"/><DataGridTextColumn Header="Fixtures" Binding="{Binding Fixtures}" Width="80"/><DataGridTextColumn Header="Aktiv" Binding="{Binding Active}" Width="65"/></DataGrid.Columns></DataGrid><TextBlock x:Name="SectionSummary" Grid.Row="1" Margin="0,8,0,8" FontWeight="Bold"/><WrapPanel Grid.Row="2"><Button x:Name="AddSection" Content="+ Ny sektion" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="EditSection" Content="Rediger" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="ToggleSection" Content="Aktivér/deaktivér" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="OpenSection" Content="Vis grupper" Padding="12,7"/></WrapPanel></Grid></TabItem></TabControl></Grid></TabItem><TabItem Header="Opsætning"><TabControl x:Name="SetupTabs" Margin="7"><TabItem Header="Gruppebehov"><Grid Margin="8"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/></Grid.RowDefinitions><TextBlock x:Name="DemandNote" TextWrapping="Wrap" Margin="0,0,0,10"/><DataGrid x:Name="Demand" Grid.Row="1" AutoGenerateColumns="False" IsReadOnly="True"><DataGrid.Columns><DataGridTextColumn Header="Etage" Binding="{Binding Level}" Width="*"/><DataGridTextColumn Header="Type" Binding="{Binding Kind}" Width="110"/><DataGridTextColumn Header="Fixtures" Binding="{Binding Count}" Width="90"/><DataGridTextColumn Header="Maks" Binding="{Binding Maximum}" Width="90"/><DataGridTextColumn Header="Behov" Binding="{Binding Need}" Width="90"/><DataGridTextColumn Header="Anvendte" Binding="{Binding Used}" Width="90"/></DataGrid.Columns></DataGrid></Grid></TabItem><TabItem Header="Family Types"><Grid Margin="8"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><CheckBox x:Name="OnlyErrors" Content="Vis kun mangler" IsChecked="True"/><DataGrid Grid.Row="1" x:Name="Types" AutoGenerateColumns="False" IsReadOnly="True"><DataGrid.Columns><DataGridTextColumn Header="Family / Type" Binding="{Binding Label}" Width="*"/><DataGridTextColumn Header="Antal" Binding="{Binding Count}" Width="80"/><DataGridTextColumn Header="Gruppetype" Binding="{Binding Kind}" Width="120"/><DataGridTextColumn Header="Maks" Binding="{Binding Maximum}" Width="80"/><DataGridTextColumn Header="Status" Binding="{Binding Status}" Width="180"/></DataGrid.Columns></DataGrid><Button Grid.Row="2" x:Name="FixType" Content="Ret valgt Family Type" HorizontalAlignment="Left" Padding="12,7" Margin="0,10,0,0"/></Grid></TabItem><TabItem Header="Gruppetyper"><Grid Margin="8"><Grid.RowDefinitions><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><DataGrid x:Name="Kinds" AutoGenerateColumns="False" IsReadOnly="True"><DataGrid.Columns><DataGridTextColumn Header="Kode" Binding="{Binding Code}" Width="120"/><DataGridTextColumn Header="Beskrivelse" Binding="{Binding Description}" Width="*"/><DataGridTextColumn Header="Aktiv" Binding="{Binding Active}" Width="90"/><DataGridTextColumn Header="Family Types" Binding="{Binding Used}" Width="130"/></DataGrid.Columns></DataGrid><WrapPanel Grid.Row="1" Margin="0,10,0,0"><Button x:Name="AddKind" Content="+ Ny gruppetype" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="EditKind" Content="Rediger" Padding="12,7" Margin="0,0,7,0"/><Button x:Name="ToggleKind" Content="Aktivér/deaktivér" Padding="12,7"/></WrapPanel></Grid></TabItem><TabItem Header="Indstillinger"><StackPanel Margin="18"><TextBlock Text="Farver til markering på tegningen" FontWeight="Bold"/><TextBlock Text="Aktiv gruppe" Margin="0,12,0,3"/><Button x:Name="ColorActive" Content="Vælg farve" Width="210" HorizontalAlignment="Left" Padding="12,7"/><TextBlock Text="Anden gruppe" Margin="0,12,0,3"/><Button x:Name="ColorOther" Content="Vælg farve" Width="210" HorizontalAlignment="Left" Padding="12,7"/><TextBlock Text="Uden gruppetildeling" Margin="0,12,0,3"/><Button x:Name="ColorMissing" Content="Vælg farve" Width="210" HorizontalAlignment="Left" Padding="12,7"/><WrapPanel Margin="0,18,0,0"><Button x:Name="ResetColors" Content="Standardfarver" Padding="12,7" Margin="0,0,8,0"/><Button x:Name="SaveColors" Content="Gem farver" Padding="12,7"/></WrapPanel></StackPanel></TabItem></TabControl></TabItem></TabControl><DockPanel Grid.Row="2" Margin="0,10,0,0"><TextBlock x:Name="Status" Text="Klar" VerticalAlignment="Center" TextWrapping="Wrap"/><Button x:Name="Close" DockPanel.Dock="Right" Content="Luk" Padding="16,7"/></DockPanel></Grid></Window>'''

FORM='''<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" Title="B&amp;K | Rediger" Width="530" SizeToContent="Height" MinHeight="230" MaxHeight="680" WindowStartupLocation="CenterOwner" ResizeMode="NoResize" FontFamily="Segoe UI"><Grid Margin="20"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><TextBlock x:Name="Heading" FontWeight="Bold" FontSize="17" Margin="0,0,0,12"/><TextBlock Grid.Row="1" x:Name="Label1"/><TextBox Grid.Row="2" x:Name="Field1" Margin="0,4,0,10"/><TextBlock Grid.Row="3" x:Name="Label2"/><TextBox Grid.Row="4" x:Name="Field2" Margin="0,4,0,10"/><StackPanel Grid.Row="5"><TextBlock x:Name="Label3"/><ComboBox x:Name="Choice3" Margin="0,4,0,10"/><TextBlock x:Name="Label4"/><TextBox x:Name="Field4" Margin="0,4,0,10"/><TextBlock x:Name="Error" Foreground="DarkRed" TextWrapping="Wrap"/></StackPanel><StackPanel Grid.Row="6" Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,12,0,0"><Button x:Name="Cancel" Content="Annuller" Padding="15,7" Margin="0,0,8,0"/><Button x:Name="Save" Content="Gem" Padding="20,7"/></StackPanel></Grid></Window>'''

def load_xaml(text):
    reader=XmlReader.Create(StringReader(text))
    try:return XamlReader.Load(reader)
    finally:reader.Close()
class Row(object):
    def __init__(self,**kwargs):self.__dict__.update(kwargs)
def notify(message):MessageBox.Show(str(message),'B&K Tavler')

def form(owner,title,labels,values,choices,validate):
    win=load_xaml(FORM);win.Owner=owner;win.Title=title
    get=win.FindName;get('Heading').Text=title
    for i,name in enumerate(('Label1','Label2','Label3','Label4')):get(name).Text=labels[i]
    get('Field1').Text=values[0];get('Field2').Text=values[1];get('Field4').Text=values[3]
    get('Choice3').ItemsSource=list(choices)
    if values[2] in choices:get('Choice3').SelectedItem=values[2]
    elif choices:get('Choice3').SelectedIndex=0
    result=[None]
    def save(sender,args):
        vals=[get('Field1').Text.strip(),get('Field2').Text.strip(),str(get('Choice3').SelectedItem or ''),get('Field4').Text.strip()]
        error=validate(vals)
        if error:get('Error').Text=error;return
        result[0]=vals;win.DialogResult=True
    def cancel(sender,args):win.DialogResult=False
    get('Save').Click+=save;get('Cancel').Click+=cancel
    win.ShowDialog()
    return result[0]

def sections(data,uid):
    records=[dict(x) for x in data.get('sections',[]) if x.get('boardUid')==uid]
    known=set(x['code'] for x in records)
    for g in data['groups']:
        c=g.get('section','')
        if g['boardUid']==uid and c and c not in known:
            records.append({'sectionId':'legacy:'+uid+':'+c,'boardUid':uid,'code':c,'description':'','breaker':'','active':True});known.add(c)
    return sorted(records,key=lambda x:x['code'])

def find_group(doc,gid):
    data=R.read(doc);g=R.group_by_id(data,gid)
    if not g:raise ValueError('Gruppe findes ikke længere')
    b=R.board_by_uid(data,g['boardUid'])
    if not b:raise ValueError('Tavle findes ikke længere')
    return b,g

class FixtureFilter(ISelectionFilter):
    def AllowElement(self,e):return e.Category is not None and e.Category.Id.IntegerValue in [int(x) for x in R.CATS]
    def AllowReference(self,ref,point):return False

# Recursively locate named WPF controls inside nested TabControl scopes.
from System.Windows import LogicalTreeHelper

def bk_find_control(root, name):
    if root is None:return None
    try:
        if root.Name==name:return root
    except Exception:pass
    try:
        found=root.FindName(name)
        if found is not None:return found
    except Exception:pass
    try:
        for child in LogicalTreeHelper.GetChildren(root):
            found=bk_find_control(child,name)
            if found is not None:return found
    except Exception:pass
    return None

class UI(object):
    def __init__(self,doc,uidoc):
        self.doc,self.uidoc=doc,uidoc;self.window=load_xaml(XAML);self.get=lambda name: bk_find_control(self.window, name)
        self.data=None;self.board=None;self.group=None;self.colors={};self.busy=True;self.closed=False;self.action=None
        self.handler=Handler(self);self.event=ExternalEvent.Create(self.handler)
        callbacks={'Refresh':self.refresh_click,'AddBoard':self.add_board,'AddGroup':self.add_group,'EditGroup':self.edit_group,'Assign':self.assign,'ShowGroup':self.show_group,'MoveGroup':self.move_group,'AddSection':self.add_section,'EditSection':self.edit_section,'ToggleSection':self.toggle_section,'OpenSection':self.open_section,'FixType':self.fix_type,'AddKind':self.add_kind,'EditKind':self.edit_kind,'ToggleKind':self.toggle_kind,'ColorActive':self.pick_color,'ColorOther':self.pick_color,'ColorMissing':self.pick_color,'ResetColors':self.reset_colors,'SaveColors':self.save_colors,'Close':self.close}
        for name,callback in callbacks.items():
            control=self.get(name)
            if control is None:
                raise ValueError('WPF control not found: '+name)
            control.Click+=callback
        self.get('Boards').SelectionChanged+=self.board_changed
        self.get('SectionFilter').SelectionChanged+=self.section_changed
        self.get('Groups').SelectionChanged+=self.group_changed
        self.get('OnlyErrors').Click+=self.refresh_click
        self.get('Sections').MouseDoubleClick+=self.open_section
        self.window.Closed+=self.closed_event
        self.refresh()
    def refresh(self):
        self.busy=True;old=self.board.get('revitUniqueId') if self.board else None
        self.data=R.read(self.doc)
        self.get('Project').Text='Sag {} | {}'.format(R.number(self.doc),self.doc.Title)
        rows=[Row(Label='{} ({})'.format(b.get('panel','?'),b['revitUniqueId'][-8:]),Value=b) for b in self.data['boards']]
        self.board=None;self.get('Boards').ItemsSource=rows
        if rows:self.get('Boards').SelectedIndex=next((i for i,r in enumerate(rows) if r.Value['revitUniqueId']==old),0)
        self.update_sections_filter();self.update_groups();self.update_sections();self.update_demand();self.update_types();self.update_kinds()
        self.colors=dict((k,list(v)) for k,v in R.colors(self.data).items());self.paint_colors();self.busy=False
    def update_sections_filter(self):
        prev=self.get('SectionFilter').SelectedItem
        values=[x['code'] for x in sections(self.data,self.board['revitUniqueId'])] if self.board else []
        self.get('SectionFilter').ItemsSource=['Alle sektioner']+values
        self.get('SectionFilter').SelectedItem=prev if prev in values else 'Alle sektioner'
    def update_groups(self):
        rows=[]
        for g in self.data['groups']:
            if not self.board or g['boardUid']!=self.board['revitUniqueId']:continue
            selected=self.get('SectionFilter').SelectedItem
            if selected and selected!='Alle sektioner' and g.get('section','')!=selected:continue
            items=R.members(self.doc,self.board.get('panel',''),g['groupNumber'])
            kinds=set(R.group_type(self.doc,e) for e in items if R.group_type(self.doc,e))
            kind=g.get('groupType','') or (list(kinds)[0] if len(kinds)==1 else 'Blandet' if kinds else '-')
            try:
                load,maximum=CAP.group_capacity(self.doc,self.data,self.board,g,items)
            except Exception:
                load,maximum=0,None
            rows.append(Row(Code=g['groupNumber'],Section=g.get('section',''),Kind=kind,Description=g.get('description',''),Capacity='{} fixtures | {}/{}'.format(len(items),load,maximum if maximum is not None else '?'),Value=g))
        self.get('Groups').ItemsSource=rows;self.group=None
        self.get('GroupSummary').Text='{} grupper'.format(len(rows))
    def update_sections(self):
        rows=[];n=0;fixtures=0
        if self.board:
            for sec in sections(self.data,self.board['revitUniqueId']):
                groups=[g for g in self.data['groups'] if g['boardUid']==self.board['revitUniqueId'] and g.get('section','')==sec['code']]
                count=sum(len(R.members(self.doc,self.board.get('panel',''),g['groupNumber'])) for g in groups)
                n+=len(groups);fixtures+=count
                rows.append(Row(Code=sec['code'],Description=sec.get('description',''),Breaker=sec.get('breaker',''),Groups=len(groups),Fixtures=count,Active='Ja' if sec.get('active',True) else 'Nej',Value=sec))
        self.get('Sections').ItemsSource=rows
        self.get('SectionSummary').Text='I alt: {} sektioner | {} grupper | {} fixtures'.format(len(rows),n,fixtures)
        self.get('BoardSummary').Text='{} sektioner | {} grupper | {} fixtures'.format(len(rows),n,fixtures)
    def update_demand(self):
        buckets={};invalid=0
        for e in R.fixtures(self.doc):
            kind=R.group_type(self.doc,e)
            try:
                weight=CAP.fixture_weight(self.doc,e)
                maximum=CAP.config(self.data,kind)
            except Exception:
                invalid+=1;continue
            try:
                lvl=self.doc.GetElement(e.LevelId);floor=lvl.Name if lvl else '(Ingen etage)'
            except Exception:floor='(Ingen etage)'
            buckets.setdefault((floor,kind),[]).append((e,weight,maximum))
        rows=[]
        for (floor,kind),items in sorted(buckets.items()):
            total=sum(w for e,w,m in items);maximum=items[0][2]
            need=int(math.ceil(float(total)/maximum))
            used=set((R.text(e,'BK_Tavle'),R.text(e,'BK_Gruppe')) for e,w,m in items if R.text(e,'BK_Tavle') and R.text(e,'BK_Gruppe'))
            rows.append(Row(Level=floor,Kind=kind,Count='{} / {} enheder'.format(len(items),total),Maximum=maximum,Need=need,Used=len(used)))
        self.get('Demand').ItemsSource=rows
        self.get('DemandNote').Text='Behov ud fra samlet BK_GruppeBelastning. {} fixtures mangler gyldige data.'.format(invalid)
    def update_types(self):
        found={};allowed=R.group_types(self.data)
        for e in R.fixtures(self.doc):
            k=e.GetTypeId().IntegerValue
            if k not in found:found[k]=[self.doc.GetElement(e.GetTypeId()),0]
            found[k][1]+=1
        rows=[]
        for key,(typ,count) in sorted(found.items()):
            p=typ.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM);kind=R.text(typ,'BK_GruppeType')
            pm=typ.LookupParameter('BK_GruppeBelastning');maximum=pm.AsInteger() if pm else 0
            errors=[]
            if maximum<=0:errors.append('Belastning mangler')
            if not kind:errors.append('Type mangler')
            elif kind not in allowed:errors.append('Ukendt type')
            else:
                try:CAP.config(self.data,kind)
                except Exception:errors.append('Gruppemaks mangler')
            if self.get('OnlyErrors').IsChecked and not errors:continue
            rows.append(Row(Label='{} / {}'.format(typ.FamilyName,p.AsString() if p else '?'),Count=count,Kind=kind or '-',Maximum=maximum,Status=', '.join(errors) if errors else 'OK',Value=typ))
        self.get('Types').ItemsSource=rows
    def update_kinds(self):
        details=self.data.get('settings',{}).get('groupTypeDetails',{});used={};seen=set()
        for e in R.fixtures(self.doc):
            key=e.GetTypeId().IntegerValue
            if key in seen:continue
            seen.add(key);kind=R.group_type(self.doc,e);used[kind]=used.get(kind,0)+1
        self.get('Kinds').ItemsSource=[Row(Code=c,Description=details.get(c,{}).get('description',''),Active='Ja' if details.get(c,{}).get('active',True) else 'Nej',Used='{} | maks {}'.format(used.get(c,0),details.get(c,{}).get('maxPerGroup','?'))) for c in R.group_types(self.data)]
    def paint_colors(self):
        for name,key in [('ColorActive','active'),('ColorOther','other'),('ColorMissing','missing')]:
            vals=self.colors[key];self.get(name).Background=SolidColorBrush(MediaColor.FromRgb(vals[0],vals[1],vals[2]))
    def board_changed(self,sender,args):
        row=self.get('Boards').SelectedItem;self.board=row.Value if row else None
        if self.data and not self.busy:self.queue('refresh')
    def section_changed(self,sender,args):
        if self.data and not self.busy:self.queue('groups')
    def group_changed(self,sender,args):
        row=self.get('Groups').SelectedItem;self.group=row.Value if row else None
    def refresh_click(self,sender,args):self.queue('refresh')
    def close(self,sender,args):self.window.Close()
    def closed_event(self,sender,args):self.closed=True
    def queue(self,name,value=None):
        if self.busy or self.closed:return
        self.busy=True;self.action=(name,value);self.get('Status').Text='Arbejder: '+name
        outcome=self.event.Raise()
        if str(outcome) not in ('Accepted','0'):
            self.busy=False;self.action=None;self.get('Status').Text='Revit er optaget'
    def done(self,message):
        self.busy=True;self.action=None
        if not self.closed:
            try:self.refresh()
            except Exception as ex:message='Opdatering fejlede: '+str(ex)
            self.get('Status').Text=message
        self.busy=False
    def current_board(self):
        if not self.board:notify('Vælg en tavle først');return None
        return self.board['revitUniqueId']
    def selected_group(self):
        if not self.group:notify('Vælg en gruppe først');return None
        return self.group['groupId']
    def selected_section(self):
        row=self.get('Sections').SelectedItem
        if not row:notify('Vælg en sektion først');return None
        return row.Code
    def add_board(self,sender,args):self.queue('board')
    def add_group(self,sender,args):
        uid=self.current_board()
        if uid:self.queue('group_form',(uid,None))
    def edit_group(self,sender,args):
        gid=self.selected_group()
        if gid:self.queue('group_form',(self.board['revitUniqueId'],gid))
    def add_section(self,sender,args):
        uid=self.current_board()
        if uid:self.queue('section_form',(uid,None))
    def edit_section(self,sender,args):
        code=self.selected_section()
        if code:self.queue('section_form',(self.board['revitUniqueId'],code))
    def toggle_section(self,sender,args):
        code=self.selected_section()
        if code:self.queue('toggle_section',(self.board['revitUniqueId'],code))
    def open_section(self,sender,args):
        code=self.selected_section()
        if code:
            self.get('BoardTabs').SelectedIndex=0;self.get('SectionFilter').SelectedItem=code
            if not self.busy:self.queue('groups')
    def move_group(self,sender,args):
        gid=self.selected_group()
        if gid:self.queue('move_group',gid)
    def assign(self,sender,args):
        gid=self.selected_group()
        if gid:self.queue('assign',gid)
    def show_group(self,sender,args):
        gid=self.selected_group()
        if gid:self.queue('show',gid)
    def fix_type(self,sender,args):
        row=self.get('Types').SelectedItem
        if row:self.queue('fix',row.Value.Id)
    def add_kind(self,sender,args):self.queue('kind_form',None)
    def edit_kind(self,sender,args):
        row=self.get('Kinds').SelectedItem
        if row:self.queue('kind_form',row.Code)
    def toggle_kind(self,sender,args):
        row=self.get('Kinds').SelectedItem
        if row:self.queue('toggle_kind',row.Code)
    def pick_color(self,sender,args):
        key={'ColorActive':'active','ColorOther':'other','ColorMissing':'missing'}[sender.Name]
        old=self.colors[key];dlg=ColorDialog();dlg.FullOpen=True;dlg.Color=DrawingColor.FromArgb(old[0],old[1],old[2])
        if dlg.ShowDialog()==DialogResult.OK:
            c=dlg.Color;self.colors[key]=[c.R,c.G,c.B];self.paint_colors()
    def reset_colors(self,sender,args):self.colors=dict((k,list(v)) for k,v in R.DEFAULT_COLORS.items());self.paint_colors()
    def save_colors(self,sender,args):self.queue('save_colors',dict((k,list(v)) for k,v in self.colors.items()))
    def show(self):self.window.Show();return self

class Handler(IExternalEventHandler):
    def __init__(self,ui):self.ui=ui
    def GetName(self):return 'BK Tavler 04H.7'
    def Execute(self,app):
        ui=self.ui
        if ui.closed or not ui.action:return
        name,value=ui.action
        try:execute(ui,name,value);ui.done('Klar: '+name)
        except Exception as ex:ui.done('Fejl: '+str(ex));notify('Handlingen blev afbrudt: '+str(ex))

def execute(ui,name,value):
    doc,uidoc=ui.doc,ui.uidoc
    if name=='refresh':ui.refresh();return
    if name=='groups':ui.update_groups();return
    if name=='board':U.add_boards(doc,uidoc);return
    if name=='save_colors':
        R.mutate(doc,lambda d:d.setdefault('settings',{}).__setitem__('colors',value));return
    if name=='group_form':
        uid,gid=value;data=R.read(doc);board=R.board_by_uid(data,uid)
        if not board:raise ValueError('Tavlen findes ikke')
        g=R.group_by_id(data,gid) if gid else None
        if gid and not g:raise ValueError('Gruppen findes ikke')
        options=['(Ingen)']+[x['code'] for x in sections(data,uid) if x.get('active',True)]
        choices=['(Ingen)']+[x for x in R.group_types(data) if data.get('settings',{}).get('groupTypeDetails',{}).get(x,{}).get('active',True)]
        # Group type and section are both selectable: section in dropdown, type in field 4.
        old=[g['groupNumber'],g.get('description',''),g.get('section','') or '(Ingen)',g.get('groupType','') or ''] if g else ['','','(Ingen)','']
        def valid(v):
            if not v[0]:return 'Gruppenummer er obligatorisk.'
            if v[2] not in options:return 'Vælg en sektion fra listen.'
            if v[3] not in choices[1:]:return 'Gruppetype skal være en aktiv kode fra Opsætning, fx STIK.'
            if any(x['boardUid']==uid and x['groupNumber'].lower()==v[0].lower() and x['groupId']!=gid for x in data['groups']):return 'Gruppenummeret findes allerede på denne tavle.'
            return ''
        values=form(ui.window,'Rediger gruppe' if gid else 'Opret gruppe',('Gruppenummer','Beskrivelse','Sektion','Gruppetype (kode)'),old,options,valid)
        if values is None:return
        def update(d):
            if gid:
                if values[0]!=g['groupNumber'] and R.members(doc,board.get('panel',''),g['groupNumber']):raise ValueError('Gruppen har tildelinger. Omnummerering kræver særskilt migrering.')
                target=R.group_by_id(d,gid)
                if not target or target['boardUid']!=uid:raise ValueError('Gruppen er ændret')
            else:
                if any(x['boardUid']==uid and x['groupNumber'].lower()==values[0].lower() for x in d['groups']):raise ValueError('Dublet')
                target={'groupId':str(uuid.uuid4()),'boardUid':uid,'active':True,'maxCount':0};d['groups'].append(target)
            target.update({'groupNumber':values[0],'description':values[1],'section':'' if values[2]=='(Ingen)' else values[2],'groupType':values[3]})
        R.mutate(doc,update);return
    if name=='section_form':
        uid,code=value;data=R.read(doc);board=R.board_by_uid(data,uid)
        if not board:raise ValueError('Tavlen findes ikke')
        sec=next((x for x in sections(data,uid) if x['code']==code),None) if code else None
        options=['Aktiv','Inaktiv']
        old=[sec['code'],sec.get('description',''),'Aktiv' if sec.get('active',True) else 'Inaktiv',sec.get('breaker','')] if sec else ['','','Aktiv','']
        def valid(v):
            if not v[0]:return 'Sektionskode er obligatorisk.'
            if any(x['code'].lower()==v[0].lower() and x['code']!=code for x in sections(data,uid)):return 'Sektionen findes allerede på tavlen.'
            if code and v[0]!=code:return 'Sektionskoden kan ikke omdøbes i denne version, fordi grupper refererer til den.'
            return ''
        vals=form(ui.window,'Rediger sektion' if code else 'Opret sektion',('Sektionskode','Beskrivelse','Status','Sektionsbryder, fx Q2'),old,options,valid)
        if vals is None:return
        def update(d):
            records=d.setdefault('sections',[])
            target=next((x for x in records if x.get('boardUid')==uid and x.get('code')==code),None) if code else None
            if not target:
                if not code and any(x['code'].lower()==vals[0].lower() for x in sections(d,uid)):raise ValueError('Dublet')
                target={'sectionId':str(uuid.uuid4()),'boardUid':uid,'code':vals[0]};records.append(target)
            target.update({'description':vals[1],'active':vals[2]=='Aktiv','breaker':vals[3]})
        R.mutate(doc,update);return
    if name=='toggle_section':
        uid,code=value
        def update(d):
            records=d.setdefault('sections',[])
            sec=next((x for x in records if x.get('boardUid')==uid and x.get('code')==code),None)
            if not sec:
                sec={'sectionId':str(uuid.uuid4()),'boardUid':uid,'code':code,'description':'','breaker':'','active':True};records.append(sec)
            sec['active']=not sec.get('active',True)
        R.mutate(doc,update);return
    if name=='move_group':
        b,g=find_group(doc,value);options=[x['code'] for x in sections(R.read(doc),b['revitUniqueId']) if x.get('active',True)]
        if not options:notify('Opret en sektion først');return
        choice=forms.SelectFromList.show(options,title='Flyt gruppe til sektion',button_name='Flyt')
        if choice:R.mutate(doc,lambda d:R.group_by_id(d,value).__setitem__('section',choice))
        return
    if name=='kind_form':
        data=R.read(doc);code=value;info=data.get('settings',{}).get('groupTypeDetails',{}).get(code,{}) if code else {}
        old=[code or '',info.get('description',''),'Aktiv' if info.get('active',True) else 'Inaktiv',str(info.get('maxPerGroup',0))]
        def valid(v):
            if not v[0] or ',' in v[0]:return 'Ugyldig kode.'
            try:
                if int(v[3])<1:return 'Maks. gruppebelastning skal være mindst 1.'
            except Exception:return 'Indtast maksimum som heltal.'
            if code and v[0]!=code:return 'Eksisterende kode kan ikke omdøbes.'
            if not code and v[0].lower() in [x.lower() for x in R.group_types(data)]:return 'Koden findes allerede.'
            return ''
        vals=form(ui.window,'Gruppetype',('Kode','Beskrivelse','Status','Maks. gruppebelastning'),old,['Aktiv','Inaktiv'],valid)
        if vals is None:return
        def update(d):
            settings=d.setdefault('settings',{})
            if not code:
                types=list(R.group_types(d))
                if vals[0].lower() in [x.lower() for x in types]:raise ValueError('Dublet')
                types.append(vals[0]);settings['groupTypes']=types
            settings.setdefault('groupTypeDetails',{})[vals[0]]={'description':vals[1],'active':vals[2]=='Aktiv','maxPerGroup':int(vals[3])}
        R.mutate(doc,update);return
    if name=='toggle_kind':
        def update(d):
            if value not in R.group_types(d):raise ValueError('Gruppetype findes ikke')
            item=d.setdefault('settings',{}).setdefault('groupTypeDetails',{}).setdefault(value,{})
            item['active']=not item.get('active',True)
        R.mutate(doc,update);return
    if name=='fix':
        typ=doc.GetElement(value)
        if not typ:raise ValueError('Family Type findes ikke')
        kind=forms.SelectFromList.show(R.group_types(R.read(doc)),title='BK_GruppeType',button_name='Vælg')
        if not kind:return
        p=typ.LookupParameter('BK_MaksPrGruppe');q=typ.LookupParameter('BK_GruppeType')
        if not p or not q or p.IsReadOnly or q.IsReadOnly:raise ValueError('Type-parametre mangler eller er låst')
        val=forms.ask_for_string(default=str(p.AsInteger()),prompt='BK_GruppeBelastning (1 eller højere)',title='B&K Tavler')
        if val is None:return
        maximum=int(val)
        if maximum<1:raise ValueError('Belastning skal være mindst 1')
        with revit.Transaction('BK - Ret Family Type'):p.Set(maximum);q.Set(kind)
        return
    if name=='assign':
        b,g=find_group(doc,value);panel=b.get('panel','');group=g['groupNumber'];count=0
        ui.get('Status').Text='Tildeling aktiv | ESC afslutter'
        while True:
            data=R.read(doc);current=R.group_by_id(data,value);board=R.board_by_uid(data,b['revitUniqueId'])
            if not current or not board or board.get('panel')!=panel or not current.get('active',True):raise ValueError('Tavle/gruppe er ændret')
            items=R.members(doc,panel,group)
            load,maximum=CAP.group_capacity(doc,data,board,current,items)
            try:ref=uidoc.Selection.PickObject(ObjectType.Element,FixtureFilter(),'{} / {} | belastning {}/{} | ESC'.format(panel,group,load,maximum))
            except OperationCanceledException:break
            e=doc.GetElement(ref.ElementId)
            try:result=CAP.check_assignment(doc,data,board,current,e)
            except Exception as ex:
                ui.get('Status').Text='AFVIST: '+str(ex)
                notify('Tildeling afvist: '+str(ex))
                continue
            if result['already']:continue
            oldp,oldg=R.text(e,'BK_Tavle'),R.text(e,'BK_Gruppe')
            if oldp and oldg and not forms.alert('Flyt fra {} / {}?'.format(oldp,oldg),yes=True,no=True):continue
            # Recheck immediately before the transaction.
            result=CAP.check_assignment(doc,R.read(doc),board,current,e)
            with revit.Transaction('BK - Tildel gruppe'):
                e.LookupParameter('BK_Tavle').Set(panel)
                e.LookupParameter('BK_Gruppe').Set(group)
            # R3: notify the adapter immediately after successful assignment.
            try:
                import bktavler.adapter
                bktavler.adapter.mark_newly_assigned(ui, e)
            except Exception as color_error:
                ui.get('Status').Text = 'Tildelt, men farvefejl: {}'.format(color_error)
            # R4: apply active color immediately after a successful transaction.
            color_callback=getattr(ui,'_bk_mark_assigned',None)
            if color_callback is not None:
                color_callback(e)
            count+=1
            ui.get('Status').Text='Tildelt {} | belastning {}/{}'.format(count,result['load'],result['maximum'])
            ui.get('GroupSummary').Text='Aktiv {} / {}: {}/{}'.format(panel,group,result['load'],result['maximum'])
            grid=ui.get('Groups')
            for row in grid.Items:
                if getattr(row,'Value',None) and row.Value.get('groupId')==value:
                    row.Capacity='{} fixtures | {}/{}'.format(len(items)+1,result['load'],result['maximum'])
                    break
            grid.Items.Refresh();grid.UpdateLayout()
            ui.window.Dispatcher.Invoke(DispatcherPriority.Render,Action(lambda:None))
        return
    if name=='show':
        b,g=find_group(doc,value);matches=R.members(doc,b.get('panel',''),g['groupNumber'])
        from System.Collections.Generic import List
        from Autodesk.Revit.DB import ElementId
        ids=List[ElementId]()
        for e in matches:ids.Add(e.Id)
        uidoc.Selection.SetElementIds(ids)
        if ids.Count:
            try:uidoc.ShowElements(ids)
            except Exception:pass
        return

# A Python module list is NOT shared between pyRevit engines.
# WPF Application.Current.Windows is process-wide and survives new engines.
_OPEN=[]
WINDOW_TITLE='B&K Tavler | CORE DEV'
def launch(doc,uidoc):
    from System.Windows import Application, WindowState
    app=Application.Current
    if app is not None:
        for window in app.Windows:
            try:
                if window.Title.startswith(WINDOW_TITLE) and window.IsLoaded:
                    if window.WindowState == WindowState.Minimized:
                        window.WindowState = WindowState.Normal
                    window.Activate()
                    window.Focus()
                    return None  # Existing window belongs to another engine.
            except Exception:
                pass
    for ui in list(_OPEN):
        if not ui.closed:
            if ui.window.WindowState == WindowState.Minimized:
                ui.window.WindowState=WindowState.Normal
            ui.window.Activate()
            return ui
    ui=UI(doc,uidoc)
    _OPEN.append(ui)
    ui.show()
    return ui

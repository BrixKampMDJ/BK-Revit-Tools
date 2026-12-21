# -*- coding: utf-8 -*-
"""04H.7.1 DEV integration over the last approved 04H.7 live-counter module.
Keeps 04H.7 code intact; changes are isolated in this adapter.
"""
import os
import clr
for a in ('PresentationFramework','PresentationCore','WindowsBase','System.Xml','System.Windows.Forms','System.Drawing'):
    clr.AddReference(a)
from System.IO import StringReader
from System.Xml import XmlReader
from System.Windows.Markup import XamlReader
from System.Windows import MessageBox
from System.Windows.Media import SolidColorBrush, Color as WpfColor
from Autodesk.Revit.DB import OverrideGraphicSettings, Color as RevitColor, FilteredElementCollector
from Autodesk.Revit.UI.Selection import ObjectType
from Autodesk.Revit.Exceptions import OperationCanceledException
from System.Windows.Threading import DispatcherPriority
from System import Action
from pyrevit import revit, forms
import bktavler.registry as R
import bktavler.window as core
import bktavler.capacity as CAP

def notify(message):
    MessageBox.Show(str(message), 'B&K Tavler')

# Patch layout only in memory: no changes to existing 04H.7 or 04G files.
def configure_layout():
    if 'RegisterRefresh' in core.XAML:return
    x=core.XAML
    # Buttons should never stretch in DockPanel.
    # Refresh is already sized in bktavler.window XAML; do not duplicate attributes.
    # Close sizing is added only if absent.
    if 'x:Name="Close" Width=' not in x:
        x=x.replace('x:Name="Close"', 'x:Name="Close" Width="100" MaxWidth="100" HorizontalAlignment="Right"')
    x=x.replace('<DockPanel Grid.Row="2"', '<DockPanel LastChildFill="False" Grid.Row="2"')
    # Existing outer DockPanel puts the Close button on the right; no changes to its action.
    # Add JSON Register as a setup tab, preserving the existing TabControl hierarchy.
    marker='<TabItem Header="Indstillinger">'
    tab='''<TabItem Header="JSON Register"><StackPanel Margin="18"><TextBlock Text="Fælles JSON-register for den aktive Revit-model" FontWeight="Bold" FontSize="16"/><TextBlock x:Name="RegisterStatus" Margin="0,14,0,14" TextWrapping="Wrap"/><StackPanel Orientation="Horizontal"><Button x:Name="RegisterRefresh" Content="Kontrollér register" Width="160" Padding="12,7" Margin="0,0,10,0"/><Button x:Name="RegisterSetup" Content="Åbn JSON Register" Width="160" Padding="12,7"/></StackPanel><TextBlock Text="Oprettelse og ændring af modeltilknytning håndteres fortsat af det eksisterende JSON Register-værktøj. Projektets JSON-data ændres ikke ved statuskontrol." Margin="0,18,0,0" TextWrapping="Wrap"/></StackPanel></TabItem>'''
    if marker not in x:
        raise ValueError('Indstillinger tab not found in existing 04H.7 XAML')
    x=x.replace(marker,tab+marker,1)
    # Validate modified WPF XML before the first window is created.
    reader=XmlReader.Create(StringReader(x))
    try:
        XamlReader.Load(reader)
    finally:
        reader.Close()
    core.XAML=x
    # The original WPF form uses Field4 as free text. Replace only the group
    # form with a second ComboBox, leaving section and other forms unchanged.

_original_form=core.form
_original_execute=core.execute
_original_launch=core.launch

def group_form(owner,title,labels,values,sections,validate):
    # Reuse existing form and replace the final text field with a ComboBox.
    x=core.FORM
    old='<TextBox Grid.Row="4" x:Name="Field4"'
    # Existing form Field4 is inside a StackPanel; replace by exact tag pattern.
    import re
    x2,count=re.subn(r'<TextBox\s+x:Name="Field4"[^>]*/>', '<ComboBox x:Name="Field4" Margin="0,4,0,10"/>',x,count=1)
    if count!=1:
        # Older layout uses Grid.Row=4 or a different attribute order.
        x2,count=re.subn(r'<TextBox\s+Grid.Row="[0-9]+"\s+x:Name="Field4"[^>]*/>', '<ComboBox x:Name="Field4" Margin="0,4,0,10"/>',x,count=1)
    if count!=1:
        raise ValueError('Cannot locate group type field in WPF form')
    reader=XmlReader.Create(StringReader(x2))
    try:win=XamlReader.Load(reader)
    finally:reader.Close()
    win.Owner=owner;win.Title=title
    get=win.FindName
    get('Heading').Text=title
    for i,n in enumerate(('Label1','Label2','Label3','Label4')):get(n).Text=labels[i]
    get('Field1').Text=values[0];get('Field2').Text=values[1]
    get('Choice3').ItemsSource=list(sections)
    if values[2] in sections:get('Choice3').SelectedItem=values[2]
    elif sections:get('Choice3').SelectedIndex=0
    data=R.read(revit.doc)
    details=data.get('settings',{}).get('groupTypeDetails',{})
    active=[c for c in R.group_types(data) if details.get(c,{}).get('active',True)]
    if values[3] and values[3] not in active:active.append(values[3]) # preserve legacy selection
    get('Field4').ItemsSource=active
    if values[3] in active:get('Field4').SelectedItem=values[3]
    elif active:get('Field4').SelectedIndex=0
    result=[None]
    def save(sender,args):
        vals=[get('Field1').Text.strip(),get('Field2').Text.strip(),str(get('Choice3').SelectedItem or ''),str(get('Field4').SelectedItem or '')]
        err=validate(vals)
        if err:get('Error').Text=err;return
        result[0]=vals;win.DialogResult=True
    def cancel(sender,args):win.DialogResult=False
    get('Save').Click+=save;get('Cancel').Click+=cancel
    win.ShowDialog()
    return result[0]

def form(owner,title,labels,values,choices,validate):
    if title in ('Opret gruppe','Rediger gruppe'):
        return group_form(owner,title,labels,values,choices,validate)
    return _original_form(owner,title,labels,values,choices,validate)

def set_status(ui):
    try:
        data=R.read(ui.doc)
        path=R.path(ui.doc)
        ui.get('RegisterStatus').Text='Sag: {}\nJSON: {}\nTavler: {} | Grupper: {}\nStatus: Tilsluttet'.format(R.number(ui.doc),path,len(data['boards']),len(data['groups']))
    except Exception as ex:
        ui.get('RegisterStatus').Text='Register kan ikke læses: '+str(ex)

def install_json_ui(ui):
    button=ui.get('RegisterRefresh')
    if button is None:raise ValueError('JSON Register button not found')
    def refresh(sender,args):ui.queue('register_status')
    button.Click+=refresh
    setup=ui.get('RegisterSetup')
    if setup is None:raise ValueError('JSON Register setup button not found')
    def open_setup(sender,args):ui.queue('register_setup')
    setup.Click+=open_setup
    # The read-only status is requested on demand, after the window is ready.

def mark_newly_assigned(ui, element):
    """Apply temporary color and remember the element's original overrides."""
    state=getattr(ui,'_bk_r4_color_state',None)
    if state is None:return
    view,originals,rgb=state
    eid=element.Id
    key=eid.IntegerValue
    if key not in originals:
        originals[key]=(eid,OverrideGraphicSettings(view.GetElementOverrides(eid)))
    color=RevitColor(int(rgb[0]),int(rgb[1]),int(rgb[2]))
    settings=OverrideGraphicSettings(view.GetElementOverrides(eid))
    settings.SetProjectionLineColor(color)
    settings.SetCutLineColor(color)
    with revit.Transaction('BK - Aktiv gruppefarve'):
        view.SetElementOverrides(eid,settings)
    ui.uidoc.RefreshActiveView()

def assignment_with_colors(ui,gid):
    """Preserve 04H.7 live-counter behavior; temporary Revit view overrides.
    Changes are restored even if selection is cancelled or raises an exception.
    """
    doc=ui.doc;uidoc=ui.uidoc
    b,g=core.find_group(doc,gid)
    panel=b.get('panel','');group=g['groupNumber']
    view=doc.ActiveView
    original={}
    colors=R.colors(R.read(doc))
    def mark(e,key):
        eid=e.Id;ident=eid.IntegerValue
        if ident not in original:original[ident]=(eid,OverrideGraphicSettings(view.GetElementOverrides(eid)))
        settings=OverrideGraphicSettings(original[ident][1])
        rgb=colors[key]
        color=RevitColor(int(rgb[0]),int(rgb[1]),int(rgb[2]))
        settings.SetProjectionLineColor(color)
        settings.SetCutLineColor(color)
        view.SetElementOverrides(eid,settings)
    try:
        visible=set(e.Id.IntegerValue for e in FilteredElementCollector(doc,view.Id).WhereElementIsNotElementType().ToElements())
        fixtures=[e for e in R.fixtures(doc) if e.Id.IntegerValue in visible]
        if len(fixtures)>800:
            fixtures=[e for e in fixtures if R.text(e,'BK_Tavle')==panel and R.text(e,'BK_Gruppe')==group]
        with revit.Transaction('BK - Temporary assignment colors'):
            for e in fixtures:
                p=R.text(e,'BK_Tavle');q=R.text(e,'BK_Gruppe')
                mark(e,'active' if (p,q)==(panel,group) else 'other' if p and q else 'missing')
        uidoc.RefreshActiveView()
        ui._bk_r3_colors=(view, original, colors['active'])
        ui._bk_mark_assigned=lambda element: mark_newly_assigned(ui,element)
        ui._bk_r4_color_state=(view,original,colors['active'])
        # Delegate to the already accepted live-counter assignment engine.
        # The original function reads JSON, validates capacity and updates WPF.
        _original_execute(ui,'assign',gid)
    finally:
        # Clear both temporary state references before restoring the view.
        ui._bk_r3_colors=None
        ui._bk_r4_color_state=None
        ui._bk_mark_assigned=None
        if original:
            try:
                with revit.Transaction('BK - Restore original graphics'):
                    for eid,settings in original.values():
                        if doc.GetElement(eid):
                            view.SetElementOverrides(eid,settings)
                uidoc.RefreshActiveView()
            except Exception as ex:
                notify('ADVARSEL: Tegningsgrafik kunne ikke genskabes: '+str(ex))

def execute(ui,name,value):
    if name=='register_status':set_status(ui);return
    if name=='register_setup':
        notify('JSON Register-opsætning udføres fortsat i den gamle DEV-fane.');return
        root=os.path.dirname(os.path.dirname(__file__))
        script=os.path.join(root,'lib','bk_json_register_setup.py')
        if not os.path.isfile(script):script=os.path.join(root,'B&K DEV.tab','Tavler.panel','JSON Register.pushbutton','script.py')
        if not os.path.isfile(script):raise ValueError('Eksisterende JSON Register-script findes ikke: '+script)
        execfile(script,{'__name__':'__main__','__file__':script})
        set_status(ui)
        return
    if name=='save_colors':
        safe={}
        for key,rgb in value.items():
            nums=[int(n) for n in rgb]
            if len(nums)!=3 or any(n<0 or n>255 for n in nums):raise ValueError('Ugyldig RGB')
            safe[key]=nums
        return _original_execute(ui,name,safe)
    if name=='assign':return assignment_with_colors(ui,value)
    return _original_execute(ui,name,value)

def launch(doc,uidoc):
    configure_layout()
    core.form=form
    if core.execute is not execute:core.execute=execute
    ui=_original_launch(doc,uidoc)
    if ui is None:
        return None
    if not getattr(ui,'_bk_json_bound',False):
        install_json_ui(ui)
        ui._bk_json_bound=True
    return ui

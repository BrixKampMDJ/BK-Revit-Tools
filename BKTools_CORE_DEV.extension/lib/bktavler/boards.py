# -*- coding: utf-8 -*-
"""BK-REVIT-04H.9 R2: safe board rename migration (DEV).
Reconciles Type Comments, JSON board labels and instance BK_Tavle.
"""
import os, shutil, datetime, traceback
from pyrevit import revit, forms
from Autodesk.Revit.DB import BuiltInParameter
import bktavler.registry as R
import bktavler.classification as H9


def board_label(doc, element):
    typ=doc.GetElement(element.GetTypeId())
    if typ is None:raise ValueError('Tavletype findes ikke')
    p=typ.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_COMMENTS)
    if p is None:p=typ.LookupParameter('Type Comments')
    return (p.AsString() or '').strip() if p else ''


def plan(doc):
    data=R.read(doc)
    boards=data.get('boards',[])
    changes=[];missing=[]
    for board in boards:
        uid=board.get('revitUniqueId')
        try:
            e=doc.GetElement(str(uid)) if uid else None
        except Exception:
            e=None
        if e is None:missing.append(uid or '?');continue
        new=board_label(doc,e);old=(board.get('panel') or '').strip()
        if not new:missing.append(uid+' (tom Type Comments)');continue
        if old!=new:changes.append((uid,old,new))
    if not changes:return [],[],missing
    # Prevent ambiguous names including swaps: this migration does not support swaps.
    oldnames=[(x.get('panel') or '').strip().lower() for x in boards if x.get('panel')]
    if len(oldnames)!=len(set(oldnames)):raise ValueError('Eksisterende JSON har dublerede tavlenavne')
    targets=[x[2].lower() for x in changes]
    if len(targets)!=len(set(targets)):raise ValueError('Flere tavler har samme nye Type Comments')
    for uid,old,new in changes:
        if new.lower() in oldnames and new.lower()!=old.lower():
            raise ValueError('Ny betegnelse {} er allerede i brug; navnebytte kræver særskilt migration'.format(new))
    if any(not old for uid,old,new in changes):raise ValueError('Tavle mangler gammelt navn i JSON')
    oldmap=dict((old, (uid,new)) for uid,old,new in changes)
    fixtures=[]
    for e in R.fixtures(doc):
        old=R.text(e,'BK_Tavle')
        if old in oldmap:
            p=e.LookupParameter('BK_Tavle')
            if p is None or p.IsReadOnly:raise ValueError('BK_Tavle mangler eller er låst på element {}'.format(e.Id))
            fixtures.append((e,p,old,oldmap[old][1]))
    return changes,fixtures,missing


def reconcile(doc):
    changes,fixtures,missing=plan(doc)
    if not changes:return 'Ingen navneændringer fundet. Manglende tavler: {}'.format(len(missing))
    summary='\n'.join('{} → {}'.format(old,new) for uid,old,new in changes)
    text=('Synkroniser tavlenavne fra Revit Type Comments?\n\n{}\n\n'
          '{} fixtures får opdateret BK_Tavle. Grupper og sektioner beholder deres tavle-UniqueId.\n'
          '{} tavler kunne ikke kontrolleres.\n\nFortsæt?').format(summary,len(fixtures),len(missing))
    if not forms.alert(text,yes=True,no=True,title='B&K Tavler - Opdater'):
        return 'Annulleret'
    path=R.path(doc)
    if not path or not os.path.isfile(path):raise ValueError('JSON-filen findes ikke: {}'.format(path))
    backup=path+'.before-board-rename-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.bak'
    shutil.copy2(path,backup)
    # Revit changes first; if JSON write fails, Revit transaction is rolled back.
    # JSON backup is retained for manual recovery from unexpected interruption.
    from Autodesk.Revit.DB import Transaction
    tx=Transaction(doc,'BK - Synkroniser tavlebetegnelser')
    tx.Start()
    json_changed=False
    committed=False
    try:
        for e,p,old,new in fixtures:
            p.Set(new)
        def change(data):
            for uid,old,new in changes:
                b=R.board_by_uid(data,uid)
                if b is None or (b.get('panel') or '').strip()!=old:
                    raise ValueError('JSON ændret under synkronisering')
                b['panel']=new
        R.mutate(doc,change)
        json_changed=True
        tx.Commit()
        committed=True
    except Exception:
        try:
            if not committed:tx.RollBack()
        except Exception:pass
        if json_changed and not committed:
            shutil.copy2(backup,path)
        raise
    return '{} tavler og {} fixtures synkroniseret. Backup: {}'.format(len(changes),len(fixtures),backup)

# Do not replace the core event handler globally: the adapter/04H9 launcher
# installs its own handler. Wrap the final handler after launching.
_INSTALLED=False
_ORIGINAL=None

def launch(doc,uidoc):
    global _INSTALLED,_ORIGINAL
    ui=H9.launch(doc,uidoc)
    import bktavler.window as core
    if not _INSTALLED:
        original=core.execute
        def dispatch(surface,name,value):
            if name=='board_rename_r3':
                try:
                    result=reconcile(surface.doc)
                    surface.refresh()
                    surface.get('Status').Text=result
                except Exception:
                    details=traceback.format_exc()
                    surface.get('Status').Text='Synkronisering fejlede - se fejlbesked'
                    forms.alert(details,title='B&K Tavler - R3 fejlrapport')
                return
            return original(surface,name,value)
        core.execute=dispatch
        _ORIGINAL=original
        _INSTALLED=True
    # Refresh is registered at UI creation. Replace event callback on the
    # actual button instance; remove previous handler if present.
    if ui is not None and not getattr(ui,'_bk_rename_r3_bound',False):
        button=ui.get('Refresh')
        if button is None:raise ValueError('Opdater-knappen findes ikke i WPF')
        button.Click-=ui.refresh_click
        def click(sender,args):ui.queue('board_rename_r3')
        button.Click+=click
        ui._bk_rename_r3_bound=True
        ui._bk_rename_r3_click=click
    return ui

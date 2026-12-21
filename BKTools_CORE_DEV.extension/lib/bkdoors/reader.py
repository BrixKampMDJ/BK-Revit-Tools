# -*- coding: utf-8 -*-
import os,json,csv,traceback
from pyrevit import revit,forms
import bk_compat.bk_admin01 as A
import bkdoors.door_registry as D
import bk_r1_wpf as W
import bkdoors.export as X
import bkdoors.access as Access
import bkdoors.proxy as Proxy
import bk_compat.bk_r4_setup as Setup
import bk_compat.bk_r5_family as Family
import bk_compat.bk_r6_update as Update
import bkdoors.history as History
import bkdoors.geometry as Geometry
import bkdoors.deliveries as Deliveries
import bkdoors.ui as P2W
import bk_compat.bk_r8_sync as Sync

def admin():
    import bk_compat.bk_admin_r7
    bk_admin_r7.run()

def doors():
    folder=forms.pick_folder(title='Vælg projektmappe til BK_Døre.json')
    if not folder:return
    path=os.path.join(folder,'BK_Døre.json')
    data=D.registry(path)
    while True:
        choice=forms.CommandSwitchWindow.show(['Scan arkitektlinks','Vis dørregister','Samlet P2-arbejdsflade','Redigér dørdata og typer','Eksportér Excel til ARK','Registrér afsendt leverance','Synkronisér proxyværdier','Opret komplet BK_DørProxy.rfa','Opdatér eksisterende BK_DørProxy','Opsæt proxy-parametre','Indlæs proxy-family','Indsæt dørproxy','Kontrollér dørproxyer','Afslut'],message='B&K Døre R1')
        if not choice or choice=='Afslut':return
        if choice=='Scan arkitektlinks':
            events=History.reconcile(data,D.scan(revit.doc));D.save(path,data);forms.alert('{} ARK-hændelser registreret'.format(len(events)))
        elif choice=='Vis dørregister':
            rows=[]
            for key,item in sorted(data['doors'].items()):
                a=item.get('architect',{})
                rows.append({'Dørnummer':a.get('doorNumber',''),'Link-ID':a.get('linkId',''),'Dør-UniqueId':a.get('doorId',''),'B&K-type':item.get('bkType',''),'Status':item.get('status',''),'ING ændret':item.get('lastING',''),'ARK opdaget':item.get('lastARK','')})
            W.show('B&K Døre | Linked døre',rows)
        elif choice=='Opret komplet BK_DørProxy.rfa':
            template=forms.pick_file(file_ext='rft',title='Vælg Generic Model.rft')
            if not template:continue
            standard=forms.pick_file(file_ext='txt',title='Vælg B&K standard Shared Parameters')
            if not standard:continue
            project=forms.pick_file(file_ext='txt',title='Vælg projekt Shared Parameters (valgfri)')
            optional=forms.ask_for_string(default='',prompt='Ekstra tekniske Shared Parameter-navne, adskilt med komma (valgfrit)')
            if optional is None:continue
            names=[x.strip() for x in optional.split(',') if x.strip()]
            output=os.path.join(folder,'BK_DørProxy.rfa')
            added=Family.create(revit.doc,template,output,standard,project,names)
            forms.alert('Family oprettet med {} Shared Instance Parameters: {}'.format(len(added),output))
        elif choice=='Opdatér eksisterende BK_DørProxy':
            standard=forms.pick_file(file_ext='txt',title='B&K standard Shared Parameters')
            if not standard:continue
            project=forms.pick_file(file_ext='txt',title='Projekt Shared Parameters (valgfri)')
            raw=forms.ask_for_string(default='',prompt='Yderligere Shared Parameter-navne (komma-separeret)')
            if raw is None:continue
            extras=[n.strip() for n in raw.split(',') if n.strip()]
            if not forms.alert('Opdatér indlæst BK_DørProxy med manglende Shared Parameters? Tag modelbackup først.',yes=True,no=True):continue
            count=Update.update(revit.doc,standard,project,extras)
            forms.alert('{} Shared Parameters tilføjet. Eksisterende parametre og værdier er ikke tilsigtet overskrevet.'.format(count))
        elif choice=='Opsæt proxy-parametre':
            standard=forms.pick_file(file_ext='txt',title='Vælg B&K standard Shared Parameters')
            if standard:
                project=forms.pick_file(file_ext='txt',title='Vælg projekt Shared Parameters (valgfri)')
                count=Setup.setup(revit.doc,standard,project)
                forms.alert('{} nye projektbindinger. Eksisterende GUIDs er kontrolleret.'.format(count))
        elif choice=='Indlæs proxy-family':
            family=forms.pick_file(file_ext='rfa',title='Vælg BK_DørProxy.rfa')
            if family:
                from Autodesk.Revit.DB import Transaction
                tx=Transaction(revit.doc,'B&K - Indlæs dørproxy');tx.Start()
                try:
                    loaded=revit.doc.LoadFamily(family)
                    tx.Commit()
                    forms.alert('Family indlæst: '+loaded.Name)
                except:
                    tx.RollBack();raise
        elif choice=='Samlet P2-arbejdsflade':
            checks=[]
            for key,record in sorted(data['doors'].items()):
                try:status=Geometry.audit(revit.doc,key,record)
                except Exception as ex:status='FEJL: '+str(ex)
                checks.append({'Dør':record.get('architect',{}).get('doorNumber',''),'Status':status,'Proxy':record.get('proxyUid','')})
            P2W.show(data,checks,lambda:D.save(path,data))
        elif choice=='Registrér afsendt leverance':
            file=os.path.join(folder,'BK_Dørændringer_ARK.xlsx')
            recipient=forms.ask_for_string(prompt='Modtager af den faktisk afsendte leverance')
            if not recipient:continue
            reference=forms.ask_for_string(prompt='Afsendelsesreference, fx maildato og emne')
            if not reference:continue
            if not forms.alert('Bekræft at Excel-filen faktisk er sendt. Dette fastlåser sammenligningsbaseline.',yes=True,no=True):continue
            event=Deliveries.register(data,file,recipient,reference)
            D.save(path,data)
            forms.alert('Leverance registreret med SHA256: '+event['sha256'])
        elif choice=='Synkronisér proxyværdier':
            if not forms.alert('Synkronisér JSON til Revit proxyparametre? Kun efter modelbackup.',yes=True,no=True):continue
            n,issues=Sync.sync(revit.doc,data)
            forms.alert('{} værdier synkroniseret. {} konflikter.\n{}'.format(n,len(issues),'\n'.join(issues[:20])))
        elif choice=='Indsæt dørproxy':
            options=['{} | {}'.format(v.get('architect',{}).get('doorNumber',''),k) for k,v in data['doors'].items()]
            selected=forms.SelectFromList.show(options,title='Vælg dør til proxy')
            if selected:
                key=selected.split(' | ',1)[1]
                uid=Proxy.place(revit.doc,key,data['doors'][key]);D.save(path,data)
                forms.alert('Proxy oprettet: '+uid)
        elif choice=='Kontrollér dørproxyer':
            rows=[]
            for key,record in sorted(data['doors'].items()):
                try:status=Proxy.validate(revit.doc,key,record)
                except Exception as ex:status='FEJL: '+str(ex)
                rows.append({'Dør':record.get('architect',{}).get('doorNumber',''),'Kontrol':status,'Proxy':record.get('proxyUid','')})
            W.show('Dørproxy | Identitet og position',rows)
        elif choice=='Eksportér Excel til ARK':
            file=os.path.join(folder,'BK_Dørændringer_ARK.xlsx')
            n=X.export(data,file);forms.alert('Excel oprettet med {} ændrede felter: {}'.format(n,file))
        else:
            D.run()

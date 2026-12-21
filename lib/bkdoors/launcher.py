# -*- coding: utf-8 -*-
import os
from pyrevit import revit, forms
import bkdoors.door_registry as D
import bkdoors.geometry as Geometry
import bkdoors.ui as P2W

def launch():
    folder=forms.pick_folder(title='Vælg projektmappe til BK_Døre.json')
    if not folder:return
    path=os.path.join(folder,'BK_Døre.json')
    data=D.registry(path)
    checks=[]
    for key,record in sorted(data.get('doors',{}).items()):
        try:status=Geometry.audit(revit.doc,key,record)
        except Exception as ex:status='FEJL: '+str(ex)
        checks.append({'Dør':record.get('architect',{}).get('doorNumber',''),'Status':status,'Proxy':record.get('proxyUid','')})
    P2W.show(data,checks,lambda:D.save(path,data))

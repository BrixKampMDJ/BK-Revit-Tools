# -*- coding: utf-8 -*-
"""Local allowlist guard; file-system ACLs must enforce actual admin security."""
import os,json

def check(config):
    if not os.path.isfile(config):raise ValueError('Administratorliste mangler: '+config)
    with open(config,'r') as f:data=json.load(f)
    identity=(os.environ.get('USERDOMAIN','')+'\\'+os.environ.get('USERNAME','')).lower()
    if identity not in [str(x).lower() for x in data.get('admins',[])]:
        raise ValueError('Administratoradgang afvist: '+identity)
    return identity

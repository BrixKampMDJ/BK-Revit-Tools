# -*- coding: utf-8 -*-
"""Read-only comparison of current Tavler source against migration baseline."""
import os,hashlib
NAMES=['bk_04h7.py','bk_04h71.py','bk_04h9.py','bk_board_refresh.py','bk_group_capacity.py','bk_registry.py','bk_analysis.py','bk_ui.py']
def run():
    root=r'C:\BK-RevitTools\BKTools_DEV.extension\lib'
    lines=[]
    for name in NAMES:
        path=os.path.join(root,name)
        if not os.path.isfile(path):lines.append('MISSING: '+name);continue
        with open(path,'rb') as f:raw=f.read()
        lines.append('{} | {} bytes | SHA256 {}'.format(name,len(raw),hashlib.sha256(raw).hexdigest()))
    return '\n'.join(lines)

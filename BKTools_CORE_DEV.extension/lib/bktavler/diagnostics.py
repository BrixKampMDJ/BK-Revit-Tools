# -*- coding: utf-8 -*-
"""Read-only validation of module structure, no model mutations."""
def check():
    from bktavler import window,adapter,classification,boards,registry,capacity
    checks=[('WPF launch',callable(getattr(window,'launch',None))),('Group adapter',callable(getattr(adapter,'launch',None))),('Classification',callable(getattr(classification,'audit',None))),('Board sync',callable(getattr(boards,'reconcile',None)))]
    return '\n'.join(('OK' if value else 'FAIL')+' | '+name for name,value in checks)

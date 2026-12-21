# -*- coding: utf-8 -*-
from pyrevit import forms
try:
    from bktavler.diagnostics import check
    forms.alert(check(),title='CORE-01 F | Tavler diagnose')
except Exception as ex:
    forms.alert(str(ex),title='CORE-01 F fejl')

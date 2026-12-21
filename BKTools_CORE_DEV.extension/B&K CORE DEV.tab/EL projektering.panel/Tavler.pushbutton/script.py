# -*- coding: utf-8 -*-
from pyrevit import forms
try:
    from bktavler.entry import launch
    launch()
except Exception as ex:
    forms.alert(str(ex),title='B&K CORE DEV | Tavler')

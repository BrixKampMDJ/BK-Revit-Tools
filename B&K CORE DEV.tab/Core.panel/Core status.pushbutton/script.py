# -*- coding: utf-8 -*-
from pyrevit import forms
try:
    import bkcore.ui
    bkcore.ui.launch()
except Exception as ex:
    forms.alert(str(ex),title='B&K CORE DEV')

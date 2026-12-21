# -*- coding: utf-8 -*-
from pyrevit import forms
import bktavler.precheck
forms.alert(bktavler.precheck.run(),title='B&K Tavler | CORE-01 D',warn_icon=False)

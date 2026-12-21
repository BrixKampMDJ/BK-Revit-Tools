# -*- coding: utf-8 -*-
"""Owner-only admin entrypoint, guarded by file system write permissions."""
from pyrevit import forms
import bk_compat.bk_admin_r7

def run():
    forms.alert('B&K Parameter Administration: Standardfilen ændres kun, hvis din Windows-konto har skriverettigheder. Tag backup før ændringer.')
    bk_admin_r7.run()

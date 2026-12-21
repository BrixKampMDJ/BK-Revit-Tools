from pyrevit import forms
try:
    from bkadmin.entry import owner
    owner()
except Exception as ex:
    import traceback
    forms.alert(traceback.format_exc(),title='CORE DEV | Parameter Administration')

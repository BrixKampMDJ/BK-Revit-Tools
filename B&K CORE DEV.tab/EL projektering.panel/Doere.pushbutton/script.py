from pyrevit import forms
try:
    from bkdoors.entry import launch
    launch()
except Exception as ex:
    import traceback
    forms.alert(traceback.format_exc(),title='CORE DEV | Doere')

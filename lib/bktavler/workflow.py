# -*- coding: utf-8 -*-
"""Single public entry point. Internal adapters retained for behavior parity."""
def launch(doc,uidoc):
    from bktavler import boards
    return boards.launch(doc,uidoc)

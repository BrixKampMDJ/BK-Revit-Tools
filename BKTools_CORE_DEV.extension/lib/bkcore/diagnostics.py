# -*- coding: utf-8 -*-
import sys

def conflicting_legacy_modules():
    return sorted(name for name in sys.modules if name.startswith(('bk_04h','bk_board_refresh','bk_pds','bk_registry','bk_door07')))

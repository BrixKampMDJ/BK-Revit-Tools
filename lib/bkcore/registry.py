# -*- coding: utf-8 -*-
"""Read-only foundation; no shared project files changed in CORE-01 C."""
import json

def read(path):
    with open(path,'r') as stream:return json.load(stream)

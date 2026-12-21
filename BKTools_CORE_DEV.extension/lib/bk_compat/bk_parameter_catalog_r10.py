# -*- coding: utf-8 -*-
"""R12.5: An empty but readable project shared parameter file is valid."""
import os

def read_txt(path):
    if not path:
        return {}
    if not os.path.isfile(path):
        raise ValueError('Shared Parameter-fil findes ikke: ' + path)
    from pyrevit import revit
    app = revit.doc.Application
    previous = app.SharedParametersFilename
    try:
        app.SharedParametersFilename = path
        source = app.OpenSharedParameterFile()
        if source is None:
            raise ValueError('Revit kan ikke laese Shared Parameter-filen: ' + path)
        result = {}
        for group in source.Groups:
            for definition in group.Definitions:
                name = definition.Name
                guid = str(definition.GUID)
                if name in result and result[name]['guid'].lower() != guid.lower():
                    raise ValueError('Dubletnavn med forskellig GUID: ' + name)
                result[name] = {'name': name, 'guid': guid,
                                'dataType': str(definition.GetDataType()),
                                'group': group.Name}
        return result
    finally:
        app.SharedParametersFilename = previous

def catalog(standard, project):
    a = read_txt(standard)
    b = read_txt(project) if project else {}
    for name in set(a) & set(b):
        if a[name]['guid'].lower() != b[name]['guid'].lower():
            raise ValueError('GUID-konflikt mellem standard og projekt: ' + name)
    result = {}
    for name, item in b.items():
        result[name] = dict(item, source='Projekt')
    for name, item in a.items():
        result[name] = dict(item, source='B&K')
    return result

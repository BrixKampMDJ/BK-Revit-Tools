# -*- coding: utf-8 -*-
"""Office Open XML workbook generated with stdlib only (IronPython compatible)."""
import os,zipfile,copy,datetime
from xml.sax.saxutils import escape

def cell(value):
    return '<c t="inlineStr"><is><t>'+escape(str(value) if value is not None else '')+'</t></is></c>'
def sheet(rows):
    lines=[]
    for i,row in enumerate(rows):lines.append('<row r="{}">{}</row>'.format(i+1,''.join(cell(x) for x in row)))
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{}</sheetData></worksheet>'.format(''.join(lines))
def export(data,path):
    base=data.get('lastSentSnapshot',{})
    changes=[['Dørreference','Dørnummer','Parameter','Sidst afsendt','Aktuel værdi']]
    current=[['Dørreference','Dørnummer','Parameter','Aktuel værdi']]
    for key,door in sorted(data.get('doors',{}).items()):
        number=door.get('architect',{}).get('doorNumber','')
        fields=door.get('technical',{})
        for name,value in sorted(fields.items()):
            current.append([key,number,name,value])
            old=base.get(key,{}).get(name)
            if old!=value:changes.append([key,number,name,old,value])
    info=[['B&K Dørleverance','Udkast, ikke registreret som afsendt'],['Genereret',datetime.datetime.now().isoformat()],['Ændringer',len(changes)-1]]
    ns='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    types='http://schemas.openxmlformats.org/package/2006/content-types'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0"?><Types xmlns="'+types+'"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+''.join('<Override PartName="/xl/worksheets/sheet{}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'.format(i) for i in range(1,4))+'</Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="'+ns+'/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="'+ns+'"><sheets>'+''.join('<sheet name="{}" sheetId="{}" r:id="rId{}"/>'.format(n,i,i) for i,n in enumerate(['Ændringer','Aktuelle dørdata','Leverance'],1))+'</sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join('<Relationship Id="rId{}" Type="{}/worksheet" Target="worksheets/sheet{}.xml"/>'.format(i,ns,i) for i in range(1,4))+'</Relationships>')
        for i,rows in enumerate([changes,current,info],1):z.writestr('xl/worksheets/sheet{}.xml'.format(i),sheet(rows))
    return len(changes)-1

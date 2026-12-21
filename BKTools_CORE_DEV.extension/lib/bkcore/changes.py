# -*- coding: utf-8 -*-
def diff(old,new):
    old=old or {};new=new or {}
    return [{'field':k,'before':old.get(k),'after':new.get(k)} for k in sorted(set(old)|set(new)) if old.get(k)!=new.get(k)]

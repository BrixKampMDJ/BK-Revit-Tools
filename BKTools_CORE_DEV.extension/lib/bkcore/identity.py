# -*- coding: utf-8 -*-
import uuid

def new_id(prefix):
    if not prefix or not prefix.replace('_','').isalnum():raise ValueError('Invalid prefix')
    return '{}-{}'.format(prefix,uuid.uuid4().hex.upper())

def linked_key(link_uid,element_uid):
    if not link_uid or not element_uid:raise ValueError('Missing identity')
    return '{}|{}'.format(link_uid,element_uid)

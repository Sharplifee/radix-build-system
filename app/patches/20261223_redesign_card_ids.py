#!/usr/bin/env python3
"""Redesigns: the Activ Auto card has a shorter id than its record in the builder. Dec 23 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
if 'function rdLid(' not in h:
    assert h.count("'roster_'+r.id")==3
    h=h.replace("'roster_'+r.id","rdLid(r)"); assert h.count('function rdLive(r){')==1
    h=h.replace('function rdLive(r){',"function rdLid(r){return 'roster_'+(r.id==='activ'?'activauto':r.id)}\nfunction rdLive(r){")
open(sys.argv[2] if len(sys.argv)>2 else sys.argv[1],'w',encoding='utf-8').write(h)

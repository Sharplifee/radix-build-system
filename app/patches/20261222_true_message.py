#!/usr/bin/env python3
"""Radix page: the message sent with a site says what is true for that business. No website of their own means it was built, not
"rebuilt", and the sentence about what stood out comes from the reader's brief when there is one. Dec 22 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxtrue*/' not in h
def rep(a,b):
    global h
    assert h.count(a)==1,(h.count(a),a[:80]); h=h.replace(a,b)
rep("function rkMsg(l){","/*rxtrue*/function rxHad(l){return ['ok','starter','found'].includes(l.sk)}\nfunction rxNote(id){const j=RXU.builds[id];return j&&j.note?' '+j.note:''}\nfunction rkMsg(l){")
rep("and ${l.name} stood out as one of the good ones. Your website wasn't showing that, so our studio rebuilt it from the ground up. Here it is,","and ${l.name} stood out as one of the good ones.${rxNote(l.id)} ${rxHad(l)?\"Your website wasn't showing that, so our studio rebuilt it from the ground up.\":l.sk==='dead'||l.sk==='down'?\"Your website isn't working right now, so our studio built you a new one from the ground up.\":\"We couldn't find a website that shows that, so our studio built one from the ground up.\"} Here it is,")
rep("I rebuilt the website for ${esc(l.name)}. It's finished","I ${rxHad(l)?'rebuilt the':'built a'} website for ${esc(l.name)}.${esc(rxNote(id))} It's finished")
rep("I rebuilt the website for ${l.name} and it's finished.","I ${rxHad(l)?'rebuilt the':'built a'} website for ${l.name} and it's finished.")
open(sys.argv[2],'w',encoding='utf-8').write(h);print('messages say what is true')

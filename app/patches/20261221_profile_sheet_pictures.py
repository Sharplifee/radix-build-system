#!/usr/bin/env python3
"""Radix page: the profile that slides up now loads the pictures of their current site and both new versions
as soon as it opens (they only loaded after a full screen redraw before). Dec 21 2026."""
import sys
h=open(sys.argv[1],encoding='utf-8').read()
assert '/*rxsheet*/' in h,'profile sheet patch missing'
assert '/*rxsheetpics*/' not in h,'already patched'
JS=r'''/*rxsheetpics*/
{const _o=sheetOpen;sheetOpen=function(id){_o(id);try{rxMedia()}catch(_){}}}
{const _f=sheetRefresh;sheetRefresh=function(){_f();try{if(ui.sheet)rxMedia()}catch(_){}}}
'''
i=h.rfind('</script>');h=h[:i]+JS+h[i:]
open(sys.argv[2],'w',encoding='utf-8').write(h);print('profile pictures load on open')

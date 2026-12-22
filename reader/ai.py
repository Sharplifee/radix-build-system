"""The reader asks its questions through the shared Rolodex (rolodex/ai.py): Claude first, then every other saved account in turn."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rolodex import ai as rolodex

def ask_json(prompt):
    a, info = rolodex.ask_json(prompt, valid=lambda d: bool(d.get('type')))
    return a, info['model']

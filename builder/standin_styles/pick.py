#!/usr/bin/env python3
"""STAND-IN for design/pick.py (job 4). Prints two different style ids for a business type.
Used only while design/ is missing from the repo; builder switches to the real one automatically."""
import sys
t=(sys.argv[1] if len(sys.argv)>1 else '').lower()
warm=['florist','bakery','boutique','restaurant','furniture','barber','gift','jewel','quilt','vintage','cafe','coffee','flower']
print('warm-editorial calm-clean' if any(w in t for w in warm) else 'calm-clean warm-editorial')

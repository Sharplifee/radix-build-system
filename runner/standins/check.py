#!/usr/bin/env python3
"""STAND-IN CHECKER (job 2). Replaced automatically when checker/check.py exists. See README.md here.
Usage: check.py --lead <lead_id> --version a|b --file <file.html>
Prints one JSON line {"pass","score","problems"}; exit 0 on pass, 1 on fail. Required parts only; no design judgement."""
import os, re, sys, json, argparse
p = argparse.ArgumentParser(); p.add_argument('--lead', required=True); p.add_argument('--version', choices=['a', 'b'], required=True); p.add_argument('--file', required=True)
A = p.parse_args(); h = open(A.file, encoding='utf-8').read(); sid = os.environ.get('RX_SITE_ID', '')
probs = []
if not re.search(r'<script data-site="%s"' % re.escape(sid), h): probs.append(f'tracker missing or wrong site id (want {sid})')
if 'Site preview by Williams &amp; Co&trade;' not in h and 'Site preview by Williams & Co™' not in h: probs.append('footer line missing')
if 'id="rxTheme"' not in h: probs.append('light/dark switch rxTheme missing')
if 'data-sec=' not in h: probs.append('no data-sec sections')
if 'data-track=' not in h: probs.append('no data-track links')
if re.search(r'data-rx-notice|we (use|collect)[^<]{0,40}(cookies|analytics|track)|this (site|page) (uses|is) track', h, re.I): probs.append('tracking notice found (must be silent)')
print(json.dumps({'pass': not probs, 'score': 100 - 20 * len(probs) if probs else 100, 'problems': probs, 'standin': True}))
sys.exit(0 if not probs else 1)

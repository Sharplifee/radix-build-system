#!/usr/bin/env python3
"""Make one link per recipient for a built site.
Usage: make_link.py <site_id> [--name "Jane Doe"] [--role owner] [--channel text|email|facebook|instagram|linkedin] [--contact x]
Prints the link. Every open of that link is tied to that recipient; a second device on it counts as forwarded."""
import sys, argparse, json
sys.path.insert(0, __import__('os').path.dirname(__file__))
import common as C
a = argparse.ArgumentParser(); a.add_argument('site'); a.add_argument('--name'); a.add_argument('--role'); a.add_argument('--channel'); a.add_argument('--contact'); a.add_argument('--lead')
o = a.parse_args()
r = C.rpc('radix_make_link', {'p_site': o.site, 'p_name': o.name, 'p_role': o.role, 'p_channel': o.channel, 'p_contact': o.contact, 'p_lead': o.lead})
print(json.dumps(r[0]))
C.log('make_link', None, True, {'site': o.site, 'tag': r[0]['tag'], 'channel': o.channel})

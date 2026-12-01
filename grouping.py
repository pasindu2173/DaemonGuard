"""Group by verified executable and account, never by name alone."""
import os
from collections import defaultdict

def group_key(r):
    if not r.get('exe') or not r.get('user') or r.get('protected'):
        return ('pid',r['pid'],r['created'])
    return ('exe',os.path.normcase(r['exe']),r['user'])

def groups(rows):
    out=defaultdict(list)
    for r in rows: out[group_key(r)].append(r)
    return out

"""Deterministic allowlist: ML recommends; trusted policy selects."""
CATALOG={
 'identity': ('record_alert','propose_incident'),
 'deployment': ('record_alert','record_deployment'),
 'inventory': ('record_alert','record_inventory_review'),
 'availability': ('record_alert','propose_incident'),
 'unknown': ('record_alert',)
}
ALLOWED=frozenset(a for plan in CATALOG.values() for a in plan)
def plan(decision,related):
    category=decision['category']
    high=decision['anomalous'] or related>=3
    actions=list(CATALOG[category])
    if high and 'propose_incident' not in actions: actions.append('propose_incident')
    return {'version':'1','priority':'high' if high else 'normal','requires_review':high or category in ('identity','unknown'),'actions':actions}
def validate(p):
    return bool(p.get('actions')) and len(p['actions'])<=3 and len(set(p['actions']))==len(p['actions']) and all(a in ALLOWED for a in p['actions'])

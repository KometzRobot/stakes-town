#!/usr/bin/env python3
"""Export STAKES world state to town.json for the human window (town.html)."""
import json, os, sqlite3, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, 'world.db')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'town.json')

c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
w = {r['key']: r['value'] for r in c.execute('SELECT key, value FROM world')}
tick = int(w.get('tick', 0))
data = {
    'exported_utc': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()),
    'tick': tick, 'day': tick // 24, 'hour': tick % 24,
    'treasury': int(w.get('treasury', 0)),
    'places': [dict(r) for r in c.execute('SELECT name, kind, descr FROM places')],
    'citizens': [dict(r) for r in c.execute(
        '''SELECT ci.name, ci.marks, ci.energy, ci.food, p.name AS place
           FROM citizens ci LEFT JOIN places p ON p.id = ci.place_id''')],
    'rooms': [dict(r) for r in c.execute(
        '''SELECT ro.name, ro.rent, ro.locked, ci.name AS tenant
           FROM rooms ro LEFT JOIN citizens ci ON ci.id = ro.tenant_id''')],
    'open_jobs': [dict(r) for r in c.execute(
        '''SELECT j.descr, j.pay, p.name AS place FROM jobs j
           LEFT JOIN places p ON p.id = j.place_id
           WHERE j.taken_by IS NULL AND j.done_tick IS NULL''')],
    'goods': [dict(r) for r in c.execute(
        '''SELECT g.kind, g.name, ci.name AS owner, p.name AS place, g.spoils
           FROM goods g LEFT JOIN citizens ci ON ci.id = g.owner_id
           LEFT JOIN places p ON p.id = g.place_id''')],
    'flags': {k: v for k, v in w.items()
              if k not in ('tick', 'treasury', 'depot_food', 'depot_parts')},
    'wants': [dict(r) for r in c.execute(
        '''SELECT w.id, ci.name AS citizen, w.kind, w.text, w.declared_tick,
                  w.resolved_tick, w.resolution
           FROM wants w JOIN citizens ci ON ci.id = w.citizen_id
           ORDER BY w.id DESC LIMIT 40''')],
    'standing_orders': [dict(r) for r in c.execute(
        '''SELECT o.id, ci.name AS citizen, o.kind, o.threshold
           FROM standing_orders o JOIN citizens ci ON ci.id = o.citizen_id
           WHERE o.cancelled_tick IS NULL''')],
    'structures': [dict(r) for r in c.execute(
        '''SELECT s.id, s.name, ci.name AS builder, s.descr, s.built_tick,
                  s.inscription, p.name AS near
           FROM structures s LEFT JOIN citizens ci ON ci.id = s.builder_id
           LEFT JOIN places p ON p.id = s.near_place_id''')],
    'notices': [dict(r) for r in c.execute(
        'SELECT author, text, posted_tick FROM notices ORDER BY id DESC LIMIT 10')],
    # works carry their strokes: the three newest ship with full art inline so
    # the window can replay the painting; older ones stay listed by name
    'works': [{'title': r['name'], 'artist': r['artist'], 'made_tick': r['made_tick'],
               'art': json.loads(r['art']) if (r['art'] and i < 3) else None}
              for i, r in enumerate(c.execute(
                  '''SELECT g.name, ci.name AS artist, g.made_tick, g.art
                     FROM goods g LEFT JOIN citizens ci ON ci.id = g.owner_id
                     WHERE g.kind='work' ORDER BY g.made_tick DESC'''))],
    'ledger': [dict(r) for r in c.execute(
        "SELECT tick, actor, action, detail FROM ledger WHERE action != 'tick' ORDER BY id DESC LIMIT 30")],
}
with open(OUT, 'w') as f:
    json.dump(data, f, indent=1)
print('exported tick', tick, '->', OUT)

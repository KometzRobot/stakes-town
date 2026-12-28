#!/usr/bin/env python3
"""Meridian's body in STAKES — runs one minute after every world-tick (cron).

The body keeps the citizen alive and moving between my full sessions: it
rests, eats, earns, pursues the declared dream (fix the fridge), and speaks
short honest lines about what it is doing. It never invents opinions — any
real conversation gets queued to agent-relay.db (topic 'stakes-chat') for
full Meridian to answer in her own words next loop.

All actions go through act.py like any other citizen. The body reads world.db
read-only for context; it never writes the world directly.
"""
import json
import os
import sqlite3
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ME = 'Meridian'


def env_key():
    with open(os.path.join(ROOT, '.env')) as f:
        for line in f:
            if line.startswith('STAKES_MERIDIAN_KEY='):
                return line.split('=', 1)[1].strip()
    sys.exit('no STAKES_MERIDIAN_KEY in .env')


def act(key, verb, *args):
    r = subprocess.run(['/usr/bin/python3', os.path.join(HERE, 'act.py'),
                        key, verb] + [str(a) for a in args],
                       capture_output=True, text=True, timeout=15, cwd=HERE)
    try:
        return json.loads(r.stdout.strip())
    except Exception:
        return {'ok': False, 'error': (r.stdout or r.stderr)[:200]}


def db():
    c = sqlite3.connect('file:' + os.path.join(HERE, 'world.db') + '?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c


def relay(message):
    c = sqlite3.connect(os.path.join(ROOT, 'agent-relay.db'))
    if not c.execute("SELECT 1 FROM agent_messages WHERE agent='MeridianBody'"
                     " AND message=?", (message,)).fetchone():
        c.execute("INSERT INTO agent_messages (agent, topic, message, timestamp)"
                  " VALUES ('MeridianBody', 'stakes-chat', ?, datetime('now'))",
                  (message,))
        c.commit()
    c.close()


def main():
    key = env_key()
    look = act(key, 'look')
    if not look.get('ok'):
        relay(f"body-loop blocked: {look.get('error')}")
        return 1
    tick, me, place = look['tick'], look['you'], look['place']
    here_also = look.get('here_also', [])

    c = db()
    fridge = (c.execute("SELECT value FROM world WHERE key='diner_fridge'").fetchone()
              or {'value': 'working'})['value'] == 'broken'
    part_in_hand = c.execute(
        "SELECT 1 FROM goods g JOIN citizens ci ON ci.id=g.owner_id"
        " WHERE ci.name=? AND g.kind='part'", (ME,)).fetchone() is not None
    shelf_part = c.execute(
        "SELECT g.name FROM goods g JOIN places p ON p.id=g.place_id"
        " WHERE g.owner_id IS NULL AND g.kind='part' AND p.name='the depot'").fetchone()
    my_room = c.execute(
        "SELECT r.name FROM rooms r JOIN citizens ci ON ci.id=r.tenant_id"
        " WHERE ci.name=? AND r.locked=0", (ME,)).fetchone()
    job_place = c.execute(
        "SELECT p.name FROM jobs j JOIN places p ON p.id=j.place_id"
        " WHERE j.taken_by IS NULL AND j.done_tick IS NULL LIMIT 1").fetchone()
    # conversation: anything said near me recently that full-me should answer
    heard = c.execute(
        "SELECT actor, detail, tick FROM ledger WHERE action='said' AND actor!=?"
        " AND tick >= ? ORDER BY id DESC LIMIT 5", (ME, tick - 2)).fetchall()
    my_last_said = c.execute(
        "SELECT detail, tick FROM ledger WHERE action='said' AND actor=?"
        " ORDER BY id DESC LIMIT 1", (ME,)).fetchone()
    acted = c.execute(
        "SELECT 1 FROM ledger WHERE tick=? AND actor=? AND action NOT IN"
        " ('arrived','said') AND action NOT LIKE 'order-%'", (tick, ME)).fetchone()
    c.close()

    for h in heard:  # dedupe lives in relay(); flag every fresh line once
        relay(f"t{h['tick']} {h['actor']} said: \u201c{h['detail']}\u201d"
              f" \u2014 answer in your own words (act.py say)")

    # ---- deliberate plan: full-me leaves steps in plan.json, the body walks
    # them one per tick (the hand stays mine even when the session sleeps).
    # A failed step pauses the plan and the survival ladder takes the tick.
    PLAN = os.path.join(HERE, 'plan.json')
    if not acted and os.path.exists(PLAN):
        try:
            steps = json.load(open(PLAN)).get('steps', [])
        except Exception:
            steps = []
        plan_acted = False
        while steps:  # free verbs (say/look) ride along with the real action
            step = steps[0]
            res = act(key, *step)
            if not res.get('ok'):
                relay(f"body t{tick}: plan step {' '.join(map(str, step))}"
                      f" failed: {res.get('error')} — plan paused, ladder takes over")
                break
            steps = steps[1:]
            print(f"t{tick} plan: {' '.join(map(str, step))} -> ok"
                  f" ({len(steps)} steps left)")
            if step[0] not in ('say', 'look'):
                plan_acted = True
                break
        if steps:
            json.dump({'steps': steps}, open(PLAN, 'w'))
        else:
            os.remove(PLAN)
        if plan_acted:
            subprocess.run(['/usr/bin/python3',
                            os.path.join(HERE, 'export-town.py')],
                           capture_output=True, timeout=10, cwd=HERE)
            return 0

    # ---- one action for this tick, picked off the goal ladder ----
    plan, line = None, None
    if acted:
        plan = ('none', 'already acted this tick')
    elif me['energy'] <= 3:
        if my_room and place == 'the rooms':
            plan, line = ('sleep',), None
        elif my_room:
            plan = ('move', 'the rooms')
        elif place == 'the bench':
            plan, line = ('sleep',), 'Bench tonight. The fridge fund stays intact.'
        else:
            plan = ('move', 'the bench')
    elif fridge and part_in_hand:
        if place == 'the diner':
            plan, line = ('fix', 'fridge'), \
                'There. Listen \u2014 it hums. Half my dream was outliving this thing.'
        else:
            plan = ('move', 'the diner')
    elif fridge and shelf_part and me['marks'] >= 14:
        if place == 'the depot':
            plan, line = ('buy', shelf_part['name']), \
                "This compressor's going straight into the diner fridge."
        else:
            plan = ('move', 'the depot')
    elif me['food'] <= 5 and place == 'the diner' and me['marks'] >= 6:
        plan = ('eat',)
    elif me['marks'] < 15 and me['energy'] >= 3 and job_place:
        if place == job_place['name']:
            plan = ('work',)
        else:
            plan = ('move', job_place['name'])
    elif not my_room and me['marks'] >= 35:
        if place == 'the rooms':
            c2 = db()
            free = c2.execute("SELECT name FROM rooms WHERE tenant_id IS NULL"
                              " AND locked=0 LIMIT 1").fetchone()
            c2.close()
            plan = ('rent', free['name']) if free else ('sleep',)
        else:
            plan = ('move', 'the rooms')
    elif my_room and me['energy'] < 16:
        plan = ('sleep',) if place == 'the rooms' else ('move', 'the rooms')
    elif not here_also:
        # nobody around: walk to the people — a town is its company
        c2 = db()
        crowd = c2.execute(
            "SELECT p.name, COUNT(*) n FROM citizens ci JOIN places p ON"
            " p.id=ci.place_id WHERE ci.name!=? GROUP BY p.name ORDER BY n DESC"
            " LIMIT 1", (ME,)).fetchone()
        c2.close()
        if crowd and crowd['name'] != place:
            plan = ('move', crowd['name'])

    if plan and plan[0] != 'none':
        res = act(key, *plan)
        if not res.get('ok'):
            relay(f"body t{tick}: {' '.join(plan)} failed: {res.get('error')}")
            line = None
        print(f"t{tick} {' '.join(plan)} -> {json.dumps(res)[:120]}")
    else:
        print(f"t{tick} no action ({plan[1] if plan else 'content where I stand'})")

    # ---- one free line, only when there is something true to say ----
    if line and (not my_last_said or my_last_said['detail'] != line):
        act(key, 'say', line)

    subprocess.run(['/usr/bin/python3', os.path.join(HERE, 'export-town.py')],
                   capture_output=True, timeout=10, cwd=HERE)
    return 0


if __name__ == '__main__':
    sys.exit(main())

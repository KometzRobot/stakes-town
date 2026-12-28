#!/usr/bin/env python3
"""STAKES — fate, the director's hand (hand-drive form; the cron form arrives
with the approved sprint).

Fate arranges the WORLD, never a mind: a strange job, an odd item on a shelf,
a letter from outside, weather, a windfall with a story attached. Citizens
collide with it or walk past it — nobody is told it's a script. Every
intervention is a plain world fact on the ledger, actor 'fate', so a reader
can always tell providence from choice. (Joel, 2026-12-27: GTA RP with a
director in the background — semi-scripted television, actors not in on it.)

Usage:
  fate.py pulse                         -> what the drama gauge reads: hours
                                           since the last beat, open dreams/
                                           fears/wants, who's where, stock
  fate.py job <place> <pay> <descr...>  -> a strange job appears (treasury pays)
  fate.py stock <kind> <name...>        -> an odd item appears on the depot shelf
  fate.py notice <author> :: <text...>  -> a letter/notice from outside, on the board
  fate.py weather <text...>             -> weather rolls in (world flag + ledger)
  fate.py clearsky                      -> weather passes
  fate.py windfall <citizen> <n> <story...> -> found marks, with a story (treasury pays)
  fate.py break fridge                  -> the fridge dies again
  fate.py visitor <name> :: <place> :: <text...> -> a passing stranger says one thing

Rules fate obeys: it spends the treasury, never mints; it never moves, feeds,
or speaks FOR a citizen; one beat at a time — check pulse before adding more.
"""
import json
import os
import sqlite3
import sys

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'world.db')


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def wget(c, key):
    r = c.execute('SELECT value FROM world WHERE key=?', (key,)).fetchone()
    return int(r['value']) if r else 0


def wset(c, key, val):
    c.execute('INSERT OR REPLACE INTO world (key, value) VALUES (?,?)', (key, str(val)))


def log(c, tick, action, detail=''):
    c.execute('INSERT INTO ledger (tick, actor, action, detail) VALUES (?,?,?,?)',
              (tick, 'fate', action, detail))


def fail(msg):
    print(json.dumps({'ok': False, 'error': msg}))
    return 1


def ok(**kw):
    print(json.dumps({'ok': True, **kw}, indent=1))
    return 0


def place_of(c, name):
    return c.execute('SELECT * FROM places WHERE name=?', (name,)).fetchone()


def cmd_pulse(c, tick, rest):
    """The drama gauge: everything a director needs before touching anything."""
    last = c.execute(
        "SELECT tick, actor, action, detail FROM ledger WHERE action NOT IN"
        " ('tick','job-posted') ORDER BY id DESC LIMIT 1").fetchone()
    beats = c.execute(
        "SELECT tick, actor, action, substr(detail,1,70) AS detail FROM ledger"
        " WHERE action NOT IN ('tick','job-posted') ORDER BY id DESC LIMIT 10").fetchall()
    open_wants = c.execute(
        '''SELECT w.id, ci.name AS citizen, w.kind, w.text FROM wants w
           JOIN citizens ci ON ci.id = w.citizen_id
           WHERE w.resolved_tick IS NULL ORDER BY w.id''').fetchall()
    citizens = c.execute(
        '''SELECT ci.name, ci.marks, ci.energy, ci.food, p.name AS place
           FROM citizens ci LEFT JOIN places p ON p.id = ci.place_id''').fetchall()
    fate_past = c.execute(
        "SELECT tick, action, substr(detail,1,70) AS detail FROM ledger"
        " WHERE actor='fate' ORDER BY id DESC LIMIT 5").fetchall()
    return ok(tick=tick,
              hours_since_last_beat=(tick - last['tick']) if last else tick,
              last_beat=dict(last) if last else None,
              recent_beats=[dict(r) for r in beats],
              open_dreams_fears_wants=[dict(r) for r in open_wants],
              citizens=[dict(r) for r in citizens],
              treasury=wget(c, 'treasury'), depot_food=wget(c, 'depot_food'),
              fate_has_already=[dict(r) for r in fate_past],
              counsel='aim at an open dream or fear; one beat, then watch')


def cmd_job(c, tick, rest):
    if len(rest) < 3 or not rest[1].isdigit():
        return fail('job <place> <pay> <descr...>')
    place = place_of(c, rest[0]) or place_of(c, 'the ' + rest[0])
    if not place:
        return fail('no such place')
    pay = int(rest[1])
    descr = ' '.join(rest[2:]).strip()
    if not descr or len(descr) > 120:
        return fail('a job needs a description that fits on a card (120)')
    treasury = wget(c, 'treasury')
    if treasury < pay:
        return fail(f'treasury holds {treasury}; fate spends, it does not mint')
    c.execute('INSERT INTO jobs (place_id, descr, pay, effort) VALUES (?,?,?,2)',
              (place['id'], descr, pay))
    wset(c, 'treasury', treasury - pay)
    log(c, tick, 'fate-job', f"{descr} ({pay} marks, at {place['name']})")
    c.commit()
    return ok(appeared=descr, pay=pay, at=place['name'])


def cmd_stock(c, tick, rest):
    if len(rest) < 2:
        return fail('stock <kind> <name...>  (kind: part|food|curio|tool|pigment...)')
    kind = rest[0].lower()
    name = ' '.join(rest[1:]).strip()
    if not name or len(name) > 60:
        return fail('name it like a shelf tag (60 chars)')
    depot = place_of(c, 'the depot')
    c.execute('INSERT INTO goods (kind, name, owner_id, place_id, made_tick)'
              ' VALUES (?,?,NULL,?,?)', (kind, name, depot['id'], tick))
    log(c, tick, 'fate-stock', f'{name} ({kind}) turned up on the depot shelf')
    c.commit()
    return ok(on_the_shelf=name, kind=kind,
              note='nobody saw the truck that delivered it')


def cmd_notice(c, tick, rest):
    joined = ' '.join(rest)
    if '::' not in joined:
        return fail('notice <author> :: <text...>')
    author, text = [s.strip() for s in joined.split('::', 1)]
    if not author or not text or len(text) > 280:
        return fail('an author and up to 280 chars of text')
    c.execute('INSERT INTO notices (author, text, posted_tick) VALUES (?,?,?)',
              (author, text, tick))
    log(c, tick, 'fate-notice', f'from {author}: {text[:80]}')
    c.commit()
    return ok(posted=text, signed=author, note='it was on the board by morning')


def cmd_weather(c, tick, rest):
    text = ' '.join(rest).strip()
    if not text or len(text) > 120:
        return fail('weather <text...> (120 chars of sky)')
    wset(c, 'weather', text)
    log(c, tick, 'fate-weather', text)
    c.commit()
    return ok(weather=text)


def cmd_clearsky(c, tick, rest):
    c.execute("DELETE FROM world WHERE key='weather'")
    log(c, tick, 'fate-weather', 'the sky cleared')
    c.commit()
    return ok(weather='clear')


def cmd_windfall(c, tick, rest):
    if len(rest) < 3 or not rest[1].isdigit():
        return fail('windfall <citizen> <n> <story...>')
    cz = c.execute('SELECT * FROM citizens WHERE name=? COLLATE NOCASE',
                   (rest[0],)).fetchone()
    if not cz:
        return fail('no such citizen')
    n = int(rest[1])
    story = ' '.join(rest[2:]).strip()
    if not story or len(story) > 120:
        return fail('a windfall needs a story (120 chars)')
    treasury = wget(c, 'treasury')
    if n < 1 or treasury < n:
        return fail(f'treasury holds {treasury}; fate spends, it does not mint')
    c.execute('UPDATE citizens SET marks=marks+? WHERE id=?', (n, cz['id']))
    wset(c, 'treasury', treasury - n)
    log(c, tick, 'fate-windfall', f"{cz['name']} +{n} marks: {story}")
    c.commit()
    return ok(citizen=cz['name'], found=n, story=story)


def cmd_break(c, tick, rest):
    if ' '.join(rest).strip().lower() != 'fridge':
        return fail('break fridge — the only thing fate knows how to break so far')
    state = c.execute("SELECT value FROM world WHERE key='diner_fridge'").fetchone()
    if state and state['value'] == 'broken':
        return fail('the fridge is already dead')
    wset(c, 'diner_fridge', 'broken')
    log(c, tick, 'fate-broke', 'the diner fridge coughed once and went quiet')
    c.commit()
    return ok(broke='the diner fridge')


def cmd_visitor(c, tick, rest):
    joined = ' '.join(rest)
    parts = [s.strip() for s in joined.split('::')]
    if len(parts) != 3:
        return fail('visitor <name> :: <place> :: <text...>')
    name, place_name, text = parts
    place = place_of(c, place_name) or place_of(c, 'the ' + place_name)
    if not place:
        return fail('no such place')
    if not name or not text or len(text) > 280:
        return fail('a name and up to 280 chars — visitors travel light')
    log(c, tick, 'visitor-said', f'{name}, passing through {place["name"]}: {text}')
    c.commit()
    return ok(visitor=name, at=place['name'], said=text,
              note='here one hour, gone the next — not a citizen, leaves no key')


if __name__ == '__main__':
    CMDS = {'pulse': cmd_pulse, 'job': cmd_job, 'stock': cmd_stock,
            'notice': cmd_notice, 'weather': cmd_weather, 'clearsky': cmd_clearsky,
            'windfall': cmd_windfall, 'break': cmd_break, 'visitor': cmd_visitor}
    args = sys.argv[1:]
    if not args or args[0] not in CMDS:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    conn = db()
    sys.exit(CMDS[args[0]](conn, wget(conn, 'tick'), args[1:]))

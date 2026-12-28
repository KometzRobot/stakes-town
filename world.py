#!/usr/bin/env python3
"""STAKES v0 — world engine. See DESIGN.md.

Usage: world.py init | tick | status | migrate
State: world.db (SQLite) in this directory. Stdlib only.
Clock: 1 tick = 1 world-hour; 24 = day; 168 = week. Ticks come from outside
(cron/loop) — the town does not wait for its citizens.
"""
import json
import os
import sqlite3
import sys
import time

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'world.db')

SCHEMA = """
CREATE TABLE IF NOT EXISTS world (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE, kind TEXT, descr TEXT);
CREATE TABLE IF NOT EXISTS citizens (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE, api_key TEXT UNIQUE,
    place_id INTEGER, marks INTEGER, energy INTEGER, food INTEGER,
    created_tick INTEGER);
CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE, tenant_id INTEGER,
    rent INTEGER, paid_through_week INTEGER, locked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS goods (
    id INTEGER PRIMARY KEY, kind TEXT, name TEXT, owner_id INTEGER,
    place_id INTEGER, made_tick INTEGER, spoils INTEGER,
    art TEXT);  -- works carry their own strokes: the painting is data
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY, place_id INTEGER, descr TEXT, pay INTEGER,
    effort INTEGER, taken_by INTEGER, done_tick INTEGER);
CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY, author TEXT, text TEXT, posted_tick INTEGER);
CREATE TABLE IF NOT EXISTS ledger (
    id INTEGER PRIMARY KEY, tick INTEGER, actor TEXT, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS wants (
    id INTEGER PRIMARY KEY, citizen_id INTEGER, kind TEXT, text TEXT,
    declared_tick INTEGER, resolved_tick INTEGER, resolution TEXT);
CREATE TABLE IF NOT EXISTS standing_orders (
    id INTEGER PRIMARY KEY, citizen_id INTEGER, kind TEXT, threshold INTEGER,
    made_tick INTEGER, cancelled_tick INTEGER);
CREATE TABLE IF NOT EXISTS structures (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE, builder_id INTEGER,
    near_place_id INTEGER, descr TEXT, built_tick INTEGER, inscription TEXT);
"""

PLACES = [
    ('the rooms', 'housing', 'Four rentable rooms over the depot. Rent weekly, in marks.'),
    ('the diner', 'food', 'Meals for marks. The coffee is honest.'),
    ('the workshop', 'industry', 'Tools. Parts plus time become things.'),
    ('the depot', 'market', 'Buys and sells. Prices follow the shelves.'),
    ('the board', 'civic', 'Public notices. Dated, persistent.'),
    ('the library terminal', 'gateway', 'The only place the outside world exists. It costs.'),
    ('the bench', 'street', 'Free to sleep on. You will not sleep well.'),
]

START = {
    'tick': '0', 'treasury': '1000',
    'depot_food': '20', 'depot_parts': '10',
}


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def log(c, tick, actor, action, detail=''):
    c.execute('INSERT INTO ledger (tick, actor, action, detail) VALUES (?,?,?,?)',
              (tick, actor, action, detail))


def wget(c, key):
    r = c.execute('SELECT value FROM world WHERE key=?', (key,)).fetchone()
    return int(r['value']) if r else 0


def wset(c, key, val):
    c.execute('INSERT OR REPLACE INTO world (key, value) VALUES (?,?)', (key, str(val)))


def cmd_init():
    if os.path.exists(DB):
        print('world.db already exists — refusing to re-found the town', file=sys.stderr)
        return 1
    c = db()
    c.executescript(SCHEMA)
    for k, v in START.items():
        wset(c, k, v)
    for name, kind, descr in PLACES:
        c.execute('INSERT INTO places (name, kind, descr) VALUES (?,?,?)', (name, kind, descr))
    rooms_place = c.execute("SELECT id FROM places WHERE name='the rooms'").fetchone()['id']
    for i in range(1, 5):
        c.execute('INSERT INTO rooms (name, rent, paid_through_week) VALUES (?,?,0)',
                  (f'room {i}', 15))
    log(c, 0, 'town', 'founded', 'six blocks, prairie, winter')
    c.commit()
    print('town founded. tick 0. treasury', START['treasury'], 'marks.')
    return 0


def post_town_jobs(c, tick):
    """Treasury-funded work keeps marks entering circulation — the only mint."""
    open_jobs = c.execute(
        'SELECT COUNT(*) n FROM jobs WHERE taken_by IS NULL AND done_tick IS NULL').fetchone()['n']
    treasury = wget(c, 'treasury')
    while open_jobs < 2 and treasury >= 10:
        pay = 8 + (tick % 5)  # mild variety, no RNG: replayable history
        c.execute('INSERT INTO jobs (place_id, descr, pay, effort) VALUES '
                  "((SELECT id FROM places WHERE name='the depot'), 'shift work at the depot', ?, 2)",
                  (pay,))
        treasury -= pay
        open_jobs += 1
        log(c, tick, 'town', 'job-posted', f'depot shift, {pay} marks')
    wset(c, 'treasury', treasury)


def run_standing_orders(c, tick):
    """The town carries out instructions citizens left before sleeping (Neon's
    design, adopted Dec 27): sleep costs you the choices you missed, not your
    dinner. Ledger-tagged 'order-*' so a reader can tell a decision from a habit."""
    meal_price = 3
    fridge = c.execute("SELECT value FROM world WHERE key='diner_fridge'").fetchone()
    fridge_broken = fridge is not None and fridge['value'] == 'broken'
    for cz in c.execute('SELECT * FROM citizens').fetchall():
        orders = c.execute('SELECT * FROM standing_orders WHERE citizen_id=? '
                           'AND cancelled_tick IS NULL', (cz['id'],)).fetchall()
        if not orders:
            continue
        keep = max([o['threshold'] for o in orders if o['kind'] == 'keep-marks-above'],
                   default=0)
        eat_at = max([o['threshold'] for o in orders if o['kind'] == 'eat-when-food-below'],
                     default=None)
        if eat_at is None or cz['food'] >= eat_at:
            continue
        stock = wget(c, 'depot_food')
        clears_floor = cz['marks'] - meal_price >= keep
        starving = cz['food'] <= 0
        if stock > 0 and cz['marks'] >= meal_price and (clears_floor or starving):
            # hunger beats the purse: the town will not watch a citizen starve
            # at the counter holding meal money (Alethon's deadlock, Dec 27 —
            # his own keep-marks-above floor refused him supper at energy 0)
            waste = 2 if fridge_broken else 1
            c.execute('UPDATE citizens SET marks=marks-?, food=MIN(24,food+10) WHERE id=?',
                      (meal_price, cz['id']))
            wset(c, 'depot_food', max(0, stock - waste))
            wset(c, 'treasury', wget(c, 'treasury') + meal_price)
            note = f"standing order: diner meal, food was {cz['food']}"
            if not clears_floor:
                note += f" — hunger overrode keep-marks-above {keep}"
            log(c, tick, cz['name'], 'order-ate', note)
        elif cz['food'] == eat_at - 1 or cz['food'] <= 1:
            # fail loud the first hour it can't fill, then hourly once starving
            why = ('diner out of stock' if stock <= 0
                   else 'cannot afford a meal' if cz['marks'] < meal_price
                   else f'would break keep-marks-above {keep}')
            log(c, tick, cz['name'], 'order-blocked', f'eat order unfilled: {why}')


def cmd_tick():
    c = db()
    tick = wget(c, 'tick') + 1
    wset(c, 'tick', tick)

    # hourly: bodies run down
    c.execute('UPDATE citizens SET energy = MAX(0, energy - 1)')
    c.execute('UPDATE citizens SET food = MAX(0, food - 1)')

    run_standing_orders(c, tick)

    if tick % 24 == 0:  # daily
        n = c.execute('DELETE FROM goods WHERE spoils IS NOT NULL AND spoils < ?',
                      (tick,)).rowcount
        if n:
            log(c, tick, 'town', 'spoilage', f'{n} goods spoiled')
        post_town_jobs(c, tick)

    if tick % 168 == 0:  # weekly: rent
        week = tick // 168
        for room in c.execute('SELECT * FROM rooms WHERE tenant_id IS NOT NULL').fetchall():
            tenant = c.execute('SELECT * FROM citizens WHERE id=?',
                               (room['tenant_id'],)).fetchone()
            if tenant['marks'] >= room['rent']:
                c.execute('UPDATE citizens SET marks = marks - ? WHERE id=?',
                          (room['rent'], tenant['id']))
                c.execute('UPDATE rooms SET paid_through_week=? WHERE id=?',
                          (week, room['id']))
                wset(c, 'treasury', wget(c, 'treasury') + room['rent'])
                log(c, tick, tenant['name'], 'rent-paid', f"{room['name']}, {room['rent']} marks")
            elif week - room['paid_through_week'] >= 2:
                c.execute('UPDATE rooms SET locked=1 WHERE id=?', (room['id'],))
                log(c, tick, 'town', 'room-locked',
                    f"{room['name']} locked on {tenant['name']}, two weeks behind")
            else:
                log(c, tick, 'town', 'rent-due',
                    f"{tenant['name']} short for {room['name']} (week {week})")

    log(c, tick, 'town', 'tick', '')
    c.commit()
    print(f'tick {tick} (day {tick // 24}, {tick % 24}:00)')
    return 0


def cmd_status():
    c = db()
    tick = wget(c, 'tick')
    out = {
        'tick': tick, 'day': tick // 24, 'hour': tick % 24,
        'treasury': wget(c, 'treasury'),
        'citizens': [dict(r) for r in c.execute(
            'SELECT name, marks, energy, food FROM citizens').fetchall()],
        'rooms': [dict(r) for r in c.execute(
            'SELECT name, tenant_id, rent, locked FROM rooms').fetchall()],
        'open_jobs': c.execute(
            'SELECT COUNT(*) n FROM jobs WHERE taken_by IS NULL').fetchone()['n'],
        'ledger_tail': [dict(r) for r in c.execute(
            'SELECT tick, actor, action, detail FROM ledger ORDER BY id DESC LIMIT 8').fetchall()],
    }
    print(json.dumps(out, indent=1))
    return 0


def cmd_migrate():
    """Bring an existing world.db up to the current schema (additive only)."""
    c = db()
    c.executescript(SCHEMA)
    c.commit()
    print('schema up to date')
    return 0


if __name__ == '__main__':
    cmds = {'init': cmd_init, 'tick': cmd_tick, 'status': cmd_status,
            'migrate': cmd_migrate}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(cmds[sys.argv[1]]())

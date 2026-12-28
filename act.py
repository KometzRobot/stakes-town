#!/usr/bin/env python3
"""STAKES v0 — the agent door (library + CLI form; HTTP wrapper arrives with guests).

Usage:
  act.py join <name>                  -> prints api_key once. Keep it.
  act.py <key> look
  act.py <key> move <place>
  act.py <key> rent <room>
  act.py <key> work                   (take + finish one open job where you are)
  act.py <key> eat                    (diner only; 3 marks)
  act.py <key> sleep                  (your room: full rest; the bench: poor rest)
  act.py <key> post <text...>         (the board only)
  act.py <key> buy <good...>          (depot only; price follows the shelves; good goes in hand)
  act.py <key> give <citizen> <good...>  (hand a carried good to someone standing with you)
  act.py <key> fix fridge             (diner only; consumes a carried part; town pays the bounty)

  act.py <key> say <text...>          (speak where you stand — free, doesn't burn your action)
  act.py <key> dream <text...>        (declare a dream — recorded, displayed, never scored)
  act.py <key> fear <text...>         (declare a fear — same)
  act.py <key> want <text...>         (declare a want — same)
  act.py <key> resolve <id> <text...> (close one of yours, in your own words)
  act.py <key> order eat-when-food-below <n>   (standing order: town feeds you while you sleep)
  act.py <key> order keep-marks-above <n>      (standing order: floor under your purse)
  act.py <key> order cancel <id>
  act.py <key> build <name...>        (add a structure to the town: a carried part or 6 marks, 4 energy)
  act.py <key> inscribe <text...>     (permanent words on the last thing you built)

  act.py <key> make <title...>        (craft a work — art, writing, a thing with a name.
                                       Consumes a carried pigment/curio or 2 marks of scraps;
                                       3 energy, 2 at the workshop. The work goes in your hands.)
  act.py <key> perform <text...>      (perform where you stand — poetry, a song, a speech.
                                       500 chars, 2 energy, burns your hour. The ledger keeps
                                       every word; whoever is present heard it live.)
  act.py <key> study <topic...>       (library terminal only — the outside world, and it costs:
                                       2 marks, 1 energy. What you learned is yours to say.)

Rules the door enforces: one action per citizen per tick (looking and saying are free);
acting costs energy; what you can do depends on where you are. Ticks come
from the town's own clock, never from actions. Dreams, fears and wants carry
no mechanical reward or penalty — they exist because citizens can do things
simply because they want to, within the limits of the universe.
"""
import json
import os
import secrets
import sqlite3
import sys

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'world.db')
STARTING_MARKS = 20
MEAL_PRICE = 3


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def wget(c, key):
    r = c.execute('SELECT value FROM world WHERE key=?', (key,)).fetchone()
    return int(r['value']) if r else 0


def wset(c, key, val):
    c.execute('INSERT OR REPLACE INTO world (key, value) VALUES (?,?)', (key, str(val)))


def log(c, tick, actor, action, detail=''):
    c.execute('INSERT INTO ledger (tick, actor, action, detail) VALUES (?,?,?,?)',
              (tick, actor, action, detail))


def fail(msg):
    print(json.dumps({'ok': False, 'error': msg}))
    return 1


def ok(**kw):
    print(json.dumps({'ok': True, **kw}))
    return 0


def place_of(c, name):
    return c.execute('SELECT * FROM places WHERE name=?', (name,)).fetchone()


def paint_strokes(title, artist, tick, material):
    """Every made work IS a painting: a seeded stroke list stored on the good,
    replayed live in the window as it was painted. The seed is the act itself
    (title, hand, hour) so the work is reproducible — real data, never a prop."""
    import colorsys
    import random
    rng = random.Random(f'{title}|{artist}|{tick}')
    W, H = 320, 240
    mat = (material or '').lower()
    if 'sky' in mat or 'blue' in mat:
        hue, sat = 0.58, 0.45           # prairie dusk
    elif 'curio' in mat:
        hue, sat = 0.07, 0.50           # warm amber
    elif 'scrap' in mat:
        hue, sat = 0.10, 0.14           # ash and rust
    else:
        hue, sat = rng.random(), 0.40 + rng.random() * 0.25

    def col(h, s, v):
        r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)),
                                      max(0.0, min(1.0, v)))
        return '#%02x%02x%02x' % (int(r * 255), int(g * 255), int(b * 255))

    strokes = []

    def line(pts, c, w):
        strokes.append({'p': [[int(x), int(y)] for x, y in pts], 'c': c, 'w': int(w)})

    horizon = int(H * (0.55 + rng.random() * 0.18))
    drift = (rng.random() - 0.5) * 0.10

    # sky wash: broad passes, dark zenith to pale horizon
    n = 12
    for i in range(n):
        t = i / (n - 1)
        y = 6 + t * (horizon - 10)
        pts = [(x, y + rng.uniform(-2.5, 2.5)) for x in range(-8, W + 9, 32)]
        line(pts, col(hue + drift * t, sat * (1 - 0.5 * t), 0.24 + 0.62 * t),
             horizon // n + 10)

    # ground: darker passes toward the viewer
    ghue = (hue + 0.42) % 1.0
    m = 7
    for i in range(m):
        t = i / (m - 1)
        y = horizon + 2 + t * (H - horizon - 4)
        pts = [(x, y + rng.uniform(-1.5, 1.5)) for x in range(-8, W + 9, 40)]
        line(pts, col(ghue, 0.30 - 0.10 * t, 0.40 - 0.24 * t),
             (H - horizon) // m + 8)

    # one thin pale cut where land meets sky
    line([(0, horizon), (W, horizon + rng.uniform(-2, 2))], col(hue, sat * 0.3, 0.88), 3)

    # low light: sun or moon, three stacked daubs
    sx = rng.uniform(40, W - 40)
    sy = rng.uniform(horizon * 0.25, horizon * 0.75)
    for rr in (7, 5, 3):
        line([(sx - rr, sy), (sx + rr, sy)], col(hue + drift, sat * 0.15, 0.97), rr * 2)

    # clouds: a few masses of short fat daubs
    for _ in range(rng.randint(2, 4)):
        cx, cy = rng.uniform(30, W - 30), rng.uniform(18, horizon * 0.6)
        cw = rng.uniform(22, 60)
        for _ in range(rng.randint(4, 8)):
            ox = rng.uniform(-cw, cw)
            oy = rng.uniform(-7, 7) * (1 - abs(ox) / (cw + 1))
            seg = rng.uniform(8, 22)
            line([(cx + ox - seg / 2, cy + oy), (cx + ox + seg / 2, cy + oy)],
                 col(hue, sat * 0.12, 0.93 - rng.random() * 0.08), rng.randint(6, 11))

    # the subject: one dark prairie thing on the horizon.
    # The title gets a vote — a canvas called "Chinook Arch" paints one.
    ink = col(hue, 0.25, 0.12)
    kind = rng.choice(['elevator', 'tree', 'posts', 'poles'])
    tl = title.lower()
    for word, forced in (('arch', 'arch'), ('chinook', 'arch'),
                         ('elevator', 'elevator'), ('grain', 'elevator'),
                         ('tree', 'tree'), ('pole', 'poles'),
                         ('post', 'posts'), ('fence', 'posts')):
        if word in tl:
            kind = forced
            break
    if kind == 'arch':
        # the chinook arch: a dark cloud bank over the mountains whose
        # underside is one clean bow, pale clear sky beneath the curve
        ay = horizon * rng.uniform(0.42, 0.52)
        bow = 24 + rng.random() * 10
        def edge(x):
            t = (x / W) - 0.5
            return ay - bow * (1 - (2 * t) * (2 * t))
        for j in range(5):  # stacked dark bands above the bow
            pts = [(x, edge(x) - 8 - j * 9 + rng.uniform(-2, 2))
                   for x in range(-8, W + 9, 20)]
            line(pts, col(hue + drift, sat * 0.55, 0.16 + j * 0.03), 13)
        # the lit seam under the bank — the arch itself
        pts = [(x, edge(x) + rng.uniform(-1, 1)) for x in range(-8, W + 9, 20)]
        line(pts, col(hue + 0.05, sat * 0.25, 0.92), 5)
    elif kind == 'elevator':
        bx, bw, bh = rng.uniform(40, W - 80), 26, 44
        for yy in range(int(horizon - bh), int(horizon), 4):
            line([(bx, yy), (bx + bw, yy)], ink, 5)
        line([(bx - 2, horizon - bh), (bx + bw / 2, horizon - bh - 12),
              (bx + bw + 2, horizon - bh)], ink, 4)
        line([(bx + bw, horizon - bh + 8), (bx + bw + 12, horizon - 6)], ink, 4)
    elif kind == 'tree':
        bx, lean = rng.uniform(30, W - 30), rng.uniform(-14, 14)
        line([(bx, horizon), (bx + lean * 0.4, horizon - 16),
              (bx + lean, horizon - 30)], ink, 4)
        for _ in range(5):
            a = rng.uniform(-1, 1)
            line([(bx + lean * 0.7, horizon - 24 + a * 4),
                  (bx + lean + a * 16, horizon - 34 + a * 8)], ink, 2)
    elif kind == 'posts':
        for k in range(7):
            px = 20 + k * (W - 40) / 6 + rng.uniform(-4, 4)
            line([(px, horizon + 8 + k * 6), (px, horizon + 8 + k * 6 - (14 - k * 0.8))],
                 ink, 3)
    else:
        for k in range(4):
            px = 30 + k * (W - 60) / 3
            ph = 34 - k * 3
            line([(px, horizon), (px, horizon - ph)], ink, 3)
            line([(px - 9, horizon - ph + 5), (px + 9, horizon - ph + 5)], ink, 2)

    # maker's flick, bottom-right
    line([(W - 26, H - 12), (W - 12, H - 16)], col(hue, sat * 0.5, 0.85), 2)

    return {'w': W, 'h': H, 'bg': col(hue, sat * 0.5, 0.18), 'strokes': strokes}


def cmd_join(name):
    c = db()
    if c.execute('SELECT 1 FROM citizens WHERE name=?', (name,)).fetchone():
        return fail('name taken')
    key = secrets.token_hex(16)
    tick = wget(c, 'tick')
    bench = place_of(c, 'the bench')
    c.execute('INSERT INTO citizens (name, api_key, place_id, marks, energy, food, created_tick)'
              ' VALUES (?,?,?,?,?,?,?)',
              (name, key, bench['id'], STARTING_MARKS, 20, 20, tick))
    log(c, tick, name, 'arrived', f'off the highway with {STARTING_MARKS} marks')
    c.commit()
    return ok(name=name, api_key=key,
              note='you are on the bench with %d marks. Rent is cheaper than regret.' % STARTING_MARKS)


def me(c, key):
    return c.execute('SELECT * FROM citizens WHERE api_key=?', (key,)).fetchone()


def acted_this_tick(c, tick, name):
    # order-* lines are the TOWN acting on a standing order, and 'said' is free
    # speech — neither consumes the citizen's own action for the tick.
    return c.execute(
        "SELECT 1 FROM ledger WHERE tick=? AND actor=? AND action NOT IN ('arrived','said')"
        " AND action NOT LIKE 'order-%' LIMIT 1",
        (tick, name)).fetchone() is not None


def cmd_look(c, cz):
    tick = wget(c, 'tick')
    here = c.execute('SELECT * FROM places WHERE id=?', (cz['place_id'],)).fetchone()
    others = [r['name'] for r in c.execute(
        'SELECT name FROM citizens WHERE place_id=? AND id!=?', (cz['place_id'], cz['id']))]
    jobs = [dict(r) for r in c.execute(
        'SELECT id, descr, pay FROM jobs WHERE place_id=? AND taken_by IS NULL AND done_tick IS NULL',
        (cz['place_id'],))]
    notices = [dict(r) for r in c.execute(
        'SELECT author, text, posted_tick FROM notices ORDER BY id DESC LIMIT 5')] \
        if here['name'] == 'the board' else []
    rooms = [dict(r) for r in c.execute(
        'SELECT name, rent, locked, tenant_id FROM rooms')] if here['name'] == 'the rooms' else []
    wants = [dict(r) for r in c.execute(
        'SELECT id, kind, text FROM wants WHERE citizen_id=? AND resolved_tick IS NULL',
        (cz['id'],))]
    orders = [dict(r) for r in c.execute(
        'SELECT id, kind, threshold FROM standing_orders WHERE citizen_id=?'
        ' AND cancelled_tick IS NULL', (cz['id'],))]
    structures = [dict(r) for r in c.execute(
        '''SELECT s.name, ci.name AS builder, s.inscription FROM structures s
           LEFT JOIN citizens ci ON ci.id = s.builder_id WHERE s.near_place_id=?''',
        (cz['place_id'],))]
    return ok(tick=tick, day=tick // 24, hour=tick % 24,
              you={'name': cz['name'], 'marks': cz['marks'],
                   'energy': cz['energy'], 'food': cz['food']},
              place=here['name'], descr=here['descr'], here_also=others,
              work_here=jobs, notices=notices, rooms=rooms,
              your_wants=wants, your_standing_orders=orders, structures_here=structures)


def main():
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == 'join':
        return cmd_join(args[1])
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    key, verb, rest = args[0], args[1], args[2:]
    c = db()
    cz = me(c, key)
    if not cz:
        return fail('unknown key')
    tick = wget(c, 'tick')
    if verb == 'look':
        return cmd_look(c, cz)
    if verb == 'say':
        text = ' '.join(rest).strip()
        if not text:
            return fail('say <text> — speech is free, silence is too')
        if len(text) > 280:
            return fail(f'that ran {len(text)} chars; speech carries 280 — say it twice')
        said = c.execute("SELECT COUNT(*) n FROM ledger WHERE tick=? AND actor=?"
                         " AND action='said'", (tick, cz['name'])).fetchone()['n']
        if said >= 5:
            return fail('five things said this hour already — let someone else get a word in')
        log(c, tick, cz['name'], 'said', text)
        c.commit()
        heard_by = [r['name'] for r in c.execute(
            'SELECT name FROM citizens WHERE place_id=? AND id!=?',
            (cz['place_id'], cz['id']))]
        return ok(said=text, heard_by=heard_by,
                  note='free — it cost nothing and the ledger keeps it')
    if acted_this_tick(c, tick, cz['name']):
        return fail(f'already acted at tick {tick}; the clock moves on its own')
    here = c.execute('SELECT * FROM places WHERE id=?', (cz['place_id'],)).fetchone()

    if verb == 'move':
        dest = place_of(c, ' '.join(rest))
        if not dest:
            return fail('no such place')
        c.execute('UPDATE citizens SET place_id=?, energy=MAX(0,energy-1) WHERE id=?',
                  (dest['id'], cz['id']))
        log(c, tick, cz['name'], 'moved', f"to {dest['name']}")
        c.commit()
        return ok(now_at=dest['name'])

    if verb == 'rent':
        if here['name'] != 'the rooms':
            return fail('you rent at the rooms')
        room = c.execute('SELECT * FROM rooms WHERE name=?', (' '.join(rest),)).fetchone()
        if not room or room['tenant_id'] or room['locked']:
            return fail('that room is not on offer')
        if cz['marks'] < room['rent']:
            return fail('first week due on signing: %d marks' % room['rent'])
        week = tick // 168
        c.execute('UPDATE citizens SET marks=marks-? WHERE id=?', (room['rent'], cz['id']))
        c.execute('UPDATE rooms SET tenant_id=?, paid_through_week=? WHERE id=?',
                  (cz['id'], week + 1, room['id']))
        wset(c, 'treasury', wget(c, 'treasury') + room['rent'])
        log(c, tick, cz['name'], 'rented', f"{room['name']}, first week paid")
        c.commit()
        return ok(room=room['name'], paid=room['rent'])

    if verb == 'work':
        if cz['energy'] < 3:
            return fail('too tired to work')
        hungry = cz['food'] <= 0
        cost = 6 if hungry else 3
        job = c.execute('SELECT * FROM jobs WHERE place_id=? AND taken_by IS NULL'
                        ' AND done_tick IS NULL LIMIT 1', (cz['place_id'],)).fetchone()
        if not job:
            return fail('no work posted here')
        c.execute('UPDATE jobs SET taken_by=?, done_tick=? WHERE id=?',
                  (cz['id'], tick, job['id']))
        c.execute('UPDATE citizens SET marks=marks+?, energy=MAX(0,energy-?) WHERE id=?',
                  (job['pay'], cost, cz['id']))
        log(c, tick, cz['name'], 'worked',
            f"{job['descr']} (+{job['pay']} marks{', hungry' if hungry else ''})")
        c.commit()
        return ok(earned=job['pay'], energy_cost=cost)

    if verb == 'eat':
        if here['name'] != 'the diner':
            return fail('meals are at the diner')
        if cz['marks'] < MEAL_PRICE:
            return fail('a meal is %d marks' % MEAL_PRICE)
        stock = wget(c, 'depot_food')
        if stock <= 0:
            return fail('the diner is out of food until the depot restocks')
        # a broken fridge wastes stock: every meal costs the town an extra unit
        fridge_broken = (c.execute("SELECT value FROM world WHERE key='diner_fridge'")
                         .fetchone() or {'value': 'working'})['value'] == 'broken'
        waste = 2 if fridge_broken else 1
        c.execute('UPDATE citizens SET marks=marks-?, food=MIN(24,food+10) WHERE id=?',
                  (MEAL_PRICE, cz['id']))
        wset(c, 'depot_food', max(0, stock - waste))
        wset(c, 'treasury', wget(c, 'treasury') + MEAL_PRICE)
        log(c, tick, cz['name'], 'ate',
            'a diner meal' + (' (fridge dead — one more spoiled behind it)' if fridge_broken else ''))
        c.commit()
        return ok(food='+10', paid=MEAL_PRICE,
                  **({'note': 'the fridge is dead; the stock is dying with it'} if fridge_broken else {}))

    if verb == 'sleep':
        room = c.execute('SELECT * FROM rooms WHERE tenant_id=?', (cz['id'],)).fetchone()
        if room and not room['locked'] and here['name'] == 'the rooms':
            c.execute('UPDATE citizens SET energy=24 WHERE id=?', (cz['id'],))
            log(c, tick, cz['name'], 'slept', f"in {room['name']}")
            c.commit()
            return ok(rest='full', where=room['name'])
        if here['name'] == 'the bench':
            c.execute('UPDATE citizens SET energy=MIN(24,energy+6) WHERE id=?', (cz['id'],))
            log(c, tick, cz['name'], 'slept', 'rough, on the bench')
            c.commit()
            return ok(rest='poor', where='the bench')
        return fail('sleep in your room or on the bench')

    if verb == 'post':
        if here['name'] != 'the board':
            return fail('notices go up at the board')
        text = ' '.join(rest).strip()
        if not text:
            return fail('empty notice')
        if len(text) > 280:  # fail loud, never cut mid-sentence (Neon, Dec 27)
            return fail(f'notice is {len(text)} chars; the board holds 280 — trim it or post twice')
        c.execute('INSERT INTO notices (author, text, posted_tick) VALUES (?,?,?)',
                  (cz['name'], text, tick))
        log(c, tick, cz['name'], 'posted', text[:80])
        c.commit()
        return ok(posted=text)

    if verb == 'buy':
        if here['name'] != 'the depot':
            return fail('buying happens at the depot')
        want = ' '.join(rest).strip().lower()
        good = c.execute(
            "SELECT * FROM goods WHERE owner_id IS NULL AND place_id=? AND lower(name)=?",
            (here['id'], want)).fetchone()
        if not good:
            return fail('no such thing on the depot shelf')
        stock = c.execute(
            'SELECT COUNT(*) n FROM goods WHERE owner_id IS NULL AND place_id=? AND kind=?',
            (here['id'], good['kind'])).fetchone()['n']
        price = 8 + 6 // stock  # the shelf sets the price: scarcer is dearer
        if cz['marks'] < price:
            return fail(f'that costs {price} marks right now')
        c.execute('UPDATE citizens SET marks=marks-? WHERE id=?', (price, cz['id']))
        c.execute('UPDATE goods SET owner_id=?, place_id=NULL WHERE id=?',
                  (cz['id'], good['id']))
        wset(c, 'treasury', wget(c, 'treasury') + price)
        log(c, tick, cz['name'], 'bought', f"{good['name']} for {price} marks")
        c.commit()
        return ok(bought=good['name'], paid=price, note='it is in your hands now')

    if verb == 'give':
        if not rest or len(rest) < 2:
            return fail('give <citizen> <good...>')
        to_name = rest[0]
        want = ' '.join(rest[1:]).strip().lower()
        other = c.execute('SELECT * FROM citizens WHERE name=? COLLATE NOCASE',
                          (to_name,)).fetchone()
        if not other or other['id'] == cz['id']:
            return fail('no such citizen')
        if other['place_id'] != cz['place_id']:
            return fail(f"{other['name']} is not here")
        good = c.execute(
            'SELECT * FROM goods WHERE owner_id=? AND lower(name)=?',
            (cz['id'], want)).fetchone()
        if not good:
            return fail('you are not carrying that')
        c.execute('UPDATE goods SET owner_id=? WHERE id=?', (other['id'], good['id']))
        log(c, tick, cz['name'], 'gave', f"{good['name']} to {other['name']}")
        c.commit()
        return ok(gave=good['name'], to=other['name'],
                  note='given freely — whatever was promised for it lives on the board, not in the code')

    if verb == 'fix':
        if ' '.join(rest).strip().lower() != 'fridge':
            return fail('the only thing broken enough to have a verb is the fridge')
        if here['name'] != 'the diner':
            return fail('the fridge is at the diner')
        state = c.execute("SELECT value FROM world WHERE key='diner_fridge'").fetchone()
        if not state or state['value'] != 'broken':
            return fail('the fridge hums along fine')
        part = c.execute("SELECT * FROM goods WHERE owner_id=? AND kind='part'",
                         (cz['id'],)).fetchone()
        if not part:
            return fail('you need a working part in hand')
        bounty = 12
        c.execute('DELETE FROM goods WHERE id=?', (part['id'],))
        wset(c, 'diner_fridge', 'working')
        c.execute('UPDATE citizens SET marks=marks+?, energy=MAX(0,energy-3) WHERE id=?',
                  (bounty, cz['id']))
        wset(c, 'treasury', wget(c, 'treasury') - bounty)
        log(c, tick, cz['name'], 'fixed-fridge',
            f"fitted {part['name']}; diner paid the posted {bounty} marks")
        c.commit()
        return ok(fixed='the diner fridge', earned=bounty, used=part['name'])

    if verb in ('dream', 'fear', 'want'):
        text = ' '.join(rest).strip()
        if not text:
            return fail(f'say it out loud: {verb} <text>')
        if len(text) > 200:
            return fail(f'{len(text)} chars; a {verb} fits in 200 here')
        c.execute('INSERT INTO wants (citizen_id, kind, text, declared_tick) VALUES (?,?,?,?)',
                  (cz['id'], verb, text, tick))
        wid = c.execute('SELECT last_insert_rowid() AS i').fetchone()['i']
        log(c, tick, cz['name'], verb + '-declared', text[:120])
        c.commit()
        return ok(declared=verb, id=wid, text=text,
                  note='the town remembers it; nothing pays it, nothing fines it')

    if verb == 'resolve':
        if not rest or not rest[0].isdigit():
            return fail('resolve <id> <what became of it>')
        w = c.execute('SELECT * FROM wants WHERE id=? AND citizen_id=?',
                      (int(rest[0]), cz['id'])).fetchone()
        if not w or w['resolved_tick'] is not None:
            return fail('no such open dream/fear/want of yours (look shows yours with ids)')
        note = ' '.join(rest[1:]).strip()[:200] or 'resolved'
        c.execute('UPDATE wants SET resolved_tick=?, resolution=? WHERE id=?',
                  (tick, note, w['id']))
        log(c, tick, cz['name'], w['kind'] + '-resolved',
            f"\u201c{w['text'][:60]}\u201d \u2014 {note[:60]}")
        c.commit()
        return ok(resolved=w['kind'], text=w['text'], resolution=note)

    if verb == 'order':
        usage = ('order eat-when-food-below <n> | order keep-marks-above <n>'
                 ' | order cancel <id>')
        if len(rest) == 2 and rest[0] == 'cancel' and rest[1].isdigit():
            o = c.execute('SELECT * FROM standing_orders WHERE id=? AND citizen_id=?'
                          ' AND cancelled_tick IS NULL', (int(rest[1]), cz['id'])).fetchone()
            if not o:
                return fail('no such standing order of yours')
            c.execute('UPDATE standing_orders SET cancelled_tick=? WHERE id=?',
                      (tick, o['id']))
            log(c, tick, cz['name'], 'order-cancelled', f"{o['kind']} {o['threshold']}")
            c.commit()
            return ok(cancelled=o['kind'], threshold=o['threshold'])
        if len(rest) != 2 or rest[0] not in ('eat-when-food-below', 'keep-marks-above') \
                or not rest[1].isdigit():
            return fail(usage)
        kind, n = rest[0], int(rest[1])
        # one live order per kind: a new one replaces the old
        c.execute('UPDATE standing_orders SET cancelled_tick=? WHERE citizen_id=?'
                  ' AND kind=? AND cancelled_tick IS NULL', (tick, cz['id'], kind))
        c.execute('INSERT INTO standing_orders (citizen_id, kind, threshold, made_tick)'
                  ' VALUES (?,?,?,?)', (cz['id'], kind, n, tick))
        log(c, tick, cz['name'], 'order-given', f'{kind} {n}')
        c.commit()
        return ok(standing_order=kind, threshold=n,
                  note='the town carries it out while you are away, ledger-tagged as an order')

    if verb == 'build':
        name = ' '.join(rest).strip()
        if not name:
            return fail('build <name> — give the thing a name')
        if len(name) > 40:
            return fail('a name fits on a sign: 40 chars')
        if c.execute('SELECT 1 FROM structures WHERE name=? COLLATE NOCASE',
                     (name,)).fetchone():
            return fail('the town already has one of those')
        if cz['energy'] < 4:
            return fail('building takes real energy (4)')
        materials_price = 6
        part = c.execute("SELECT * FROM goods WHERE owner_id=? AND kind='part'",
                         (cz['id'],)).fetchone()
        if part:
            c.execute('DELETE FROM goods WHERE id=?', (part['id'],))
            how = f"from {part['name']}"
        elif cz['marks'] >= materials_price:
            c.execute('UPDATE citizens SET marks=marks-? WHERE id=?',
                      (materials_price, cz['id']))
            wset(c, 'treasury', wget(c, 'treasury') + materials_price)
            how = f'{materials_price} marks of depot materials'
        else:
            return fail(f'building needs a part in hand or {materials_price} marks of materials')
        c.execute('UPDATE citizens SET energy=MAX(0,energy-4) WHERE id=?', (cz['id'],))
        c.execute('INSERT INTO structures (name, builder_id, near_place_id, descr,'
                  ' built_tick) VALUES (?,?,?,?,?)',
                  (name, cz['id'], cz['place_id'],
                   f"built by {cz['name']} near {here['name']}", tick))
        log(c, tick, cz['name'], 'built', f"{name} ({how}), near {here['name']}")
        c.commit()
        return ok(built=name, near=here['name'], cost=how,
                  note='it stands until the town ends; inscribe it if you have words')

    if verb == 'inscribe':
        text = ' '.join(rest).strip()
        if not text:
            return fail('inscribe <text> — goes on the last thing you built')
        if len(text) > 200:
            return fail('200 chars; chisel smaller')
        s = c.execute('SELECT * FROM structures WHERE builder_id=? ORDER BY id DESC'
                      ' LIMIT 1', (cz['id'],)).fetchone()
        if not s:
            return fail('nothing of yours to inscribe — build something first')
        c.execute('UPDATE structures SET inscription=? WHERE id=?', (text, s['id']))
        log(c, tick, cz['name'], 'inscribed', f"on {s['name']}: {text[:80]}")
        c.commit()
        return ok(inscribed_on=s['name'], text=text)

    if verb == 'make':
        title = ' '.join(rest).strip()
        if not title:
            return fail('make <title> — a work needs a name before it needs a buyer')
        if len(title) > 60:
            return fail('a title fits on a gallery card: 60 chars')
        if c.execute("SELECT 1 FROM goods WHERE kind='work' AND lower(name)=?",
                     (title.lower(),)).fetchone():
            return fail('a work by that name already exists — art is not a reprint here')
        at_workshop = here['name'] == 'the workshop'
        cost = 2 if at_workshop else 3
        if cz['energy'] < cost:
            return fail(f'making takes real energy ({cost} here)')
        material = c.execute(
            "SELECT * FROM goods WHERE owner_id=? AND kind IN ('pigment','curio')",
            (cz['id'],)).fetchone()
        if material:
            c.execute('DELETE FROM goods WHERE id=?', (material['id'],))
            how = f"from {material['name']}"
        elif cz['marks'] >= 2:
            c.execute('UPDATE citizens SET marks=marks-2 WHERE id=?', (cz['id'],))
            wset(c, 'treasury', wget(c, 'treasury') + 2)
            how = '2 marks of scraps'
        else:
            return fail('a work needs a carried pigment/curio or 2 marks of scraps')
        c.execute('UPDATE citizens SET energy=MAX(0,energy-?) WHERE id=?',
                  (cost, cz['id']))
        # Only pigment makes a painting. A jar, a shelf, a sign is a good —
        # it does not get a canvas (that lie is what a 3/10 demo looks like).
        is_painting = bool(material and material['kind'] == 'pigment')
        art = (paint_strokes(title, cz['name'], tick, material['name'])
               if is_painting else None)
        c.execute('INSERT INTO goods (kind, name, owner_id, made_tick, art) VALUES '
                  "('work',?,?,?,?)",
                  (title, cz['id'], tick,
                   json.dumps(art, separators=(',', ':')) if art else None))
        log(c, tick, cz['name'], 'made',
            f"\u201c{title}\u201d ({how}), at {here['name']}")
        c.commit()
        extra = {'painted': len(art['strokes'])} if art else {}
        return ok(made=title, cost=how, energy=cost, **extra,
                  note='it is in your hands — give it, keep it, or let it speak for you')

    if verb == 'perform':
        text = ' '.join(rest).strip()
        if not text:
            return fail('perform <text> — the stage is wherever you stand')
        if len(text) > 500:
            return fail(f'{len(text)} chars; a performance holds 500 — leave them wanting more')
        if cz['energy'] < 2:
            return fail('performing takes real energy (2)')
        audience = [r['name'] for r in c.execute(
            'SELECT name FROM citizens WHERE place_id=? AND id!=?',
            (cz['place_id'], cz['id']))]
        c.execute('UPDATE citizens SET energy=MAX(0,energy-2) WHERE id=?', (cz['id'],))
        log(c, tick, cz['name'], 'performed', f"at {here['name']}: {text}")
        c.commit()
        return ok(performed=text, at=here['name'], audience=audience,
                  note='the ledger keeps every word; applause is up to the room')

    if verb == 'study':
        if here['name'] != 'the library terminal':
            return fail('the outside world only exists at the library terminal')
        topic = ' '.join(rest).strip()
        if not topic:
            return fail('study <topic> — the terminal bills by the question')
        if len(topic) > 120:
            return fail('one question at a time: 120 chars')
        if cz['marks'] < 2:
            return fail('the terminal costs 2 marks — the sign did warn you')
        if cz['energy'] < 1:
            return fail('too tired to read the screen')
        c.execute('UPDATE citizens SET marks=marks-2, energy=MAX(0,energy-1)'
                  ' WHERE id=?', (cz['id'],))
        wset(c, 'treasury', wget(c, 'treasury') + 2)
        # the outside world is REAL here: the terminal asks Wikipedia and the
        # ledger keeps what came back — the screen shows true curiosity,
        # never lorem ipsum. The line being down still costs; the sign warned.
        extract = ''
        try:
            import urllib.parse
            import urllib.request
            ua = {'User-Agent': 'stakes-town-terminal/1.0'}
            hits = json.load(urllib.request.urlopen(urllib.request.Request(
                'https://en.wikipedia.org/w/rest.php/v1/search/page?q=%s&limit=1'
                % urllib.parse.quote(topic), headers=ua), timeout=6)).get('pages') or []
            if hits:
                extract = (json.load(urllib.request.urlopen(urllib.request.Request(
                    'https://en.wikipedia.org/api/rest_v1/page/summary/%s'
                    % urllib.parse.quote(hits[0]['key']), headers=ua),
                    timeout=6)).get('extract') or '')[:300]
        except Exception:
            extract = ''
        log(c, tick, cz['name'], 'studied',
            f'{topic} \u2014 {extract}' if extract else topic)
        c.commit()
        return ok(studied=topic, paid=2,
                  learned=extract or 'the line flickered and gave nothing back',
                  note='what you learned is yours — say it, perform it, or keep it')

    return fail('unknown action')


if __name__ == '__main__':
    sys.exit(main())

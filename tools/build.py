#!/usr/bin/env python3
"""Zet een ruwe export van de agenda van info@ om naar events.json voor de website.

Invoer (NIET in deze repo bewaren): JSON-lijst van events met velden
  subject, start, end (ISO, lokale tijd Brussel, all-day = 00:00 tot 00:00 volgende dag),
  isAllDay, categories (lijst), body (platte tekst).
Uitvoer: events.json met ENKEL wat publiek mag:
  days: { "YYYY-MM-DD": "bezet" | "optie" }
  events: [ {date, start, end, name, url, photo, text} ]  (enkel bevestigd + Publiek tonen: ja)
Regels:
  - Telt enkel als zaalboeking: categorie die begint met 01-05, of helemaal geen categorie.
    Andere categorieën (VERLOF, To Do, Werkmannen, 10 Verlof personeel, ...) worden genegeerd.
    Ook genegeerd: onderwerp met SJABLOON en lege "Nieuwe gebeurtenis".
  - Bevestigd = categorie 03 contract getekend of 04/05 (geld ontvangen, ...).
    Alle dagen van het blok (ook op- en afbouw) = "bezet".
  - Anders (01 OPTIE, 02 contract doorgestuurd, geen categorie) = "optie": dag blijft open, met "vraag even na".
  - Publiek event: uit het blok === WEBSITE === (Publiek tonen: ja, Naam op website, Event start, Event einde,
    Website, Foto, Korte tekst). Enkel de uren tussen Event start en Event einde worden getoond.
  - Niets uit === AFSPRAKEN MET HUURDER === of de rest van de notities komt in de uitvoer.
"""
import json, re, sys, datetime as dt

def d(s): return dt.datetime.fromisoformat(s[:19])

def plain(body):
    import html
    b = body or ''
    if '<' in b:
        b = re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', '', b)
        b = re.sub(r'(?i)<br\s*/?>|</(div|p|li|tr|h\d)>', '\n', b)
        b = html.unescape(re.sub(r'<[^>]+>', '', b)).replace('\xa0', ' ')
    return b

def parse_web(body):
    body = plain(body)
    m = re.search(r'===\s*WEBSITE\s*===(.*?)(===|$)', body or '', re.S | re.I)
    if not m: return {}
    out = {}
    for line in m.group(1).splitlines():
        if ':' in line:
            k, v = line.split(':', 1); out[k.strip().lower()] = v.strip()
    return out

def when(s):
    m = re.match(r'(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2})[:u.h](\d{2})', s or '')
    if not m: return None
    D, M, Y, h, mi = map(int, m.groups()); return dt.datetime(Y, M, D, h, mi)

def safe_url(u):
    u = (u or '').strip()
    return u if re.match(r'^https://[^\s<>"]+$', u) and 'sharepoint.com' not in u else ''

def main(src, dst):
    raw = json.load(open(src, encoding='utf-8'))
    today = dt.date.today()
    days, events = {}, []
    for e in raw:
        subj = e.get('subject') or ''
        cats = e.get('categories') or []
        if 'SJABLOON' in subj.upper() or subj.strip().lower() == 'nieuwe gebeurtenis': continue
        hall = [c for c in cats if re.match(r'^0[1-5]\b', c)]
        if cats and not hall: continue
        confirmed = any(re.match(r'^0[3-5]\b', c) for c in hall)
        s, en = d(e['start']), d(e['end'])
        last = (en - dt.timedelta(seconds=1)).date() if (e.get('isAllDay') or en.time() == dt.time(0)) else en.date()
        day = s.date()
        while day <= last:
            if day >= today:
                k = day.isoformat()
                if confirmed: days[k] = 'bezet'
                elif days.get(k) != 'bezet': days[k] = 'optie'
            day += dt.timedelta(days=1)
        if confirmed:
            w = parse_web(e.get('body'))
            if w.get('publiek tonen', '').lower().startswith('ja') and w.get('naam op website'):
                a, b = when(w.get('event start')), when(w.get('event einde'))
                if a and a.date() >= today:
                    events.append({'date': a.date().isoformat(), 'start': a.strftime('%H:%M'), 'end': b.strftime('%H:%M') if b else '',
                                   'endDate': b.date().isoformat() if b else '', 'name': w['naam op website'][:80],
                                   'url': safe_url(w.get('website')), 'photo': safe_url(w.get('foto')), 'text': (w.get('korte tekst') or '')[:240]})
    events.sort(key=lambda x: x['date'])
    out = {'updated': dt.datetime.now().strftime('%Y-%m-%dT%H:%M'), 'days': dict(sorted(days.items())), 'events': events}
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"{len(days)} dagen, {len(events)} publieke events")

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'events.json')

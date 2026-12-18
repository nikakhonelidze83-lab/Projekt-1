"""Kraken Spielgeld-Bot (Paper Trading, KEIN echtes Geld).
Strategie: Trendfilter auf Tageskerzen - Coin halten, solange der letzte abgeschlossene Tagesschluss
ueber dem 100-Tage-Durchschnitt liegt, sonst in Euro (Cash). Gebuehr 0,4 % pro Kauf/Verkauf (Annahme).
Aufruf: python3 bot.py state.json neuer_state.json (state.json darf fehlen -> Start mit 1000 EUR)
Nutzt nur die oeffentliche Kraken-API (Kurse), braucht keinen Login und handelt nie echt."""
import json, sys, urllib.request, datetime, os

PAIRS = {'BTC': 'XBTEUR', 'ETH': 'ETHEUR'}
FEE = 0.004
SMA = 100
START = 1000.0


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'paperbot'})
    return json.load(urllib.request.urlopen(req, timeout=30))


def daily(pair):
    d = get(f'https://api.kraken.com/0/public/OHLC?pair={pair}&interval=1440')
    k = [x for x in d['result'] if x != 'last'][0]
    rows = d['result'][k][:-1]  # letzte (laufende) Kerze weglassen
    return [(int(r[0]), float(r[4])) for r in rows]


def ticker(pair):
    d = get(f'https://api.kraken.com/0/public/Ticker?pair={pair}')
    k = list(d['result'])[0]
    return float(d['result'][k]['c'][0])


src = sys.argv[1] if len(sys.argv) > 1 else None
st = json.load(open(src)) if src and os.path.exists(src) else {
    'start': str(datetime.date.today()), 'cash': {c: START / 2 for c in PAIRS}, 'coins': {c: 0.0 for c in PAIRS},
    'start_price': {}, 'trades': [], 'history': []}
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
rep = []
tot = 0
tot_bh = 0
for c, p in PAIRS.items():
    closes = [x[1] for x in daily(p)]
    last = closes[-1]
    sma = sum(closes[-SMA:]) / SMA
    px = ticker(p)
    st['start_price'].setdefault(c, px)
    want = last > sma
    have = st['coins'][c] > 0
    act = 'halten' if have else 'warten'
    if want and not have:
        q = st['cash'][c] * (1 - FEE) / px
        st['coins'][c] = q
        st['trades'].append({'t': now, 'coin': c, 'art': 'KAUF', 'preis': px, 'menge': q, 'euro': st['cash'][c]})
        st['cash'][c] = 0
        act = 'KAUF'
    elif not want and have:
        e = st['coins'][c] * px * (1 - FEE)
        st['trades'].append({'t': now, 'coin': c, 'art': 'VERKAUF', 'preis': px, 'menge': st['coins'][c], 'euro': e})
        st['cash'][c] = e
        st['coins'][c] = 0
        act = 'VERKAUF'
    val = st['cash'][c] + st['coins'][c] * px
    bh = START / 2 * px / st['start_price'][c]
    tot += val
    tot_bh += bh
    rep.append(f"{c}: Kurs {px:,.0f} € | 100-Tage-Schnitt {sma:,.0f} € | Trend {'↑' if want else '↓'} | Aktion: {act} | Wert {val:,.2f} €")
st['history'].append({'t': now, 'wert': round(tot, 2), 'kaufen_halten': round(tot_bh, 2)})
json.dump(st, open(sys.argv[2], 'w'), indent=1, ensure_ascii=False)
print('\n'.join(rep))
print(f"GESAMT Bot: {tot:,.2f} € ({(tot / START - 1) * 100:+.1f} %) | Vergleich Kaufen&Halten: {tot_bh:,.2f} € "
      f"({(tot_bh / START - 1) * 100:+.1f} %) | Start {st['start']} mit {START:.0f} € Spielgeld | Trades bisher: {len(st['trades'])}")

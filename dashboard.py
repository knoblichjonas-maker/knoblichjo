#!/usr/bin/env python3
"""Create a private GitHub Markdown dashboard from the existing StockBot account.
Read-only database access; no network, orders, or extra Python dependencies.
Run from the repository root after stockbot.py once.
"""
import csv
import json
import sqlite3
from pathlib import Path
from html import escape

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'paper_output'
NAMES = {'SAP.DE':'SAP', 'SIE.DE':'Siemens', 'ALV.DE':'Allianz',
         'DTE.DE':'Deutsche Telekom', 'BAS.DE':'BASF'}


def number(v, digits=2):
    return f'{float(v):,.{digits}f}'.translate(str.maketrans({',':'.','.':','}))


def euro(v):
    return number(v) + ' €'


def chart(points, path):
    vals = [v for _, v in points]
    low, high = min(vals), max(vals)
    pad = max(5, (high-low)*.12)
    low, high = low-pad, high+pad
    w, h = 680, 300
    left, right, top, bottom = 85, 650, 32, 247
    def x(i): return (left+right)/2 if len(vals)==1 else left+(right-left)*i/(len(vals)-1)
    def y(v): return bottom-(v-low)/(high-low)*(bottom-top)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
             '<rect width="100%" height="100%" rx="14" fill="#101827"/>',
             '<g font-family="Arial,sans-serif" font-size="15" fill="#cbd5e1">']
    for i in range(5):
        v = low+(high-low)*i/4; yy=y(v)
        parts += [f'<path d="M{left} {yy:.2f}H{right}" stroke="#344155" stroke-dasharray="4 5"/>',
                  f'<text x="{left-9}" y="{yy+5:.2f}" text-anchor="end">{escape(number(v))}</text>']
    if len(vals)>1:
        coords=' '.join(f'{x(i):.2f},{y(v):.2f}' for i,v in enumerate(vals))
        color='#4ade80' if vals[-1]>=vals[0] else '#fb7185'
        parts.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round"/>')
    else:
        color='#4ade80'
    parts.append(f'<circle cx="{x(len(vals)-1):.2f}" cy="{y(vals[-1]):.2f}" r="5" fill="{color}"/>')
    if len(vals)==1:
        parts.append(f'<text x="{x(0):.2f}" y="280" text-anchor="middle">{escape(points[0][0])}</text>')
    else:
        parts += [f'<text x="{left}" y="280">{escape(points[0][0])}</text>', f'<text x="{right}" y="280" text-anchor="end">{escape(points[-1][0])}</text>']
    parts.append('</g></svg>')
    path.write_text('\n'.join(parts), encoding='utf-8')


def main():
    s=json.loads((OUT/'summary.json').read_text(encoding='utf-8'))
    with sqlite3.connect((ROOT/'paper.sqlite3').as_uri()+'?mode=ro', uri=True) as db:
        row=db.execute('SELECT state FROM paper WHERE id=1').fetchone()
    if row is None:
        raise RuntimeError('Kein Testkonto vorhanden.')
    state=json.loads(row[0]); pos=state['positions']
    if len(pos)!=s['open_positions'] or state['last']!=s['last']:
        raise RuntimeError('Kontodaten stimmen nicht überein.')
    with (OUT/'equity.csv').open(encoding='utf-8-sig',newline='') as f:
        curve=list(csv.DictReader(f))
    with (OUT/'trades.csv').open(encoding='utf-8-sig',newline='') as f:
        trades=list(csv.DictReader(f))
    if len(trades)!=s['orders']:
        raise RuntimeError('Handelsverlauf stimmt nicht mit Kontodaten überein.')
    start=float(s['start_eur']); equity=float(s['equity_eur']); cash=float(s['cash_eur'])
    points=[('Start',start)]+[(r['date'],float(r['equity'])) for r in curve]
    chart(points, OUT/'kapital.svg')
    lines=['# StockBot · Mein Testkonto','', '> **Nur Simulation. Kein Echtgeldhandel.**', '',
           f'## {euro(equity)}', '', f'**Gewinn / Verlust:** {euro(equity-start)} ({number(s["return_pct"])} %)', '',
           f'Letzter verarbeiteter Kursstand: **{s["last"]}**. Kein Live-Kurs.', '',
           '| Kennzahl | Wert |','|---|---:|',
           f'| Startkapital | {euro(start)} |', f'| Guthaben | {euro(cash)} |',
           f'| Positionswert gesamt | {euro(equity-cash)} |',
           f'| Offene Positionen | {s["open_positions"]} |', f'| Orders (Käufe + Verkäufe) | {s["orders"]} |',
           f'| Max. Kapitalrückgang | {number(s["max_drawdown_pct"])} % |',
           f'| Handelssperre | {"Aktiv" if s["halted"] else "Nicht aktiv"} |', '',
           '## Kapitalentwicklung','', '![Kapitalentwicklung in Euro](kapital.svg)','',
           'Darstellung gespeicherter Tageswerte, keine Prognose.', '', '## Aktien im Testportfolio','',
           '| Aktie | Stückzahl | Einstieg je Stück |','|---|---:|---:|']
    for ticker,name in NAMES.items():
        p=pos.get(ticker)
        lines.append(f'| {name} | {number(p["qty"],6) if p else "–"} | {euro(p["entry"]) if p else "Keine Position"} |')
    lines += ['', 'Einzelne aktuelle Positionswerte sind im vorhandenen Bot nicht gespeichert.', '', '## Letzte Orders', '']
    if not trades:
        lines.append('Noch keine simulierten Orders ausgeführt.')
    else:
        for t in reversed(trades[-15:]):
            lines += [f'- **{t["date"]} · {NAMES.get(t["symbol"],t["symbol"])} · {"Kauf" if t["side"]=="BUY" else "Verkauf"}**: {number(t["qty"],6)} Stück zu {euro(t["price"])}; Gebühr {euro(t["fee"])}. {t["reason"]}.']
    lines += ['', '[Vollständiger Handelsverlauf](trades.csv) · [Tageswerte](equity.csv) · [Kontodaten](summary.json)', '',
              'Automatische Aktualisierung bei erfolgreichem Bot-Durchlauf. Zeitplan Mo–Fr 19:23 UTC; Verzögerungen möglich.', '']
    (OUT/'dashboard.md').write_text('\n'.join(lines), encoding='utf-8')
    print('Dashboard erstellt: paper_output/dashboard.md')

if __name__=='__main__':
    main()

# BedFinder

A small tool that helps a family in an emergency find which hospital
has a bed, ICU space or oxygen — before they set off.

## The problem

In an emergency, families in Nigeria often phone hospital after
hospital asking the same question: "Do you have a bed?" There is no
public, live list of bed availability to check first, so people lose
precious time driving to hospitals that are already full.

This tool shows how such a search would work: pick the bed type you
need (general ward, ICU, or oxygen-supported bed), how far you can
travel, and whether oxygen is required, and it ranks the hospitals
in range with a clear verdict for each — AVAILABLE, NO OXYGEN, or
FULL — and explains every finding.

## What it checks

| Check | Why it matters |
| --- | --- |
| Bed type | General ward, ICU, or oxygen-supported bed — each hospital reports free beds of each type |
| Distance | Only hospitals within the maximum distance are listed; the rest are counted, not hidden silently |
| Oxygen | If oxygen is required, a hospital with beds but no oxygen cylinders gets a NO OXYGEN verdict instead of AVAILABLE |

Ranking is transparent: **score = (beds of the requested type × 5)
− distance in km**, plus 10 when oxygen is available and needed,
minus 25 when oxygen is needed but the hospital has none. A hospital
with no bed of the requested type always ranks below every hospital
that has one. Among available hospitals, more beds and a shorter
distance rank higher.

Verdicts:

- **AVAILABLE** — a bed of the requested type is free (and oxygen is
  in stock if it was asked for).
- **NO OXYGEN** — a bed is free, but oxygen was requested and the
  hospital has no oxygen cylinders in stock.
- **FULL** — no bed of the requested type is free.

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/bedfinder.git
cd bedfinder
```

## Run

**Command line — the built-in DEMO example (ICU bed within 20 km, oxygen required):**

```bash
python cli.py --example
```

**Command line — your own search:**

```bash
python cli.py --bed-type icu --distance 20 --oxygen
python cli.py --bed-type general --distance 50
python cli.py --bed-type oxygen --distance 100 --oxygen
```

**Command line — interactive (prompts for everything):**

```bash
python cli.py
```

**Command line — JSON output:**

```bash
python cli.py --example --json
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8008
```

## Example

```bash
$ python cli.py --example

Bed needed: ICU bed — within 20 km, with oxygen required (DEMO data)
================================================================

[AVAILABLE] Unity Care Hospital (DEMO) — Keffi, 3 km away
  Beds of this type free: 2 | ICU beds: 2 | General beds: 12 | Oxygen beds: 4 | Oxygen cylinders: 18
  Score: 17 — 2 icu bed(s) free at Unity Care Hospital (DEMO) (DEMO data). Oxygen in stock: 18 cylinder(s).

[AVAILABLE] Sunrise Medical Centre (DEMO) — Keffi, 7 km away
  Beds of this type free: 1 | ICU beds: 1 | General beds: 0 | Oxygen beds: 2 | Oxygen cylinders: 6
  Score: 8 — 1 icu bed(s) free at Sunrise Medical Centre (DEMO) (DEMO data). Oxygen in stock: 6 cylinder(s).

[FULL] Greenfield Health Centre (DEMO) — Keffi, 12 km away
  Beds of this type free: 0 | ICU beds: 0 | General beds: 0 | Oxygen beds: 0 | Oxygen cylinders: 2
  Score: -62 — No icu bed free at Greenfield Health Centre (DEMO) (DEMO data) — 0 available.

2 of 3 hospital(s) in range have a bed available; 1 in range are full; 5 DEMO hospital(s) are beyond the distance limit.

What to do:
  - This is DEMO data — these hospitals are fictional and the bed counts are made up. It cannot confirm a real bed.
  - In a real emergency, phone the hospital first and confirm a bed, ICU space or oxygen before travelling.
  - If no hospital has a bed, widen the distance and phone the nearest hospitals directly.
```

All hospital names, bed counts and distances in the examples are
fictional DEMO data. No real hospital is named.

## Project structure

```
bedfinder/
├── checker.py             # search engine (all logic lives here)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8008)
├── tests/
│   └── test_checker.py
├── requirements.txt       # empty — standard library only
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **There is no live hospital data source for this.** No public
  registry, API or government system publishes real-time bed, ICU
  or oxygen availability for Nigerian hospitals, so this tool cannot
  query one. It searches only its own built-in list.
- **All data is fictional DEMO data.** The eight hospitals, their
  names, bed counts, oxygen cylinders and distances were invented
  for this project so the search and ranking logic can be
  demonstrated and tested. No real hospital, person or organisation
  is named anywhere in this project.
- **It cannot confirm a real bed.** An AVAILABLE verdict here means
  "available in the fictional demo data", nothing more. Bed
  availability changes minute by minute, and only the hospital
  itself knows whether a bed is actually free.
- **It cannot book, reserve or hold a bed**, and it cannot phone a
  hospital for you. In a real emergency, phone the hospital first
  and confirm a bed, ICU space or oxygen before travelling.
- **Distances are demo figures**, not measured routes — they do not
  account for traffic, road conditions or how long the journey
  actually takes.

## Notes and limits

- The ranking score is a simple, explained formula (beds × 5, minus
  distance, with an oxygen bonus/penalty) — it is a way to order a
  short demo list, not a medical triage decision. In a real
  emergency, the nearest hospital with a confirmed bed matters more
  than any score.
- Everything runs locally. Nothing you enter is sent anywhere.

## License

MIT — see [LICENSE](LICENSE).

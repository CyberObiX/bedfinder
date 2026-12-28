"""Web UI for BedFinder (standard library only).

Run:
    python app.py            # serves on http://127.0.0.1:8008
    python app.py --port 8080

Everything runs locally; nothing you enter is sent anywhere. All
hospital data is fictional DEMO data — this tool does not query any
real hospital, and a result here cannot confirm a real bed. In a
real emergency, phone the hospital first.
"""

from __future__ import annotations

import argparse
import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from checker import BED_TYPE_LABELS, BED_TYPES, search_hospitals

FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>BedFinder — hospital bed search (DEMO)</title>
<style>
body {{ font-family: sans-serif; max-width: 720px; margin: 2em auto; padding: 0 1em; }}
label {{ display: block; margin-top: 1em; font-weight: bold; }}
input[type=text], select {{ width: 100%; padding: 0.5em; margin-top: 0.25em; }}
button {{ margin-top: 1em; padding: 0.6em 1.2em; font-size: 1em; }}
li {{ margin-bottom: 0.5em; }}
.demo {{ background: #fff3cd; border: 1px solid #e6c200; padding: 0.75em; }}
.verdict {{ font-weight: bold; }}
.available {{ color: #1a7f37; }}
.full {{ color: #b3261e; }}
.nooxygen {{ color: #9a6700; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1em; }}
th, td {{ border: 1px solid #ccc; padding: 0.4em 0.6em; text-align: left; }}
</style></head>
<body>
<h1>BedFinder</h1>
<p>Find which hospital has a bed, ICU space or oxygen in an
emergency. Pick the bed type, how far you can travel, and whether
oxygen is needed. Everything runs on this computer — nothing you
enter leaves it.</p>
<p class="demo"><b>DEMO DATA WARNING:</b> every hospital listed here
is fictional and every bed count is made up, for demonstration only.
There is no live hospital data source behind this tool. It
<b>cannot</b> confirm a real bed — in a real emergency, always phone
the hospital first.</p>
<form method="post" action="/">
  <label>Bed type needed
    <select name="bed_type">
      {options}
    </select></label>
  <label>Maximum distance in km
    <input type="text" name="distance" value="{distance}"></label>
  <label><input type="checkbox" name="oxygen" value="yes" {oxygen_checked}>
    Oxygen is required</label>
  <button type="submit">Search for a bed</button>
</form>
{result}
</body></html>
"""

RESULT_HTML = """<hr>
<h2>Results — {label} within {distance:g} km{oxy}</h2>
<p>{summary}</p>
<table>
<tr><th>Hospital (DEMO)</th><th>Area</th><th>Distance</th>
<th>Beds of this type</th><th>ICU</th><th>Oxygen beds</th>
<th>Oxygen cylinders</th><th>Verdict</th></tr>
{rows}
</table>
<h2>What to do</h2>
<ul>{advice}</ul>
"""

ROW_HTML = """<tr><td>{name}</td><td>{area}</td><td>{distance:g} km</td>
<td>{beds}</td><td>{icu}</td><td>{oxy_beds}</td><td>{cylinders}</td>
<td class="verdict {css}">{verdict}</td></tr>
"""

VERDICT_CSS = {
    "AVAILABLE": "available",
    "NO OXYGEN": "nooxygen",
    "FULL": "full",
}


def _render_result(result) -> str:
    label = BED_TYPE_LABELS[result.bed_type]
    oxy = ", oxygen required" if result.needs_oxygen else ""
    if not result.results:
        summary = ("No DEMO hospital is within that distance. "
                   "Try a larger maximum distance.")
    else:
        summary = (
            f"{len(result.available)} of {len(result.results)} "
            f"hospital(s) in range have a bed available; "
            f"{result.full_in_range} in range are full; "
            f"{result.excluded_out_of_range} DEMO hospital(s) are "
            f"beyond the distance limit."
        )
    rows = "".join(
        ROW_HTML.format(
            name=html.escape(item.hospital.name),
            area=html.escape(item.hospital.area),
            distance=item.hospital.distance_km,
            beds=item.beds_available,
            icu=item.hospital.icu_beds,
            oxy_beds=item.hospital.oxygen_beds,
            cylinders=item.hospital.oxygen_cylinders,
            verdict=html.escape(item.verdict),
            css=VERDICT_CSS[item.verdict],
        )
        for item in result.results
    )
    advice = "".join(
        f"<li>{html.escape(a)}</li>" for a in result.advice
    )
    return RESULT_HTML.format(
        label=html.escape(label),
        distance=result.max_distance_km,
        oxy=html.escape(oxy),
        summary=html.escape(summary),
        rows=rows,
        advice=advice,
    )


def _bed_type_options(selected: str) -> str:
    rows = []
    for key in BED_TYPES:
        sel = "selected" if key == selected else ""
        rows.append(
            f'<option value="{key}" {sel}>'
            f"{html.escape(BED_TYPE_LABELS[key])}</option>"
        )
    return "\n".join(rows)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _page(self, bed_type="icu", distance="20", oxygen=False,
              result="") -> str:
        return FORM_HTML.format(
            options=_bed_type_options(bed_type),
            distance=html.escape(distance),
            oxygen_checked="checked" if oxygen else "",
            result=result,
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        self._send(self._page())

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        fields = urllib.parse.parse_qs(
            self.rfile.read(length).decode("utf-8", "replace"))

        def get(name: str) -> str:
            return fields.get(name, [""])[0].strip()

        bed_type = get("bed_type") or "general"
        distance_text = get("distance") or "50"
        oxygen = "oxygen" in fields
        try:
            distance = float(distance_text)
            result = search_hospitals(bed_type, distance,
                                      needs_oxygen=oxygen)
            rendered = _render_result(result)
        except ValueError as exc:
            rendered = (
                "<hr><p><b>Error:</b> "
                f"{html.escape(str(exc))}</p>"
                "<p>Check the bed type and distance and try again.</p>"
            )
        self._send(self._page(
            bed_type=bed_type,
            distance=distance_text,
            oxygen=oxygen,
            result=rendered,
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description="BedFinder web UI")
    parser.add_argument("--port", type=int, default=8008)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port} — press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()

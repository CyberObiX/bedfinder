"""Command-line interface for BedFinder.

Usage:
    python cli.py --example
    python cli.py --bed-type icu --distance 20 --oxygen
    python cli.py --bed-type general --distance 50
    python cli.py --interactive
    python cli.py --example --json

Run without arguments to be prompted interactively.

All hospital data is fictional DEMO data. This tool does not query
any real hospital or bed-availability system, and a result here
cannot confirm a real bed — always phone the hospital first.
"""

from __future__ import annotations

import argparse
import json
import sys

from checker import (
    BED_TYPE_LABELS,
    BED_TYPES,
    SearchResult,
    normalise_bed_type,
    search_hospitals,
)


def _print_result(result: SearchResult) -> None:
    label = BED_TYPE_LABELS[result.bed_type]
    oxygen = "with oxygen required" if result.needs_oxygen else \
        "oxygen not required"
    print(f"\nBed needed: {label} — within {result.max_distance_km:g} km, "
          f"{oxygen} (DEMO data)")
    print("=" * 64)
    if not result.results:
        print("No DEMO hospital is within that distance.")
    else:
        for item in result.results:
            h = item.hospital
            print(f"\n[{item.verdict}] {h.name} — {h.area}, "
                  f"{h.distance_km:g} km away")
            print(f"  Beds of this type free: {item.beds_available} "
                  f"| ICU beds: {h.icu_beds} "
                  f"| General beds: {h.general_beds} "
                  f"| Oxygen beds: {h.oxygen_beds} "
                  f"| Oxygen cylinders: {h.oxygen_cylinders}")
            print(f"  Score: {item.score:g} — {item.reason}")
        print(f"\n{len(result.available)} of {len(result.results)} "
              f"hospital(s) in range have a bed available; "
              f"{result.full_in_range} in range are full; "
              f"{result.excluded_out_of_range} DEMO hospital(s) are "
              f"beyond the distance limit.")
    print("\nWhat to do:")
    for tip in result.advice:
        print(f"  - {tip}")


def _result_json(result: SearchResult) -> dict:
    return {
        "bed_type": result.bed_type,
        "bed_type_label": BED_TYPE_LABELS[result.bed_type],
        "max_distance_km": result.max_distance_km,
        "needs_oxygen": result.needs_oxygen,
        "demo": True,
        "total_in_range": result.total_in_range,
        "available_count": len(result.available),
        "full_in_range": result.full_in_range,
        "excluded_out_of_range": result.excluded_out_of_range,
        "results": [
            {
                "name": item.hospital.name,
                "area": item.hospital.area,
                "distance_km": item.hospital.distance_km,
                "general_beds": item.hospital.general_beds,
                "icu_beds": item.hospital.icu_beds,
                "oxygen_beds": item.hospital.oxygen_beds,
                "oxygen_cylinders": item.hospital.oxygen_cylinders,
                "beds_available": item.beds_available,
                "verdict": item.verdict,
                "score": item.score,
                "reason": item.reason,
                "demo": True,
            }
            for item in result.results
        ],
        "advice": result.advice,
    }


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _interactive() -> SearchResult:
    print("What kind of bed is needed? (DEMO data — fictional "
          "hospitals only)\n")
    print("  1. General ward bed")
    print("  2. ICU bed")
    print("  3. Oxygen-supported bed")
    choice = _ask("Choose 1, 2 or 3 (or type the bed type): ").lower()
    mapping = {"1": "general", "2": "icu", "3": "oxygen"}
    bed_type = mapping.get(choice, choice)
    try:
        bed_type = normalise_bed_type(bed_type)
    except ValueError as exc:
        print(f"Error: {exc}")
        raise SystemExit(2) from exc
    distance_text = _ask("Maximum distance in km (e.g. 20): ")
    try:
        distance = float(distance_text)
    except ValueError:
        print(f"Error: maximum distance must be a number, "
              f"got {distance_text!r}.")
        raise SystemExit(2) from None
    oxygen = _ask("Is oxygen required? (y/n): ").lower().startswith("y")
    return search_hospitals(bed_type, distance, needs_oxygen=oxygen)


def _example() -> SearchResult:
    """The DEMO example: an ICU bed within 20 km, oxygen required."""
    return search_hospitals("icu", 20, needs_oxygen=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find which DEMO hospital has a bed, ICU space or "
                    "oxygen — fictional data for demonstration only."
    )
    parser.add_argument("--bed-type", choices=BED_TYPES,
                        help="Bed type needed: general, icu or oxygen")
    parser.add_argument("--distance", type=float, default=50,
                        help="Maximum distance in km (default: 50)")
    parser.add_argument("--oxygen", action="store_true",
                        help="Oxygen is required")
    parser.add_argument("--example", action="store_true",
                        help="Run the built-in DEMO example search "
                             "(ICU bed within 20 km, oxygen required)")
    parser.add_argument("--interactive", action="store_true",
                        help="Enter the search details interactively")
    parser.add_argument("--json", action="store_true",
                        help="Print the result as JSON")
    args = parser.parse_args(argv)

    if args.example:
        result = _example()
    elif args.interactive or len(sys.argv) == 1:
        result = _interactive()
    else:
        try:
            result = search_hospitals(
                args.bed_type or "general",
                args.distance,
                needs_oxygen=args.oxygen,
            )
        except ValueError as exc:
            print(f"Error: {exc}")
            return 2

    if args.json:
        print(json.dumps(_result_json(result), indent=2))
    else:
        _print_result(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

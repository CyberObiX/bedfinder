"""BedFinder — core search for hospital bed availability (DEMO data).

What this tool does:
  1. Searches a built-in DEMO list of fictional hospitals for a bed
     of the type needed (general ward, ICU, or oxygen-supported bed).
  2. Filters by maximum distance in kilometres and, optionally, by
     whether oxygen is required.
  3. Ranks the hospitals in range and gives each one a clear
     availability verdict.

What it does NOT do: there is no live hospital data source for bed
availability in Nigeria, and this tool does not contact any hospital,
registry or government system. Every hospital in the built-in list
is fictional and labelled DEMO. A result here cannot confirm that a
real bed exists. In a real emergency, phone the hospital first.

Ranking (explained in full in ``score_hospital``):
  score = (beds of the requested type x 5) - distance in km
          + 10 if oxygen is available when it is needed
          - 25 if oxygen is needed but the hospital has none
  Hospitals with no bed of the requested type score below every
  hospital that has one, so available beds always rank first; among
  available hospitals, more beds and a shorter distance rank higher.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Bed types
# ---------------------------------------------------------------------------

BED_TYPES = ("general", "icu", "oxygen")

BED_TYPE_LABELS = {
    "general": "General ward bed",
    "icu": "ICU bed",
    "oxygen": "Oxygen-supported bed",
}

# Free-text spellings the user may type, mapped to a canonical key.
BED_TYPE_ALIASES = {
    "general": "general",
    "general ward": "general",
    "general ward bed": "general",
    "ward": "general",
    "ward bed": "general",
    "icu": "icu",
    "icu bed": "icu",
    "intensive care": "icu",
    "intensive care unit": "icu",
    "oxygen": "oxygen",
    "oxygen bed": "oxygen",
    "oxygen-supported bed": "oxygen",
    "oxygen supported bed": "oxygen",
}


def normalise_bed_type(value: str | None) -> str:
    """Return the canonical bed-type key for a user-supplied value.

    Raises ValueError for anything that is not a recognised bed type.
    """
    cleaned = str(value or "").strip().lower()
    if cleaned in BED_TYPE_ALIASES:
        return BED_TYPE_ALIASES[cleaned]
    raise ValueError(
        f"Unknown bed type: {value!r}. Choose one of: "
        + ", ".join(BED_TYPES)
        + " (general ward, ICU, or oxygen-supported bed)."
    )


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Hospital:
    """One fictional hospital in the DEMO list."""

    name: str  # always ends with "(DEMO)" — fictional, invented name
    area: str  # town/area the fictional hospital is placed in
    distance_km: float  # distance from the searcher's location (demo)
    general_beds: int  # free general ward beds (demo figures)
    icu_beds: int  # free ICU beds (demo figures)
    oxygen_beds: int  # free oxygen-supported beds (demo figures)
    oxygen_cylinders: int  # oxygen cylinders in stock (demo figures)


@dataclass
class HospitalResult:
    """One hospital in range, with its verdict and ranking score."""

    hospital: Hospital
    beds_available: int  # free beds of the requested type
    verdict: str  # AVAILABLE / NO OXYGEN / FULL
    score: float  # ranking score — higher ranks first
    reason: str  # plain-language explanation of the verdict


@dataclass
class SearchResult:
    """The full result of one bed search."""

    bed_type: str
    max_distance_km: float
    needs_oxygen: bool
    results: list[HospitalResult] = field(default_factory=list)
    excluded_out_of_range: int = 0
    full_in_range: int = 0
    advice: list[str] = field(default_factory=list)

    @property
    def available(self) -> list[HospitalResult]:
        """Results with a bed of the requested type actually free."""
        return [r for r in self.results if r.verdict == "AVAILABLE"]

    @property
    def total_in_range(self) -> int:
        return len(self.results)


# ---------------------------------------------------------------------------
# DEMO hospital list (fictional data)
# ---------------------------------------------------------------------------
# *** DEMO DATA — fictional hospitals for demonstration only. ***
# These hospitals do not exist. Their names were invented for this
# project, their bed counts and distances are made up, and they must
# never be treated as real availability. The towns (Keffi, Abuja,
# Lafia, Makurdi) are real places used only to make the demo feel
# concrete; no real hospital in any of them is named here.

DEMO_HOSPITALS: list[Hospital] = [
    Hospital(
        name="Unity Care Hospital (DEMO)",
        area="Keffi",
        distance_km=3,
        general_beds=12,
        icu_beds=2,
        oxygen_beds=4,
        oxygen_cylinders=18,
    ),
    Hospital(
        name="Sunrise Medical Centre (DEMO)",
        area="Keffi",
        distance_km=7,
        general_beds=0,
        icu_beds=1,
        oxygen_beds=2,
        oxygen_cylinders=6,
    ),
    Hospital(
        name="Greenfield Health Centre (DEMO)",
        area="Keffi",
        distance_km=12,
        general_beds=0,
        icu_beds=0,
        oxygen_beds=0,
        oxygen_cylinders=2,
    ),
    Hospital(
        name="Lifeline Specialist Hospital (DEMO)",
        area="Abuja",
        distance_km=38,
        general_beds=6,
        icu_beds=0,
        oxygen_beds=1,
        oxygen_cylinders=0,
    ),
    Hospital(
        name="Hopewell General Hospital (DEMO)",
        area="Abuja",
        distance_km=45,
        general_beds=25,
        icu_beds=0,
        oxygen_beds=6,
        oxygen_cylinders=20,
    ),
    Hospital(
        name="Graceview Specialist Hospital (DEMO)",
        area="Abuja",
        distance_km=52,
        general_beds=8,
        icu_beds=5,
        oxygen_beds=3,
        oxygen_cylinders=12,
    ),
    Hospital(
        name="New Dawn Clinic (DEMO)",
        area="Lafia",
        distance_km=68,
        general_beds=4,
        icu_beds=0,
        oxygen_beds=0,
        oxygen_cylinders=0,
    ),
    Hospital(
        name="Mercy Gate Hospital (DEMO)",
        area="Makurdi",
        distance_km=120,
        general_beds=15,
        icu_beds=3,
        oxygen_beds=5,
        oxygen_cylinders=9,
    ),
]


def beds_for(hospital: Hospital, bed_type: str) -> int:
    """Free beds of the requested type at one hospital."""
    if bed_type == "general":
        return hospital.general_beds
    if bed_type == "icu":
        return hospital.icu_beds
    if bed_type == "oxygen":
        return hospital.oxygen_beds
    raise ValueError(f"Unknown bed type: {bed_type!r}")


def verdict_for(hospital: Hospital, bed_type: str,
                needs_oxygen: bool) -> tuple[str, str]:
    """Return (verdict, reason) for one hospital.

    AVAILABLE — a bed of the requested type is free, and oxygen is
        available if it was asked for.
    NO OXYGEN — a bed is free, but oxygen was asked for and the
        hospital has no oxygen cylinders in stock.
    FULL — no bed of the requested type is free.
    """
    beds = beds_for(hospital, bed_type)
    label = BED_TYPE_LABELS[bed_type]
    if beds <= 0:
        return "FULL", (
            f"No {label.lower()} free at {hospital.name} "
            f"(DEMO data) — {beds} available."
        )
    if needs_oxygen and hospital.oxygen_cylinders <= 0:
        return "NO OXYGEN", (
            f"{beds} {label.lower()}(s) free at {hospital.name} "
            "(DEMO data), but oxygen was requested and this hospital "
            "has no oxygen cylinders in stock."
        )
    oxygen_note = ""
    if needs_oxygen:
        oxygen_note = (
            f" Oxygen in stock: {hospital.oxygen_cylinders} cylinder(s)."
        )
    return "AVAILABLE", (
        f"{beds} {label.lower()}(s) free at {hospital.name} "
        f"(DEMO data).{oxygen_note}"
    )


def score_hospital(hospital: Hospital, bed_type: str,
                   needs_oxygen: bool) -> float:
    """Ranking score — higher ranks first.

    score = (beds of the requested type x 5) - distance in km
            + 10 if oxygen is available when it is needed
            - 25 if oxygen is needed but the hospital has none
    A hospital with no bed of the requested type scores
    -50 - distance, so it always ranks below every hospital that
    has a bed, however far away that hospital is.
    """
    beds = beds_for(hospital, bed_type)
    if beds <= 0:
        return -50 - hospital.distance_km
    score = beds * 5 - hospital.distance_km
    if needs_oxygen:
        if hospital.oxygen_cylinders > 0:
            score += 10
        else:
            score -= 25
    return score


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


def search_hospitals(bed_type: str, max_distance_km: float = 50,
                     needs_oxygen: bool = False) -> SearchResult:
    """Search the DEMO hospital list for a bed.

    ``bed_type`` is "general", "icu" or "oxygen" (aliases such as
    "general ward" and "ICU bed" are accepted). ``max_distance_km``
    must be zero or more. Results are ranked best first: available
    beds first, then more beds and shorter distance; hospitals in
    range that are full are listed last with a FULL verdict, and
    hospitals beyond the distance limit are counted, not listed.

    Raises ValueError for an unknown bed type or a negative distance.
    """
    key = normalise_bed_type(bed_type)
    try:
        max_distance = float(max_distance_km)
    except (TypeError, ValueError):
        raise ValueError(
            f"Maximum distance must be a number, got {max_distance_km!r}."
        ) from None
    if max_distance < 0:
        raise ValueError(
            f"Maximum distance cannot be negative, got {max_distance_km!r}."
        )

    results: list[HospitalResult] = []
    excluded_out_of_range = 0
    full_in_range = 0
    for hospital in DEMO_HOSPITALS:
        if hospital.distance_km > max_distance:
            excluded_out_of_range += 1
            continue
        beds = beds_for(hospital, key)
        if beds <= 0:
            full_in_range += 1
        verdict, reason = verdict_for(hospital, key, needs_oxygen)
        results.append(HospitalResult(
            hospital=hospital,
            beds_available=beds,
            verdict=verdict,
            score=score_hospital(hospital, key, needs_oxygen),
            reason=reason,
        ))

    # Rank: available first (highest score), then NO OXYGEN, then FULL;
    # ties break on shorter distance.
    results.sort(key=lambda r: (-r.score, r.hospital.distance_km))

    return SearchResult(
        bed_type=key,
        max_distance_km=max_distance,
        needs_oxygen=needs_oxygen,
        results=results,
        excluded_out_of_range=excluded_out_of_range,
        full_in_range=full_in_range,
        advice=_advice(results, excluded_out_of_range),
    )


def _advice(results: list[HospitalResult],
            excluded_out_of_range: int) -> list[str]:
    base = [
        "This is DEMO data — these hospitals are fictional and the bed "
        "counts are made up. It cannot confirm a real bed.",
        "In a real emergency, phone the hospital first and confirm a "
        "bed, ICU space or oxygen before travelling.",
        "If no hospital has a bed, widen the distance and phone the "
        "nearest hospitals directly.",
    ]
    if not results:
        return [
            "No DEMO hospital is within that distance. Try a larger "
            "maximum distance.",
        ] + base
    if not any(r.verdict == "AVAILABLE" for r in results):
        return [
            "No DEMO hospital in range has a bed of this type free. "
            "Widen the distance or try another bed type.",
        ] + base
    return base

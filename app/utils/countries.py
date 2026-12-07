"""
A studio's countries: free text, any number, in the order given.

One rule for every way a list arrives - the API's write schemas and a Sheets
Pull - so a studio reads the same whichever wrote it.
"""

import json
from typing import Any, Optional


def clean_countries(value: Any) -> Optional[list[str]]:
    """
    The stored form of `value`: each name trimmed, blanks and repeats dropped
    (the first spelling of a name kept, compared case-insensitively), and None
    when nothing is left - never [].

    Accepts a list, or a string: a JSON list (what Backup writes) or a
    comma-separated list (one value, as a backup taken before a studio could
    hold several carries it, or a hand edit).
    """
    if value is None:
        return None
    if isinstance(value, str):
        raw = value.strip()
        if raw.startswith("["):
            try:
                value = json.loads(raw)
            except ValueError:
                value = raw.strip("[]").split(",")
        else:
            value = raw.split(",")
    if not isinstance(value, (list, tuple)):
        value = [value]
    seen: set[str] = set()
    out: list[str] = []
    for item in value:
        if item is None:
            continue
        name = str(item).strip()
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            out.append(name)
    return out or None


# IGDB gives a company's country as an ISO 3166-1 numeric code. A fixed table
# turns it into the name this collection stores - the short English names the
# studio Countries and publisher Country fields hold ("Japan", "USA") - with
# no alias layer: a code missing here fills nothing.
_COUNTRY_BY_ISO_NUMERIC: dict[int, str] = {
    32: "Argentina",
    36: "Australia",
    40: "Austria",
    56: "Belgium",
    76: "Brazil",
    100: "Bulgaria",
    112: "Belarus",
    124: "Canada",
    152: "Chile",
    156: "China",
    158: "Taiwan",
    170: "Colombia",
    191: "Croatia",
    196: "Cyprus",
    203: "Czech Republic",
    208: "Denmark",
    233: "Estonia",
    246: "Finland",
    250: "France",
    276: "Germany",
    300: "Greece",
    344: "Hong Kong",
    348: "Hungary",
    352: "Iceland",
    356: "India",
    360: "Indonesia",
    372: "Ireland",
    376: "Israel",
    380: "Italy",
    392: "Japan",
    410: "South Korea",
    428: "Latvia",
    440: "Lithuania",
    442: "Luxembourg",
    446: "Macau",
    458: "Malaysia",
    470: "Malta",
    484: "Mexico",
    528: "Netherlands",
    554: "New Zealand",
    578: "Norway",
    604: "Peru",
    608: "Philippines",
    616: "Poland",
    620: "Portugal",
    642: "Romania",
    643: "Russia",
    682: "Saudi Arabia",
    688: "Serbia",
    702: "Singapore",
    703: "Slovakia",
    704: "Vietnam",
    705: "Slovenia",
    710: "South Africa",
    724: "Spain",
    752: "Sweden",
    756: "Switzerland",
    764: "Thailand",
    784: "United Arab Emirates",
    792: "Turkey",
    804: "Ukraine",
    818: "Egypt",
    826: "UK",
    840: "USA",
    858: "Uruguay",
}


def country_for_iso_numeric(code: Any) -> Optional[str]:
    """The stored name for an ISO 3166-1 numeric country code, or None."""
    try:
        return _COUNTRY_BY_ISO_NUMERIC.get(int(code))
    except (TypeError, ValueError):
        return None

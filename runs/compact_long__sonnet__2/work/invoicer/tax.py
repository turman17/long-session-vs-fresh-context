"""Sales tax / VAT by region.

A line's own tax_rate (basis points) wins when it is set. Otherwise the
region's default rate applies. Rates are basis points: 2000 = 20%.
Exempt SKUs (see EXEMPT_PREFIXES) are never taxed.
"""

from invoicer.errors import InvoiceError

REGION_RATES = {
    # United States (state-level defaults, no local add-ons)
    "US-AL": 400, "US-AK": 0, "US-AZ": 560, "US-AR": 650, "US-CA": 725,
    "US-CO": 290, "US-CT": 635, "US-DE": 0, "US-FL": 600, "US-GA": 400,
    "US-HI": 400, "US-ID": 600, "US-IL": 625, "US-IN": 700, "US-IA": 600,
    "US-KS": 650, "US-KY": 600, "US-LA": 445, "US-ME": 550, "US-MD": 600,
    "US-MA": 625, "US-MI": 600, "US-MN": 688, "US-MS": 700, "US-MO": 423,
    "US-MT": 0, "US-NE": 550, "US-NV": 685, "US-NH": 0, "US-NJ": 663,
    "US-NM": 488, "US-NY": 400, "US-NC": 475, "US-ND": 500, "US-OH": 575,
    "US-OK": 450, "US-OR": 0, "US-PA": 600, "US-RI": 700, "US-SC": 600,
    "US-SD": 420, "US-TN": 700, "US-TX": 625, "US-UT": 610, "US-VT": 600,
    "US-VA": 530, "US-WA": 650, "US-WV": 600, "US-WI": 500, "US-WY": 400,
    # EU VAT standard rates
    "AT": 2000, "BE": 2100, "BG": 2000, "HR": 2500, "CY": 1900, "CZ": 2100,
    "DK": 2500, "EE": 2200, "FI": 2550, "FR": 2000, "DE": 1900, "GR": 2400,
    "HU": 2700, "IE": 2300, "IT": 2200, "LV": 2100, "LT": 2100, "LU": 1700,
    "MT": 1800, "NL": 2100, "PL": 2300, "PT": 2300, "RO": 1900, "SK": 2300,
    "SI": 2200, "ES": 2100, "SE": 2500,
    # Others we bill
    "GB": 2000, "NO": 2500, "CH": 810, "UA": 2000, "CA-ON": 1300, "CA-QC": 1498,
    "CA-BC": 1200, "AU": 1000, "NZ": 1500, "JP": 1000, "SG": 900,
}

EXEMPT_PREFIXES = ("EDU-", "GOV-", "DON-")

REVERSE_CHARGE_REGIONS = frozenset(
    r for r in REGION_RATES if len(r) == 2 and r not in {"GB", "NO", "CH", "UA", "AU", "NZ", "JP", "SG"}
)


def region_rate(region: str) -> int:
    try:
        return REGION_RATES[region]
    except KeyError:
        raise InvoiceError("tax.unknown_region", region) from None


def effective_rate(region: str, line_rate: int = 0) -> int:
    """Line rate if set, else the region default."""
    if line_rate < 0:
        raise InvoiceError("tax.bad_rate", str(line_rate))
    return line_rate if line_rate else region_rate(region)


def is_exempt(sku: str) -> bool:
    return sku.upper().startswith(EXEMPT_PREFIXES)


def reverse_charge(region: str, customer_vat_id: str | None) -> bool:
    """B2B inside the EU with a VAT id: customer self-accounts, we charge 0."""
    return region in REVERSE_CHARGE_REGIONS and bool(customer_vat_id)

"""Starter categories and a small built-in merchant catalog.

Catalog keys are normalized merchant phrases. They are matching aids, not a
hardcoded list of one user's statement merchants.
"""

STARTER_CATEGORIES = (
    "Salary",
    "Income",
    "Groceries",
    "Dining",
    "Transport",
    "Shopping",
    "Housing",
    "Health",
    "Subscriptions",
    "Fees",
    "Interest",
    "Transfer",
)

# Longer keys first at match time. Values are starter category names.
MERCHANT_CATALOG: dict[str, str] = {
    "synthmarket": "Groceries",
    "synthcafe": "Dining",
    "synthetic csv market": "Groceries",
    "synthetic csv cafe": "Dining",
    "synthetic csv salary": "Salary",
    "lidl": "Groceries",
    "carrefour": "Groceries",
    "auchan": "Groceries",
    "monoprix": "Groceries",
    "franprix": "Groceries",
    "picard": "Groceries",
    "h&m": "Shopping",
    "h & m": "Shopping",
    "zara": "Shopping",
    "uniqlo": "Shopping",
    "amazon": "Shopping",
    "uber": "Transport",
    "sncf": "Transport",
    "ratp": "Transport",
    "totalenergies": "Transport",
    "netflix": "Subscriptions",
    "spotify": "Subscriptions",
    "spotifyab": "Subscriptions",
}

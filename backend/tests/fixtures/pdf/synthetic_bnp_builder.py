from __future__ import annotations

import pymupdf

SYNTHETIC_INSTITUTION = "SYNTHETIC BNP PARIBAS FIXTURE"
TRANSACTION_A = ("01.12", "SYNTHETIC PDF ROW ALPHA", "01.12", "3,50")
TRANSACTION_B = ("15.12", "SYNTHETIC PDF ROW BETA", "15.12", "120,00")


def build_known_totals_pdf() -> bytes:
    """BNP-style positioned text with two movements: -3.50 and +120.00 (total 116.50)."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 40), SYNTHETIC_INSTITUTION, fontsize=11)
    page.insert_text((50, 55), "RELEVE SYNTHETIQUE 01.12.2026", fontsize=9)
    page.insert_text((28, 124), "Date", fontsize=9)
    page.insert_text((68, 124), "Nature", fontsize=9)
    page.insert_text((307, 124), "Valeur", fontsize=9)
    page.insert_text((420, 124), "Débit", fontsize=9)
    page.insert_text((516, 124), "Crédit", fontsize=9)
    y = 145
    page.insert_text((28, y), TRANSACTION_A[0], fontsize=9)
    page.insert_text((68, y), TRANSACTION_A[1], fontsize=9)
    page.insert_text((307, y), TRANSACTION_A[2], fontsize=9)
    page.insert_text((420, y), TRANSACTION_A[3], fontsize=9)
    y = 170
    page.insert_text((28, y), TRANSACTION_B[0], fontsize=9)
    page.insert_text((68, y), TRANSACTION_B[1], fontsize=9)
    page.insert_text((307, y), TRANSACTION_B[2], fontsize=9)
    page.insert_text((516, y), TRANSACTION_B[3], fontsize=9)
    page.insert_text((68, 363), "SOLDE CREDITEUR AU 30.12.2026", fontsize=9)
    page.insert_text((516, 363), "116,50", fontsize=9)
    payload = doc.tobytes()
    doc.close()
    return payload


def build_empty_text_pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    payload = doc.tobytes()
    doc.close()
    return payload


def build_description_line_above_date_pdf() -> bytes:
    """Libellé slightly above the date/amount row (common BNP layout)."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 40), SYNTHETIC_INSTITUTION, fontsize=11)
    page.insert_text((28, 124), "Date", fontsize=9)
    page.insert_text((68, 124), "Nature", fontsize=9)
    page.insert_text((307, 124), "Valeur", fontsize=9)
    page.insert_text((420, 124), "Débit", fontsize=9)
    page.insert_text((516, 124), "Crédit", fontsize=9)
    page.insert_text((68, 144.8), "SYNTHETIC LIBELLE ABOVE DATE", fontsize=9)
    page.insert_text((28, 145.1), "02.12", fontsize=9)
    page.insert_text((307, 145.1), "02.12", fontsize=9)
    page.insert_text((420, 145.1), "9,99", fontsize=9)
    payload = doc.tobytes()
    doc.close()
    return payload


def build_far_wrapped_description_pdf() -> bytes:
    """Description wrapped far below the anchor row on the same page."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 40), SYNTHETIC_INSTITUTION, fontsize=11)
    page.insert_text((28, 124), "Date", fontsize=9)
    page.insert_text((68, 124), "Nature", fontsize=9)
    page.insert_text((307, 124), "Valeur", fontsize=9)
    page.insert_text((420, 124), "Débit", fontsize=9)
    page.insert_text((516, 124), "Crédit", fontsize=9)
    page.insert_text((28, 200.0), "03.12", fontsize=9)
    page.insert_text((307, 200.0), "03.12", fontsize=9)
    page.insert_text((420, 200.0), "1,25", fontsize=9)
    page.insert_text((68, 320.0), "SYNTHETIC WRAPPED LINE ONE", fontsize=9)
    page.insert_text((68, 335.0), "SYNTHETIC WRAPPED LINE TWO", fontsize=9)
    payload = doc.tobytes()
    doc.close()
    return payload


def build_split_thousand_credit_pdf() -> bytes:
    """Credit amount split as thousand group + cents (e.g. '1' and '234,56' -> 1234.56)."""
    doc = pymupdf.open()
    page1 = doc.new_page(width=595, height=842)
    page1.insert_text((50, 40), SYNTHETIC_INSTITUTION, fontsize=11)
    page1.insert_text((28, 124), "Date", fontsize=9)
    page1.insert_text((68, 124), "Nature", fontsize=9)
    page1.insert_text((307, 124), "Valeur", fontsize=9)
    page1.insert_text((420, 124), "Débit", fontsize=9)
    page1.insert_text((516, 124), "Crédit", fontsize=9)
    page1.insert_text((420, 363), "10,00", fontsize=9)
    page1.insert_text((68, 363.3), "SOLDE DEBITEUR AU 01.12.2026", fontsize=9)
    page1.insert_text((68, 160), "SYNTHETIC SPLIT THOUSAND CREDIT", fontsize=9)
    page1.insert_text((28, 160.3), "02.12", fontsize=9)
    page1.insert_text((307, 160.3), "02.12", fontsize=9)
    page1.insert_text((508, 160.3), "1", fontsize=9)
    page1.insert_text((516, 160.3), "234,56", fontsize=9)
    page2 = doc.new_page(width=595, height=842)
    page2.insert_text((50, 40), SYNTHETIC_INSTITUTION, fontsize=11)
    page2.insert_text((28, 124), "Date", fontsize=9)
    page2.insert_text((68, 124), "Nature", fontsize=9)
    page2.insert_text((307, 124), "Valeur", fontsize=9)
    page2.insert_text((420, 124), "Débit", fontsize=9)
    page2.insert_text((516, 124), "Crédit", fontsize=9)
    page2.insert_text((516, 225), "1 224,56", fontsize=9)
    page2.insert_text((68, 225.4), "SOLDE CREDITEUR AU 02.12.2026", fontsize=9)
    payload = doc.tobytes()
    doc.close()
    return payload


def build_solde_before_movement_pdf() -> bytes:
    """SOLDE line followed by first movement — opening must not borrow movement amount."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 40), SYNTHETIC_INSTITUTION, fontsize=11)
    page.insert_text((28, 124), "Date", fontsize=9)
    page.insert_text((68, 124), "Nature", fontsize=9)
    page.insert_text((307, 124), "Valeur", fontsize=9)
    page.insert_text((420, 124), "Débit", fontsize=9)
    page.insert_text((516, 124), "Crédit", fontsize=9)
    page.insert_text((68, 160), "SOLDE DEBITEUR AU 01.12.2026", fontsize=9)
    page.insert_text((68, 175.1), "SYNTHETIC FIRST MOVEMENT", fontsize=9)
    page.insert_text((28, 175.4), "01.12", fontsize=9)
    page.insert_text((420, 175.4), "4,00", fontsize=9)
    payload = doc.tobytes()
    doc.close()
    return payload


def _bnp_header(page: pymupdf.Page) -> None:
    page.insert_text((50, 40), SYNTHETIC_INSTITUTION, fontsize=11)
    page.insert_text((50, 55), "RELEVE SYNTHETIQUE 01.12.2026", fontsize=9)
    page.insert_text((28, 124), "Date", fontsize=9)
    page.insert_text((68, 124), "Nature", fontsize=9)
    page.insert_text((307, 124), "Valeur", fontsize=9)
    page.insert_text((420, 124), "Débit", fontsize=9)
    page.insert_text((516, 124), "Crédit", fontsize=9)


def build_neighbour_libelle_pdf() -> bytes:
    """Two movements whose libellé sits just above each date row, with wrap lines."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    _bnp_header(page)
    page.insert_text((68, 144.8), "FACTURE CARTE DU 021226 SYNTHMARKET", fontsize=9)
    page.insert_text((28, 145.1), "02.12", fontsize=9)
    page.insert_text((307, 145.1), "02.12", fontsize=9)
    page.insert_text((420, 145.1), "9,99", fontsize=9)
    page.insert_text((68, 155.6), "SYNTHMARKET PARIS", fontsize=9)
    page.insert_text((68, 169.8), "FACTURE CARTE DU 031226 SYNTHCAFE", fontsize=9)
    page.insert_text((28, 170.1), "03.12", fontsize=9)
    page.insert_text((307, 170.1), "03.12", fontsize=9)
    page.insert_text((420, 170.1), "4,50", fontsize=9)
    page.insert_text((68, 180.6), "SYNTHCAFE PARIS", fontsize=9)
    payload = doc.tobytes()
    doc.close()
    return payload


def build_page_tail_after_last_movement_pdf() -> bytes:
    """Last near-libellé movement must not absorb a distant footer nature line."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    _bnp_header(page)
    page.insert_text((68, 144.8), "FACTURE CARTE DU 021226 SYNTHMARKET", fontsize=9)
    page.insert_text((28, 145.1), "02.12", fontsize=9)
    page.insert_text((307, 145.1), "02.12", fontsize=9)
    page.insert_text((420, 145.1), "9,99", fontsize=9)
    page.insert_text((68, 155.6), "SYNTHMARKET PARIS", fontsize=9)
    page.insert_text((68, 330.0), "SYNTHETIC PAGE TAIL NOTICE", fontsize=9)
    payload = doc.tobytes()
    doc.close()
    return payload
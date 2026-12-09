"""Business-category matching over realistic and adversarial category strings (whole-word alias matching)."""

from __future__ import annotations

import pytest

from review_intelligence.taxonomy import Taxonomy

CASES = [
    ("Multi-speciality Hospital", "healthcare"),
    ("Cardiology Clinic", "healthcare"),
    ("Diagnostic Laboratory", "healthcare"),
    ("Dental Clinic", "healthcare"),
    ("Cafe & Bakery", "restaurant"),
    ("Restaurant & Bar", "restaurant"),
    ("Barbeque Nation", "restaurant"),
    ("QSR Pizza Outlet", "restaurant"),
    ("NBFC Gold Loan Branch", "banking"),
    ("Credit Union", "banking"),
    ("Insurance Office", "banking"),
    ("Two Wheeler Service Centre", "automobile"),
    ("Car Wash", "automobile"),
    ("Tyre Dealership", "automobile"),
    ("Footwear Showroom", "retail"),
    ("Grocery store", "retail"),
    ("Pet Shop", "retail"),
    ("Jewellery Showroom", "retail"),
    # substrings that used to leak: 'bar' in barber, 'car' in daycare/caravan, 'lab' in label
    ("Barber Shop", "retail"),  # 'shop' is the only whole-word alias
    ("Hair Salon", "default"),
    ("Daycare", "default"),
    ("Caravan Rentals", "default"),
    ("Label Printing", "default"),
    ("Scrap Dealer", "default"),
    ("Preschool", "default"),
    ("Gym", "default"),
    ("Coaching Centre", "default"),
    ("", "default"),
]


@pytest.mark.parametrize(("category", "expected"), CASES)
def test_category_matching(taxonomy: Taxonomy, category: str, expected: str) -> None:
    found = taxonomy.category_for(category)
    assert (found.key if found is not taxonomy.default else "default") == expected

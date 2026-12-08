from review_intelligence.taxonomy import Attribute, Taxonomy, slugify


def test_category_matching_uses_aliases(taxonomy: Taxonomy) -> None:
    assert taxonomy.category_for("Multi-speciality Hospital").key == "healthcare"
    assert taxonomy.category_for("Cafe & Bakery").key == "restaurant"
    assert taxonomy.category_for("NBFC Gold Loan Branch").key == "banking"
    assert taxonomy.category_for("Two Wheeler Service Centre").key == "automobile"
    assert taxonomy.category_for("Footwear Showroom").key == "retail"


def test_unknown_category_falls_back_to_default(taxonomy: Taxonomy) -> None:
    category = taxonomy.category_for("Co-working space")
    assert category.key == "default"
    assert any(a.name == "Staff Behaviour" for a in category.attributes)


def test_resolve_merges_brand_and_custom_attributes(taxonomy: Taxonomy) -> None:
    attributes = taxonomy.resolve("Pharmacy", brand_name="apollo pharmacy", custom_attributes=["Parking", " ", "Billing"])
    names = {a.name for a in attributes}
    assert {"Doctor Expertise", "Billing", "Medicine Availability", "Home Delivery", "Parking"} <= names
    assert sum(1 for a in attributes if a.name == "Billing") == 1, "custom attribute must not duplicate a configured one"
    assert next(a for a in attributes if a.name == "Parking").parent == "Custom"
    assert next(a for a in attributes if a.name == "Home Delivery").parent == "Brand Specific"


def test_hierarchy_and_ids(taxonomy: Taxonomy) -> None:
    attributes = taxonomy.resolve("Restaurant")
    food_quality = next(a for a in attributes if a.name == "Food Quality")
    assert food_quality.parent == "Food"
    assert food_quality.category == "Restaurant / Hotel"
    assert food_quality.id == "food_quality"
    assert slugify("Staff Behaviour / Attitude!") == "staff_behaviour_attitude"


def test_canonical_lookup_is_case_insensitive(taxonomy: Taxonomy) -> None:
    candidates = taxonomy.resolve("Bank")
    assert taxonomy.canonical("staff behaviour", candidates) == Attribute("Staff Behaviour", "Service", "Banking / Financial Services")
    assert taxonomy.canonical("Parking", candidates) is None

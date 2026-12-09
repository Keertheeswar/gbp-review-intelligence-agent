"""Attribute taxonomy: category-specific, hierarchical and brand-configurable attributes."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import yaml

OTHER_PARENT = "Other"


def slugify(name: str) -> str:
    """'Staff Behaviour' -> 'staff_behaviour'. Used as the stable Attribute ID."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


@dataclass(frozen=True)
class Attribute:
    name: str
    parent: str
    category: str  # display name of the category the attribute belongs to

    @property
    def id(self) -> str:
        return slugify(self.name)


@dataclass(frozen=True)
class Category:
    key: str
    display_name: str
    aliases: tuple[str, ...]
    attributes: tuple[Attribute, ...]


@dataclass
class Taxonomy:
    categories: dict[str, Category]
    default: Category
    brand_attributes: dict[str, tuple[Attribute, ...]] = field(default_factory=dict)

    def category_for(self, business_category: str) -> Category:
        """Match a free-text business category (e.g. 'Multi-speciality Hospital') to a configured category.

        Aliases match whole words only: 'bar' must not turn a barber shop into a restaurant.
        """
        text = (business_category or "").lower()
        for category in self.categories.values():
            if any(re.search(rf"\b{re.escape(alias)}\b", text) for alias in category.aliases):
                return category
        return self.default

    def resolve(
        self,
        business_category: str,
        brand_name: str = "",
        custom_attributes: Iterable[str] = (),
    ) -> list[Attribute]:
        """Attributes to look for in a review: category attributes + brand config + per-review custom ones."""
        category = self.category_for(business_category)
        resolved: dict[str, Attribute] = {a.id: a for a in category.attributes}
        for attribute in self.brand_attributes.get(_norm(brand_name), ()):
            resolved.setdefault(attribute.id, attribute)
        for name in custom_attributes:
            name = name.strip()
            if name:
                resolved.setdefault(slugify(name), Attribute(name, "Custom", category.display_name))
        return list(resolved.values())

    def canonical(self, name: str, candidates: Iterable[Attribute]) -> Attribute | None:
        """Find the configured attribute whose name matches ``name`` (case/punctuation-insensitive)."""
        wanted = slugify(name)
        return next((a for a in candidates if a.id == wanted), None)


def _norm(brand: str) -> str:
    return (brand or "").strip().lower()


def _parse_attributes(groups: dict[str, list[str]] | None, category_display: str) -> tuple[Attribute, ...]:
    attributes: list[Attribute] = []
    for parent, names in (groups or {}).items():
        attributes.extend(Attribute(str(name), str(parent), category_display) for name in names or [])
    return tuple(attributes)


def load_taxonomy(path: str | Path) -> Taxonomy:
    """Load and validate the YAML taxonomy file."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    categories: dict[str, Category] = {}
    for key, spec in (data.get("categories") or {}).items():
        display = str(spec.get("display_name") or key.title())
        categories[key] = Category(
            key=key,
            display_name=display,
            aliases=tuple(str(a).lower() for a in spec.get("aliases") or [key]),
            attributes=_parse_attributes(spec.get("attributes"), display),
        )
    default_spec = data.get("default") or {}
    default_display = str(default_spec.get("display_name") or "General Business")
    default = Category("default", default_display, (), _parse_attributes(default_spec.get("attributes"), default_display))

    brand_attributes = {
        _norm(brand): _parse_attributes(spec.get("custom_attributes"), "Brand Specific")
        for brand, spec in (data.get("brands") or {}).items()
    }
    if not categories and not default.attributes:
        raise ValueError(f"taxonomy file {path} defines no attributes")
    return Taxonomy(categories=categories, default=default, brand_attributes=brand_attributes)

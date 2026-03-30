# AdPrinter — by Adam Larson (adamsportfolio.digital)
"""
Shared campaign configuration — single source of truth for category and avatar classification.

This file is populated during onboarding. Claude Code will fill in BRAND_NAME,
categories, and avatars based on your brand setup.

Categories (default 6):
  Brand-level:  promo, static
  Avatar-level: editorial, native, founder, ugc
"""

# Brand name (set during onboarding)
BRAND_NAME = ""

# Brand-level categories (same regardless of avatar)
BRAND_CATEGORIES = {"promo", "static"}

# Avatar-specific categories
AVATAR_CATEGORIES = {"editorial", "native", "founder", "ugc"}

# All valid categories
ALL_CATEGORIES = BRAND_CATEGORIES | AVATAR_CATEGORIES

# Folder name for brand-level creatives
BRAND_FOLDER = "_brand"

# Known avatars (populated during onboarding)
# Example: {"the_budget_buyer", "the_eco_shopper"}
AVATARS = set()


def resolve_campaign_folder(category, avatar_name=None):
    """Return the campaign subfolder for a given category.

    Brand-level categories (promo, static) go to _brand/.
    Avatar-specific categories require an avatar_name.

    Args:
        category: Category slug, e.g. "editorial", "promo", "ugc"
        avatar_name: e.g. "the_budget_buyer" (required for avatar-specific)

    Returns:
        Folder name, e.g. "_brand" or "the_budget_buyer"
    """
    cat = category.lower().strip()
    if cat in BRAND_CATEGORIES:
        return BRAND_FOLDER
    if cat in AVATAR_CATEGORIES:
        if avatar_name:
            return avatar_name
        raise ValueError(f"Avatar name required for avatar-specific category: {category}")
    raise ValueError(f"Unknown category: {category}. Valid: {', '.join(sorted(ALL_CATEGORIES))}")

"""Audience geography labels shared by proposal and campaign matching."""
REGION_LABELS={'US':'United States','UK':'United Kingdom','CA':'Canada','AU':'Australia','EU':'Europe','APAC':'Asia-Pacific','Global':'Global'}


def region_name(region):
    return REGION_LABELS.get(region,region)


def normalize_region(region):
    region=(region or '').strip()
    for code,label in REGION_LABELS.items():
        if region.casefold() in (code.casefold(),label.casefold()):return code
    return region


def matches_market(markets,region):
    normalized={normalize_region(m).casefold() for m in markets}
    return 'global' in normalized or normalize_region(region).casefold() in normalized

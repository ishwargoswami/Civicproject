"""Deterministic category + area/city municipal routing suggestions (no fabricated contacts)."""
from __future__ import annotations

from typing import Dict, Optional

CHECKED_DATE = '2026-12-21'

ROUTING_TABLE = {
    'gandhinagar': {
        'city_label': 'Gandhinagar',
        'authority': 'Gandhinagar Municipal Corporation (GMC)',
        'source': 'https://gandhinagarmunicipal.com/',
        'source_label': 'GMC Official Portal — Municipal Services Directory',
        'area_keywords': (
            'gandhinagar', 'sargasan', 'kudasan', 'infocity', 'pethapur',
            'chiloda', 'adalaj', 'raisan', 'koba', 'sector 1', 'sector 2',
            'sector 3', 'sector 4', 'sector 5', 'sector 6', 'sector 7',
            'sector 8', 'sector 9', 'sector 10', 'sector 11', 'sector 16',
            'sector 17', 'sector 21', 'sector 22', 'sector 24', 'sector 28',
            'gh road', 'ch road', 'kh road', 'mahatma mandir',
        ),
        'departments': {
            'road_pothole': 'GMC Engineering / Road Maintenance Department',
            'garbage': 'GMC Solid Waste Management & Sanitation Branch',
            'water_drainage': 'GMC Water Works & Underground Drainage Branch',
            'streetlight': 'GMC Streetlight & Electrical Cell',
        },
    },
    'ahmedabad': {
        'city_label': 'Ahmedabad',
        'authority': 'Ahmedabad Municipal Corporation (AMC)',
        'source': 'https://ahmedabadcity.gov.in/',
        'source_label': 'AMC Official Portal — Civic Services & CCRS',
        'area_keywords': (
            'ahmedabad', 'navrangpura', 'bopal', 'satellite', 'maninagar',
            'vastrapur', 'thaltej', 'naranpura', 'paldi', 'gota', 'chandkheda',
            'cg road', 'sg highway', 'prahladnagar', 'bodakdev', 'ranip',
            'sabarmati', 'naroda', 'odhav', 'vasna', 'ellisbridge', 'nikol',
        ),
        'departments': {
            'road_pothole': 'AMC Road & Bridge Engineering Department',
            'garbage': 'AMC Solid Waste Management (SWM) Department',
            'water_drainage': 'AMC Water Supply & Storm Water Drainage Department',
            'streetlight': 'AMC Street Light Engineering Department',
        },
    },
}


def detect_supported_city(area: str = '', address: str = '') -> Optional[str]:
    haystack = f'{area or ""} {address or ""}'.strip().lower()
    if not haystack:
        return None
    for city_key, spec in ROUTING_TABLE.items():
        if any(kw in haystack for kw in spec['area_keywords']):
            return city_key
    return None


def suggest_routing(*, category: str, area: str = '', address: str = '') -> Dict[str, object]:
    """Return seeded GMC/AMC routing suggestion or honest null for unknown cities."""
    city_key = detect_supported_city(area=area, address=address)
    if not city_key:
        return {
            'matched': False,
            'city': None,
            'authority': None,
            'department': None,
            'source': None,
            'source_label': None,
            'checked_date': None,
            'note': (
                'Area is outside the verified Gandhinagar/Ahmedabad routing table; '
                'department assignment remains manual.'
            ),
        }

    city_spec = ROUTING_TABLE[city_key]
    department = city_spec['departments'].get(category)
    if not department:
        return {
            'matched': False,
            'city': city_spec['city_label'],
            'authority': city_spec['authority'],
            'department': None,
            'source': city_spec['source'],
            'source_label': city_spec['source_label'],
            'checked_date': CHECKED_DATE,
            'note': 'No verified department mapping for this category.',
        }

    return {
        'matched': True,
        'city': city_spec['city_label'],
        'authority': city_spec['authority'],
        'department': department,
        'source': city_spec['source'],
        'source_label': city_spec['source_label'],
        'checked_date': CHECKED_DATE,
        'note': 'Suggested from public municipal department table; citizen/official review still applies.',
    }

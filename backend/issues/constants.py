"""Single source of truth for Phase 1 civic issue categories, statuses, and SLAs."""

# Canonical Phase 1 categories and per-category SLA response targets (in days).
# Short SLAs reflect public health/safety urgency:
# - garbage (2d): sanitation / waste overflow degrades rapidly
# - streetlight (3d): night-time safety hazard
# - water_drainage (5d): waterlogging / pipe leaks / sewage
# - road_pothole (7d): civil repair scheduling
CANONICAL_CATEGORY_SPECS = {
    'road_pothole': {
        'name': 'Road & Pothole',
        'description': 'Damaged roads, potholes, broken footpaths, and traffic hazards',
        'icon': 'road',
        'color': '#EF4444',
        'sla_days': 7,
    },
    'garbage': {
        'name': 'Garbage',
        'description': 'Uncollected waste, overflowing bins, and illegal dumping',
        'icon': 'trash',
        'color': '#10B981',
        'sla_days': 2,
    },
    'water_drainage': {
        'name': 'Water & Drainage',
        'description': 'Blocked drains, waterlogging, leaking pipes, and supply issues',
        'icon': 'droplet',
        'color': '#3B82F6',
        'sla_days': 5,
    },
    'streetlight': {
        'name': 'Streetlight',
        'description': 'Dead or flickering streetlights and dark public stretches',
        'icon': 'lightbulb',
        'color': '#F59E0B',
        'sla_days': 3,
    },
}

CATEGORY_CHOICES = [
    (slug, spec['name']) for slug, spec in CANONICAL_CATEGORY_SPECS.items()
]

SLA_DAYS_BY_CATEGORY = {
    slug: spec['sla_days'] for slug, spec in CANONICAL_CATEGORY_SPECS.items()
}
DEFAULT_SLA_DAYS = 7

# Mapping from legacy categories (and pre-Phase-1 frontend category IDs/slugs)
# to canonical Phase 1 category slugs.
LEGACY_CATEGORY_SLUG_MAP = {
    'infrastructure': 'road_pothole',
    'transportation': 'road_pothole',
    'roads': 'road_pothole',
    'environment': 'garbage',
    'sanitation': 'garbage',
    'waste': 'garbage',
    'utilities': 'water_drainage',
    'water': 'water_drainage',
    'safety': 'streetlight',
    'security': 'streetlight',
    'other': 'road_pothole',
}

LEGACY_CATEGORY_ID_MAP = {
    1: 'road_pothole',   # infrastructure
    2: 'garbage',        # environment
    3: 'streetlight',    # safety
    4: 'road_pothole',   # transportation
    5: 'water_drainage', # utilities
    6: 'road_pothole',   # other
}

STATUS_CHOICES = [
    ('reported', 'Reported'),
    ('assigned', 'Assigned'),
    ('in_progress', 'In Progress'),
    ('resolved', 'Resolved'),
    ('reopened', 'Reopened'),
    ('closed', 'Closed'),
]

# Days each office gets before its turn counts as late. A contractor's target
# is the repair time of the category (sla_days above).
STEP_TARGET_DAYS = {'representative': 2, 'officer': 3}

# Whoever gave the work hears about it this long after the target date.
GIVER_ALERT_AFTER_DAYS = 2

# How long a private reply link works.
REPLY_LINK_DAYS = 30

OPEN_STATUSES = ('reported', 'assigned', 'in_progress', 'reopened')
OFFICIAL_ROLES = ('official', 'admin')

MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'WEBP'}
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}

# How far from the pin a photo may be taken, on top of what the phone itself is unsure of.
MAX_PHOTO_DISTANCE_M = 200
MAX_PHOTO_INACCURACY_M = 200

# Ceilings that keep one request from loading an entire city.
MAX_NEARBY_RADIUS_M = 5000
MAX_NEARBY_CANDIDATES = 500

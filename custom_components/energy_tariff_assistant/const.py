"""Constants for Energy Tariff Assistant."""

from __future__ import annotations

DOMAIN = "energy_tariff_assistant"

CONF_PLAN = "plan"
CONF_PLAN_SOURCE = "plan_source"
CONF_SOURCE = "source"
CONF_LIBRARY_FILE = "library_file"
CONF_PLAN_JSON = "plan_json"
CONF_PLAN_PATH = "plan_path"
CONF_IMPORT_SENSOR = "import_sensor"
CONF_EXPORT_SENSOR = "export_sensor"
# Active tariff: the household's controlled-load energy sensors, one per controlled-load meter (slot 1 and 2)
CONF_CL_SENSORS = {1: "controlled_load_1_sensor", 2: "controlled_load_2_sensor"}
# Plan entry: which slot each of the plan's controlled loads is ({load id: 0, 1 or 2}); absent = matched by name
CONF_CL_SLOTS = "controlled_load_slots"
CONF_BILLING_DAY = "billing_day"
CONF_BILLING_MODE = "billing_mode"  # monthly | days | reads (engine.billing); absent = monthly (before modes)
CONF_BILLING_EVERY = "billing_every"
CONF_BILLING_ANCHOR = "billing_anchor"
CONF_BILLING_STARTS = "billing_starts"  # bill periods started by hand (the start_bill_period action)
BILLING_MODES = ("monthly", "days", "reads")
CONF_POSTCODE = "postcode"  # Active tariff: the user's postcode, so the library starts at their network. Never leaves HA

# Two kinds of entry: one per imported plan, and one "Active tariff" that points at the plan in use
CONF_KIND = "kind"
KIND_PLAN = "plan"
KIND_ACTIVE = "active"
CONF_SLUG = "slug"  # eta_<retailer>_<plan>: the start of a plan entry's entity IDs, fixed at creation
CONF_ACTIVE_ENTRY = "active_entry"  # Active tariff: the plan entry in use
ACTIVE_UNIQUE_ID = "active_tariff"
ACTIVE_TITLE = "Active Tariff"
ACTIVE_SLUG = "eta_grid"
# The plan files other tools read (Energy Manager): one per plan entry, plus active.json for the plan in use
ACTIVE_PLANS_DIR = "energy_tariff_assistant/active"

SOURCE_LIBRARY = "library"
SOURCE_PASTE = "paste"
SOURCE_FILE = "file"
SOURCE_BUILD = "build"
SOURCES = [SOURCE_LIBRARY, SOURCE_BUILD, SOURCE_PASTE, SOURCE_FILE]

# Where the wizard saves the plans it builds, relative to the config folder
BUILT_PLANS_DIR = "energy_tariff_assistant/plans"

# Plan browser (GitHub Pages): the library with filters, a timeline per plan and validation results.
PLAN_BROWSER_URL = "https://roving-ronin.github.io/energy-tariff-assistant/"
LIBRARY_BASE_URL = (
    "https://raw.githubusercontent.com/Roving-Ronin/energy-tariff-assistant/main/"
)
# The library index, split by country, state and customer type: the manifest lists the parts (plans/index/...).
LIBRARY_MANIFEST = "plans/index/manifest.json"
# Postcode -> distributors -> current plan count (weekly, from Energy Made Easy): facts only, fetched whole, so the
# user's postcode is never sent anywhere
LIBRARY_RETAILERS = "plans/{country}/retailers.json"  # who sells on each distributor (AU: from Energy Made Easy)
LIBRARY_METERS = "plans/meters.json"  # known systems' grid energy sensors, for setup's suggestions
LIBRARY_POSTCODES = "plans/{country}/postcodes.json"  # a country's own table (AU: from Energy Made Easy)
# Plans deleted from the library long after they ended (file -> when it ended, its replacement)
LIBRARY_RETIRED = "plans/retired.json"
LIBRARY_PLAN_IDS = "plans/index/ids/{key}.json"  # plan ID -> index entries, one file per key (engine.plan_ids)
# Postcode points from ABS Postal Areas (CC BY 4.0), shipped with the integration: Home zone -> suggested postcode
POSTCODE_POINTS_FILE = "data/postcodes.json"

STREAM_IMPORT = "import"
STREAM_EXPORT = "export"

FORECAST_DAYS = 2
STORAGE_VERSION = 1
SAVE_DELAY = 30

SERVICE_SET_ACTIVE_PLAN = "set_active_plan"
SERVICE_CALIBRATE = "calibrate"
SERVICE_START_BILL_PERIOD = "start_bill_period"
SERVICE_SCHEDULE_PLAN_SWITCH = "schedule_plan_switch"
SERVICE_BACKFILL = "backfill"
CARD_URL = "/energy_tariff_assistant/eta-plan-comparison-card.js"  # the plan comparison card, served and loaded
CARD_FILE = "frontend/eta-plan-comparison-card.js"
DATA_BACKFILL = "backfill"  # Active tariff's data: backfill from statistics once it's set up (cleared when done)
SERVICE_CANCEL_PLAN_SWITCH = "cancel_plan_switch"
# Active tariff: a switch to another plan entry at a set time (ISO, UTC); both absent = none
CONF_SWITCH_TO = "switch_to"
CONF_SWITCH_AT = "switch_at"
ATTR_VALUE = "value"
ATTR_CONFIG_ENTRY = "config_entry"

ENERGY_UNIT_FACTORS = {"Wh": 0.001, "kWh": 1.0, "MWh": 1000.0, "GWh": 1_000_000.0}


def signal_active() -> str:
    """Dispatcher signal fired when Active tariff's figures or the plan in use change."""
    return f"{DOMAIN}_active_update"


def signal_update(entry_id: str) -> str:
    """Dispatcher signal fired when an entry's figures change."""
    return f"{DOMAIN}_{entry_id}_update"

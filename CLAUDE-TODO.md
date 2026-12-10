# CLAUDE-TODO

Work that's planned, waiting on something, or decided against, with what's needed to pick it up again. Read
this at the start of a session (CLAUDE.md points here); update it when an item moves, and delete items once
they're released. Newest decisions win: date each status line. Once something is built, its rules and traps go
in CLAUDE.md and its item here goes (git history keeps the design notes).

## Waiting

### First stable release
**Status (2026-12-02):** pre-releases v0.1.0b1-b10 and v0.2.0b1 out; v0.2.0b2 (plan comparison and card, backfill,
scheduled switch, 100 days) in its PR. The first stable release will be v0.2.0.
Before it:
- Run it on a live Home Assistant 2026.11 (the `hacs.json` minimum; tests run on 2026.10.4, Python 3.14): setup from the
  library, the maintainer's Sigenergy import/export sensors, a day's meters against the Energy dashboard.
- Remove the README's "under development, don't install" warning.
- A `## v0.2.0 (YYYY-MM-DD)` CHANGELOG section (TL;DR rewritten) and a PR titled `v0.2.0: …`.
- The Google Drive backup workflow stays **disabled** while developing (maintainer 2026-12-02: it would back up
  on every push). Add its three secrets and enable it when development settles.

### Full import (staged rollout)
**Status (2026-12-02):** `scripts/import_schedule.json`, maintainer's plan: **stage 1** (from 2026-12-02)
Residential, 10 per retailer, all pricing; if no issues, **stage 2** Residential all + Business 5 (once b8 is
installed); if no issues, **stage 3** Residential + Business all (~22,000 plans: NSW 7,032 res / 4,719 bus,
VIC 3,430 / 2,466, QLD 1,448 / 953, SA 604 / 430, ACT 559 / 207, TAS 75 / 72). Watch the first runs' skip reasons
for VIC, SA and TAS (never imported at scale; Victorian `@VEC` IDs have no version). NT later.
2026-12-02: NSW's first scheduled night (Tue 15:13 UTC) didn't run (no scheduled run listed; the schedule change
landed about 50 minutes before it). Stage 2 waits for stage 1's scheduled runs: QLD Wed, VIC Thu, SA Fri, ACT Sat,
TAS Sun, NSW next Tue.
2026-12-02 (evening): maintainer moved straight to **stage 3** (Residential + Business, all pricing, no limit) from
the next scheduled runs: VIC Thu (Wed 15:13 / 19:13 UTC), SA Fri, ACT Sat, TAS Sun, NSW Tue, QLD Wed. Check each
night's PR (skip reasons, run time: NSW Residential ~7,000 plans at ~1 s each must stay under the 6-hour job limit).

### Plans the format can't express yet (watching, not planned)
**Status (2026-12-03):** maintainer: keep track, see if needed; not adding for now. NSW Residential by hand (run
46878165730, PR #121): 642 of ~3,600 not converted. Reasons seen (about 300 of them; the PR lists the first 200, the
log the rest): **yearly limits** (the engine's tiers reset daily, monthly or per bill, not yearly): usage stepping
after so many kWh **per year** (`P1Y`, mostly AGL "General Supply All Time", also Shoulder / Free Usage Period) ~170;
feed-in capped **per year** ("Solar Surplus FiT", "Solar FIT") ~125. Also Alinta demand charges whose text gives
other months than the tariff period (42: right to skip, the data contradicts itself) and EnergyAustralia plans
labelled "option 1" with no other option (25: could be read as the only feed-in). If added: a `year` tier reset
(from the plan's start, or 1 July when the plan says so) and a lone labelled option as the plan's feed-in. Recount
from the stage 3 PRs (every state, Residential and Business) before deciding.

### Utility Bill Assistant (the other repo)
**Status (2026-12-10):** UBA (`Roving-Ronin/Utility-Bill-Assistant`) reads ETA's entities, attributes and Active
Tariff's billing options: the list is in CLAUDE.md, "Read by Utility Bill Assistant", and the same list is in UBA's
CLAUDE.md. Before renaming or changing anything on it, change UBA too (a linked PR there). UBA waits on **gas plans,
then water** (below): it keys bills by utility for them. Findings for UBA go in an issue there, linked here.

### Gas plans from Energy Made Easy (planned, gas first)
**Status (2026-12-09):** maintainer: add to the to-do; not started. The CDR feed the imports read already lists gas
plans (the importer drops them: `fuelType=ALL`, electricity only). Same shape as electricity (daily supply + usage
rates), so most of the importer, library, plan browser and HA side is reused. Differences to design:
- **Units**: billed per **MJ**; meters and HA gas sensors are mostly m³. m³ → MJ needs the network's heating value
  (~38-39 MJ/m³) and a pressure correction factor, both published by networks about monthly: start with a factor
  the user enters from their bill.
- **Blocks**: declining blocks per day or per bill (first N MJ at one rate); Victoria has winter / summer rates.
  Tiers and seasons mostly cover it; **yearly** blocks can't be expressed (same gap as the electricity yearly limits).
- No time of use.
- **Format**: a fuel field and MJ rates → bump the plan format `version`, so older releases refuse gas plans rather
  than misread them. Dual-fuel plans split into a gas plan and an electricity plan.
- **HA**: a gas price sensor in the unit the Energy dashboard's gas section takes, gas cost totals, a gas meter sensor.

### Water charges (planned, after gas)
**Status (2026-12-09):** maintainer: add to the to-do; not started. No data feed: each water authority publishes its
own prices once a year (usually from 1 July), often as a PDF or council fees document (NSW alone: Sydney Water,
Hunter Water and ~90 council-run utilities). So a **hand-kept library** like the Synergy plans: added a utility at a
time (maintainer, PRs, the submission form), checked yearly. Structure: fixed water access / sewerage / stormwater
charges per quarter or year; usage per kL, sometimes a higher step above a yearly threshold; sewerage usage on some
(a share of water used). HA: a water price sensor per kL, cost totals, a water meter sensor. Start with a handful of
utilities and let the community fill in the rest.

### Sibling plans: labels by network tariff
Released (b10): identical siblings merged, the rest labelled by controlled loads / demand. Not done: labels by
network tariff ("interval meter", "basic meter", "Sun Soaker"), which the CDR feed doesn't carry (identical
records apart from `planId`); needs EME's site API (`api.energymadeeasy.gov.au/consumerplan/plan/<id>`, `tags`) in
the importer.

### Validating plans
Built: Confirm this plan (plan browser and HA), 2 confirmations = Confirmed, the weekly EME check and badges.
Later: the badges in HA's library steps.

### Plan browser
Later: a plan comparison (two plans' cost for a typical day).

## Next
- Library steps: show "retailers with no library plans here yet" (from `plans/AU/retailers.json`) as a prompt to
  share one.
- Control loads in Build a plan.

## Yearly
- **Review the "cents entered as dollars" rule** (each August, after the 1 July price changes; maintainer
  2026-12-01; a scheduled task reminds): are $2/kWh and $20/day still above every real price (demand-heavy
  business plans, new tariffs)? Are 5c-$1.50/kWh and 20c-$10/day still the believable ranges? List the library's
  highest rates and supply charges and the plans carrying the "cents entered as dollars" note; adjust
  `CENTS_LIMITS` in `engine/importers/cdr.py` if needed. Last reviewed: 2026-12-01 (set up).

## Later (not started)
- **New Zealand** (researched 2026-12-02): NZ's Open Electricity (Customer and Product Data Act 2025) requires every
  retailer offering generally available tariffs to provide product data (tariff plans) from **1 July 2027**;
  ~15,000 plans, 39 network reporting regions. Until then: no public feed (Powerswitch has negotiated data; ahiko.nz
  sells an API). When the standard is published: an importer for its format, NZ networks (EDBs) and regions,
  NZ GST (15%), `Pacific/Auckland`; the plan format already has `country`. Check the standards in 2027 H1.
  Others: US has NREL/OpenEI's Utility Rate Database (free API key, 3,700+ utilities, quality varies); UK only
  per-supplier APIs (Octopus) until its Tariff Interoperability rules (consulted May 2026).
- **Scale** (measured 2026-12-02 at 1,558 plans): the plan browser build is ~4.7 KB a plan (~175 MB at AU + NZ,
  under Pages' 1 GB); split its per-state files by customer type too if NSW's (~5 MB) feels slow. Workflow
  checkouts are depth 1, so git history isn't a cost for years. `plans/retired.json` (~150 bytes a pruned plan):
  drop entries after a few years if it grows.
- **Use live Energy Made Easy in Home Assistant**: state → DNSP → retailer → plan converted on the spot, with the
  library as fallback.
- **Export to Energy Manager** (maintainer 2026-12-02): `engine/importers/energy_manager.py` is kept as a reference
  for its format.
- **Wholesale-priced retailers** (Amber, Localvolts: prices follow the market, updated every 5 minutes): no fixed
  plan exists to convert. Would need a live price source (their APIs, or an existing HA integration's price
  sensor) as a plan's import/export price, metered by the same ledgers.
- **Wizard: edit the current plan** (pre-fill the steps from the entry's plan, e.g. after a price change) rather
  than building from scratch.
- **Wizard: more of the format:** public holidays as Sunday/Saturday, seasons, demand charges, controlled load.
- **Check shared plans automatically:** a workflow on `plan`-labelled issues that runs `validate_plans.py` on the
  pasted Plan JSON and comments the errors/warnings (read the body only via `github-script` or `env:`).
- **Plan comparison: library plans not added** (maintainer 2026-12-02): price plans you haven't added on your usage
  (an action fetching a few library plans and replaying the statistics through them). The comparison of added plans
  is built (bill estimates, Cheapest Plan).
- **Discounts / concessions / GST-exclusive plans** in the bill estimate.

## Decided against (and why)
- **`_used` sensors for capped control-load rates** (maintainer 2026-12-02): no library plan has one and the
  maintainer has never seen one; the meters would still price such a cap correctly (the ledger tiers every
  stream), only the visible counter is missing. Revisit if such a plan turns up.
- **Translated names for Active tariff's entities** (maintainer 2026-12-01): HA translates names only with
  `has_entity_name`, which puts the device name first ("Active Tariff Grid - Import Price"), and renaming the
  device to "Grid" would change names people pick in the Energy dashboard. They keep `_attr_name`.
- **Postcode data from Australia Post, G-NAF or community CSVs** (2026-12-01): Australia Post's files are for
  non-commercial reference only, G-NAF has its own EULA, community CSVs mix sources of unclear licence. ABS Postal
  Areas (CC BY 4.0) instead. A reverse-geocoding service: the location would leave Home Assistant.
- **MIT licence** (2026-11-20): the repo was already GPL-3.0 from Phase 1; maintainer chose to keep GPL-3.0.
- **Adding tariff plans to utility_meter_next_gen (cabberley/utility_meter_evolved)** (2026-11-20): a second
  integration's worth of code in someone else's project, and Abode Power Tariffs (Apache-2.0) couldn't be copied
  into MIT code anyway. Built here instead, written fresh (Abode used only as a reference).
- **Driving a `utility_meter` select at period boundaries** (Abode's approach) (2026-11-20): the ledger meters
  directly, splitting increases across boundaries by time instead of crediting whichever tariff is selected.
- **Re-reading the source at boundary ticks** (2026-11-20): moves the baseline forward and defeats the time split
  (see CLAUDE.md).

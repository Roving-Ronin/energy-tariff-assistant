# CLAUDE-TODO

Work that's planned, waiting on something, or decided against, with what's needed to pick it up again. Read
this at the start of a session (CLAUDE.md points here); update it when an item moves, and delete items once
they're released. Newest decisions win: date each status line. Once something is built, its rules and traps go
in CLAUDE.md and its item here goes (git history keeps the design notes).

## Waiting

### Before telling people to install it
**Status (2026-12-10):** stable releases are out (v1.0.0, v1.1.0, v1.2.0, the last published from #170). Still left
from the old "first stable release" list:
- The README still opens with "Under development: please don't install this yet." Remove it when the maintainer is
  happy for others to install.
- The Google Drive backup workflow is still **disabled** (maintainer 2026-12-02: it would back up on every push). Add
  its three secrets and enable it when development settles.
- v1.0.0 and v1.1.0 were published with GitHub's generated notes, so CHANGELOG.md jumps from v0.2.0b3 to v1.2.0.
  Release through Auto Release (a `## vX.Y.Z (date)` section) from now on.

### Full import (staged rollout)
**Status (2026-12-10):** **stage 3** (Residential + Business, all pricing, no limit; `scripts/import_schedule.json`)
since 2026-12-02. Every scheduled stage 3 run so far succeeded: VIC 12-04 (Residential 53 min / Business 50 min),
SA 12-05 (28 / 20), ACT 12-06 (21 / 18), TAS 12-07 (25 / 19), NSW 12-09 (78 / 61): far under the 6-hour job limit.
QLD's scheduled runs were dropped by GitHub; run by hand 12-10 (#172, #173). Scheduled runs start hours late (NSW's
~10 h) and a late one can cancel a queued run in the same concurrency group, so check each state ran. Left: read the stage 3 PRs' skip reasons (for "Plans the format can't express yet" below). NT later.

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

### Gas plans from Energy Made Easy (in progress)
**Status (2026-12-10):** library side merged (#176: format v2, converter, importer `--fuel gas`, workflow **Import
Gas Plans**, `plans/AU/Gas/`, `plans/index/gas/`; rules in CLAUDE.md, "Gas plans"). Residential imported for NSW,
QLD, ACT, SA (VIC running). The plan browser's fuel choice, gas coverage and the gas postcode table (→
`excluded_postcodes`) in their PR. Next:
- **Weekly gas imports** (maintainer 2026-12-11): every state in one run, Mondays (Residential 01:13 UTC, Business
  05:13 UTC). Business gas hasn't been imported yet: the first Monday run brings it in (or run Import Gas Plans → ALL,
  Business by hand). Check the first scheduled runs finished before the EME check.
- The weekly EME check, pruning and renaming for gas (the tools take one fuel; electricity by default).
- **Gas in Home Assistant** (2026-12-11): stage 1 (engine) and stage 2 (the Gas Tariff device, gas plan entries,
  enter_gas_bill; CLAUDE.md "Gas Tariff") done; **stage 3** (the library step's Fuel choice, the gas index, plan ID
  lookup and postcode table, one zone per retailer, update entities for gas plans) done 2026-12-11. The gas manifest's
  part paths pointed at electricity's parts (`build_index.split` wrote `plans/index/<part>` for both): fixed with it.
  Since 2026-12-11 days after the last entered bill take that bill's heat value and correction (maintainer: the
  fallback until the next bill's are entered, which reprices its days), so stage 4 only improves the first bill and
  Victoria's day-to-day values. INT139a checked 2026-12-11 (`int139a_v4_daily_zonal_heating_1.csv` in NEMWeb
  `Reports/Current/VicGas/`, 146 zones named by place, "VIC Ballarat", ~20 of them plant; ~9:30 am, last 90 gas days; columns gas_date, hv_zone (400-699), hv_zone_desc,
  heating_value in GJ/1000 m³ = MJ/m³, current_date; INT188 maps transmission meters only, so a household picks its
  zone by name). **Stage 4** (the Victorian heating values table and the `gas_heating_zone` option) done 2026-12-11; SA's
  published typical figure wasn't added (no source checked; the last bill's figures stand in). Check the first
  scheduled **Gas Heating Values (AEMO)** run reaches NEMWeb from GitHub (Synergy refuses GitHub's runners). Then the
  UBA contract gains the gas IDs. **Release v1.4.0 once stages 3 and 4 are in** (maintainer 2026-12-11: v1.4.x
  for gas, v1.5.x for water; no users waiting).

- **Home Assistant** (maintainer 2026-12-10): a gas meter sensor in m³; MJ = m³ x heat value x correction factor
  (his CovaU bill: 178 m³ x 1.0000 multiplier x 0.9708 correction x 38.66 MJ/m³ = 6,680.54 MJ). Values per bill
  entered (or read from the bill), else published ones (Victoria: AEMO's daily zonal heating values, INT139a, with
  INT188's zone mapping; SA Government's typical 38.61 MJ/m³ and 1.0139), else a typical 38.5 and 1.0; entering a
  bill's values recounts that bill period from the recorder's statistics. AEMO's STTM, Gas Bulletin Board and other
  DWGM reports give no household heating value or correction factor (checked 2026-12-10). The engine counts in the
  plan's unit (`up_to_mj` read as the tier limit). The Energy dashboard's gas price units: check before building.
  Dual-fuel: none listed today.
- **Blocks on basic meters** (maintainer 2026-12-10): gas meters here are mostly read every 2-3 months, so nobody
  knows each day's use and retailers bill a "per day" block as **limit x the bill's days** across the whole bill
  (30 MJ/day over 90 days: the first 2,700 MJ at step 1, however the use fell). P1M blocks: limit x the bill's
  months; P2M is per bill already. The plan keeps the published per-day figures; the **ledger** prices the bill
  period as a whole: during the bill against limit x days so far (an estimate), and when the bill's read dates,
  readings, heat value and correction factor are entered, the period's m³ → MJ again, the blocks repriced against
  limit x the bill's days (read to read) and the totals recounted. UBA reads ETA's figures, so its bill follows.
- **Entering a bill** (maintainer 2026-12-10, electricity, gas and water): confirm the period's start (suggested: the
  day after the last bill's read date) and the read that made this bill (date and reading; gas also heat value and
  correction factor). The read date starts the next bill period, so read-based billing (`billing_mode: reads`) is
  set from bills instead of by hand; the readings check counted usage against the bill. Entry is UBA's
  (`invoices.py`): **with ETA**, UBA sets the start through ETA's `start_bill_period` (one set of periods); **without
  ETA**, UBA keeps the starts and reads itself (its own read-based periods). ETA stays optional for UBA. Item for
  UBA's to-do too (its chat).

### Water charges (planned, after gas)
**Status (2026-12-09):** maintainer: add to the to-do; not started. No data feed: each water authority publishes its
own prices once a year (usually from 1 July), often as a PDF or council fees document (NSW alone: Sydney Water,
Hunter Water and ~90 council-run utilities). So a **hand-kept library** like the Synergy plans: added a utility at a
time (maintainer, PRs, the submission form), checked yearly. Structure: fixed water access / sewerage / stormwater
charges per quarter or year; usage per kL, sometimes a higher step above a yearly threshold; sewerage usage on some
(a share of water used). HA: a water price sensor per kL, cost totals, a water meter sensor. Start with a handful of
utilities and let the community fill in the rest.
- **No import schedule** (maintainer 2026-12-11): no feed, charges change once a year (mostly 1 July; some set for
  several years with a yearly update), so a yearly update by hand from `sources.json`, with an August reminder like
  the cents check.
- **Where each utility's charges come from** (maintainer 2026-12-10: so a yearly update isn't research again):
  `plans/AU/Water/sources.json`, hand-kept: per utility its name, the area it serves (council areas and postcodes),
  the page or PDF its charges came from, when they usually change (most 1 July) and when last checked. Each water plan's
  `source` names its document too. A yearly reminder lists the utilities due; the water postcode table (for the
  plan browser's Postcode box and HA's postcode step) comes from the same file, and water coverage shows which
  utilities have charges in the library. The plan browser's Water choice is a "Coming soon" placeholder until then.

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

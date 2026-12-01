# CLAUDE-TODO

Work that's planned, waiting on something, or decided against, with what's needed to pick it up again. Read
this at the start of a session (CLAUDE.md points here); update it when an item moves, and delete items once
they're released. Newest decisions win: date each status line.

## Waiting

### v0.1.0: first release
**Status (2026-12-01):** pre-releases b1-b5 out; b6 (postcode step) released 2026-12-01 (#72); b7 (2620 fix, Confirm this plan in HA) released 2026-12-01 (#78); b8 (index split in HA, retired plans) in its release PR. CovaU SolarMax reviewed against the maintainer's bill (#73).
README warns not to install while under development: remove that warning for v0.1.0.
Repo topics are set (HACS Validate passes). Before releasing v0.1.0:
- Run it on a live Home Assistant 2026.11 (tests only ran on 2026.2.3, the `hacs.json` minimum): setup from the
  library, the maintainer's own Sigenergy import/export sensors, check the Covau plan's prices and a day's meters
  against the Energy dashboard.
- Google Drive backup secrets (`GDRIVE_CLIENT_ID`, `GDRIVE_CLIENT_SECRET`, `GDRIVE_REFRESH_TOKEN`), or that
  workflow fails on every push to main.
- Feedback from testing v0.1.0b1; then a `## v0.1.0 (YYYY-MM-DD)` CHANGELOG section (TL;DR rewritten) and a PR
  titled `v0.1.0: …`.

### Library at scale (agreed 2026-11-21)
**Status (2026-12-02):** step 4 (full import) under way as a staged rollout in `scripts/import_schedule.json`
(maintainer): **stage 1** (from 2026-12-02) Residential, 10 per retailer, all pricing; if no issues, **stage 2**
Residential all + Business 5 (after v0.1.0b8 is released and installed: HA on b7 reads the whole plans/index.json); if no issues,
**stage 3** Residential + Business all.
**Earlier (2026-12-01, later):** step 2 (index split) built: `plans/index/` per state and customer type + manifest for HA, one file per state for the plan browser (asks for a state or postcode first). Next: the full import.
**Earlier (2026-12-01):** weekly limited imports scheduled (each state, Residential, tou, 3 per retailer, auto-merged) to keep the
existing library current; the full import still waits for the index split (step 2).
Order: (1) plan versions and expiry in the EME importer: built 2026-11-21 (see CLAUDE.md, Import plans), (2) index split per state and customer type
(`index/AU-NSW-residential.json`; HA and the plan browser load only what's picked; plan paths unchanged),
(3) weekly EME check + badges (built 2026-12-01), (4) full import, scheduled and staggered per state/customer type (~22,000 files:
NSW 7,032 res / 4,719 bus, VIC 3,430 / 2,466, QLD 1,448 / 953, SA 604 / 430, ACT 559 / 207, TAS 75 / 72).
Decided (maintainer 2026-11-22): import PRs auto-merge once the checks pass (the import job runs them and merges). WA: Synergy and Horizon Power scrapers built
(2026-11-21); NT later.

### Location → postcode → distributor, retailers and plans (design 2026-11-21, with step 2 above)
**Status (2026-12-01, later):** both tables on main (#68/#70 points v2, Retailer coverage run wrote `plans/postcodes.json`); HA setup step "Your postcode" built (#71, released in v0.1.0b6). Plan browser Postcode box built (2026-12-01). Still to do: hiding plans that exclude a postcode needs per-plan postcodes in the index (not done: distributor-level only).
**Earlier (2026-12-01):** coverage check done (PR #61, run 46564539661): **all 17,616 current electricity plans
list included postcodes** (none use excluded postcodes; list = plan detail in 74 of 74 checked). 2,221 distinct
postcodes across the 13 distributors; 158 under more than one (boundaries). So the postcode table can be built
from EME plan geography, no boundary files needed. Next: decide the design details, then build the table.
Suggest the user's distributor and plans from Home Assistant's Home zone, **as a suggestion they confirm**.
- **Offline only:** HA's home latitude/longitude → nearest postcode centre from a small shipped table (~3,000
  postcodes, tens of KB). No reverse-geocoding service; the location never leaves HA (not to GitHub either).
- **Postcode → distributor(s) and retailers** from a derived table built from Energy Made Easy plan geography
  (distributors, included/excluded postcodes): facts only, like `retailers.json`. One distributor: preselect it
  and the state. Two (boundary postcodes, e.g. Ausgrid/Endeavour): offer just those. Retailers and plans: only
  those sold there; plans that exclude the postcode are hidden.
- **Postcode first digit** narrows to a state as a sanity check and fallback: 0 NT (08xx-09xx) / ACT (02xx);
  1-2 NSW, except **ACT 2600-2618 and 2900-2920**; 3/8 VIC; 4/9 QLD; 5 SA; 6 WA; 7 TAS. Jervis Bay 2540 is an
  oddity; border towns follow their own state (Queanbeyan 2620 NSW, Albury 2640 NSW). 1xxx is PO boxes / large
  receivers, never a supply address: ask the user to check. A postcode that doesn't fit HA's state/time zone means
  the location guess is wrong: just ask for the postcode.
- **Why only a suggestion:** nearest-centre can pick a neighbouring postcode near an edge; the Home zone may never
  have been set (defaults elsewhere); network boundary files are partial and caveated (Ausgrid's Data.NSW area:
  not for "legal service boundaries"), and there's no single national DNSP-boundary dataset. Setup says "you look
  to be in 2580 (Essential Energy), is that right?" with the postcode editable; the bill names the distributor.
- **First task:** done (above): every plan lists its postcodes.
- **Postcode centres (agreed 2026-12-01; tables in PR, then run Postcode Points (ABS)):** source = ABS ASGS **Postal Areas (POA)**,
  CC BY 4.0 (attribution: "Based on Australian Bureau of Statistics data"), Edition 4 (2026) when its Non ABS
  Structures are out, else Edition 3. Not Australia Post's files (paid licence for business use), not G-NAF (own
  EULA), not community CSVs whose licence mixes sources. POAs are the ABS's Mesh Block approximation of postcodes
  (not Australia Post's boundaries): fine for a suggestion the user confirms.
  - `scripts/build_postcodes.py` (by hand, needs GDAL/`pyogrio`; not a weekly job: POAs change every 5 years):
    reads the POA GeoPackage, keeps postcodes with any electricity plan (plus ACT/NSW/VIC/QLD/SA/TAS others),
    writes `custom_components/energy_tariff_assistant/data/postcodes.json`: per postcode a **representative point**
    (inside the area, not a centroid that can fall outside a crescent-shaped one) and a bounding box, coordinates
    to 3 decimals (~100 m). ~2,600 rows, ~100 KB. Licence note in the file and README.
  - Lookup in HA: postcodes whose box contains the home point, nearest representative point among those; none
    (offshore, a typo'd Home zone): nearest overall, then the state/time-zone sanity check.
- **Postcode → distributors table:** `plans/postcodes.json`, written by the weekly Retailer coverage workflow
  (it already reads every plan's geography): postcode → distributors → plan count. Facts only. HA reads it with
  the library index; the plan browser gets a Postcode box (type one, see its distributors and plans).
- **Setup:** first plan's flow opens with "Your postcode" (pre-filled from the Home zone, editable) → distributor
  (pre-selected, or a choice of the 2 at a boundary) → retailers/plans sold there. Stored on Active Tariff
  (`postcode`, changeable in its options) so later plan additions start filtered. No location or postcode leaves HA.

### WA scrapers (2026-11-21)
**Status (2026-12-01):** both done. Horizon Power weekly from GitHub (merges itself). Synergy's four plans (A1,
Midday Saver, K1, EV Add On, from 1 July 2026) are in the library from saved pages; the DEBS schedule (1 July 2026:
10c 3pm-9pm, 2c otherwise) matches. Synergy is refused from GitHub (403), so the next price change (1 July) is a
by-hand `--from` run; Horizon's weekly run opens an issue when A2/K2 stop matching A1/K1.

### Validating plans (design agreed 2026-11-21, after the importer)
**Status (2026-11-21):** 2 and 3 built as one-click: Confirm this plan → pre-filled issue → Plan feedback
workflow records it (no review PR, maintainer's choice: HACS users have GitHub accounts); 2 confirmations =
Confirmed (maintainer, 2026-11-21). Confirm this plan in HA's Configure menu built (2026-12-01). 1 (weekly EME check + badges) built (2026-12-01, PR). Later: the badges in HA's library steps.
Statuses, shown as badges in the plan browser (and later in HA's library steps): **not checked** → **matches
Energy Made Easy** (or **differs from EME**) → **confirmed by N customers**. **Never one issue per plan**: the
library could hold thousands of plans.
1. **Automatic, weekly:** the library check (as proven on Covau) for every library plan with a plan ID. Results
   go in a generated `plans/checks.json` (per file: status matches / differs / not on EME any more, date,
   number of differing time ranges; no CDR plan text), committed like `retailers.json`; the plan browser reads it
   for the badges and a "Differs from EME" filter. Differences are fixed in batches by the maintainer (or a
   re-import), not by issues. "Matches EME" isn't "confirmed": EME can be wrong (Covau's AEST).
2. **People:** **Confirm this plan** on each plan page and in HA's Configure menu (next to Share this plan) opens a
   short pre-filled GitHub form: plan file, checked against (bill / fact sheet / EME) and its date, yes or no per
   part (rates, times, caps, supply, feed-in). A "no" is a correction, like Report a problem. Nothing sent from HA;
   no meter data or IDs.
3. **Recording confirmations:** a workflow reads the form (`github-script` only), checks the plan file exists, and
   adds the confirmation to an optional `checks` list on the plan (schema addition) in a PR the maintainer
   approves, batching confirmations so it isn't one PR each. One confirmation clears `needs_review`.

### Plan browser (GitHub Pages)
**Status (2026-12-01):** live, with a Postcode box. Still to do: a plan comparison (two
plans' cost for a typical day).

## Next (v0.2)
- **Controlled load:** streams are in the format (`controlled_load`), the resolver handles them. Needs an energy
  sensor per controlled-load stream in the flow, ledgers, entities, and its supply charge in the bill.

### Retailer coverage: settled (2026-11-20)
**Status (2026-11-20):** diagnostics run: 38 of the 39 empty paths report `totalRecords: 0` on Energy Made Easy
itself (really no plans listed, e.g. Localvolts, whose prices follow the wholesale market live and so publish no
fixed plans); `perpetual` has gas plans only. The CDR Register's brand summary has 84 energy brands but no
`productBaseUri`, so the AER list is the only source of paths; brands in the Register but not the list are now
reported as `register_brands_not_in_list` (a warning in the workflow).

## Next (after retailer coverage has data)
- **Wizard and library: suggest retailers by DNSP** from `plans/retailers.json` (fetched like `index.json`):
  in Build a plan, ask the DNSP before the retailer and offer the retailers selling there; in the library, show
  "retailers with no library plans here yet" as a prompt to share one.
- **Importer from Energy Made Easy** (design agreed 2026-11-20; converter in PR #11, `engine/importers/cdr.py`;
  next: a script/workflow fetching real plan detail to convert and add as test samples):
  - **Source:** CDR Get Generic Plan Detail (`/energy/plans/{planId}`, `x-v: 3`, no auth) for one plan at a time;
    plan ids from Get Generic Plans. Current plans only (no history or future), NEM states incl. VIC (DEECA).
  - **Converter** (`engine/importers/cdr.py`, pure, tested on real plan-detail samples): `electricityContract`
    → `ha_tariff_plan`: `tariffPeriod` dates → `effective_from`/`to` (several periods → seasons or plan versions);
    `dailySupplyCharge` → `supply_charge`; `singleRate` / `timeOfUseRates` (days, start/end times) → import periods
    and windows; rate blocks (`unitPrice` + `volume`) → `tiers`; `solarFeedInTariff` single / time-varying (with
    volume caps) → export periods; `demandCharges` → `demand`; `controlledLoad` → `controlled_load`;
    `geography.distributors` → `dnsp` (via the retailer-coverage DNSP map), `customerType` → `customer_type`.
    **Add GST**: check the standard's wording, but CDR prices are understood to be GST-exclusive. Discounts,
    pay-on-time conditions, incentives and fees go in `notes`, not prices. Plans that can't be represented
    (wholesale-linked e.g. Amber, `FLEXIBLE` pricing) are skipped with a reason, never guessed.
  - **Use 1, library importer:** built (`scripts/import_eme_plans.py`; plan versions, expiry and kept period ids:
    see CLAUDE.md, Import plans); weekly per state since 2026-12-01.
  - **Use 2, live in Home Assistant**: state → DNSP → retailer → plan from Energy Made Easy, converted on the spot
    (`async_add_executor_job` for the conversion if it gets heavy), with the library as fallback.
  - ~17,600 electricity plans: fetch on demand or per DNSP, not all weekly.
  - **First real run (2026-11-20):** 111 plans (3 per path), 108 converted and valid, 3 skipped (2 stepped
    rates on an unsupported reset period, 1 season off month boundaries); pricing models TOU 33, TOU+CL 29,
    single 28, single+CL 21; time zones LOCAL 82, AEST 15, absent 14. Artifacts can't be downloaded from this
    workspace (Azure blob host not allowed), so the check now logs full reasons, converter-note counts and a
    **library check** (library plans found in the listing are converted and priced against the library copy).
  - **Second run (2026-11-21):** 112 plans, 109 converted, 3 skipped. Library check, now logged in full as time
    ranges: Covau SolarMax **says AEST** on Energy Made Easy, so every January window is an hour later than the
    library (local time); July import agrees exactly. Essential Energy follows local time ("AEST or AEDST"), so
    either Covau's data or the library is wrong. **Settled:** CovaU bills on local time (maintainer, 2026-11-21),
    so the library is right and its EME data isn't: `RETAILER_CLOCKS` overrides it. Rule otherwise: the plan's
    stated zone wins, absent uses the network's clock (Evoenergy, TasNetworks: AEST; others local), and a
    disagreement adds a review note. **Feed-in:** converted pays 16.5c all day vs library 15c super FiT (18:00-21:00, 30 kWh/day) then
    5c: 15c x 1.1, so the converter adds GST to feed-in (import matches exactly after x1.1, so only feed-in is
    affected); and the cap and the 5c rate are missing: WATTever shows SolarMax's feed-in as a condition, "15c per
    kWh for the first 30kWh exported per day. 5c per kWh for exports at all other times", i.e. stepped FiT only in
    the description (CDS standards-maintenance #520). GST fixed (2026-11-21): residential and unstated feed-in as published, business feed-in +GST (bill amounts;
    claiming it back is the business's accounting). Feed-in steps (2026-11-21): not text after all. The
    data splits them over separate entries (capped block + the rest for the same times, seasons as dated
    entries; seen in Covau, Flow Power, 1st Energy, Red Energy); the converter read only the first. Now combined
    (see CLAUDE.md); the check logs `FEED-IN TEXT` lines for entries whose text has numbers.
  - **Real samples:** Actions → **CDR conversion check** (`scripts/check_cdr_conversion.py`) converts a few plans per
    path and uploads `report.json` + raw details as an artifact (not committed). Use it to find what real data
    does that the hand-written samples don't, and add trimmed cases to `tests/test_importer_cdr.py`.

## Pruning (built 2026-12-02, PR)
Monthly: plans ended more than 13 months ago are deleted whatever their review status (maintainer 2026-12-02);
keep list `scripts/keep_plans.json`; `plans/retired.json` keeps replacements. Later: drop `retired.json` entries
after a few years if it grows (each ~150 bytes).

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
- **Scale before the full import / NZ** (measured 2026-12-02, 1,558 plans; fixed 2026-12-02): the EME check (~1 s a
  plan) now runs one job per state and merges them; the schema test builds its validator once (60 s → 2 s; the
  whole suite 70 s → 16 s). The plan browser build is ~4.7 KB a plan (7.3 MB now; ~175 MB at AU + NZ, under Pages'
  1 GB). Git history: workflow checkouts are depth 1 (only the Google Drive backup takes it all), so it isn't a
  cost for years.
- **Wholesale-priced retailers** (Amber, Localvolts: prices follow the market, updated every 5 minutes): no fixed
  plan exists to convert. Would need a live price source (their APIs, or an existing HA integration's price
  sensor) as a plan's import/export price, metered by the same ledgers.
- **Wizard: edit the current plan** (pre-fill the steps from the entry's plan, e.g. after a price change) rather
  than building from scratch.
- **Wizard: more of the format:** public holidays as Sunday/Saturday, seasons, demand charges, controlled load.
- **Check shared plans automatically:** a workflow on `plan`-labelled issues that runs `validate_plans.py` on the
  pasted Plan JSON and comments the errors/warnings (read the body only via `github-script` or `env:`).
- **Plan library growth:** more AU plans (Ausgrid, Endeavour, Evoenergy, Energex/Ergon, CitiPower/Powercor,
  SA Power Networks...), ideally through the Energy Made Easy importer above.
- **Library update notice:** a Repairs issue when the library has a newer version of the entry's plan
  (`plan_source.library_file` is stored for this), showing the changed rates; never update silently.
- **Statistics import:** backfill per-period kWh/cost from long-term statistics of the source sensors, so a new
  setup isn't empty.
- **Discounts / concessions / GST-exclusive plans** in the bill estimate.

## Decided against (and why)
- **Translated names for Active tariff's entities** (maintainer 2026-12-01): HA translates names only with
  `has_entity_name`, which puts the device name first ("Active Tariff Grid - Import Price"), and renaming the
  device to "Grid" would change names people pick in the Energy dashboard. They keep `_attr_name`.
- **MIT licence** (2026-11-20): the repo was already GPL-3.0 from Phase 1; maintainer chose to keep GPL-3.0.
- **Adding tariff plans to utility_meter_next_gen (cabberley/utility_meter_evolved)** (2026-11-20): a second
  integration's worth of code in someone else's project, and Abode Power Tariffs (Apache-2.0) couldn't be copied
  into MIT code anyway. Built here instead, written fresh (Abode used only as a reference).
- **Driving a `utility_meter` select at period boundaries** (Abode's approach) (2026-11-20): the ledger meters
  directly, splitting increases across boundaries by time instead of crediting whichever tariff is selected.
- **Re-reading the source at boundary ticks** (2026-11-20): moves the baseline forward and defeats the time split
  (see CLAUDE.md).

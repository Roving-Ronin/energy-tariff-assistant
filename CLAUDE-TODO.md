# CLAUDE-TODO

Work that's planned, waiting on something, or decided against, with what's needed to pick it up again. Read
this at the start of a session (CLAUDE.md points here); update it when an item moves, and delete items once
they're released. Newest decisions win: date each status line. Once something is built, its rules and traps go
in CLAUDE.md and its item here goes (git history keeps the design notes).

## Waiting

### v0.1.0: first release
**Status (2026-12-02):** pre-releases b1-b9 out; b10 (plan ID search, demand charges, sibling plans, HA 2026.11) in its PR.
Before v0.1.0:
- Run it on a live Home Assistant 2026.11 (the `hacs.json` minimum; tests run on 2026.10.4, Python 3.14): setup from the
  library, the maintainer's Sigenergy import/export sensors, a day's meters against the Energy dashboard.
- Remove the README's "under development, don't install" warning.
- A `## v0.1.0 (YYYY-MM-DD)` CHANGELOG section (TL;DR rewritten) and a PR titled `v0.1.0: …`.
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

### Postcodes: plans that exclude a postcode
**Status (2026-12-02):** PR open (`feat/postcode-availability`): the importer writes `excluded_postcodes` (the
distributor's postcodes from `plans/AU/postcodes.json` that the CDR detail's `geography.includedPostcodes` leaves
out); HA's postcode step and the plan browser's Postcode box hide those plans. Library plans pick it up at their
state's next import (a change counts as an update); reviewed and hand-made plans don't. Real case: AGL "Residential
Smart Saver - BP Fuel New To AGL" (Essential Energy) isn't sold at 2580, 2582, 2620.

### Sibling plans: same name, different plan IDs (found 2026-12-02)
Retailers publish one plan ID per **network tariff** and/or **controlled-load combination**, often with one name.
The CDR feed doesn't say which; EME's site API does (`planData.tags`, see above). Checked:
- CovaU (Essential): identical prices, split by network tariff: BLNT3AU (ToU, basic meter) COV1118750SRE1,
  BLNT3AL (ToU, interval meter) COV1118747SRE1; with controlled load ("+ CL1"/"+ CL2" in the name): BLNRSS2
  (Sun Soaker) COV940736/940737SRE2, BLNT3AL COV1118748/1118749SRE1, BLNT3AU COV1118752SRE1 (no CL1 for basic).
- Origin (Endeavour): split by controlled loads, same name: Battery Charge ORI1202124MRE2 (CL2, N54) vs
  ORI1202126MRE2 (CL1 N50 + CL2); Battery Earner ORI1206298MRE1 (CL2) vs ORI1206297MRE1 (none). Our copies are
  right; only the names can't be told apart (a CL1 household could pick the CL2-only plan).
- AGL (Essential): tags "Time of use" (TOUS_CU), "Time of use with CL" (+ HW8_INT, Y18_INT), "Demand" (TOUD_INT).
Ideas, undecided: (1) label siblings by what differs, from our own data: "(CL1 + CL2)", "(CL2)", "(no controlled
load)", "(demand)"; (2) merge identical-price siblings into one library plan listing every plan ID (CovaU's 5
"+ CL" plans become 2); (3) or label by network tariff from EME's tags ("interval meter", "basic meter", "Sun
Soaker"), which needs the site API in the importer. Matching, update candidates and the same-plan check would
need to follow whichever is chosen.
**Status (2026-12-02): (1) and (2) in a PR** (stacked on the demand-charge PR); (3) not started, needs EME's site API.
**Found (CDR conversion check, 2026-12-02):** the CDR records of network-tariff siblings are identical apart from
`planId` and `lastUpdated` (COV1118750SRE1 vs COV1118747SRE1): the CDR feed has no meter-type or network-tariff
field, so (3) needs EME's site API, but (2) merging identical siblings is safe from CDR alone. Controlled-load
siblings differ in the CDR data (ORI1202124MRE2 vs ORI1202126MRE2: `controlledLoad` entries), so (1) works from it.

### Period ids that differ between siblings
CovaU's older plans name rates "Peak Charge"/"Off-Peak Charge" (ids `peak_charge`, `off_peak_charge`), newer
siblings "Peak"/"Off Peak" (`peak`, `off_peak`); AGL's "Domestic Time of Use Peak" gives
`domestic_time_of_use_peak`. Moving between siblings starts new meters and entities. Idea: `rate_name` drops a
trailing "Charge" and leading "Domestic Time of Use"; existing library plans keep their ids (`keep_ids`).
**Status (2026-12-02): in a PR** (`feat/period-names`). 10 library plans (CovaU, AGL) get the shorter names at
their state's next import, with their old ids.

### Demand charges: bill period and per-day rates (found 2026-12-02)
- AGL1055776MRE5 ("Demand", Essential) has "Peak Demand: Maximum Demand during Peak period in the month",
  `chargePeriod`/`measurementPeriod` MONTH, rate 17.07 in EME's data; **our library copy has no demand charge**.
  EME's plan page shows $0.1878/kW/day inc GST (17.07c ex GST x1.1), so the unit is **c/kW/day** despite MONTH;
  its worked example: 8 kW x 4.76c x 35 days = $13.33. Waiting on the CDR conversion check run (2026-12-02) to see
  whether the CDR record has it: our `DEMAND_MIN_PER_MONTH` rule would skip the whole plan, not drop the charge, so
  CDR may simply lack it. Then: never import a plan tagged Demand without its demand charge.
- Maintainer 2026-12-02: demand "in the month" is per **billing period** (the customer's), not a calendar month.
  Converter: MONTH / "month" / "billing period" -> `over: "bill"`; calendar `month` only when the text says
  "calendar month"; 12 months / 365 days stays rolling. A rate under $1 with MONTH -> per day (as AGL), not skipped.
- **CDR conversion check, 2026-12-02** (run 46777116343, `per_path` 0: every listed library plan): 1,286 tried,
  1,241 converted, 1,210 of those agree with the library. The 31 "differences" are all Red Energy feed-in options:
  `check_cdr_conversion.py` matches the library copy by DNSP only, so option A was compared with option B (fix: match
  `feed_in_option` too, as `check_eme_plans.py` does). **45 library plans the converter now skips, all with no demand
  charge in the library copy** (imported before demand support; the importer leaves plans it can't convert): AGL x4
  and Momentum Bill Boss (Ausgrid, Endeavour) x8 ("a month looks like a daily price"); CovaU Freedom TOU Demand x3,
  ENGIE Home Business x3, Next Business x1, Red BCNA x1 ("several month ranges"); Kogan x6, Powershop x4, Red x6
  ($0 demand: data incomplete); GEE x5 (6.71, 9.24: cents as dollars?); Alinta x1 (text months differ); plus 3
  EnergyAustralia ("feed-in option 1" with no other). These under-price bills: to fix.
- **Demand units** (raw CDR, 2026-12-02): `chargePeriod` can't be trusted. Momentum names carry the unit: "Peak
  Demand ($/kVA/month)" 5.1925 (Essential), "($/kW/month)" 7.00 (Energex), "High/Low Season Demand ($/kW/day)"
  0.0834-0.39485 (Ausgrid, Endeavour) all with MONTH; AGL "Peak Demand" 0.1707 MONTH is per day (x365/12 = $5.19,
  Essential's network monthly price). EME's page shows Momentum MOM1214315MRE1 as "$5.7118 per kW per day" (it's per
  kVA per month); householdbills.au shows 18.78c/kW/day (= 5.7118 x 12/365). Rule: a unit in the name wins; else
  under $1 = per day, over $1 = per month; monthly -> daily x 12/365 (today /30, ~1.4% out). MOM1162821MRE2 has
  0.01458 where its siblings have 0.39485: skip with a reason.
- **Status (2026-12-02): in a PR** (converter units, cents, several month ranges, Peak-period windows, bill period
  by default; importer ends plans whose data stops converting and revives them; `compare_plans` compares demand;
  the conversion check matches feed-in options). Against the 1,286 sampled records: skipped 45 -> 20 (16 $0 demand,
  1 Alinta, 3 EnergyAustralia "option 1"); 132 converted plans carry demand charges; none invalid. After merging,
  the next scheduled imports give the incomplete library demand plans their charges (or end the $0 ones).

### Billing cycle (found 2026-12-02, from the maintainer's bills)
Bill periods aren't a fixed day of the month: Red Energy about monthly, drifting (21 Apr-19 May 2025, 20 May-18
Jun; "next read within two days of"); Amber monthly from the 7th; GloBird **every 28 days** (4 Jun-1 Jul, 2 Jul-29
Jul, 30 Jul-26 Aug 2026) plus short first/last bills (14 days, 1 day) and a price change split mid-bill (27 days
old rate, 1 day new); CovaU follows meter reads (28 Aug-14 Sep 18 days first, 15 Sep-13 Oct 29, 14 Oct-10 Nov 28).
**Status (2026-12-02): merged (#98), out with the next release** (modes monthly / days / reads, Start bill period action, 45-day recount).
Active tariff only had `billing_day` (day of month, 1-28), used by per-bill caps and demand meters. Proposal: (1) billing cycle mode: monthly on day N (today's), every N days from a start date, or follows meter
reads; (2) a "New bill period started" action on Active tariff (now or a given date; a past date re-counts from
the day buckets) for reads that move a day or two, meter-read billing and switching retailers; (3) the converter
change above. Entry `VERSION` bump + migration (day N carries over).

### Validating plans
Built: Confirm this plan (plan browser and HA), 2 confirmations = Confirmed, the weekly EME check and badges.
Later: the badges in HA's library steps.

### Plan browser
Later: a plan comparison (two plans' cost for a typical day).

## Next (v0.2)
**Status (2026-12-02): in a PR** (`feat/controlled-load`): controlled loads (two slots on Active tariff, matched
by name with a per-plan override, price / cost / own supply totals; maintainer: keep the CL fee apart from the
house's supply charge) and Build a plan's distributor-first step with retailers selling there.
Same PR (maintainer 2026-12-02): totals as today / this bill / lifetime, "Grid -" dropped but for the grid prices,
"Control Load" in names, supply charge rates on the plan entries, Supply Charges (combined), demand totals only
when a plan has demand.
Still to do: in the library steps, show "retailers with no library plans here yet" as a prompt to share one;
`_used` sensors for capped controlled-load rates (none in the library); controlled load in Build a plan.

### Scheduled plan switch (maintainer 2026-12-02)
Add a new plan ahead of time (a retailer change, a new price list) and have Active Tariff switch to it, or to any
other installed plan, at a chosen date and time. Options: a blueprint shipped with the integration (time trigger
→ `energy_tariff_assistant.set_active_plan` or `select.select_option` on `select.eta_grid_active_tariff_plan`),
or built in (a "switch on" date on a plan entry, or a pending switch on Active Tariff's options, with a repair if
the plan is removed). Not started.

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
- **Statistics import:** backfill per-period kWh/cost from long-term statistics of the source sensors, so a new
  setup isn't empty.
- **Discounts / concessions / GST-exclusive plans** in the bill estimate.

## Decided against (and why)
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

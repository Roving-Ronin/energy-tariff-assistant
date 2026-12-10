// Energy Tariff Assistant plan browser. Plain JavaScript, no build step.
// Data: data/library.json (the list of parts, one per state) and data/library/<CC>-<REGION>.json (index entries +
// validation, written by scripts/build_site.py; loaded only for the states shown),
// the plan files themselves, data/coverage.json (from plans/AU/retailers.json) and data/postcodes.json
// (postcode -> distributor -> plans on Energy Made Easy, from plans/AU/postcodes.json). Each part names its fuel;
// gas has data/library/gas/, data/gas/coverage.json and data/gas/postcodes.json (from plans/AU/Gas/).
"use strict";

const REPO = "https://github.com/Roving-Ronin/energy-tariff-assistant";
const ISSUE_FORM = `${REPO}/issues/new`;
const MAX_URL_LENGTH = 7500; // same limit as share.py
const DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const DAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const DAY_SETS = { all: [0, 1, 2, 3, 4, 5, 6], weekdays: [0, 1, 2, 3, 4], weekends: [5, 6] };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const STATES = ["NSW", "ACT", "VIC", "QLD", "SA", "TAS", "WA", "NT"];
// Periods are coloured by price, so a rate in the wrong place stands out: import runs from green (cheapest)
// to red (dearest), feed-in from grey (lowest) to dark blue (highest).
const SCALES = {
  buy: ["#2f9e44", "#82c91e", "#fab005", "#fd7e14", "#e03131", "#a61e4d"],
  sell: ["#adb5bd", "#74c0fc", "#339af0", "#1c7ed6", "#1864ab"],
};
const RESET_LABEL = { day: "per day", month: "per month", bill: "per bill" };
const STREAM_LABEL = { import: "Import (buying)", export: "Export (selling)" };

// Fuels in the order shown; water has no plans yet (maintainer 2026-12-10: a placeholder)
// Each fuel has its own colour (style.css, [data-fuel]) and icon (our own drawings: a bolt, a flame, a drop), so the
// header and the fuel choice show which library you're in (maintainer 2026-12-11)
const FUELS = [
  { id: "electricity", label: "Electricity", unit: "kWh", network: "Distributor",
    icon: "M13.5 2 4.5 13.5h6L9.5 22l9-11.5h-6z" },
  { id: "gas", label: "Gas", unit: "MJ", network: "Gas network", data: "data/gas",
    icon: "M12 2.5c.6 3.2 5.5 5.6 5.5 11a5.5 5.5 0 0 1-11 0c0-2.6 1.3-4.3 2.6-5.4.1 2.1.9 3.4 2.2 3.9-.6-3.4 0-6.4.7-9.5z" },
  { id: "water", label: "Water", soon: true, icon: "M12 3c3.2 4.2 6.5 7.6 6.5 11.5a6.5 6.5 0 0 1-13 0C5.5 10.6 8.8 7.2 12 3z" },
];
const FUEL = Object.fromEntries(FUELS.map((f) => [f.id, f]));

const SVG_NS = "http://www.w3.org/2000/svg";
function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  for (const child of children.flat()) {
    if (child === null || child === undefined) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}
function fuelIcon(fuel) {
  return svg("svg", { viewBox: "0 0 24 24", width: "16", height: "16", class: "fuel-icon", "aria-hidden": "true" },
    svg("path", { d: FUEL[fuel].icon }));
}
// The page's colour follows the fuel shown
function showFuel(fuel) {
  document.body.dataset.fuel = fuel;
}

const state = { library: null, loaded: new Map(), coverage: {}, postcodes: {}, plans: new Map(), typePickerOpen: false };

// The fuel a page shows: ?fuel=gas, else electricity (links from before fuels have none)
function fuelOf(params) {
  const fuel = params.get("fuel");
  return FUEL[fuel] && !FUEL[fuel].soon ? fuel : "electricity";
}
function partFuel(part) {
  return part.fuel || "electricity";
}
// A fuel's coverage and postcode tables, loaded the first time they're needed (null when there are none)
async function fuelTables(fuel) {
  if (!(fuel in state.coverage)) {
    const dir = FUEL[fuel].data || "data";
    const [coverage, postcodes] = await Promise.all([
      getJSON(`${dir}/coverage.json`).catch(() => null), getJSON(`${dir}/postcodes.json`).catch(() => null)]);
    state.coverage[fuel] = coverage;
    state.postcodes[fuel] = postcodes;
  }
  return { coverage: state.coverage[fuel], postcodes: state.postcodes[fuel] };
}

// Electricity | Gas | Water (coming soon): a choice of pages, so each fuel keeps its own filters out of the others
function fuelPicker(path, fuel, params) {
  return h("div", { class: "fuels", role: "group", "aria-label": "Fuel" }, FUELS.map((f) => {
    if (f.soon) return h("span", { class: "fuel soon", title: "Coming soon", "data-fuel": f.id }, fuelIcon(f.id), f.label, h("small", {}, "Coming soon"));
    const next = new URLSearchParams();
    if (params.get("customer") !== null) next.set("customer", params.get("customer"));
    if (params.get("postcode")) next.set("postcode", params.get("postcode"));
    else if (params.get("state")) next.set("state", params.get("state"));
    if (f.id !== "electricity") next.set("fuel", f.id);
    return h("a", { class: f.id === fuel ? "fuel active" : "fuel", href: `#${path}${[...next].length ? `?${next}` : ""}`,
      "data-fuel": f.id, "aria-current": f.id === fuel ? "page" : null }, fuelIcon(f.id), f.label);
  }));
}

// ---------- the library, one part per state ----------

function planIdCell(ids) {
  // A merged plan has several IDs: the first, then "+N more" (all of them on hover), so one plan can't widen the
  // column for every row
  if (!ids.length) return h("td", { class: "nowrap" }, "—");
  const cell = h("td", { class: "nowrap", title: ids.join("\n") }, ids[0]);
  if (ids.length > 1) cell.append(h("div", { class: "more" }, `+${ids.length - 1} more`));
  return cell;
}

function partsWhere(test) {
  return state.library.parts.filter(test);
}
function loadedPlans(parts) {
  return parts.flatMap((p) => state.loaded.get(p.file) || []);
}
// Load the parts not loaded yet; true when something had to be fetched (the caller renders again).
async function ensureParts(parts) {
  const missing = parts.filter((p) => !state.loaded.has(p.file));
  if (!missing.length) return false;
  const label = missing.length === 1 ? `${missing[0].region} plans` : "the plans";
  app.replaceChildren(h("p", { class: "muted" }, `Loading ${label}…`));
  const loaded = await Promise.all(missing.map((p) => getJSON(p.file)));
  missing.forEach((p, i) => state.loaded.set(p.file, loaded[i].plans || []));
  return true;
}
const app = document.getElementById("app");

// ---------- small helpers ----------

// Build an element. Text is always set as text, never parsed as HTML: plan files come from contributors.
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "style") el.style.cssText = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

async function getJSON(url) {
  const response = await fetch(url, { cache: "no-cache" });
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  return response.json();
}

function dollars(value) {
  if (typeof value !== "number") return "?";
  return `$${value.toFixed(Math.max(2, decimals(value)))}`;
}
function decimals(value) {
  const text = String(value);
  return text.includes(".") ? text.split(".")[1].length : 0;
}
function today() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function hhmm(minutes) {
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}
function minutesOf(text) {
  const [hours, mins] = String(text).split(":").map(Number);
  return hours * 60 + mins;
}
// "Nov – Mar", or "Apr – May, Sep – Oct" for months that aren't one run (December wraps to January)
function monthRange(months) {
  const set = new Set(months);
  if (set.size === 12) return "All year";
  const starts = [...set].filter((m) => !set.has(m === 1 ? 12 : m - 1)).sort((a, b) => a - b);
  return starts.map((start) => {
    let end = start;
    while (set.has(end === 12 ? 1 : end + 1)) end = end === 12 ? 1 : end + 1;
    return start === end ? MONTHS[start - 1] : `${MONTHS[start - 1]}\u00a0–\u00a0${MONTHS[end - 1]}`;
  }).join(", ");
}

function seasonName(season, seasons) {
  const months = (seasons || {})[season];
  return months && months.length ? monthRange(months) : title(season.replace(/_/g, " "));
}

const SOURCE_NAMES = { EME: "Energy Made Easy" };

// The source's name, linked to the plan's own page when there is one (Energy Made Easy: plan?id=<plan ID>)
function sourceLink(plan) {
  const source = plan.source || {};
  const name = SOURCE_NAMES[source.type] || title(source.type || "?");
  let url = /^https?:\/\//i.test(source.url || "") ? source.url : null;
  if (source.type === "EME" && plan.plan_id && (!url || !url.includes("plan?id="))) {
    url = `https://www.energymadeeasy.gov.au/plan?id=${encodeURIComponent(plan.plan_id)}`;
  }
  return url ? h("a", { href: url, rel: "noopener noreferrer" }, name) : name;
}

function title(text) {
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : "";
}

// Hash routes: #/?filters, #/plan/<file>, #/coverage?filters
function route() {
  const raw = location.hash.replace(/^#/, "") || "/";
  const [path, query = ""] = raw.split("?");
  return { path, params: new URLSearchParams(query) };
}
function go(path, params) {
  const query = params && [...params].length ? `?${params}` : "";
  const target = `#${path}${query}`;
  if (location.hash !== target) history.replaceState(null, "", target);
}

function status(entry) {
  const now = today();
  if (entry.effective_to && entry.effective_to < now) return "expired";
  if (entry.effective_from > now) return "upcoming";
  return "current";
}

function badges(entry) {
  // Current / Expired / Upcoming first, then review and checks (maintainer 2026-12-03)
  const when = status(entry);
  const out = [h("span", { class: when === "current" ? "badge ok" : "badge plain" }, title(when))];
  if (entry.errors.length) out.push(h("span", { class: "badge err" }, `${entry.errors.length} error${entry.errors.length > 1 ? "s" : ""}`));
  if (entry.warnings.length) out.push(h("span", { class: "badge warn" }, `${entry.warnings.length} warning${entry.warnings.length > 1 ? "s" : ""}`));
  const confirmed = entry.confirmations || 0;
  const needed = state.library.confirmations_needed || 2;
  if (entry.needs_review) {
    out.push(h("span", { class: "badge review", title: `Not yet confirmed by ${needed} people on the plan, or a problem was reported` }, "Needs review"));
    if (confirmed) out.push(h("span", { class: "badge plain", title: "People on this plan who confirmed it matches their bill" },
      `${confirmed} of ${needed} confirmations`));
  } else if (confirmed) {
    out.push(h("span", { class: "badge confirmed", title: "Confirmed to match their bill by people on this plan" },
      confirmed > 1 ? `Confirmed by ${confirmed}` : "Confirmed"));
  }
  const check = entry.eme_check;
  if (check) {
    const on = ` (checked ${check.checked})`;
    if (check.status === "matches") out.push(h("span", { class: "badge eme", title: `Energy Made Easy's copy prices the same${on}. Not the same as confirmed: Energy Made Easy can be wrong.` }, "Matches EME"));
    else if (check.status === "differs") out.push(h("span", { class: "badge warn", title: `Energy Made Easy's copy prices differently in ${check.differences} time range${check.differences === 1 ? "" : "s"}${on}` }, "Differs from EME"));
    else if (check.status === "not_listed") out.push(h("span", { class: "badge plain", title: `Energy Made Easy no longer lists this plan ID${on}` }, "Not on EME"));
  }
  return out;
}

// ---------- plan maths (mirrors engine/model.py and engine/resolver.py) ----------

function windowDays(value) {
  if (value === undefined) return DAY_SETS.all;
  if (typeof value === "string") return DAY_SETS[value] || [];
  return value.map((name) => DAY_NAMES.indexOf(name)).filter((i) => i >= 0);
}

// Pieces of one listed day a window covers, end exclusive. A window ending at or before its start
// wraps: start to midnight and midnight to end, both on the listed day (as Window.segments does).
function segments(win) {
  if (win.all_day) return [[0, 1440]];
  const start = minutesOf(win.start);
  const end = minutesOf(win.end);
  if (end > start) return [[start, end]];
  const pieces = [[start, 1440]];
  if (end > 0) pieces.push([0, end]);
  return pieces;
}

function covers(win, weekday, minute, season) {
  if (!windowDays(win.days).includes(weekday)) return false;
  if (win.seasons && win.seasons.length && !win.seasons.includes(season)) return false;
  return segments(win).some(([lo, hi]) => lo <= minute && minute < hi);
}

function defaultPeriod(periods) {
  return periods.find((p) => p.default) || (periods.length === 1 ? periods[0] : null);
}

// First non-default period whose window covers the moment, else the default (Resolver._period).
function periodAt(periods, weekday, minute, season) {
  for (const period of periods) {
    if (period.default) continue;
    if ((period.windows || []).some((w) => covers(w, weekday, minute, season))) return period;
  }
  return defaultPeriod(periods);
}

// One day as [startMinute, endMinute, period] runs.
function dayRuns(periods, weekday, season) {
  const cuts = new Set([0, 1440]);
  for (const period of periods) {
    for (const win of period.windows || []) for (const [lo, hi] of segments(win)) { cuts.add(lo); cuts.add(hi); }
  }
  const points = [...cuts].sort((a, b) => a - b);
  const runs = [];
  for (let i = 0; i < points.length - 1; i++) {
    const period = periodAt(periods, weekday, points[i], season);
    const last = runs[runs.length - 1];
    if (last && last[2] === period) last[1] = points[i + 1];
    else runs.push([points[i], points[i + 1], period]);
  }
  return runs;
}

function dayGroupLabel(days) {
  const key = days.join(",");
  if (key === "0,1,2,3,4,5,6") return "Every day";
  if (key === "0,1,2,3,4") return "Weekdays";
  if (key === "5,6") return "Weekends";
  return days.map((d) => DAY_LABELS[d]).join(", ");
}

// Rows for a stream: one per season (or one if no seasons), days with the same pattern grouped.
function timelineRows(plan, periods) {
  const seasons = Object.entries(plan.seasons || {});
  const usesSeasons = periods.some((p) => (p.windows || []).some((w) => w.seasons && w.seasons.length));
  let list = [[null, null]];
  if (usesSeasons && seasons.length) {
    const covered = new Set(seasons.flatMap(([, months]) => months));
    const rest = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].filter((m) => !covered.has(m));
    list = rest.length ? [...seasons, [null, rest]] : seasons;
  }
  const rows = [];
  for (const [season, months] of list) {
    const groups = [];
    for (let day = 0; day < 7; day++) {
      const runs = dayRuns(periods, day, season);
      const key = runs.map(([a, b, p]) => `${a}-${b}-${p ? p.id : "?"}`).join("|");
      const group = groups.find((g) => g.key === key);
      if (group) group.days.push(day);
      else groups.push({ key, runs, days: [day] });
    }
    for (const group of groups) {
      const label = dayGroupLabel(group.days);
      const seasonLabel = months ? (season ? seasonName(season, plan.seasons) : `Other months (${monthRange(months)})`) : null;
      rows.push({ label, seasonLabel, runs: group.runs });
    }
  }
  return rows;
}

// Price used for colouring: the rate, or a tiered period's first tier.
function headlineRate(period, periods) {
  if (!period.tiers) return period.rate;
  const tier = period.tiers[0];
  if (tier.rate !== undefined) return tier.rate;
  const other = periods.find((p) => p.id === tier.use_period);
  return other && !other.tiers ? other.rate : 0;
}

function colourMap(periods, scale) {
  const colours = SCALES[scale];
  const prices = [...new Set(periods.map((p) => headlineRate(p, periods)))].sort((a, b) => a - b);
  const map = new Map();
  for (const period of periods) {
    const rank = prices.indexOf(headlineRate(period, periods));
    const step = prices.length > 1 ? Math.round((rank * (colours.length - 1)) / (prices.length - 1)) : 0;
    map.set(period.id, colours[step]);
  }
  return map;
}

function rateText(period, periods, unit = "kWh") {
  if (!period.tiers) return [dollars(period.rate)];
  const key = unit === "MJ" ? "up_to_mj" : "up_to_kwh";
  let previous = 0;
  const parts = period.tiers.map((tier) => {
    const price = tier.use_period
      ? `${(periods.find((p) => p.id === tier.use_period) || { name: tier.use_period }).name} rate`
      : dollars(tier.rate);
    if (tier[key] === undefined) return `then ${price}`;
    const range = previous === 0 ? `first ${tier[key]} ${unit}` : `${previous}–${tier[key]} ${unit}`;
    previous = tier[key];
    return `${range} at ${price}`;
  });
  const reset = RESET_LABEL[period.tier_reset || "day"] || period.tier_reset;
  return [parts.join(", "), h("span", { class: "muted" }, ` (${unit === "MJ" ? "blocks" : "caps"} ${reset})`)];
}

// In this order in the Plan type filter; a plan can be several (Time of use with Demand and Controlled load)
const PLAN_TYPES = ["Single rate", "Time of use", "Demand", "Controlled load"];

// Single rate and Time of use describe the import prices, so ticking both means either; the rest must all be there
// (Time of use + Demand: time-of-use plans with a demand charge)
const PRICE_SHAPES = ["Single rate", "Time of use"];

function typesMatch(entry, types) {
  const has = entry.plan_types || [];
  const shapes = types.filter((t) => PRICE_SHAPES.includes(t));
  return (!shapes.length || shapes.some((t) => has.includes(t))) &&
    types.filter((t) => !PRICE_SHAPES.includes(t)).every((t) => has.includes(t));
}

// A drop-down of tick boxes; it stays open while ticking (the page re-renders on each change)
function typePicker(selected, options, onchange) {
  const shown = [...new Set([...options, ...selected])].sort((a, b) => PLAN_TYPES.indexOf(a) - PLAN_TYPES.indexOf(b));
  const details = h("details", { class: "multi", open: state.typePickerOpen },
    h("summary", {}, selected.length ? selected.join(" + ") : "All plan types"),
    h("div", { class: "multi-list" },
      shown.map((t) => h("label", { class: "check" },
        h("input", {
          type: "checkbox", checked: selected.includes(t),
          onchange: (e) => onchange(e.target.checked ? [...selected, t] : selected.filter((x) => x !== t)),
        }), t)),
      selected.length ? h("button", { type: "button", onclick: () => onchange([]) }, "Clear") : null));
  details.addEventListener("toggle", () => { state.typePickerOpen = details.open; });
  // Not a <label>: a click on the summary would tick the first box
  return h("div", { class: "field" }, "Plan type", details);
}

const DEMAND_OVER = { month: "each month", bill: "each bill", rolling_12_months: "over the last 12 months" };

// "Highest 30-min kW reading in the peak window each month (at least 1.5 kW)": demand counts only inside the
// charge's windows (shown in the When column)
function measureText(charge) {
  const m = charge.measure || {};
  const minutes = m.interval_minutes || 30;
  const what = m.method === "mean_of_top_n" ? `Average of the top ${m.n} ${minutes}-min kW readings`
    : `Highest ${minutes}-min kW reading`;
  const windows = charge.windows || [];
  const anyTime = windows.every((w) => w.all_day && (w.days === undefined || w.days === "all") && !(w.seasons || []).length);
  const where = anyTime ? "at any time" : "in the peak window";  // the When column shows the window
  const floor = m.minimum_kw ? ` (at least ${m.minimum_kw} kW)` : "";
  return `${what} ${where} ${DEMAND_OVER[m.over || "month"] || m.over}${floor}`;
}

function windowText(win, seasons) {
  const days = typeof win.days === "string" || win.days === undefined
    ? title(win.days || "all") === "All" ? "All days" : title(win.days)
    : win.days.map((d) => title(d)).join(", ");
  const time = win.all_day ? "all day" : `${win.start}–${win.end}`;
  const when = win.seasons && win.seasons.length ? ` (${win.seasons.map((s) => seasonName(s, seasons)).join(", ")})` : "";
  return `${days} ${time}${when}`;
}

// ---------- views ----------

// The state a postcode's first digit gives, with the ACT's ranges inside NSW's (engine/postcodes.py state_of).
// 1xxx are PO boxes and large mail receivers, never a supply address.
function postcodeState(code) {
  if (!/^\d{4}$/.test(code) || code[0] === "1") return null;
  const n = Number(code);
  if ((n >= 200 && n <= 299) || (n >= 2600 && n <= 2618) || (n >= 2900 && n <= 2920)) return "ACT";
  if (code[0] === "0") return n >= 800 ? "NT" : null;
  return { 2: "NSW", 3: "VIC", 8: "VIC", 4: "QLD", 9: "QLD", 5: "SA", 6: "WA", 7: "TAS" }[code[0]] || null;
}

// A postcode's state and distributors (most plans on Energy Made Easy first), or null for no postcode.
function postcodeInfo(code, table) {
  if (!code) return null;
  const region = postcodeState(code);
  const found = (table && table.postcodes && table.postcodes[code]) || {};
  const networks = Object.keys(found).sort((a, b) => found[b] - found[a] || (a < b ? -1 : 1));
  return { code, region, networks, counts: found, sizes: zoneSizes(table, networks) };
}

// How many postcodes each zone covers (Jemena - Capital Region 4, Jemena Country Network ~120)
function zoneSizes(table, networks) {
  const sizes = Object.fromEntries(networks.map((n) => [n, 0]));
  for (const counts of Object.values((table && table.postcodes) || {})) {
    for (const n of networks) if (n in counts) sizes[n] += 1;
  }
  return sizes;
}

// Gas, a postcode in two pricing zones (maintainer 2026-12-11: Goulburn 2580 is Jemena - Capital Region, a zone
// inside Jemena's Country Network): a retailer with plans in both is shown only in the smaller, more specific zone
// (CovaU, EnergyAustralia, ENGIE, Origin list Goulburn on multi-zone plans that can't say which zone is whose);
// a retailer with plans in one only keeps them (Red Energy lists Goulburn on its Country plans alone). Electricity
// boundaries are real (2620: Essential Energy or Evoenergy), so this is gas only.
function zoneFilter(plans, postcode) {
  if (!postcode || postcode.networks.length < 2) return () => true;
  const zones = new Map();
  for (const e of plans) {
    if (!postcode.networks.includes(e.dnsp)) continue;
    if (!zones.has(e.retailer)) zones.set(e.retailer, new Set());
    zones.get(e.retailer).add(e.dnsp);
  }
  const best = new Map([...zones].map(([retailer, set]) =>
    [retailer, [...set].sort((a, b) => postcode.sizes[a] - postcode.sizes[b])[0]]));
  return (e) => !postcode.networks.includes(e.dnsp) || best.get(e.retailer) === e.dnsp;
}

function postcodeNote(info, plans, fuel) {
  if (!info.region) return h("p", { class: "notice err" }, `${info.code} isn't a postcode for a supply address: enter 4 digits (not a PO box).`);
  if (!info.networks.length) {
    if (fuel === "gas") {
      return h("p", { class: "muted" }, `${info.code} is in ${info.region}. Energy Made Easy lists no gas plans for it `,
        "(no mains gas there, or a network it doesn't cover), so all of the state's gas plans are shown.");
    }
    return h("p", { class: "muted" }, `${info.code} is in ${info.region}. `,
      info.region === "WA" ? "WA isn't on Energy Made Easy: Western Power and Horizon Power plans are shown." :
        "Energy Made Easy lists no plans for it, so all of the state's plans are shown.");
  }
  const withPlans = info.networks.filter((d) => plans.some((e) => e.dnsp === d));
  return h("p", { class: "muted" }, `${info.code} is supplied by `,
    info.networks.flatMap((d, i) => [i ? (i === info.networks.length - 1 ? " or " : ", ") : "",
      h("strong", {}, d), ` (${info.counts[d].toLocaleString()} plans on Energy Made Easy)`]),
    info.networks.length > 1
      // Gas: Energy Made Easy's names are pricing zones, not always separate pipes (Jemena - Capital Region is a
      // zone inside Jemena's Country Network: Goulburn, Yass, Boorowa, Young; maintainer 2026-12-11)
      ? (fuel === "gas" ? ". These are Energy Made Easy's gas pricing zones: a retailer with plans in both shows only its " +
        `${[...info.networks].sort((a, b) => info.sizes[a] - info.sizes[b])[0]} plans; retailers with plans in one zone only show those.`
        : ". Postcodes on a network boundary have two: your bill names yours.")
      : ".",
    withPlans.length < info.networks.length ? ` The library has no plans on ${info.networks.filter((d) => !withPlans.includes(d)).join(" or ")} yet.` : "");
}

function setNav(name) {
  for (const link of document.querySelectorAll("[data-nav]")) link.classList.toggle("active", link.dataset.nav === name);
}

const LIST_COLUMNS = (fuel) => [
  ["retailer", "Retailer"], ["plan", "Plan"], ["region", "State"], ["dnsp", FUEL[fuel].network],
  ["customer_type", "Customer"], ["effective_from", "Effective"], ["effective_to", "Ends"],
  ["plan_id", "Plan ID"],
  ["source_checked", "Checked"], [null, "Status"],
];

// Which states the list needs: a postcode's networks (perhaps two states), its state, the chosen state, or all.
// A search with no state or postcode chosen looks in every state (a plan ID from Home Assistant, say).
// A state chosen with a postcode narrows it further (2620: Essential Energy NSW or Evoenergy ACT; maintainer 2026-12-11).
function listParts(fuel, postcode, chosen, searching) {
  const mine = (test) => partsWhere((p) => partFuel(p) === fuel && test(p));
  const inState = (p) => !chosen || chosen === "all" || p.region === chosen;
  if (postcode && postcode.networks.length) return mine((p) => inState(p) && p.dnsps.some((d) => postcode.networks.includes(d)));
  const region = postcode ? (chosen || postcode.region) : chosen;
  if (region === "all" || (!region && searching)) return mine(() => true);
  return region ? mine((p) => p.region === region) : [];
}

async function renderList(params) {
  setNav("list");
  const pick = (key) => params.get(key) || "";
  const customer = params.has("customer") ? pick("customer") : "residential";
  const fuel = fuelOf(params);
  const gas = fuel === "gas";
  showFuel(fuel);
  let tables;
  try {
    tables = await fuelTables(fuel);
  } catch (err) {
    tables = { postcodes: null };
  }
  const postcode = postcodeInfo(pick("postcode").trim(), tables.postcodes);
  const scope = listParts(fuel, postcode, pick("state"), pick("q").trim() !== "");
  try {
    if (await ensureParts(scope)) { render(); return; }
  } catch (err) {
    app.replaceChildren(h("div", { class: "notice err" }, `Couldn't load the plans: ${err.message}`));
    return;
  }
  const sold = postcode ? (e) => !(e.excluded_postcodes || []).includes(postcode.code) : () => true;
  const inZone = gas ? zoneFilter(loadedPlans(scope).filter((e) => status(e) !== "expired" && sold(e)), postcode) : () => true;
  const plans = loadedPlans(scope).filter(inZone);
  const filters = {
    // A postcode's networks can be in two states (2620: Essential Energy NSW, Evoenergy ACT): with networks
    // known, they filter; without (WA, or not on Energy Made Easy), its state does
    networks: postcode && postcode.networks.length ? postcode.networks : null,
    customer, retailer: pick("retailer"), dnsp: pick("dnsp"),
    // The state filter applies with or without a postcode; a postcode with no networks known gives its own state
    region: pick("state") === "all" ? "" : pick("state") || (postcode && !postcode.networks.length ? postcode.region || "" : ""),
    types: gas ? [] : pick("type").split(",").filter((t) => PLAN_TYPES.includes(t)),
    q: pick("q").toLowerCase(), confirmed: params.get("confirmed") === "1", all: params.get("all") === "1",
    differs: params.get("differs") === "1",  // the weekly check covers gas too (2026-12-11)
    postcode: postcode && postcode.region ? postcode.code : "",
  };
  const sort = pick("sort") || "-effective_from";

  const matches = (entry, skip) =>
    (skip === "customer" || !filters.customer || entry.customer_type === filters.customer) &&
    (skip === "region" || !filters.region || entry.region === filters.region) &&
    (skip === "dnsp" || !filters.dnsp || entry.dnsp === filters.dnsp) &&
    (!filters.networks || filters.networks.includes(entry.dnsp)) &&
    // Not sold at this postcode, though its network is (Energy Made Easy's included postcodes)
    (!filters.postcode || !(entry.excluded_postcodes || []).includes(filters.postcode)) &&
    (skip === "retailer" || !filters.retailer || entry.retailer === filters.retailer) &&
    (skip === "type" || typesMatch(entry, filters.types)) &&
    (!filters.q || [entry.retailer, entry.plan, ...(entry.plan_ids || [entry.plan_id]), entry.dnsp, entry.file].join(" ").toLowerCase().includes(filters.q)) &&
    (!filters.confirmed || !entry.needs_review) &&
    (!filters.differs || (entry.eme_check && entry.eme_check.status === "differs")) &&
    (filters.all || status(entry) !== "expired");

  const optionsFor = (key, skip) => [...new Set(plans.filter((e) => matches(e, skip)).map((e) => e[key]).filter(Boolean))].sort();

  const update = (key, value) => {
    const next = new URLSearchParams(params);
    if (value === "" && key !== "customer") next.delete(key); else next.set(key, value);
    if (key === "state" || key === "postcode") { next.delete("dnsp"); next.delete("retailer"); }
    if (key === "postcode") next.delete("state");  // a new postcode is a new place; a state keeps the postcode
    if (key === "dnsp") next.delete("retailer");
    go("/", next);
    render();
  };
  const select = (label, key, value, options, allLabel) =>
    h("label", {}, label,
      h("select", { onchange: (e) => update(key, e.target.value) },
        h("option", { value: "" }, allLabel),
        options.map((o) => h("option", { value: o, selected: o === value }, o))));

  const rows = plans.filter((e) => matches(e));
  const [desc, sortKey] = sort.startsWith("-") ? [true, sort.slice(1)] : [false, sort];
  rows.sort((a, b) => {
    const x = a[sortKey] || ""; const y = b[sortKey] || "";
    return (x < y ? -1 : x > y ? 1 : 0) * (desc ? -1 : 1);
  });

  const fuelParts = partsWhere((p) => partFuel(p) === fuel);
  const fuelCount = fuelParts.reduce((sum, p) => sum + p.plans, 0);
  const regions = [...new Set(fuelParts.map((p) => p.region))];
  const stateOptions = [...STATES.filter((s) => regions.includes(s)), ...regions.filter((r) => !STATES.includes(r)).sort()];
  const stateSelect = h("label", {}, "State",
    h("select", { onchange: (e) => update("state", e.target.value) },
      h("option", { value: "" }, "Choose a state…"),
      stateOptions.map((o) => h("option", { value: o, selected: o === pick("state") }, o)),
      h("option", { value: "all", selected: pick("state") === "all" }, "All states")));
  let searchTimer;
  const view = h("div", {},
    h("h1", {}, "Plan library"),
    fuelPicker("/", fuel, params),
    h("p", { class: "muted" },
      `${fuelCount.toLocaleString()} ${gas ? "gas " : ""}plan${fuelCount === 1 ? "" : "s"} in the library`,
      scope.length ? [", ", h("strong", {}, `${rows.length.toLocaleString()} shown`), " with these filters"] : null,
      gas ? ". Gas plans can't be used in Home Assistant yet (it's planned): browse and check them here."
        : [". Pick one in Home Assistant under ", h("em", {}, "Choose from the plan library"),
          ", or copy its JSON from the plan page."]),
    h("div", { class: "filters" },
      h("label", {}, "Customer",
        h("select", { onchange: (e) => update("customer", e.target.value) },
          [["residential", "Residential"], ["business", "Business"], ["", "Both"]].map(([v, t]) =>
            h("option", { value: v, selected: v === filters.customer }, t)))),
      h("label", {}, "Postcode",
        h("input", {
          type: "text", inputmode: "numeric", maxlength: "4", size: "5", class: "postcode", value: pick("postcode"),
          placeholder: "e.g. 2580",
          oninput: (e) => { const v = e.target.value.trim(); if (v === "" || v.length === 4) update("postcode", v); },
        })),
      stateSelect,
      select(FUEL[fuel].network, "dnsp", filters.dnsp, optionsFor("dnsp", "dnsp"), gas ? "All gas networks" : "All distributors"),
      select("Retailer", "retailer", filters.retailer, optionsFor("retailer", "retailer"), "All retailers"),
      // Plan types describe electricity's prices; gas plans are one usage rate (in blocks)
      gas ? null : typePicker(filters.types, PLAN_TYPES.filter((t) => plans.some((e) => matches(e, "type") && (e.plan_types || []).includes(t))),
        (types) => update("type", types.join(","))),
      h("label", {}, "Search",
        h("input", {
          type: "search", value: pick("q"), placeholder: "Plan name, plan ID…",
          oninput: (e) => { clearTimeout(searchTimer); const v = e.target.value; searchTimer = setTimeout(() => update("q", v), 250); },
        })),
      h("label", { class: "check" }, h("input", { type: "checkbox", checked: filters.confirmed, onchange: (e) => update("confirmed", e.target.checked ? "1" : "") }), "Confirmed plans only"),
      h("label", { class: "check" }, h("input", { type: "checkbox", checked: filters.differs, onchange: (e) => update("differs", e.target.checked ? "1" : "") }), "Differs from EME"),
      h("label", { class: "check" }, h("input", { type: "checkbox", checked: filters.all, onchange: (e) => update("all", e.target.checked ? "1" : "") }), "Include expired"),
      // Back to the start: every filter cleared, the sort kept (maintainer 2026-12-04)
      [...params.keys()].some((k) => k !== "sort" && k !== "fuel")
        // (the fuel isn't a filter: it stays)
        ? h("button", { type: "button", class: "btn reset", onclick: () => {
          const next = new URLSearchParams();
          if (params.get("sort")) next.set("sort", params.get("sort"));
          if (gas) next.set("fuel", fuel);
          go("/", next);
          render();
        } }, "Reset filters")
        : null,
    ),
    postcode ? postcodeNote(postcode, plans, fuel) : null,
  );

  if (!scope.length) {
    view.append(h("div", { class: "card" },
      h("p", {}, "Choose a state, or enter your postcode to see the plans on your network (or search every state for a plan name or ID):"),
      h("p", {}, stateOptions.flatMap((s, i) => {
        const n = fuelParts.filter((p) => p.region === s).reduce((sum, p) => sum + p.plans, 0);
        return [i ? " · " : "", h("a", { href: `#/?${new URLSearchParams({ ...Object.fromEntries(params), state: s })}` }, s), ` (${n.toLocaleString()})`];
      }), " · ", h("a", { href: `#/?${new URLSearchParams({ ...Object.fromEntries(params), state: "all" })}` }, "All states"))));
  } else if (!rows.length) {
    view.append(h("div", { class: "card" },
      h("p", {}, "No library plans match these filters yet."),
      filters.confirmed ? h("p", {}, "Plans show as Confirmed once 2 people on them have pressed Confirm this plan. Untick Confirmed plans only to see the rest.") : null,
      h("p", {}, "You can build your plan step by step in Home Assistant and share it, or ",
        h("a", { href: `${ISSUE_FORM}?template=plan_submission.yml` }, "submit it here"), ".")));
  } else {
    const head = h("tr", {}, LIST_COLUMNS(fuel).map(([key, label]) => {
      if (!key) return h("th", {}, label);
      const cls = sortKey === key ? (desc ? "sortable sorted-desc" : "sortable sorted-asc") : "sortable";
      return h("th", { class: cls, onclick: () => update("sort", sortKey === key && !desc ? `-${key}` : key) }, label);
    }));
    const body = rows.map((entry) => h("tr", {},
      h("td", {}, entry.retailer),
      h("td", {}, h("a", { href: `#/plan/${encodeURIComponent(entry.file)}` }, entry.plan)),
      h("td", {}, entry.region),
      h("td", { class: "nowrap" }, entry.dnsp || "—"),
      h("td", { class: "nowrap" }, title(entry.customer_type)),
      h("td", { class: "nowrap" }, entry.effective_from),
      h("td", { class: "nowrap" }, entry.effective_to || "—"),
      planIdCell((entry.plan_ids || [entry.plan_id]).filter(Boolean)),
      h("td", { class: "nowrap" }, entry.source_checked || "—"),
      h("td", { class: "nowrap" }, badges(entry)),
    ));
    view.append(h("div", { class: "table-wrap card", style: "padding:0" }, h("table", {}, h("thead", {}, head), h("tbody", {}, body))));
  }
  app.replaceChildren(view);
}

function timelineView(plan, periods, scale) {
  const colours = colourMap(periods, scale);
  const rows = timelineRows(plan, periods);
  const wrap = h("div", { class: "timeline" });
  let lastSeason = null;
  for (const row of rows) {
    if (row.seasonLabel && row.seasonLabel !== lastSeason) {
      wrap.append(h("div", { class: "muted", style: "font-size:13px;margin-top:8px" }, row.seasonLabel));
      lastSeason = row.seasonLabel;
    }
    const bar = h("div", { class: "tl-bar" }, row.runs.map(([start, end, period]) => {
      const name = period ? period.name : "Not covered";
      return h("div", {
        class: "tl-seg",
        style: `width:${((end - start) / 1440) * 100}%;background:${period ? colours.get(period.id) : "repeating-linear-gradient(45deg,#c92a2a,#c92a2a 4px,#fff 4px,#fff 8px)"}`,
        title: `${name}: ${hhmm(start)}–${hhmm(end)}`,
      }, end - start >= 120 ? h("span", {}, name) : null);
    }));
    wrap.append(h("div", { class: "tl-row" }, h("div", { class: "tl-label" }, row.label), bar));
  }
  wrap.append(h("div", { class: "tl-axis" }, h("div"), h("div", {}, ["00", "03", "06", "09", "12", "15", "18", "21", "24"].map((t) => h("span", {}, t)))));
  const legend = h("div", { class: "legend" }, periods.map((p) => h("span", {}, h("i", { style: `background:${colours.get(p.id)}` }), p.name)));
  return [wrap, legend];
}

function ratesTable(periods, seasons) {
  return h("div", { class: "table-wrap" }, h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, "Period"), h("th", {}, "Rate ", h("span", { style: "text-transform:none" }, "($/kWh)")), h("th", {}, "When"))),
    h("tbody", {}, periods.map((p) => h("tr", {},
      h("td", { title: `Meter id: ${p.id}` }, p.name),
      h("td", {}, rateText(p, periods)),
      h("td", {}, p.default ? "All other times" : (p.windows || []).map((w) => h("div", {}, windowText(w, seasons)))),
    )))));
}

function streamCard(plan, label, periods, extra, scale = "buy") {
  return h("div", { class: "card" },
    h("h2", { style: "margin-top:0" }, label),
    extra || null,
    timelineView(plan, periods, scale),
    ratesTable(periods, plan.seasons));
}

function reportLink(plan, entry) {
  const planText = JSON.stringify(plan, null, 2);
  const fields = {
    template: "plan_submission.yml",
    title: `[Plan] ${plan.retailer} ${plan.plan} (${plan.region}${plan.dnsp ? `, ${plan.dnsp}` : ""})`,
    kind: "Correction to a library plan",
    "retailer-plan": `${plan.retailer} ${plan.plan}`,
    dnsp: plan.dnsp || "",
    "plan-id": `${plan.plan_id || "unknown"}, from ${plan.effective_from}`,
    rates: "What's wrong, and what it should be:\n\n",
    source: `Reported from the plan browser; library file ${entry.file}`,
  };
  if (plan.customer_type) fields["customer-type"] = title(plan.customer_type);
  if (STATES.includes(plan.region)) fields.state = plan.region;
  const withPlan = `${ISSUE_FORM}?${new URLSearchParams({ ...fields, "plan-json": planText })}`;
  return withPlan.length <= MAX_URL_LENGTH ? withPlan : `${ISSUE_FORM}?${new URLSearchParams(fields)}`;
}

// Plan feedback checks Energy Made Easy's data and ends the plan if it's gone (maintainer 2026-12-04)
function withdrawnLink(plan, entry) {
  const fields = {
    template: "plan_submission.yml",
    title: `[Plan] ${plan.retailer} ${plan.plan} (${plan.region}${plan.dnsp ? `, ${plan.dnsp}` : ""}): no longer available`,
    kind: "No longer available on Energy Made Easy",
    "retailer-plan": `${plan.retailer} ${plan.plan}`,
    dnsp: plan.dnsp || "",
    "plan-id": (plan.plan_ids || [plan.plan_id]).filter(Boolean).join(" "),
    source: `Reported from the plan browser; library file ${entry.file}`,
  };
  if (plan.customer_type) fields["customer-type"] = title(plan.customer_type);
  if (STATES.includes(plan.region)) fields.state = plan.region;
  return `${ISSUE_FORM}?${new URLSearchParams(fields)}`;
}

// A GitHub issue with everything filled in: the person only presses Submit; Plan feedback records it.
function confirmLink(plan, entry) {
  return `${ISSUE_FORM}?${new URLSearchParams({
    template: "plan_confirmation.yml",
    title: `[Confirm] ${plan.retailer} ${plan.plan} (${plan.region}${plan.dnsp ? `, ${plan.dnsp}` : ""})`,
    "plan-file": entry.file,
    "plan-id": plan.plan_id || "",
  })}`;
}

// plans/<CC>/<Fuel>/<REGION>/<Retailer>/<file>.json; a link from before the fuel folders (2026-12-10) has no
// <Fuel>: mirrors engine/library_paths.current_path
function currentPath(file) {
  const m = /^plans\/([A-Z]{2})\/([A-Z]{2,3})\/([A-Za-z0-9]+\/[A-Za-z0-9-]+\.json)$/.exec(file);
  return m ? `plans/${m[1]}/Electricity/${m[2]}/${m[3]}` : file;
}

async function renderPlan(file) {
  setNav("list");
  file = currentPath(file);
  const [, country, folder, region] = file.split("/");
  const fuel = (FUELS.find((f) => f.label === folder) || FUEL.electricity).id;
  showFuel(fuel);
  try {
    if (await ensureParts(partsWhere((p) => partFuel(p) === fuel && p.country === country && p.region === region))) { render(); return; }
  } catch (err) {
    app.replaceChildren(h("div", { class: "notice err" }, `Couldn't load the plans: ${err.message}`));
    return;
  }
  const entry = loadedPlans(state.library.parts).find((e) => e.file === file);
  if (!entry) {
    app.replaceChildren(h("div", { class: "card" }, h("p", {}, "That plan isn't in the library. "), h("a", { href: "#/" }, "Back to the plans")));
    return;
  }
  app.replaceChildren(h("p", { class: "muted" }, "Loading the plan…"));
  let plan = state.plans.get(file);
  if (!plan) {
    try { plan = await getJSON(file); state.plans.set(file, plan); } catch (err) {
      app.replaceChildren(h("div", { class: "notice err" }, `Couldn't load ${file}: ${err.message}`));
      return;
    }
  }
  const text = JSON.stringify(plan, null, 2);
  const copyButton = h("button", { class: "btn primary", onclick: async () => {
    try { await navigator.clipboard.writeText(text); copyButton.textContent = "Copied"; } catch { copyButton.textContent = "Copy failed: use Download"; }
    setTimeout(() => { copyButton.textContent = "Copy JSON"; }, 2000);
  } }, "Copy JSON");
  const download = h("a", { class: "btn", href: file, download: file.split("/").pop() }, "Download");
  const source = plan.source || {};
  const supply = plan.supply_charge || {};
  const holidays = (plan.holidays || {}).treat_as || "none";

  const view = h("div", {},
    h("p", {}, h("a", { href: `#/?${new URLSearchParams(fuel === "electricity" ? { state: region } : { state: region, fuel })}` },
      `← ${region} ${fuel === "electricity" ? "" : `${FUEL[fuel].label.toLowerCase()} `}plans`)),
    h("div", { class: "plan-head" },
      h("div", {},
        h("h1", {}, `${plan.retailer} · ${plan.plan}`),
        h("div", {}, badges(entry))),
      h("div", { class: "actions" }, copyButton, download,
        h("a", { class: "btn", href: confirmLink(plan, entry),
          title: "I'm on this plan and it matches my bill (opens a filled-in GitHub issue: just press Submit)" },
          "Confirm this plan"),
        h("a", { class: "btn", href: reportLink(plan, entry) }, "Report a problem"),
        plan.source && plan.source.type === "EME" && status(entry) !== "expired"
          ? h("a", { class: "btn", href: withdrawnLink(plan, entry),
            title: "Energy Made Easy says it's no longer available (opens a filled-in GitHub issue: just press Submit; it's checked against Energy Made Easy's data)" },
            "No longer on EME")
          : null,
        h("a", { class: "btn", href: `${REPO}/blob/main/${entry.file}` }, "View on GitHub"))),
    h("div", { class: "facts card" },
      fact("State", plan.region), fact(FUEL[fuel].network, plan.dnsp || "—"), fact("Customer", title(plan.customer_type)),
      fact(plan.plan_ids ? "Plan IDs" : "Plan ID", (plan.plan_ids || [plan.plan_id]).filter(Boolean).join(", ") || "—"),
      fact("Effective", `${plan.effective_from}${plan.effective_to ? ` to ${plan.effective_to}` : " onwards"}`),
      fact("Supply charge", supply.rate !== undefined ? `${dollars(supply.rate)} ${supply.unit === "per_day" ? "per day" : supply.unit || ""}` : "—"),
      fuel === "electricity" ? fact("Time zone", plan.timezone) : fact("Usage in", plan.unit || "MJ"),
      fuel === "electricity" ? fact("Public holidays", holidays === "none" ? "Same as any other day" : `Priced as a ${title(holidays)}`) : null,
      fact("Source", sourceLink(plan)),
      fact("Checked", source.checked || "—")),
  );

  if (entry.errors.length) view.append(h("div", { class: "notice err" }, "The validator found errors:", h("ul", {}, entry.errors.map((e) => h("li", {}, e)))));
  if (entry.warnings.length) view.append(h("div", { class: "notice warn" }, "Warnings:", h("ul", {}, entry.warnings.map((w) => h("li", {}, w)))));
  if (entry.eme_check && entry.eme_check.status === "differs") view.append(h("div", { class: "notice warn" },
    `Energy Made Easy's copy of this plan prices differently in ${entry.eme_check.differences} time range${entry.eme_check.differences === 1 ? "" : "s"} (checked ${entry.eme_check.checked}). Check it against the retailer's Basic Plan Information Document.`));
  if (entry.needs_review) view.append(h("div", { class: "notice warn" }, `Needs review: it shows as Confirmed once ${state.library.confirmations_needed || 2} people on the plan have confirmed it. If you're on it, compare it with your bill: press Confirm this plan if it matches, or Report a problem if it doesn't.`));

  if (fuel !== "electricity") {
    view.append(usageCard(plan));
    finishPlan(view, plan, text);
    return;
  }
  const streams = h("div", { class: "grid-2", style: "margin-top:16px" });
  for (const key of ["import", "export"]) {
    if (plan[key] && plan[key].periods) streams.append(streamCard(plan, STREAM_LABEL[key], plan[key].periods, null, key === "export" ? "sell" : "buy"));
  }
  view.append(streams);
  // Controlled loads on their own row, two to a row, so import and feed-in always sit side by side
  const loads = h("div", { class: "grid-2", style: "margin-top:16px" });
  for (const load of plan.controlled_load || []) {
    const charge = load.supply_charge ? h("p", { class: "muted" }, `Supply charge ${dollars(load.supply_charge.rate)} per day`) : null;
    loads.append(streamCard(plan, `Controlled load: ${load.name}`, load.periods, charge));
  }
  if (loads.children.length) view.append(loads);

  if ((plan.demand || []).length) {
    // Its heading sits inside its card, like Import (buying) and Export (selling)
    view.append(h("div", { class: "card", style: "margin-top:16px" },
      h("h2", { style: "margin-top:0" }, "Demand charges"),
      h("div", { class: "table-wrap" }, h("table", {},
        h("thead", {}, h("tr", {}, h("th", {}, "Charge"), h("th", {}, "Rate"), h("th", {}, "When"), h("th", {}, "Measured"))),
        h("tbody", {}, plan.demand.map((d) => h("tr", {},
          h("td", {}, d.name), h("td", {}, `${dollars(d.rate)} ${d.unit === "per_kw_per_month" ? "per kW per month" : "per kW per day"}`),
          h("td", {}, d.windows.map((w) => h("div", {}, windowText(w, plan.seasons)))),
          h("td", {}, measureText(d)))))))));
  }
  finishPlan(view, plan, text);
}

function finishPlan(view, plan, text) {
  if (plan.notes) view.append(h("div", { class: "card", style: "margin-top:16px" }, h("strong", {}, "Notes: "), plan.notes));
  view.append(h("details", {}, h("summary", {}, "Plan JSON"), h("pre", { class: "json" }, text)));
  app.replaceChildren(view);
  document.title = `${plan.retailer} ${plan.plan}: Energy Tariff Assistant`;
}

// Gas: one usage rate a season (Victoria's winter), in blocks; the same at any time of day, so no timeline.
// A row per block, like electricity's periods (maintainer 2026-12-10). Energy Made Easy has no one name for the
// period (Summer, Peak, Single Rate Tariff Period, Usage, Consumption...): "General usage", the season under When.
const BLOCK_EVERY = { day: "a day", month: "a month", bill: "a bill" };

function blockRows(period, periods, unit) {
  const key = unit === "MJ" ? "up_to_mj" : "up_to_kwh";
  const every = BLOCK_EVERY[period.tier_reset || "day"] || "";
  if (!period.tiers) return [["All usage", dollars(period.rate)]];
  let previous = 0;
  return period.tiers.map((tier, i) => {
    const price = tier.use_period
      ? `${(periods.find((p) => p.id === tier.use_period) || { name: tier.use_period }).name} rate`
      : dollars(tier.rate);
    const upTo = tier[key];
    const label = upTo === undefined
      ? (i === 0 ? "All usage" : `Over ${previous.toLocaleString()} ${unit} ${every}`)
      : i === 0 ? `First ${upTo.toLocaleString()} ${unit} ${every}`
        : `Next ${(Math.round((upTo - previous) * 1000) / 1000).toLocaleString()} ${unit} ${every} (${previous.toLocaleString()}–${upTo.toLocaleString()})`;
    if (upTo !== undefined) previous = upTo;
    return [label, price];
  });
}

// A block tariff as steps: each block's width its MJ (the last, open block a fixed share), its height its rate, so
// a falling price per block reads at a glance, as electricity's timeline does for times of day.
function blockChart(period, periods, unit) {
  const key = unit === "MJ" ? "up_to_mj" : "up_to_kwh";
  const tiers = (period.tiers || [{ rate: period.rate }]).map((t) => ({ ...t,
    rate: t.rate !== undefined ? t.rate : ((periods.find((p) => p.id === t.use_period) || {}).rate || 0) }));
  const limits = tiers.map((t) => t[key]).filter((v) => v !== undefined);
  const top = Math.max(...tiers.map((t) => t.rate)) || 1;
  const width = 640, height = 150, left = 8, base = 120, rise = 92;
  const last = limits.length ? limits[limits.length - 1] : 1;
  const open = tiers.length > 1 ? 0.22 : 1;  // the open-ended block's share of the width
  const scale = (width - left * 2) * (1 - (tiers.length > 1 ? open : 0)) / last;
  let x = left, previous = 0;
  const bars = tiers.map((t, i) => {
    const w = t[key] !== undefined ? (t[key] - previous) * scale : (width - left) - x;
    const barH = Math.max(4, (t.rate / top) * rise);
    const g = svg("g", {},
      svg("rect", { x: x + 1, y: base - barH, width: Math.max(2, w - 2), height: barH, rx: 3, class: `step step-${Math.min(i, 3)}` }),
      w > 60 ? svg("text", { x: x + w / 2, y: base - barH - 6, "text-anchor": "middle", class: "step-rate" }, dollars(t.rate)) : null,
      t[key] !== undefined ? svg("text", { x: x + w, y: base + 16, "text-anchor": "middle", class: "step-limit" },
        `${t[key].toLocaleString()} ${unit}`) : null);
    x += w;
    if (t[key] !== undefined) previous = t[key];
    return g;
  });
  return svg("svg", { viewBox: `0 0 ${width} ${height}`, class: "blocks", role: "img",
    "aria-label": `Price per ${unit} by block: ${tiers.map((t) => dollars(t.rate)).join(", ")}` },
    svg("line", { x1: left, x2: width - left, y1: base, y2: base, class: "step-axis" }), bars);
}

function usageCard(plan) {
  const unit = plan.unit || "MJ";
  const periods = (plan.import || {}).periods || [];
  const seasonsOf = (p) => [...new Set((p.windows || []).flatMap((w) => w.seasons || []))];
  const resets = new Set(periods.filter((p) => p.tiers).map((p) => p.tier_reset || "day"));
  // The default period's months: the year less the other periods' seasons
  const taken = new Set(periods.filter((p) => !p.default).flatMap((p) => seasonsOf(p).flatMap((s) => (plan.seasons || {})[s] || [])));
  const when = (p) => seasonsOf(p).length ? seasonsOf(p).map((s) => seasonName(s, plan.seasons)).join(", ")
    : p.default ? monthRange([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].filter((m) => !taken.has(m))) : "—";
  // The converter names gas usage "Usage" (seasons: "Usage (Jun – Sep)"); the season shows under When
  const name = (p) => (/^Usage( \(|$)/.test(p.name) ? "General usage" : p.name);
  return h("div", { class: "card", style: "margin-top:16px" },
    h("h2", { style: "margin-top:0" }, "Usage"),
    h("div", { class: "table-wrap" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "Period"), h("th", {}, "Usage"),
        h("th", {}, "Rate ", h("span", { style: "text-transform:none" }, `($/${unit})`)), h("th", {}, "When"))),
      h("tbody", {}, periods.flatMap((p) => blockRows(p, periods, unit).map(([label, price], i) => h("tr", {},
        h("td", { title: `Meter id: ${p.id}` }, i === 0 ? name(p) : ""),
        h("td", {}, label),
        h("td", {}, price),
        h("td", {}, i === 0 ? when(p) : ""))))))),
    // One chart per period (seasonal plans: one per season), under the table
    periods.some((p) => p.tiers) ? h("div", { class: "block-charts" }, periods.filter((p) => p.tiers).map((p) =>
      h("figure", {}, blockChart(p, periods, unit),
        h("figcaption", { class: "muted" }, periods.length > 1 ? `${name(p)}, ${when(p)}: ` : "",
          `price per ${unit} as use passes each block (${BLOCK_EVERY[p.tier_reset || "day"] || ""})`)))) : null,
    // Basic gas meters are read every two or three months, so a block "per day" is the limit x the bill's days
    // (maintainer 2026-12-10: 30 MJ a day over a 90-day bill = the first 2,700 MJ, however the use fell)
    resets.has("day") || resets.has("month")
      ? h("p", { class: "muted" }, "Blocks ", resets.has("day") ? "per day" : "per month",
        " apply across the bill: with a meter read every few months, the first block is its limit × the bill's ",
        resets.has("day") ? "days" : "months",
        ` (20 ${unit} a day over a 90-day bill: the first 1,800 ${unit}), however the use fell from day to day.`)
      : null,
    resets.has("bill") ? h("p", { class: "muted" }, "Blocks per bill: the limits apply to each bill's usage.") : null);
}

function fact(label, value) {
  return h("div", {}, h("span", {}, label), value);
}

async function renderCoverage(params) {
  setNav("coverage");
  const fuel = fuelOf(params);
  const gas = fuel === "gas";
  showFuel(fuel);
  const parts = partsWhere((p) => partFuel(p) === fuel);
  let coverage;
  try {
    if (await ensureParts(parts)) { render(); return; }  // counts every state's plans
    coverage = (await fuelTables(fuel)).coverage;
  } catch (err) {
    app.replaceChildren(h("div", { class: "notice err" }, `Couldn't load the plans: ${err.message}`));
    return;
  }
  const view = h("div", {}, h("h1", {}, "Coverage"), fuelPicker("/coverage", fuel, params));
  if (!coverage) {
    view.append(h("p", { class: "muted" }, "Retailer coverage isn't available yet."));
    app.replaceChildren(view);
    return;
  }
  const region = params.get("state") || "";
  const library = loadedPlans(parts).filter((e) => status(e) !== "expired");
  const count = (fn) => library.filter(fn).length;
  const distributors = Object.entries(coverage.distributors || {})
    .filter(([, d]) => !region || d.state === region)
    .sort(([a, x], [b, y]) => (x.state + a).localeCompare(y.state + b));

  view.append(
    h("p", { class: "muted" },
      gas ? "Retailers selling gas (and dual-fuel) plans on each gas network, from the Energy Made Easy plan data"
        : "Retailers selling electricity plans in each distributor's area, from the Energy Made Easy plan data",
      coverage.updated_at ? ` (updated ${coverage.updated_at.slice(0, 10)})` : "",
      gas ? ", against the gas plans in this library." :
        ", against the plans in this library. Distributors with no library plans are where contributions help most."),
    h("div", { class: "filters" },
      h("label", {}, "State",
        h("select", { onchange: (e) => {
          const p = new URLSearchParams();
          if (e.target.value) p.set("state", e.target.value);
          if (gas) p.set("fuel", fuel);
          go("/coverage", p);
          render();
        } },
          h("option", { value: "" }, "All states"),
          STATES.map((s) => h("option", { value: s, selected: s === region }, s))))),
    h("div", { class: "card table-wrap", style: "padding:0" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "State"), h("th", {}, FUEL[fuel].network), h("th", { class: "num" }, "Retailers on EME"), h("th", { class: "num" }, "Library plans"), h("th", {}, "Retailers with library plans"))),
      h("tbody", {}, distributors.map(([name, d]) => {
        const plans = library.filter((e) => e.dnsp === name);
        const retailers = [...new Set(plans.map((e) => e.retailer))].sort();
        return h("tr", {},
          h("td", {}, d.state), h("td", {}, name),
          h("td", { class: "num" }, (d.retailers || []).length),
          h("td", { class: "num" }, plans.length
            ? h("a", { href: `#/?${new URLSearchParams({ customer: "", state: d.state, dnsp: name, ...(gas ? { fuel } : {}) })}` }, plans.length)
            : h("span", { class: "badge warn" }, "none yet")),
          h("td", {}, retailers.join(", ") || "—"));
      })))),
  );

  const retailers = (coverage.retailers || []).filter((r) => !region || (r.states || []).includes(region));
  view.append(h("h2", {}, `Retailers (${retailers.length})`),
    h("div", { class: "card table-wrap", style: "padding:0" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "Retailer"), h("th", {}, "States"), h("th", { class: "num" }, "Plans on EME"), h("th", { class: "num" }, "Library plans"))),
      h("tbody", {}, retailers.map((r) => {
        const n = count((e) => e.retailer.toLowerCase() === r.name.toLowerCase() && (!region || e.region === region));
        return h("tr", {}, h("td", {}, r.name), h("td", {}, (r.states || []).join(", ")),
          h("td", { class: "num" }, r.plans ?? "—"), h("td", { class: "num" }, n || "—"));
      })))));
  app.replaceChildren(view);
}

function render() {
  const { path, params } = route();
  document.title = "Energy Tariff Assistant: plan library";
  if (path.startsWith("/plan/")) renderPlan(decodeURIComponent(path.slice(6)));
  else if (path === "/coverage") renderCoverage(params);
  else renderList(params);
}

async function start() {
  try {
    state.library = await getJSON("data/library.json");
  } catch (err) {
    app.replaceChildren(h("div", { class: "notice err" }, `Couldn't load the library: ${err.message}`));
    return;
  }
  document.getElementById("built").textContent = ` Library built ${state.library.built_at.replace("T", " ").slice(0, 16)} UTC.`;
  window.addEventListener("hashchange", render);
  render();
}

start();

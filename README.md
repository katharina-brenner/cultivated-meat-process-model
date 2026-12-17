# Cultivated meat process model

Process model for cultivated meat production, from media preparation through packaging, exposed as an interactive bioprocess facility interface.
The model draws on Brenner et al. (2026), [Decoding cultured meat
manufacturing: a full process model to identify scale-up bottlenecks](https://doi.org/10.3389/fnut.2026.1844185).
The browser calculator and the Python reference flowsheet have different scopes.
See [Interactive model](#interactive-model) and [Material ledger and reporting basis](#material-ledger-and-reporting-basis).

## Structure

```
config/baseline.yaml          Scenario parameters
src/cm_process_model/         Core library
  streams.py                  Material streams
  flowsheet.py                Process assembly and simulation
  units/                      Unit operations
  integrations/               External model adapters
notebooks/01_baseline_model.ipynb   Exploratory analysis
tests/                        Pytest suite
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Run tests

```bash
pytest
node --test tests/webapp.test.mjs
```

The browser tests use the Node.js standard library and exercise the JavaScript
entry point with the slider defaults from the HTML. They check numerical
invariants, the four equipment rosters and the downloadable reports. Canvas
drawing uses a test double.

## Quick start

```python
from pathlib import Path
from cm_process_model import Flowsheet, load_config

config = load_config(Path("config/baseline.yaml"))
flowsheet = Flowsheet(config)
results = flowsheet.simulate()
report = flowsheet.mass_energy_report()
print(f"Daily product: {flowsheet.daily_product_kg:.1f} kg")
print(report["energy_kwh"])
```

## Web app

Open [webapp/index.html](webapp/index.html) in a browser to use the interactive cultivated meat process facility.
For browser-safe local use, run a static server from the repository root:

```bash
python -m http.server 8765
```

Then open `http://127.0.0.1:8765/webapp/index.html`.

After pushes to `main`, the GitHub Pages workflow deploys the static web app
from `webapp/`. The expected public URL is:
`https://katharina-brenner.github.io/cultivated-meat-process-model/`.

The workflow publishes the contents of `webapp/` as the site root. For
convenience, the legacy public path
`https://katharina-brenner.github.io/cultivated-meat-process-model/webapp/index.html`
redirects back to the correct public URL above.

For first-time publication on GitHub, open the repository on GitHub and set
`Settings` -> `Pages` -> `Build and deployment` -> `Source` to
`GitHub Actions`. After the next successful `Deploy webapp to GitHub Pages`
action, the app can be opened and used directly from the public URL above.

### Interactive model

The browser uses capped growth and treats the density target and transferred
counts as total cells. The legacy input key `peakVcd` is retained for compatibility.
Viability enters the wet biomass calculation once. Changing a duration changes
all stages. At a final volume of 2,000 L, the standard train omits one seed
stage. Changing recipe concentrations at fixed volume displaces water without
changing the cell calculation.

The browser uses the gas and impurity ratios of Decoding Reaction 2. Remaining
broth liquid is the residual of prepared medium plus modeled oxygen less
biomass, impurities and CO₂. It can include unused medium. A warning marks
cases above the reference biomass yield of 10% of prepared medium. Closing
this ledger does not establish nutrient sufficiency or biological feasibility.

Mixed reject S-147 splits into captured solids and liquid leaving storage as
S-156. Wash waste S-154 leaves separately. Available liquid and supplied buffer
limit retention. The filling adjustment reconciles the reported bulk mass
and has no assigned physical destination. The initial inoculum mass, filter
challenge tracer, cleaning streams and full air supply lie outside this ledger.

The default recovered wet mass remains 1,890.5 kg and the default endpoint
remains 736.26 h. The corrected broth inventory changes downstream cooling.
The sum of selected duties is now 2,661.63 kWh at default settings. It covers
preparation, agitation and selected downstream loads. Stage warming is
reported separately. Cooling equivalents use a 5 K temperature rise and
do not quantify water consumption. Published utilities from Table 8 appear
only alongside matching presets. The clock uses nominal stage blocks plus
a reference timing allowance. Transfer durations are descriptive metadata.

All browser presets run the full illustrative sequence. The 2,000 L preset
uses the same nominal 616.26 h sequence as the equivalent manual settings.
Decoding reports cooled bulk at 614 h and completion of the local waste-tank
purge at 616.50 h. Its STR variant ends after expansion. Both browser variants keep
the interactive model's initial cell count and the additional downstream
steps. Use the Python flowsheet for the published scenario boundaries.

Browser export schema 2 separates `massBalance`, `modelScope`, `warnings`,
`parameters`, `referenceUtilities` and live estimates. The data package
distinguishes recovered, gross and packaged mass. The timeline uses
`(stage, time_h)` as its key, including both sides of a stage transition.
Chart counts use a log scale while exported counts are raw. The timeline column
`cumulative_cooling_equivalent_5k_kg` replaces the historical
`cumulative_utility_water_kg` field. It records the cumulative mass equivalent
of cooling duties for a 5 K temperature rise. Reproduce earlier exports with the
[previous calculator version](https://github.com/katharina-brenner/cultivated-meat-process-model/tree/c7767467683d3a161e457de8cfef12e707841910).

### What the app shows

- live cultivation controls for final STR volume, target total cell density, doubling time, culture duration, cell mass, viability, media composition, sterilization split, biomass recovery, wash fraction, and buffer volume
- click-through views for `Factory`, `Timeline`, `Data`, and `Downloads`
- first-page factory map with every major equipment item and animated process stream from media prep through packaged product
- clickable equipment and streams with bioprocess-specific operation icons, hover-only explanations, and a live inspector for physical properties, reactions, mass balances, utilities, and connected objects
- light high-end scientific interface with a unified SF Pro/system font stack, warm white surfaces, restrained steel-blue, teal, green, amber, and red process accents
- summary cards for packaged mass per sequence day, longest phase, selected duties per packed kg, cooling equivalent and packaged mass relative to medium plus buffer
- Celonis-like process diagram and factory map with equipment icons for media prep, seed expansion, production STR, clarification, washing, extrusion, packaging, and waste
- paper reference table showing live app values, paper values, and numerical deltas
- simplified spatial factory view with 3D-style vessels and utility rail
- process-time slider, sticky Play/Pause control, elapsed-time readout, remaining-time readout, active-unit label, and an explicit time-balance strip where media prep + seed train + production + downstream + closeout equals the displayed total
- Timeline `PFD plant view` with chemical-engineering style symbols for tanks, sterile filters, heat exchangers, stirred-tank reactors, pumps, centrifugation, washing, extrusion, filling, utilities, waste, and product flow
- compact live time response with selectable cells, biomass, energy, medium, oxygen, CO2, and cooling-equivalent curves
- full inputs, outputs, chemical equations, mass equations, energy equations, utilities, stream tables, equipment tables, paper reference deltas, and stage-level outputs in the downloadable data package
- export scenario selection inside `Downloads`, including the 90:10 sterile split, 50:50 sterile split, local volume and STR-train illustrations
- uploaded ZIP reference screenshots kept out of the visible page preview; they are available only as text download links and in the downloadable manifest

# Right-click export

Right-click anywhere in the process facility to download the current model state as JSON,
CSV, or Markdown. The same menu can copy the active equations.

# Downloads and step export

The blue `Export model` button downloads a complete HTML report with
parameters, summary metrics, all chemical/mass/energy equations, every
process-step input and output, utility data, reference-asset links, structured
equipment and stream tables, timeline data, paper reference deltas, and the full JSON
payload.

The `Data package JSON` download exposes the same technical tables as machine
readable JSON: equipment, streams, equations, utilities, energy, timing,
timeline, selectable response variables, paper reference deltas, plant-intelligence
KPIs, and the reference-file manifest.

The `Operation notes JSON` download contains the same hover explanations for
all process steps, equipment, and streams, including the relevant equations,
properties, mass balances, and utilities.

Each process node has an `Export step` button. It downloads a focused HTML
report for that unit operation, including equations, inputs, outputs,
utilities, and the step-level JSON payload.

Each equipment item and stream on the `Factory` page can also be right-clicked
for scoped JSON/CSV/Markdown export. The inspector additionally offers focused
HTML reports for the selected equipment or stream.

## Process flow

Media prep → Seed train → Production bioreactor → Clarification centrifuge →
Biomass washing → Extrusion → Packaging

The Python flowsheet uses published scenario references for process accounting.
`BioreactorAdapter` returns a separate placeholder estimate in
`results["culture"].metadata["growth_estimate"]`. Changes to its density or
duration inputs leave the reference broth composition and published schedule
independent. The configured culture duration still feeds the agitation estimate.

Paper-derived features now represented in the model include:

- artificial medium composition from the paper's Table 3
- medium-forming Reaction 1 with adjusted water mass and 19,907.5903 kg Medium per 20,000 L batch
- 90:10 and 50:50 sterile-filtration / heat-sterilization media-prep scenarios
- staged expansion through shake flasks, wave bioreactors, and stirred-tank reactors
- Table 4 broth composition at 20,000 L nominal reactor working volume
- centrifugation, depleted-medium waste, buffer washing, extrusion cooling, and 1 kg filling
- CIP, heating/cooling, aeration, and timing references for the paper scenarios
- standalone media-prep, cell-expansion, and downstream subprocess descriptions
- Scenario 3 local-scale cooling to S-143 and Scenario 4 BR-105 STR-only expansion

Use `apply_scenario(config, scenario_name)` for the variants listed below.

## Reference model details

### Correct Reaction 1 medium mass

The earlier Python model kept 20,000 kg water plus solids. The paper instead
adjusts water so the artificial medium becomes one water-like `Medium`
component:

```text
25.4375 Amino Acids + 90.0000 Glucose + 0.0001 IGF-1
+ 60.0000 Proteins + 191.7802 Salts + 0.1001 Trace Elements
+ 0.5874 Vitamins + 19539.6850 Water -> 19907.5903 Medium
```

That is now represented in `results["media"].metadata["reaction_1"]`.

### Media operation details

The model now includes the paper's 60 min blending, 0.1 kW/m3 mixing power,
5 h transfer-out duration, 90:10 flow rates of 3,600 L/h and 400 L/h,
1 bar pump pressure increase, 2.013 bar pump outlet pressure, 250 L/m2/h
filtration flux, and 0.1% impurity challenge on the heat-sensitive fraction.

### Sterile filtration removal sequence

The paper contaminated the heat-sensitive fraction with impurities before
filtration. The first dead-end filter removes 80%; the second removes the
remaining impurities. This is now in `metadata["sterile_filtration"]`.

### Equipment sizing and timing

The metadata now includes paper sizing/timing references such as V-101/V-102
tank volumes, filter cartridge counts, storage cooling time, cooling rate,
heating/cooling duties, and storage pressure. Browser equipment entries
identify their sizing source. The local scenario in section 3.2.1 of Decoding
assigns two capacities to V-103. The browser labels the 14,402.33 L value
as a 90:10 main-process reference. It makes no local V-103 sizing claim.

The browser represents the medium additions from V-110 as one flow per
active vessel. The sum of those additions and the initial inoculum volume
equals the nominal working volume. Within each device ledger, biomass in
broth and discarded buffer in wash waste are component properties. Adding
those components to their respective parent streams would count them twice.

### Operation sequences

Each expansion vessel now carries purge, transfer-in, fermentation,
aeration/venting, and transfer-out operation metadata. BR-102 keeps the
paper-specific 4,000 L/h transfer-out flow.

### CIP templates

`flowsheet.cip_report()["templates"]` now records `CIP_Template_Full`,
`CIP_Template_Reduced`, equipment assignments, post-CIP air purge behavior,
and equipment where CIP/autoclaves were omitted in the paper.

### Process variations

The local scenario ends at cooled bulk stream `S-143` after `P-14/EC-101`.
BR-101 is its final reactor. Broth and reactive-gas quantities use one-tenth of
the main reference, and the wash-buffer charge follows the same proportional
assumption. The resulting 210.06 kg cooled bulk is a Python accounting estimate.
The CIP and utility totals remain scenario-specific paper values.

### Standalone subprocess models

`cell_expansion_standalone` ends at `S-107`. The five-STR
`cell_expansion_variation` ends at `S-121`. Both scenarios start at the
prepared-medium inlets and end at culture broth. Their
`simulate()` results contain `seed` and `culture`, and
`daily_product_kg` is zero because the boundary ends before downstream recovery.
The prepared-medium mass uses the configured density. The initial inoculum
mass is unavailable. STR seed agitation in the five-STR scenario is estimated
by scaling the Table 7 BR-101 power with working volume.

`flowsheet.standalone_subprocess_report()` describes the published standalone
media preparation, cell expansion, and downstream files.

### Paper scope boundaries

Some things are not simulated because the paper itself explicitly did not model
them. They are now recorded in `flowsheet.paper_scope_report()`:

- fed-batch operation
- microcarriers
- differentiation, maturation, and structured tissue formation
- lactate and ammonia accumulation
- explicit residual nutrient composition inside depleted medium
- extrusion additives such as plant proteins
- shake-flask and wave-bioreactor autoclaves
- cell banking for high-density cryopreservation
- media recycling, CO2 reuse, and anaerobic digestion

## Calculation model

The model now exposes chemical, mass, and energy calculations through stream
metadata and through `Flowsheet.mass_energy_report()`.

### Medium component masses

Each medium component from the paper's artificial medium is converted from g/L
to kg/batch:

```text
component_kg = concentration_g_L * batch_volume_L / 1000
```

For the 20,000 L baseline this gives 90 kg glucose, 25.44 kg amino acids,
191.8 kg salts, 60 kg proteins, 0.587 kg vitamins, 0.100 kg trace elements,
and 0.0001 kg IGF-1 growth factor.

### Media sterilization split

The 90:10 baseline sends growth factors, proteins, and vitamins to sterile
filtration and sends amino acids, glucose, salts, and trace elements to heat
sterilization. The 50:50 scenario is available with
`apply_scenario(config, "main_50_50")`.

### Sensible heat

Heating and cooling use the water-like heat capacity assumption from the paper:

```text
Q_kWh = mass_kg * 4.184 kJ/kg/K * delta_T_K / 3600
```

The model reports these values in `metadata["heat_sterilization"]`,
`metadata["storage_cooling"]`, `metadata["initial_cooling"]`,
`metadata["centrifuge_cooling"]`, and `metadata["cooling_kwh"]`.

### Steam and coolant estimates

The model keeps the paper's reported utility demands and also calculates
first-principles estimates:

```text
steam_kg = abs(Q_kWh) * 3600 / 2110 kJ/kg
coolant_kg = abs(Q_kWh) * 3600 / (4.184 * coolant_delta_T)
```

The scenario utilities remain available as
`flowsheet.utility_demands_kg_per_batch`. The local synthetic air quantity is
a proportional estimate. Table 8 reports no synthetic air row.

### Fermentation reaction

The production bioreactor stores the paper's pseudo-stoichiometry:

```text
100 Medium + 5 O2 -> 5 Impurities + 10 Biomass + 10 CO2 + 80 Depleted Medium
```

At 20,000 L nominal working volume, Table 4 gives a rounded broth composition
of 1,990 kg biomass, 15,930 kg depleted medium, and 1,000 kg impurities. The
reference liquid volume at the downstream inlet is 18,982.64 L from Appendix
A.1. The seed transfer carries a nominal share of prepared-medium mass.

### Cell-growth calculations

Each expansion stage reports:

```text
N = log2(end_cell_count / starting_cell_count)
medium_L = configured_inlet_volume_L, or working_volume_L - previous_stage_volume_L
E_kWh = power_kW * culture_duration_h
```

The seed train and production reactor also report medium warming and
agitation heat removal. The model assumes mechanical agitation energy
dissipates as heat in the culture. These estimates and the other thermal duties
have their own accounting bases. Adding them would double-count some duties
and would omit the efficiencies required to estimate facility electricity.

### Downstream mass balances

The reference centrifuge recovers 95% of biomass and carries 5% of
impurities into the product stream. Its reject goes to DE-103. The model records
the captured biomass and impurities in `filter_captured_solids`, and
`depleted_medium` represents the filtered liquid at S-156. The wash targets
90% biomass and 10% buffer by mass, with retention capped at available buffer.

Filling applies the reference fraction (2,091.69 kg filled bulk divided by
2,100.56 kg baseline washed bulk) to the current feed. Any configured packaging
loss is applied to that result. Containers are a separate input.
`filling_residual` accounts for the remaining bulk material with unreported
disposition.

### Material ledger and reporting basis

`mass_energy_report()` accounts for prepared medium, oxygen consumed, and,
where applicable, wash buffer and containers. Outputs include generated CO₂
and the final product or standalone culture broth. The full-process ledger
also includes filtered depleted medium, filter captures, wash waste, and any
filling residual. Cleaning agents, the full aeration stream, and initial
inoculum mass fall outside this ledger.

`unreconciled_mass_kg` is input minus output. The rounded main reference
leaves −7.41 kg, meaning listed outputs exceed listed inputs by 7.41 kg.
The ledger preserves this discrepancy and the original reference quantities.
`timing_h` is the published scenario schedule. `daily_product_kg` applies
the configured batches per day to per-batch finished product. A custom scenario
label can use the configured process simulation. Without a published match,
the report returns null for reference utility demands, CIP chemistry, and
timing basis, and an empty schedule.

Python factory and impact views are restricted to the main 90:10 baseline.
Use `Flowsheet` for other configurations. When supplied directly to
`build_impact_summary()`, the reference and factory data must match the bundled
baseline. The version 2.0 API export reports mass balances where scoped inlet
and outlet masses are available. Energy and elemental closure are unavailable.
The impact export gives individual published utilities, with 1,720.08 kWh
labeled as a standalone cell-expansion value. Main-process electricity and
total CO₂ footprint fields are null. The export lists the steam-supply
estimate, CO₂ supplied with synthetic air, and modeled culture CO₂ separately.

`/api/v2/factory` and `/api/v2/impact` return `schema_version: "2.0"`.
The existing `/api/factory` and `/api/impact` URLs are aliases for the current
schema. Their earlier responses have no schema version field. The React
client accepts those responses and shows unavailable metrics when the
older response omits a field.

### CIP chemistry

The CIP report converts paper utility masses into active chemical and water
masses:

```text
AWS = 0.5 mass% HNO3
CWS = 1.0 mass% NaOH
SWS = 1.0 mass% NaClO
```

Use `flowsheet.cip_report()` or `flowsheet.mass_energy_report()["cip_chemistry"]`.

## Paper process steps represented

### Media preparation

- `P-1/V-101`: blend heat-sensitive growth factor, protein, and vitamin fraction.
- `P-2/V-102`: blend heat-stable amino acid, glucose, salt, and trace-element fraction.
- `P-7/PM-102` and `P-6/PM-101`: pump both fractions to sterilization.
- `P-4/DE-102` and `P-16/DE-101`: sterile dead-end filtration.
- `P-3/ST-101`: heat sterilization at 121 C.
- `P-13/MX-101`: mix sterile-filtered and heat-sterilized streams.
- `P-5/V-110`: cool and store prepared medium at 4 C.

### Cell expansion

- `S-131`: thaw/charge inoculum.
- `SFR-101`: 100 mL shake flask expansion.
- `SFR-102`: 1.6 L shake flask expansion.
- `RBS-101`: 25 L wave bioreactor expansion.
- `RBS-102`: 250 L wave bioreactor expansion.
- `BR-101`: 2,000 L stirred-tank expansion.
- `BR-102`: 20,000 L production stirred-tank culture.
- Each vessel includes purge, transfer-in/charge, fermentation, aeration/venting, and transfer-out metadata.

### Downstream processing

- `P-15/PM-103`: pump production broth downstream.
- `P-18/HX-101`: cool broth from 37 C to 25 C.
- `P-17/DS-101`: disk-stack centrifugation with product and reject outlets.
- `P-19/DE-103`: reject filtration yielding depleted medium and retained solids.
- `P-20/V-103`: depleted-medium storage tank.
- `P-21/WSH-101`: buffer wash of biomass product.
- `P-22/XD-101`: extrusion placeholder and cooling to 4 C.
- `P-23/FL-101`: filling into 1 kg product entities with 10 g container mass.
- `P-14/EC-101`: local-scale final cooling to `S-143` at 4 C.

### Utilities and support operations

- `CIP_Template_Full`: applied to media tanks, storage tanks, and STRs.
- `CIP_Template_Reduced`: applied to pumps, heat sterilization, heat exchanger, centrifuge, washer, extruder, and filler.
- Synthetic air is represented as 5% CO2 and 95% air.
- Scenario timing and utility demands from the paper are exposed through
  `flowsheet.timing_h` and `flowsheet.utility_demands_kg_per_batch`.

### Process variations and standalone models

- `main_90_10`: main process with 90% sterile filtration and 10% heat sterilization.
- `main_50_50`: main process with equal sterile-filtration and heat-sterilization volumes.
- `local_scale`: 2,000 L final cell expansion, no extrusion/filling, final cooling to `S-143`.
- `cell_expansion_standalone`: six-reactor baseline expansion ending at `S-107`.
- `cell_expansion_variation`: five STRs from BR-101 to BR-105 ending at `S-121`.
- Standalone media preparation, cell expansion, and downstream processing are documented in `standalone_subprocess_report()`.

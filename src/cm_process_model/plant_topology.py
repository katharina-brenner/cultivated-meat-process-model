"""Digital factory topology aligned with Brenner et al. (2026)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from cm_process_model.brenner_data import load_brenner_reference
from cm_process_model.calculations import mass_balance
from cm_process_model.flowsheet import Flowsheet, load_config
from cm_process_model.report_schema import REPORT_SCHEMA_VERSION
from cm_process_model.streams import Stream


REFERENCE_SCENARIO = "main_90_10"


@dataclass
class Equipment:
    tag: str
    name: str
    area_id: str
    equipment_type: str
    x: float
    y: float
    width: float = 72
    height: float = 56
    properties: dict[str, Any] = field(default_factory=dict)
    phenomena: list[str] = field(default_factory=list)
    operations: list[str] = field(default_factory=list)


@dataclass
class ProcessStream:
    tag: str
    name: str
    from_tag: str
    to_tag: str
    area_id: str
    properties: dict[str, Any] = field(default_factory=dict)
    composition: dict[str, float] = field(default_factory=dict)
    materials: dict[str, float] = field(default_factory=dict)


@dataclass
class ProcessArea:
    id: str
    name: str
    x: float
    y: float
    width: float
    height: float
    equipment_tags: list[str] = field(default_factory=list)
    description: str = ""


@dataclass
class RawMaterial:
    id: str
    name: str
    mass_kg_per_batch: float
    concentration_g_L: float
    category: str
    sterilization: str
    route: str
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass
class Phenomenon:
    id: str
    name: str
    equipment_tag: str
    equation: str
    description: str
    parameters: dict[str, Any] = field(default_factory=dict)
    live_values: dict[str, Any] = field(default_factory=dict)
    diagram: list[str] = field(default_factory=list)


@dataclass
class MassBalance:
    equipment_tag: str
    inputs: dict[str, float]
    outputs: dict[str, float]
    closure: dict[str, float | None]
    residual_kg: float | None
    basis: str


def _mass_balance(
    tag: str, inputs: dict[str, float], outputs: dict[str, float], basis: str
) -> MassBalance:
    ledger = mass_balance(inputs, outputs)
    total_in = ledger["input_kg"]
    has_ledger = bool(inputs and outputs)
    return MassBalance(
        tag, inputs, outputs,
        {"mass": 100 * ledger["output_kg"] / total_in if has_ledger and total_in else None,
         "energy": None, "carbon": None, "nitrogen": None},
        ledger["difference_kg"] if has_ledger else None,
        basis,
    )


def _stream_inventory(stream: Stream) -> dict[str, float]:
    return {name.replace("_", " ").title(): mass for name, mass in stream.components.items()}


def _default_config_path() -> Path:
    return Path(__file__).resolve().parents[2] / "config" / "baseline.yaml"


def _eq(
    tag: str, name: str, area: str, etype: str, x: float, y: float,
    props: dict[str, Any] | None = None, ops: list[str] | None = None,
    phenomena: list[str] | None = None, w: float = 72, h: float = 56,
) -> Equipment:
    return Equipment(
        tag, name, area, etype, x, y, w, h,
        properties=props or {},
        operations=ops or [],
        phenomena=phenomena or [],
    )


def build_plant_topology(config_path: str | Path | None = None) -> dict[str, Any]:
    """Build the published 90:10 factory view with its baseline simulation.

    A supplied path must contain the same configuration as the bundled baseline.
    Use Flowsheet for custom inputs and other scenarios.
    """
    config = load_config(_default_config_path())
    if (
        config.get("plant", {}).get("scenario") != REFERENCE_SCENARIO
        or (config_path is not None and load_config(config_path) != config)
    ):
        raise ValueError("The factory view only supports the published main 90:10 baseline.")
    brenner = load_brenner_reference()
    ref = brenner["reference"]
    params = brenner["process_parameters"]
    raw_list = brenner["raw_materials"]
    vessels = brenner["cell_expansion_vessels"]
    utils = brenner["utilities_per_batch"]

    flowsheet = Flowsheet(config)
    sim = flowsheet.simulate()
    br102 = next(v for v in vessels if v["tag"] == "BR-102")
    peak_vcd = float(params["max_cell_density_cells_mL"])

    raw_materials = [
        RawMaterial(
            m["id"], m["name"], float(m["mass_kg_per_batch"]),
            float(m.get("concentration_g_L", 0)),
            m.get("category", ""), m.get("sterilization", ""),
            m.get("route", "direct"),
            properties={k: v for k, v in m.items() if k not in (
                "id", "name", "mass_kg_per_batch", "concentration_g_L",
                "category", "sterilization", "route",
            )},
        )
        for m in raw_list
    ]

    areas = [
        ProcessArea("raw", "Raw Materials", 20, 300, 200, 120, [],
                    "Table 3 · Brenner et al. 2026 artificial medium"),
        ProcessArea("inoculum", "Inoculum", 240, 300, 100, 100, ["IN-101"],
                    "Cryostock thaw · 2 mL inoculum"),
        ProcessArea("media_prep", "Media Preparation", 360, 160, 520, 220,
                    ["V-101", "V-102", "ST-101", "DE-101", "DE-102", "MX-101", "V-110", "PM-101", "PM-102"],
                    "P-1…P-5 · 90:10 filtration/heat sterilization split"),
        ProcessArea("cell_expansion", "Cell Expansion", 900, 160, 720, 220,
                    ["SFR-101", "SFR-102", "RBS-101", "RBS-102", "BR-101", "BR-102"],
                    "Table 2 · six-stage expansion cascade"),
        ProcessArea("dsp", "Downstream Processing", 1640, 160, 480, 220,
                    ["HX-101", "DS-101", "DE-103", "V-103", "WSH-101", "XD-101", "FL-101", "PM-103"],
                    "Centrifugation · wash · extrusion · fill"),
        ProcessArea("utilities", "CIP / SIP", 2140, 360, 200, 100, [],
                    "Table 8 · cleaning & utility agents"),
        ProcessArea("product", "Product", 2360, 280, 160, 100, ["PK-101"],
                    "DS-102 packaged biomass"),
    ]

    equipment: list[Equipment] = [
        _eq("IN-101", "Inoculum Thaw", "inoculum", "tank", 260, 320,
            {"volume_mL": 2, "cell_density_cells_mL": 1e7, "temperature_C": 37},
            ["Thaw", "Transfer"]),
        _eq("V-101", "Blend Tank (Filtration)", "media_prep", "tank", 380, 200,
            {"volume_L": 20000, "temperature_C": 25, "contents": "GF, proteins, vitamins",
             "sterilization_route": "filtration 90%"}, ["Mix 60 min", "Transfer Out"]),
        _eq("V-102", "Blend Tank (Heat)", "media_prep", "tank", 380, 290,
            {"volume_L": 2222, "temperature_C": 25,
             "contents": "AA, glucose, salts, trace elements", "sterilization_route": "heat 10%"},
            ["Mix 60 min", "Transfer Out"]),
        _eq("PM-101", "Centrifugal Pump", "media_prep", "pump", 470, 290,
            {"flow_L_h": 400, "deltaP_bar": 1}, ["Pump"]),
        _eq("PM-102", "Centrifugal Pump", "media_prep", "pump", 470, 200,
            {"flow_L_h": 3600, "deltaP_bar": 1}, ["Pump"]),
        _eq("ST-101", "Heat Sterilizer", "media_prep", "heat_exchanger", 560, 290,
            {"temperature_C": 121, "steam_C": 152, "cooling_duty_kW": 0.48,
             "heating_duty_kW": 5.0}, ["Sterilize", "Cool to 35°C"]),
        _eq("DE-102", "Dead-End Filter I", "media_prep", "filter", 560, 200,
            {"filter_area_m2": 20, "flux_L_m2_h": 250, "pore_size_um": 0.22},
            ["Sterile Filtration"]),
        _eq("DE-101", "Dead-End Filter II", "media_prep", "filter", 650, 200,
            {"filter_area_m2": 20, "flux_L_m2_h": 250, "retention": "100% impurities"},
            ["Polish Filtration"]),
        _eq("MX-101", "Media Mixer", "media_prep", "mixer", 740, 245,
            {"outlet_temperature_C": 26.0, "total_volume_L": 20000}, ["Mix streams"]),
        _eq("V-110", "Medium Storage", "media_prep", "tank", 830, 245,
            {"volume_L": 20000, "temperature_C": 4, "pressure_bar": 1.013,
             "cooling_kWh_reference": brenner["energy_per_batch"]["media_storage_cooling_kWh"]},
            ["React", "Store", "Split to bioreactors"], w=80, h=64),
    ]

    cx = 920
    for v in vessels:
        y = 210 if v["tag"] in ("SFR-101", "RBS-101", "BR-101") else 280
        equipment.append(_eq(
            v["tag"], v["name"],
            "cell_expansion", "bioreactor", cx, y,
            {
                "working_volume_L": v["working_volume_L"],
                "vessel_volume_L": v["vessel_volume_L"],
                "temperature_C": 37,
                "culture_time_h": v["culture_time_h"],
                "specific_power_kW_m3": v["specific_power_kW_m3"],
                "total_power_kW": v["total_power_kW"],
                "coolant_kg_h": v["coolant_kg_h"],
                "max_cell_density_cells_mL": peak_vcd if v["tag"] == "BR-102" else None,
            },
            ["Purge Synthetic Air", "Ferment 5 d", "Transfer Out", "CIP"],
            ["mass_transfer", "cell_growth", "metabolism", "heat_transfer", "gas_transfer"]
            if v["tag"] == "BR-102" else [],
            w=88 if v["tag"] == "BR-102" else 72,
            h=64 if v["tag"] == "BR-102" else 56,
        ))
        cx += 110

    equipment.extend([
        _eq("PM-103", "Transfer Pump", "dsp", "pump", 1660, 240,
            {"flow_L_h": 4000, "deltaP_bar": 1}, ["Pump"]),
        _eq("HX-101", "Broth Cooler", "dsp", "heat_exchanger", 1740, 240,
            {"inlet_C": 37, "outlet_C": 25, "coolant_kg_h": 8892.12}, ["Cool"]),
        _eq("DS-101", "Disk-Stack Centrifuge", "dsp", "centrifuge", 1820, 240,
            {"power_kW": 35.64, "outlet_C": 15, "g_force": 8000}, ["Clarify"]),
        _eq("DE-103", "Waste Filtration", "dsp", "filter", 1900, 200,
            {"filter_area_m2": 20}, ["Filter depleted medium"]),
        _eq("V-103", "Depleted Medium Tank", "dsp", "tank", 1900, 290,
            {"volume_L": 14402, "temperature_C": 15}, ["Store"]),
        _eq("WSH-101", "Biomass Washer", "dsp", "column", 1980, 240,
            {"buffer": "Wash buffer", "outlet_C": 10.8}, ["Wash"]),
        _eq("XD-101", "Extruder", "dsp", "formulator", 2060, 240,
            {"rpm": 200, "outlet_C": 4.0}, ["Extrude / compact"]),
        _eq("FL-101", "Filling Line", "dsp", "formulator", 2140, 240,
            {"pack_size_kg": brenner["outlet_streams"]["product"]["pack_size_kg"]}, ["Fill"]),
        _eq("PK-101", "Packaged Product", "product", "formulator", 2380, 300,
            {"container_g": brenner["outlet_streams"]["product"]["container_g"]}, ["Store"]),
    ])

    streams: list[ProcessStream] = []

    for m in raw_list:
        if m["id"] == "inoculum":
            continue
        route = m.get("route", "V-101")
        streams.append(ProcessStream(
            f"RM-{m['id'][:3].upper()}", f"Raw · {m['name']}", "raw", route, "raw",
            properties={"mass_kg_per_batch": m["mass_kg_per_batch"],
                        "concentration_g_L": m.get("concentration_g_L", 0),
                        "temperature_C": 22},
            composition={m["name"]: 100.0},
            materials={m["name"]: float(m["mass_kg_per_batch"])},
        ))

    streams.extend([
        ProcessStream("S-131", "Inoculum", "IN-101", "SFR-101", "inoculum",
                      properties={"volume_mL": 2, "cell_density_cells_mL": 1e7}),
        ProcessStream("S-102", "Sterilized Filtrate", "DE-101", "MX-101", "media_prep",
                      properties={"volumetric_flow_L_h": 3600, "temperature_C": 25}),
        ProcessStream("S-103", "Heat-Sterilized Broth", "ST-101", "MX-101", "media_prep",
                      properties={"volumetric_flow_L_h": 400, "temperature_C": 35}),
        ProcessStream("S-108", "Prepared Medium", "V-110", "SFR-101", "media_prep"),
        ProcessStream("S-145", "Culture Broth", "BR-102", "PM-103", "cell_expansion"),
        ProcessStream("S-151", "Centrifuge Product", "DS-101", "WSH-101", "dsp"),
        ProcessStream("S-147", "Centrifuge Reject", "DS-101", "DE-103", "dsp"),
        ProcessStream("S-FIL", "Clarified Liquid to Storage", "DE-103", "V-103", "dsp"),
        ProcessStream("S-156", "Depleted Medium Outlet", "V-103", "utilities", "dsp"),
        ProcessStream("S-153", "Washed Biomass", "WSH-101", "XD-101", "dsp"),
        ProcessStream("S-154", "Wash Waste", "WSH-101", "utilities", "dsp"),
        ProcessStream("S-155", "Product Slurry", "XD-101", "FL-101", "dsp"),
        ProcessStream("DS-102", "Packaged Product", "FL-101", "PK-101", "product"),
    ])

    stream_sources = {**sim, "reject": sim["clarified"].metadata["waste_stream"]}
    simulated_streams = {
        "S-108": ("media", "storage_temperature_C"),
        "S-145": ("culture", "temperature_C"),
        "S-147": ("reject", "temperature_C"),
        "S-FIL": ("depleted_medium", "temperature_C"),
        "S-151": ("clarified", "outlet_temperature_C"),
        "S-153": ("washed", "outlet_temperature_C"),
        "S-156": ("depleted_medium", "temperature_C"),
        "S-154": ("wash_waste", "temperature_C"),
        "S-155": ("extruded", "outlet_temperature_C"),
        "DS-102": ("packaged", "outlet_temperature_C"),
    }
    for stream in streams:
        if stream.tag not in simulated_streams:
            continue
        model_key, temperature_key = simulated_streams[stream.tag]
        modeled = stream_sources.get(model_key)
        if modeled is None:
            continue
        stream.materials = _stream_inventory(modeled)
        stream.properties = {"mass_kg": modeled.mass_kg, "basis": "Python simulation"}
        if modeled.mass_kg:
            stream.composition = {
                name: 100 * mass / modeled.mass_kg for name, mass in stream.materials.items()
            }
        if temperature_key and temperature_key in modeled.metadata:
            stream.properties["temperature_C"] = modeled.metadata[temperature_key]
        if stream.tag == "DS-102":
            stream.properties["entities"] = modeled.metadata["pack_units"]

    vessel_tags = [v["tag"] for v in vessels]
    for i in range(len(vessel_tags) - 1):
        streams.append(ProcessStream(
            f"S-E{i+1}", f"{vessel_tags[i]} → {vessel_tags[i+1]}",
            vessel_tags[i], vessel_tags[i+1], "cell_expansion",
            properties={"transfer_cell_density_cells_mL": 1e7, "temperature_C": 37},
        ))

    internal = [
        ProcessStream("S-V101", "V-101 → DE-102", "V-101", "DE-102", "media_prep",
                      properties={"flow_L_h": 3600}),
        ProcessStream("S-V102", "V-102 → ST-101", "V-102", "ST-101", "media_prep",
                      properties={"flow_L_h": 400}),
        ProcessStream("S-HX", "PM-103 → HX-101", "PM-103", "HX-101", "dsp",
                      properties={"flow_L_h": 4000}),
        ProcessStream("S-CEN", "HX-101 → DS-101", "HX-101", "DS-101", "dsp",
                      properties={"temperature_C": 25}),
    ]
    streams.extend(internal)

    br102_p = next(e for e in equipment if e.tag == "BR-102")
    phenomena = [
        Phenomenon("mass_transfer", "Oxygen Mass Transfer", "BR-102",
                   r"OTR = k_L a \,(C^*_{O_2} - C_{O_2})",
                   "Gas-liquid O₂ transfer · Synthetic Air 5% CO₂ (Brenner et al. 2026).",
                   live_values={"synthetic_air_kg_batch": utils["aeration"]["synthetic_air_kg"]},
                   diagram=["Gas bubble → gas film → liquid film → bulk → cell"]),
        Phenomenon("cell_growth", "Cell Growth", "BR-102",
                   r"\mu = \mu_{max} \frac{S}{K_s + S}",
                   "5×10⁷ cells/mL max · 120 h batch (Table 1).",
                   parameters={"doubling_time_h_reference": params["doubling_time_h"]},
                   live_values={"vcd_cells_mL": peak_vcd, "culture_time_h": 120}),
        Phenomenon("metabolism", "Metabolism", "BR-102",
                   r"Glucose \rightarrow Biomass + Lactate + CO_2 + NH_3",
                   "Conceptual products of cellular metabolism. Lactate output is unavailable."),
        Phenomenon("reactions", "Reaction Network", "BR-102",
                   r"Medium + O_2 \rightarrow Biomass + Depleted\ Medium + Impurities + CO_2",
                   "The model uses a lumped mass reaction. Elemental carbon allocation is unavailable."),
        Phenomenon("heat_transfer", "Heat Transfer", "BR-102",
                   r"Q_{cool} = \dot{m}_{CW} c_p \Delta T",
                   f"Agitation {br102_p.properties['total_power_kW']} kW → chilled water "
                   f"{br102['coolant_kg_h']} kg/h.",
                   live_values={"Q_agitation_kW": br102["total_power_kW"],
                                "coolant_kg_h": br102["coolant_kg_h"]}),
        Phenomenon("gas_transfer", "Gas Transfer", "BR-102",
                   "Synthetic Air = 5% CO₂ + 95% Air",
                   "Purging + sparging during 120 h fermentation.",
                   live_values={"synthetic_air_kg": utils["aeration"]["synthetic_air_kg"],
                                "CO2_mol_percent": 5}),
    ]

    culture = sim.get("culture")
    culture_metadata = culture.metadata if culture else {}
    br102_ledger = culture_metadata if culture_metadata.get("stage", {}).get("vessel") == "BR-102" else {}
    mass_balances = {
        "BR-102": _mass_balance(
            "BR-102",
            br102_ledger.get("mass_balance_inputs_kg", {}),
            br102_ledger.get("mass_balance_outputs_kg", {}),
            "Modeled liquid feeds, broth and net reaction gas species.",
        ),
        "V-110": _mass_balance(
            "V-110", {}, {},
            "The model does not resolve independent inlet and outlet masses at the vessel boundary.",
        ),
    }
    clarified = sim.get("clarified")
    if culture and clarified:
        mass_balances["DS-101"] = _mass_balance(
            "DS-101", {"Culture broth": culture.mass_kg},
            {"Product stream": clarified.mass_kg,
             "Centrifuge reject (before DE-103)": clarified.metadata["waste_stream"].mass_kg},
            "Modeled centrifuge partition before waste filtration.",
        )

    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "plant": {**config.get("plant", {}), "reference": ref["citation"], "doi": ref["doi"]},
        "daily_product_kg": flowsheet.daily_product_kg,
        "batch": {
            "duration_h": ref["batch_duration_h"],
            "product_kg": ref["product_mass_kg_per_batch"],
            "scenario": ref["scenario"],
        },
        "areas": [asdict(a) for a in areas],
        "equipment": [asdict(e) for e in equipment],
        "streams": [asdict(s) for s in streams],
        "raw_materials": [asdict(r) for r in raw_materials],
        "phenomena": [asdict(p) for p in phenomena],
        "mass_balances": {k: asdict(v) for k, v in mass_balances.items()},
        "utilities": utils,
        "simulation": {key: asdict(stream) for key, stream in sim.items()},
    }

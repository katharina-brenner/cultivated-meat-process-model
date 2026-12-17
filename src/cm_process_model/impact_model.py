"""Reported utilities and partial impact indicators with documented boundaries."""

from __future__ import annotations

from typing import Any

from cm_process_model.brenner_data import load_brenner_reference
from cm_process_model.plant_topology import build_plant_topology
from cm_process_model.report_schema import REPORT_SCHEMA_VERSION


def _co2_from_synthetic_air(air_kg: float, co2_mol_percent: float) -> float:
    """Estimate CO₂ mass in synthetic air supply (balance dry air)."""
    co2_mol_fraction = co2_mol_percent / 100
    co2_mass_fraction = co2_mol_fraction * 44.01 / (
        co2_mol_fraction * 44.01 + (1 - co2_mol_fraction) * 28.84
    )
    return air_kg * co2_mass_fraction


def build_impact_summary(
    brenner: dict[str, Any] | None = None,
    factory: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Summarize the 90:10 reference using its matched baseline factory data.

    A supplied reference or factory must match the bundled baseline data.
    Use the flowsheet accounting report for custom or alternate scenarios.
    """
    reference = load_brenner_reference()
    if brenner is not None and brenner != reference:
        raise ValueError("The impact summary requires the published main 90:10 baseline reference.")
    baseline_factory = build_plant_topology()
    if factory is not None and factory != baseline_factory:
        raise ValueError("The impact summary requires the published main 90:10 baseline factory.")
    return _summarize_baseline(reference, baseline_factory)


def _summarize_baseline(ref: dict[str, Any], plant: dict[str, Any]) -> dict[str, Any]:
    meta = ref["reference"]
    utils = ref["utilities_per_batch"]
    energy = ref["energy_per_batch"]
    footprint = ref["footprint_assumptions"]
    product_kg = float(meta["product_mass_kg_per_batch"])
    batch_h = float(meta["batch_duration_h"])
    cip = utils["cip"]
    hc = utils["heating_cooling"]
    aeration = utils["aeration"]
    steam_kg = float(hc["steam_kg"])
    supplied_co2 = _co2_from_synthetic_air(
        float(aeration["synthetic_air_kg"]), float(aeration["synthetic_air_CO2_mol_percent"])
    )

    raw_materials = ref["raw_materials"]
    medium_inputs = [material for material in raw_materials if material["id"] != "inoculum"]
    media_kg = sum(float(material["mass_kg_per_batch"]) for material in medium_inputs)
    medium_water_kg = sum(
        float(material["mass_kg_per_batch"]) for material in medium_inputs if material["id"] == "water"
    )
    simulation = plant.get("simulation", {})
    culture_metadata = simulation.get("culture", {}).get("metadata", {})
    waste_streams = {key: dict(value) for key, value in ref["outlet_streams"].items()}
    depleted_medium = simulation.get("depleted_medium")
    if depleted_medium is not None:
        waste_streams["depleted_medium"]["modeled_mass_kg_per_batch"] = (
            depleted_medium["components"].get("depleted_medium")
        )

    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "reference": meta,
        "citation": meta["citation"],
        "doi": meta["doi"],
        "scenario": meta["scenario"],
        "batch": {
            "duration_h": batch_h,
            "duration_days": round(batch_h / 24, 1),
            "product_kg": product_kg,
            "product_entities": meta["product_entities_per_batch"],
        },
        "energy": {
            "electricity_kWh_per_batch": None,
            "electricity_kWh_per_kg_product": None,
            "media_storage_cooling_kWh": float(energy["media_storage_cooling_kWh"]),
            "standalone_str_expansion_kWh": float(energy["standalone_str_expansion_kWh"]),
        },
        "materials": {
            "raw_materials": raw_materials,
            "total_media_kg_per_batch": round(media_kg, 2),
            "cip_per_batch": cip,
            "utilities_per_batch": {**hc, **aeration},
            "medium_water_kg_per_batch": medium_water_kg,
            "medium_and_cip_rinse_water_kg_per_batch": medium_water_kg + float(cip["water_kg"]),
        },
        "co2": {
            "total_kg_per_batch": None,
            "total_kg_per_kg_product": None,
            "steam_supply_estimate_kg": steam_kg * float(footprint["steam_emission_factor_kgCO2_per_kg"]),
            "aeration_supply_kg": supplied_co2,
            "modeled_production_co2_kg": culture_metadata.get("carbon_dioxide_generated_kg"),
            "assumptions": footprint,
        },
        "by_stage": [
            {"stage": "Media preparation", "medium_water_kg": medium_water_kg,
             "medium_inputs_kg": media_kg},
            {"stage": "Cleaning in place", "cip_rinse_water_kg": float(cip["water_kg"]),
             "cip_solutions_kg": sum(float(cip[key]) for key in ("aws_kg", "cws_kg", "sws_kg"))},
        ],
        "waste_streams": waste_streams,
        "batches_per_year": meta["batches_per_year"],
    }


def build_export_bundle() -> dict[str, Any]:
    factory = build_plant_topology()
    impact = _summarize_baseline(load_brenner_reference(), factory)
    return {
        "export_version": REPORT_SCHEMA_VERSION,
        "generated_from": "cm-process-model",
        "reference": impact["reference"],
        "factory": factory,
        "impact": impact,
    }

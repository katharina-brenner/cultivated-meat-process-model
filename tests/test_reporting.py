import json
from math import isclose
from pathlib import Path

import pytest
import yaml

from cm_process_model import apply_scenario, load_config
from cm_process_model.impact_model import build_export_bundle, build_impact_summary
from cm_process_model.plant_topology import build_plant_topology


BASELINE_CONFIG = Path(__file__).parents[1] / "config" / "baseline.yaml"


def test_equipment_balances_report_the_displayed_mass_ledger():
    balances = build_plant_topology()["mass_balances"]
    for balance in balances.values():
        assert all(balance["closure"][key] is None for key in ("energy", "carbon", "nitrogen"))
        if balance["closure"]["mass"] is None:
            continue
        total_in = sum(balance["inputs"].values())
        total_out = sum(balance["outputs"].values())
        assert isclose(balance["closure"]["mass"], 100 * total_out / total_in)
        assert isclose(balance["residual_kg"], total_in - total_out, abs_tol=1e-8)
    assert balances["DS-101"]["closure"]["mass"] == pytest.approx(100)
    assert balances["BR-102"]["closure"]["mass"] is not None
    assert balances["V-110"]["closure"]["mass"] is None


def test_topology_stream_composition_comes_from_simulation():
    factory = build_plant_topology()
    streams = {stream["tag"]: stream for stream in factory["streams"]}
    simulation = factory["simulation"]
    assert streams["S-145"]["materials"]["Biomass"] == simulation["culture"]["components"]["biomass"]
    assert streams["S-155"]["composition"] == pytest.approx({"Biomass": 90, "Buffer Solution": 10})
    assert streams["DS-102"]["composition"]["Container"] == pytest.approx(100 * 0.01 / 1.01)
    assert streams["S-156"]["composition"] == {"Depleted Medium": 100}
    assert streams["S-156"]["properties"]["mass_kg"] == pytest.approx(simulation["depleted_medium"]["components"]["depleted_medium"])
    assert "density_kg_m3" not in streams["S-108"]["properties"]
    assert "pH" not in streams["S-108"]["properties"]
    assert sum(streams["S-108"]["composition"].values()) == pytest.approx(100)


def test_impact_reports_supported_quantities_on_separate_bases():
    summary = build_impact_summary()
    assert summary["energy"]["electricity_kWh_per_batch"] is None
    assert summary["energy"]["standalone_str_expansion_kWh"] == 1720.08
    assert summary["co2"]["total_kg_per_batch"] is None
    assert summary["co2"]["modeled_production_co2_kg"] == pytest.approx(
        build_plant_topology()["simulation"]["culture"]["metadata"]["carbon_dioxide_generated_kg"]
    )
    rinse_water = summary["materials"]["cip_per_batch"]["water_kg"]
    assert sum(row.get("cip_rinse_water_kg", 0) for row in summary["by_stage"]) == rinse_water
    assert summary["batches_per_year"] == 10


def test_export_contains_serializable_stream_metadata():
    exported = json.loads(json.dumps(build_export_bundle(), allow_nan=False))
    assert exported["factory"]["simulation"]["clarified"]["metadata"]["waste_stream"]["mass_kg"] > 0


@pytest.mark.parametrize("scenario", ["main_50_50", "local_scale", "cell_expansion_variation"])
def test_reference_factory_rejects_other_scenarios(tmp_path, scenario):
    baseline = load_config(BASELINE_CONFIG)
    config_path = tmp_path / "factory.yaml"
    config_path.write_text(yaml.safe_dump(apply_scenario(baseline, scenario)))
    with pytest.raises(ValueError, match="only supports the published main 90:10 baseline"):
        build_plant_topology(config_path)


def test_reference_factory_rejects_numerical_overrides(tmp_path):
    baseline = load_config(BASELINE_CONFIG)
    config_path = tmp_path / "factory.yaml"
    config_path.write_text(yaml.safe_dump(baseline))
    assert build_plant_topology(config_path)["batch"] == build_plant_topology()["batch"]
    baseline["clarification"]["biomass_recovery"] /= 2
    config_path.write_text(yaml.safe_dump(baseline))
    with pytest.raises(ValueError, match="only supports the published main 90:10 baseline"):
        build_plant_topology(config_path)


def test_reference_impact_rejects_non_baseline_factory():
    factory = build_plant_topology()
    factory["plant"]["scenario"] = "local_scale"
    with pytest.raises(ValueError, match="requires the published main 90:10 baseline"):
        build_impact_summary(factory=factory)


def test_downstream_metadata_and_map_use_distinct_stream_identifiers():
    factory = build_plant_topology()
    streams = {s["tag"]: s for s in factory["streams"]}
    sim = factory["simulation"]
    assert streams["S-156"]["from_tag"] == "V-103"
    assert streams["S-147"]["to_tag"] == "DE-103"
    assert streams["S-147"]["properties"]["mass_kg"] == pytest.approx(
        streams["S-156"]["properties"]["mass_kg"] + sim["filter_captured_solids"]["mass_kg"]
    )
    for key, tag, temperature in (
        ("culture", "S-145", 37), ("clarified", "S-151", 15),
        ("washed", "S-153", 10.8), ("wash_waste", "S-154", 10.8),
        ("extruded", "S-155", 4), ("packaged", "DS-102", 4),
    ):
        assert sim[key]["metadata"]["stream_id"] == tag
        assert streams[tag]["properties"]["temperature_C"] == temperature
        assert streams[tag]["properties"]["mass_kg"] == pytest.approx(sum(streams[tag]["materials"].values()))
    assert "stream_id" not in sim["filling_residual"]["metadata"]
    assert "waste_stream" not in sim["packaged"]["metadata"]


def test_impact_rejects_modified_reference_with_same_scenario():
    from cm_process_model.brenner_data import load_brenner_reference

    reference = load_brenner_reference()
    reference["reference"]["product_mass_kg_per_batch"] = 999
    with pytest.raises(ValueError, match="requires the published main 90:10 baseline"):
        build_impact_summary(brenner=reference)


@pytest.mark.parametrize("section", ["batch", "simulation"])
def test_impact_rejects_modified_factory_with_same_scenario(section):
    factory = build_plant_topology()
    if section == "batch":
        factory["batch"]["product_kg"] = 999
    else:
        factory["simulation"]["culture"]["metadata"]["carbon_dioxide_generated_kg"] = 999
    with pytest.raises(ValueError, match="requires the published main 90:10 baseline"):
        build_impact_summary(factory=factory)


def test_api_responses_have_matching_schema_versions():
    pytest.importorskip("fastapi")
    from cm_process_model.api import app

    from fastapi.routing import APIRoute

    routes = {route.path: route.endpoint for route in app.routes if isinstance(route, APIRoute)}
    export = json.loads(routes["/api/export"]().body)
    assert export["export_version"] == "2.0"
    for resource in ("factory", "impact"):
        response = routes[f"/api/{resource}"]()
        assert response["schema_version"] == "2.0"
        assert response == routes[f"/api/v2/{resource}"]()
        assert json.loads(json.dumps(response)) == export[resource]

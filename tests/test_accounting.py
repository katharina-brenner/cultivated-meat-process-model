from pathlib import Path

import pytest

from cm_process_model import Flowsheet, apply_scenario, load_config


@pytest.fixture
def config():
    return load_config(Path(__file__).parents[1] / "config" / "baseline.yaml")


def test_reference_boundary_retains_only_unreconciled_culture_mass(config):
    flowsheet = Flowsheet(config)
    streams = flowsheet.simulate()
    report = flowsheet.mass_energy_report()

    assert report["outputs_kg"]["carbon_dioxide"] == 1990
    assert report["outputs_kg"]["filter_captured_solids"] == pytest.approx(1049.5)
    assert report["outputs_kg"]["filling_residual"] == pytest.approx(8.86555556)
    assert report["stream_mass_balance"]["difference_kg"] == pytest.approx(-7.4097)
    assert streams["culture"].metadata["mass_balance"]["difference_kg"] == pytest.approx(
        report["stream_mass_balance"]["difference_kg"]
    )


def test_filling_scales_with_feed(config):
    config["clarification"]["biomass_recovery"] /= 2
    streams = Flowsheet(config).simulate()
    assert streams["packaged"].metadata["product_mass_kg"] == pytest.approx(1045.845)
    assert streams["packaged"].metadata["mass_balance"]["input_kg"] == pytest.approx(
        streams["extruded"].mass_kg + streams["packaged"].components["container"]
    )
    assert streams["filling_residual"].mass_kg >= 0


def test_stream_components_and_volumes(config):
    streams = Flowsheet(config).simulate()
    for stream in streams.values():
        assert sum(stream.components.values()) == pytest.approx(stream.mass_kg)
    assert streams["culture"].volume_L == pytest.approx(18982.64)
    assert set(streams["depleted_medium"].components) == {"depleted_medium"}
    assert streams["clarified"].volume_L == pytest.approx((1890.5 + 50) / 0.4)
    assert streams["wash_waste"].volume_L == pytest.approx(streams["wash_waste"].mass_kg)


def test_local_reference_scales_once(config):
    flowsheet = Flowsheet(apply_scenario(config, "local_scale"))
    streams = flowsheet.simulate()
    assert streams["culture"].mass_kg == pytest.approx(1892)
    assert streams["cooled_product"].mass_kg == pytest.approx(210.05556)
    assert streams["culture"].metadata["oxygen_consumed_kg"] == pytest.approx(99.5)
    assert streams["culture"].metadata["carbon_dioxide_generated_kg"] == pytest.approx(199)
    assert streams["washed"].metadata["buffer_volume_L"] == 200
    assert streams["clarified"].metadata["transfer_flow_L_h"] == 400
    assert all(stage["vessel"] != "BR-101" for stage in streams["seed"].metadata["stage_results"])
    assert "P-14/BR-102" not in flowsheet.cip_report()["templates"]["full"]["equipment"]


@pytest.mark.parametrize("scenario, outlet", [
    ("cell_expansion_standalone", "S-107"),
    ("cell_expansion_variation", "S-121"),
])
def test_expansion_only_boundary(config, scenario, outlet):
    flowsheet = Flowsheet(apply_scenario(config, scenario))
    results = flowsheet.simulate()
    report = flowsheet.mass_energy_report()
    assert set(results) == {"seed", "culture"}
    assert results["culture"].metadata["stream_id"] == outlet
    assert all(stage["agitation_energy_kwh"] > 0 for stage in results["seed"].metadata["stage_results"])
    assert "prepared_media" in report["inputs_kg"]
    assert report["outputs_kg"]["culture_broth"] == results["culture"].mass_kg
    assert flowsheet.daily_product_kg == 0
    assert not flowsheet.cip_report()["templates"]["reduced"]["equipment"]


def test_media_cip_reference_uses_selected_scenario(config):
    flowsheet = Flowsheet(apply_scenario(config, "main_50_50"))
    assert flowsheet.simulate()["media"].metadata["cip_chemistry"]["rinse_water_kg"] == 60514.8


def test_growth_estimate_is_separate_from_reference_ledger(config):
    config["production_bioreactor"]["peak_viable_cell_density"] = 2.5e7
    config["production_bioreactor"]["culture_duration_h"] /= 2
    flowsheet = Flowsheet(config)
    culture = flowsheet.simulate()["culture"]
    assert culture.components["biomass"] == 1990
    assert culture.metadata["growth_estimate"]["biomass_kg"] == 1000
    assert flowsheet.mass_energy_report()["timing_basis"] == "published scenario schedule"


def test_clarification_cannot_retain_depleted_medium_missing_from_feed(config):
    config["production_bioreactor"]["outlet_composition_kg"]["depleted_medium"] = 1.0
    streams = Flowsheet(config).simulate()
    assert streams["depleted_medium"].mass_kg == 0.0
    assert streams["clarified"].components["depleted_medium"] == 1.0
    assert streams["clarified"].metadata["mass_balance"]["difference_kg"] == pytest.approx(0.0)


def test_limited_buffer_caps_retention(config):
    config["washing"]["buffer_volume_L"] = 1.0
    streams = Flowsheet(config).simulate()
    assert streams["washed"].components["buffer_solution"] == 1.0
    assert streams["wash_waste"].components["buffer_solution"] == 0.0
    assert streams["washed"].metadata["mass_balance"]["difference_kg"] == pytest.approx(0.0)


def test_packaging_loss_applies_after_reference_fraction(config):
    config["packaging"]["packaging_loss"] = 0.1
    streams = Flowsheet(config).simulate()
    assert streams["packaged"].metadata["product_mass_kg"] == pytest.approx(2091.69 * 0.9)
    assert streams["packaged"].metadata["mass_balance"]["difference_kg"] == pytest.approx(0.0)


def test_excess_formulated_solids_are_rejected(config):
    config["media_prep"]["composition_g_L"]["salts"] = 1200
    with pytest.raises(ValueError, match="solute mass exceeds prepared medium mass"):
        Flowsheet(config).simulate()

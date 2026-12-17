"""Flowsheet assembly and simulation driver."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from cm_process_model.calculations import cip_solution_composition, mass_balance
from cm_process_model.process_steps import PAPER_PROCESS_STEPS
from cm_process_model.streams import Stream
from cm_process_model.units.downstream import (
    BiomassWash,
    ClarificationCentrifuge,
    Extrusion,
    ProductCooling,
)
from cm_process_model.units.media_prep import MediaPrep
from cm_process_model.units.packaging import Packaging
from cm_process_model.units.production_bioreactor import ProductionBioreactor
from cm_process_model.units.seed_train import SeedTrain
from cm_process_model.utilities import (
    EXPANSION_ONLY_SCENARIOS,
    UTILITY_DEMANDS_KG_PER_BATCH,
    cip_templates,
    paper_exclusions_and_limitations,
    scenario_timing,
    scenario_utility_demands,
    standalone_subprocess_models,
)


def load_config(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


class Flowsheet:
    """Reference process and standalone expansion accounting."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.flowsheet_config = config.get("flowsheet", {})
        self.scenario = config.get("plant", {}).get("scenario", "main_90_10")
        self.expansion_only = self.scenario in EXPANSION_ONLY_SCENARIOS
        self.media_prep = MediaPrep({
            "cip_kg": self.utility_demands_kg_per_batch,
            **config["media_prep"],
            "cip_basis": (
                "scenario-wide utility reference"
                if self.scenario in UTILITY_DEMANDS_KG_PER_BATCH
                else "configured media preparation demand"
            ),
        })
        self.seed_train = SeedTrain(config["seed_train"])
        self.production_bioreactor = ProductionBioreactor(
            config["production_bioreactor"],
            adapter_config=config.get("bioreactor_adapter"),
        )
        self.clarification = ClarificationCentrifuge(config["clarification"])
        self.washing = BiomassWash(config["washing"])
        self.extrusion = Extrusion(config["extrusion"])
        self.local_cooling = ProductCooling(config.get("local_cooling", {}))
        self.packaging = Packaging(config["packaging"])

    def simulate(self) -> dict[str, Stream]:
        if self.expansion_only:
            volume_L = self.production_bioreactor.working_volume_L
            # Nominal prepared-medium charge using the configured density. The
            # small initial inoculum volume has no independent mass datum.
            medium_volume_L = volume_L - float(self.config["seed_train"]["inoculum_volume_L"])
            medium_kg = medium_volume_L * float(
                self.config["media_prep"].get("medium_density_kg_L", 1.0)
            )
            media = Stream(
                name="standalone_medium_inlets",
                mass_kg=medium_kg,
                volume_L=volume_L,
                components={"medium": medium_kg},
            )
        else:
            media = self.media_prep.run(
                Stream(name="raw_media_inputs", volume_L=self.media_prep.batch_volume_L)
            )
        seed = self.seed_train.run(media)
        culture = self.production_bioreactor.run(seed)
        if self.expansion_only:
            return {"seed": seed, "culture": culture}
        clarified = self.clarification.run(culture)
        washed = self.washing.run(clarified)
        product = washed
        results = {
            "media": media,
            "seed": seed,
            "culture": culture,
            "clarified": clarified,
            "depleted_medium": clarified.metadata["filtrate_stream"],
            "filter_captured_solids": clarified.metadata["filter_captured_solids"],
            "washed": washed,
            "wash_waste": washed.metadata["waste_stream"],
        }

        if self.flowsheet_config.get("include_extrusion", True):
            product = self.extrusion.run(product)
            results["extruded"] = product

        if self.flowsheet_config.get("include_local_cooling", False):
            product = self.local_cooling.run(product)
            results["cooled_product"] = product

        if self.flowsheet_config.get("include_packaging", True):
            product = self.packaging.run(product)
            results["packaged"] = product
            results["filling_residual"] = product.metadata["filling_residual"]
        elif "cooled_product" not in results:
            results["cooled_product"] = product

        return results

    @property
    def utility_demands_kg_per_batch(self) -> dict[str, float] | None:
        if self.scenario not in UTILITY_DEMANDS_KG_PER_BATCH:
            return None
        return scenario_utility_demands(self.scenario)

    @property
    def timing_h(self) -> dict[str, float]:
        return scenario_timing(self.scenario)

    @property
    def process_steps(self) -> list[dict[str, str]]:
        steps = [dict(step) for step in PAPER_PROCESS_STEPS]
        if self.expansion_only:
            steps = [step for step in steps if step["section"] == "cell_expansion"]
            first_vessel = "BR-101" if self.scenario == "cell_expansion_variation" else "SFR-101"
            final_vessel = "BR-105" if self.scenario == "cell_expansion_variation" else "BR-102"
            replacements = {
                "S-131": "S-106" if self.scenario == "cell_expansion_variation" else "Standalone inoculum",
                "SFR-101 through BR-102": f"{first_vessel} through {final_vessel}",
                "S-145": self.config["production_bioreactor"]["outlet_stream_id"],
            }
            for step in steps:
                step["id"] = replacements.get(step["id"], step["id"])
        elif self.scenario == "local_scale":
            for step in steps:
                if step["id"] == "S-145":
                    step["id"] = "S-124"
                elif step["id"] == "SFR-101 through BR-102":
                    step["id"] = "SFR-101 through BR-101"
            steps = [step for step in steps if step["id"] not in {"P-22/XD-101", "P-23/FL-101"}]
        return steps

    def cip_report(self) -> dict[str, Any] | None:
        utilities = self.utility_demands_kg_per_batch
        if utilities is None:
            return None
        return {
            "templates": cip_templates(self.scenario),
            "aws": {
                "solution_kg": utilities.get("aws", 0.0),
                "composition": cip_solution_composition(
                    utilities.get("aws", 0.0), 0.005, "hno3"
                ),
            },
            "cws": {
                "solution_kg": utilities.get("cws", 0.0),
                "composition": cip_solution_composition(
                    utilities.get("cws", 0.0), 0.010, "naoh"
                ),
            },
            "sws": {
                "solution_kg": utilities.get("sws", 0.0),
                "composition": cip_solution_composition(
                    utilities.get("sws", 0.0), 0.010, "naclo"
                ),
            },
            "rinse_water": {"solution_kg": utilities.get("water", 0.0)},
        }

    def standalone_subprocess_report(self) -> dict[str, Any]:
        return standalone_subprocess_models()

    def paper_scope_report(self) -> dict[str, Any]:
        return {
            "implemented_process_steps": self.process_steps,
            "paper_exclusions_and_limitations": paper_exclusions_and_limitations(),
            "note": "Items listed as paper exclusions were intentionally outside the original paper model, so the Python model records them as scope boundaries rather than simulating them.",
        }

    def mass_energy_report(self) -> dict[str, Any]:
        results = self.simulate()
        culture = results["culture"]
        input_streams = {
            "prepared_media": results["seed"].metadata["prepared_medium_mass_kg"],
            "oxygen": culture.metadata["oxygen_consumed_kg"],
        }
        output_streams = {"carbon_dioxide": culture.metadata["carbon_dioxide_generated_kg"]}
        energy_kwh = {
            "seed_agitation": results["seed"].metadata["total_agitation_energy_kwh"],
            "production_agitation": culture.metadata["stage"]["agitation_energy_kwh"],
        }
        if self.expansion_only:
            output_streams["culture_broth"] = culture.mass_kg
        else:
            product = results.get("packaged") or results["cooled_product"]
            input_streams.update(
                buffer_solution=results["washed"].metadata["buffer_input_kg"],
                containers=product.components.get("container", 0.0),
            )
            output_streams["product"] = product.mass_kg
            for name in ("depleted_medium", "filter_captured_solids", "wash_waste", "filling_residual"):
                if name in results:
                    output_streams[name] = results[name].mass_kg
            media = results["media"].metadata
            clarified = results["clarified"].metadata
            energy_kwh.update(
                media_heat_sterilization=media["heat_sterilization"]["sensible_heat_to_121_kwh"],
                media_storage_cooling=media["storage_cooling"]["sensible_heat_kwh"],
                downstream_initial_cooling=clarified["initial_cooling"]["sensible_heat_kwh"],
                centrifuge_cooling=clarified["centrifuge_cooling"]["sensible_heat_kwh"],
                centrifuge_dissipated_heat=clarified["dissipated_heat_kwh"],
                wash_thermal_mixing=results["washed"].metadata["thermal_mixing_kwh"],
            )
            if "extruded" in results:
                energy_kwh["extrusion_cooling"] = results["extruded"].metadata["cooling_kwh"]
            if self.flowsheet_config.get("include_local_cooling"):
                energy_kwh["local_product_cooling"] = results["cooled_product"].metadata["cooling_kwh"]
        balance = mass_balance(input_streams, output_streams)
        timing = self.timing_h
        return {
            "scenario": self.scenario,
            "process_steps": self.process_steps,
            "boundary": "cell expansion only" if self.expansion_only else "prepared medium to final product",
            "stream_mass_balance": balance,
            "unreconciled_mass_kg": balance["difference_kg"],
            "inputs_kg": input_streams,
            "outputs_kg": output_streams,
            "utility_demands_kg_per_batch": self.utility_demands_kg_per_batch,
            "cip_chemistry": self.cip_report(),
            "timing_h": timing,
            "timing_basis": "published scenario schedule" if timing else None,
            "standalone_subprocess_models": self.standalone_subprocess_report(),
            "paper_scope": self.paper_scope_report(),
            "energy_kwh": energy_kwh,
            "calculation_notes": {
                "mass": "Component and stream masses are tracked in kg; liquid density is approximated as 1 kg/L where the paper used water-like properties.",
                "mass_residual": "Prepared medium and net reactive gas inventory are compared with rounded broth data. The signed difference is input minus output. The material ledger excludes separately reported utilities and initial inoculum mass.",
                "material_disposition": "Captured solids are accounted for as retained filter material. The proportional filling residual is bulk material whose disposition is unreported.",
                "heat": "Sensible heat uses Q = m * Cp * deltaT with Cp(water) = 4.184 kJ/kg/K.",
                "steam": "Steam demand estimates convert heat duty using 2110 kJ/kg latent heat; paper-reported utility tables remain available as reference demands.",
                "reaction": "The fermentation reaction follows the paper pseudo-stoichiometry: 100 Medium + 5 O2 -> 5 Impurities + 10 Biomass + 10 CO2 + 80 Depleted Medium.",
            },
        }

    @property
    def daily_product_kg(self) -> float:
        if self.expansion_only:
            return 0.0
        result = self.simulate()
        product = result.get("packaged") or result["cooled_product"]
        return product.mass_kg * self.production_bioreactor.runs_per_day

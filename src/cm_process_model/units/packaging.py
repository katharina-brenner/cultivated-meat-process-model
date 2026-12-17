"""Packaging unit operation."""

from __future__ import annotations

from cm_process_model.calculations import mass_balance
from cm_process_model.streams import Stream
from cm_process_model.units import UnitOperation


class Packaging(UnitOperation):
    def run(self, feed: Stream) -> Stream:
        product_per_entity_kg = float(
            self.config.get("product_per_entity_kg", self.config.get("pack_size_kg", 1.0))
        )
        container_kg = float(self.config.get("container_kg", 0.01))
        packaging_loss = float(self.config.get("packaging_loss", 0.0))
        if product_per_entity_kg <= 0 or container_kg < 0:
            raise ValueError("Packaging requires a positive fill size and nonnegative container mass.")
        if not 0 <= packaging_loss <= 1:
            raise ValueError("Packaging loss must be between zero and one.")

        reported_units = self.config.get("reported_product_entities_per_batch")
        reported_packaged_mass = self.config.get("reported_packaged_mass_kg_per_batch")
        reference_bulk_feed_kg = self.config.get("reference_bulk_feed_kg")
        reference_fill_fraction = 1.0
        if reference_bulk_feed_kg and reported_units is not None:
            reference_product_kg = float(reported_units) * float(
                self.config.get("reference_product_per_entity_kg", 1.0)
            )
            reference_fill_fraction = min(
                max(reference_product_kg / float(reference_bulk_feed_kg), 0.0), 1.0
            )

        fill_fraction = reference_fill_fraction * (1.0 - packaging_loss)
        outlet = feed.scale(fill_fraction, name="packaged_product")
        residual = feed.scale(1.0 - fill_fraction, name="filling_residual")
        # Upstream stream IDs, balances and side streams do not describe the filled product.
        outlet.metadata = {"stream_id": self.config.get("outlet_stream_id", "DS-102")}
        if "outlet_temperature_C" in feed.metadata:
            outlet.metadata["outlet_temperature_C"] = feed.metadata["outlet_temperature_C"]
        residual.metadata = {"basis": "Unallocated bulk retained by the filling reconciliation."}
        product_mass_kg = outlet.mass_kg
        units = product_mass_kg / product_per_entity_kg
        container_mass_kg = units * container_kg
        outlet.mass_kg += container_mass_kg
        outlet.components["container"] = container_mass_kg
        outlet.metadata.update(
            {
                "product_per_entity_kg": product_per_entity_kg,
                "container_kg": container_kg,
                "packaging_loss": packaging_loss,
                "pack_units": units,
                "product_mass_kg": product_mass_kg,
                "container_mass_kg": container_mass_kg,
                "reported_packaged_mass_kg": reported_packaged_mass,
                "reference_fill_fraction": reference_fill_fraction,
                "filling_calibration_kg": feed.mass_kg * (reference_fill_fraction - 1.0),
                "filling_residual": residual,
                "entity_mass_kg": product_per_entity_kg + container_kg,
                "volume_basis": "estimated filled bulk volume excluding containers",
                "mass_balance": mass_balance(
                    {"bulk_product": feed.mass_kg, "containers": container_mass_kg},
                    {"packaged_product": outlet.mass_kg, "filling_residual": residual.mass_kg},
                ),
                "calculations": {
                    "entities": "entities = product_mass_kg / product_per_entity_kg",
                    "container_mass": "container_mass_kg = entities * container_kg",
                    "paper_fill_calibration": "The baseline reference fraction is applied to current bulk feed.",
                    "total_packaged_mass": "packaged_mass_kg = product_mass_kg + container_mass_kg",
                },
            }
        )
        return outlet

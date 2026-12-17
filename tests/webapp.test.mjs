import assert from "node:assert/strict";
import test from "node:test";
import { loadCalculator } from "./webapp-harness.mjs";

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, `${a} != ${b}`);
const sum = obj => Object.values(obj).reduce((a, b) => a + b, 0);

test("interactive baseline preserves archived recovered mass and separates utility references", () => {
  const app = loadCalculator();
  const sim = app.current;
  near(sim.downstream.productBiomassKg, 1890.5);
  near(sim.downstream.packagedKg, 2112.6069);
  near(sim.reaction.depletedMediumKg, 15927.5903);
  near(sim.energy.totalEnergyKwh, 2661.631754776555);
  near(sim.downstream.capturedSolidsKg, 1044.75);
  near(sim.downstream.fillingResidualKg, 8.865555555556);
  near(sim.totalTimeH, 736.26);
  near(sim.utility.estimatedSteamKg, 380.7241706161137);
  near(sim.referenceUtilities.steamKg, 42.72);
  assert.match(app.equations(sim).find(item => item.title === "Steam estimate").expression, /380\.7/);
  assert.equal(sim.warnings.length, 0);
  assert.equal(Number(app.controls.timeSlider.max), sim.totalTimeH);
});

test("mass closes independently at culture, clarification, filtration, washing, filling and overall", () => {
  const app = loadCalculator();
  for (const settings of [{}, { peakVcd: 64000000 }, { cellMass: 4 }, { doublingTime: 65 },
    { stageDuration: 48, doublingTime: 65, cellMass: 0.8, viability: 70 },
    { bufferVolume: 200, washFraction: 70, peakVcd: 100000000, cellMass: 4, viability: 100,
      recovery: 99, finalVolume: 30000, stageDuration: 168, doublingTime: 16 }]) {
    const s = app.calculate(settings);
    const r = s.reaction, d = s.downstream, ledger = s.massBalance;
    near(s.medium.mediumKg + r.oxygenKg, r.cultureMassKg + r.co2Kg);
    near(r.cultureMassKg, r.biomassKg + r.impuritiesKg + r.depletedMediumKg);
    near(r.cultureMassKg, d.productMassAfterCentrifuge + d.centrifugeWasteKg);
    near(d.centrifugeWasteKg, d.depletedWasteKg + d.capturedSolidsKg);
    near(d.productMassAfterCentrifuge + s.params.bufferVolumeL, d.washedProductKg + d.washWasteKg);
    near(d.washedProductKg + d.containerKg, d.packagedKg + d.fillingResidualKg);
    near(sum(ledger.inputsKg), sum(ledger.outputsKg));
    near(ledger.residualKg, 0);
    for (const value of [...Object.values(ledger.outputsKg), d.discardedBufferKg, r.depletedMediumKg]) assert.ok(value >= 0);
  }
});

test("represent unavailable liquid and buffer and warn on reference yield exceedance", () => {
  const app = loadCalculator();
  const sim = app.calculate({ peakVcd: 100000000, cellMass: 4, viability: 100, recovery: 99,
    stageDuration: 168, doublingTime: 16, bufferVolume: 200, washFraction: 70 });
  assert.equal(sim.warnings.length, 3);
  near(sim.downstream.retainedBufferKg, 200);
  near(sim.downstream.depletedWasteKg, 0);
  assert.ok(sim.downstream.actualWashBiomassFraction > 0.7);
  assert.equal(app.calculate({ peakVcd: 64000000 }).reaction.referenceYieldExceeded, true);
});

test("manual and preset settings agree and presets restore all inputs", () => {
  const app = loadCalculator();
  const local = app.calculate({ finalVolume: 2000 });
  app.calculate({ cellMass: 4, glucose: 8, recovery: 80, bufferVolume: 300 });
  app.applyPreset("local");
  near(app.current.totalTimeH, local.totalTimeH);
  near(app.current.downstream.packagedKg, local.downstream.packagedKg);
  near(app.current.referenceUtilities.chilledWaterKg, 30750.46);
  app.applyPreset("heat");
  near(app.current.totalTimeH, 736.92);
  near(app.current.referenceUtilities.steamKg, 216.53);
  const split = app.calculate({ sterileFraction: 51 });
  assert.equal(split.referenceUtilities, null);
  app.applyPreset("main");
  near(app.calculate({ sterileFraction: 51 }).utility.estimatedSteamKg, split.utility.estimatedSteamKg);
  app.applyPreset("str");
  assert.equal(app.current.referenceUtilities, null);
});

test("small packaged masses are used without a 1 kg floor", () => {
  const app = loadCalculator();
  const s = app.calculate({ doublingTime: 65 });
  assert.ok(s.downstream.packagedKg < 1);
  const intensity = app.plantInsights(s).find(i => i.key === "intensity");
  near(Number(intensity.value.split(" ")[0].replaceAll(",", "")), Number((s.energy.totalEnergyKwh / s.downstream.packagedKg).toFixed(2)));
});

test("exports include inputs, cautions, matching columns and phase-consistent cooling equivalents", () => {
  const app = loadCalculator();
  const sim = app.calculate({ cellMass: 4 });
  const pack = app.downloadDataPackage(sim);
  assert.ok(pack.warnings.length);
  assert.equal(pack.parameters.cellMassNg, 4);
  near(pack.massBalance.residualKg, 0);
  for (const m of pack.timelineVariableCatalog) assert.ok(m.exported_column in pack.timelineTable[0], m.key);
  const points = sim.timeline;
  assert.equal(points[1].cells, 0);
  near(points.at(-1).energy, sim.energy.totalEnergyKwh);
  near(points.at(-1).utilityWater, sim.utility.estimatedChilledWaterKg + sim.utility.estimatedCoolingWaterKg);
  near(points[1].utilityWater, points.find(p => p.t === sim.finalStage.endTimeH).utilityWater);
  for (let i = 1; i < points.length; i++) {
    assert.ok(points[i].t >= points[i-1].t);
    assert.ok(points[i].utilityWater >= points[i-1].utilityWater - 1e-8);
  }
});

for (const preset of ["main", "heat", "local", "str"]) {
  test(`equipment, drawings and material streams follow the ${preset} train`, () => {
    const app = loadCalculator();
    app.applyPreset(preset);
    const sim = app.current;
    const { deviceCatalog, streamCatalog, pfdNodes, activePfdNodeKey } = app;
    const catalog = deviceCatalog(sim);
    const stageDevices = catalog.filter((device) => ["seed", "production"].includes(device.stepKey));
    assert.equal(stageDevices.map((d) => d.id).join(","), sim.stages.map((s) => s.id).join(","), preset + " equipment roster");
    assert.equal(new Set(catalog.map((d) => d.key)).size, catalog.length);
    assert.equal(stageDevices.at(-1).key, "br102");
    const streams = streamCatalog(sim);
    for (const item of streams) {
      for (const endpoint of ["from", "to"]) {
        if (!item[endpoint + "Key"]) continue;
        assert.equal(catalog.find(d => d.key === item[endpoint + "Key"])?.id, item[endpoint], item.key);
      }
    }
    const inoculum = streams.find((s) => s.title === "Production inoculum");
    assert.equal(inoculum.properties.cells, sim.finalStage.startCells, preset + " inoculum count");
    assert.equal(pfdNodes(sim).filter(n => ["seed", "production"].includes(n.phase)).map(n => n.id).join(","), sim.stages.map(s => s.id).join(","));
    for (const [index, stage] of sim.stages.entries()) {
      assert.equal(activePfdNodeKey(sim, stage.startTimeH + stage.durationH / 2), stageDevices[index].key);
      assert.equal(stageDevices[index].energy.agitation_kwh, stage.agitationKwh);
    }
    const diagramNodes = Object.fromEntries(pfdNodes(sim).map((node) => [node.key, node]));
    const diagramEdges = [];
    app.drawPfdStreams(null, diagramNodes, sim, 1, (ctx, from, to, kind, label) => {
      assert.ok(from && to, "PFD routes only between active devices");
      diagramEdges.push({ from: from.key, to: to.key, label });
    });
    assert.equal(diagramEdges.find((edge) => edge.from === "st101" && edge.to === "mx101").label, "35 °C");
    assert.equal(diagramEdges.find((edge) => edge.from === "ds101" && edge.to === "de103").label, "S-147");
    assert.equal(diagramEdges.find((edge) => edge.from === "de103" && edge.to === "v103").label, "clarified");
    assert.equal(diagramEdges.find((edge) => edge.from === stageDevices.at(-2).key && edge.to === "br102").label, "inoculum");
    const byKey = Object.fromEntries(catalog.map(d => [d.key, d]));
    const streamByKey = Object.fromEntries(streams.map(s => [s.key, s]));
    assert.match(streamByKey["s-depleted"].title, /S-147/);
    assert.equal(streamByKey["s-depleted"].properties.centrifuge_waste_kg, sim.downstream.centrifugeWasteKg);
    assert.equal(streamByKey["s-liquid-out"].properties.stream_id, "S-156");
    assert.equal(streamByKey["s-liquid-out"].from, "V-103");
    assert.equal(byKey.v110.properties.mixed_inlet_C, sim.medium.mixedTemperatureC);
    assert.equal(byKey.xd101.properties.inlet_C, 10.8);
    assert.equal(byKey.de102.energy.chilled_water_kg, undefined);
    assert.equal(byKey.de102.massBalance.inputs.water_kg, undefined);
    assert.equal(byKey.pm103.properties.flow_L_h, sim.finalStage.transferOut.flowLh);
    assert.equal(byKey.fl101.properties.filling_calibration_kg, sim.downstream.fillingCalibrationKg);
    if (preset === "str") near(sim.stages[0].mediumAdditionL, 1.8);
    if (preset === "local") near(sim.finalStage.transferOut.flowLh, 400);
    if (["local", "str"].includes(preset)) assert.equal(app.referenceComparisons(sim).length, 0);
    assert.ok(!/NaN|undefined|Infinity/.test(app.completeHtmlReport()));
  });
}

test("all download formats keep custom-case warnings and select the correct unit", () => {
  const app = loadCalculator();
  app.controls.cellMass.value = "4";
  app.render();
  const expected = /exceeds the 10% medium yield/;
  for (const scope of ["full", "data-package", "operation-notes", "summary", "timeline", "device-br102", "stream-s-broth", "node-clarification", "stage-BR-102"]) {
    const data = app.dataForExport(scope);
    assert.match(data.warnings[0], expected);
    assert.match(app.toCsv(data), expected);
    assert.match(app.toMarkdown(scope), expected);
    assert.equal(data.parameters.preset, null);
  }
  assert.match(app.detailHtmlReport("device-br102"), expected);
  assert.match(app.stepHtmlReport("clarification"), expected);
  assert.match(app.completeHtmlReport(), expected);
  assert.equal(app.dataForExport("stream-s-broth").stream.properties.biomass_kg, 3980);
});

import { readFileSync } from "node:fs";
import vm from "node:vm";

const html = readFileSync(new URL("../webapp/index.html", import.meta.url), "utf8");
const source = readFileSync(new URL("../webapp/app.js", import.meta.url), "utf8");

// Execute the actual entry point and render paths. Canvas drawing itself is a no-op.
export function loadCalculator() {
  const elements = new Map();
  const noop = () => {};
  const graphic = new Proxy({
    measureText: text => ({ width: String(text).length * 7 }),
    createLinearGradient: () => ({ addColorStop: noop }),
  }, { get: (obj, key) => obj[key] ?? noop });
  const document = {
    addEventListener: noop,
    querySelectorAll: () => [],
    getElementById(id) {
      if (!elements.has(id)) elements.set(id, {
        id, value: "", defaultValue: "", style: { setProperty: noop }, dataset: {},
        getContext: () => graphic, getBoundingClientRect: () => ({ width: 970, height: 560 }),
        classList: { toggle: noop, add: noop, remove: noop }, setAttribute: noop,
        querySelectorAll: () => [], addEventListener: noop,
      });
      return elements.get(id);
    },
  };
  for (const [_, id, value] of html.matchAll(/<input id="([^"]+)" type="range"[^>]+value="([^"]+)"/g)) {
    Object.assign(document.getElementById(id), { value, defaultValue: value });
  }
  const window = { addEventListener: noop, devicePixelRatio: 1 };
  const api = vm.runInNewContext(source + `
    ({ controls, simulate, render, applyPreset, plantInsights, equations, downloadDataPackage,
       deviceCatalog, streamCatalog, pfdNodes, referenceComparisons, processStepCatalog,
       activePfdNodeKey, drawPfdStreams, drawPfdExternalStreams, toCsv, toMarkdown, dataForExport, completeHtmlReport, detailHtmlReport, stepHtmlReport,
       get current() { return simulation; } })
  `, { document, window, console });
  const defaults = Object.fromEntries(Object.entries(api.controls).map(([k, e]) => [k, e.defaultValue]));
  function calculate(values = {}) {
    for (const [key, val] of Object.entries({ ...defaults, ...values })) api.controls[key].value = String(val);
    return api.simulate();
  }
  return { ...api, calculate, document, get current() { return api.current; } };
}

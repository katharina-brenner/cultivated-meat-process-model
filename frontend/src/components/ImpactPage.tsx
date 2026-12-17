import type { ImpactSummary } from '../types/factory'

interface Props {
  data: ImpactSummary
}

function fmt(n: number | null | undefined, dec = 1, unit = '') {
  if (n == null || !Number.isFinite(n)) return 'Unavailable'
  const value = n.toLocaleString('en-US', { maximumFractionDigits: dec })
  return unit ? `${value} ${unit}` : value
}

export function ImpactPage({ data }: Props) {
  const { energy, materials, co2, by_stage, batch } = data
  const mediumAndRinseKg = materials.medium_and_cip_rinse_water_kg_per_batch
  const steamFactor = co2.assumptions?.steam_emission_factor_kgCO2_per_kg

  return (
    <div className="impact-page">
      <header className="impact-page__intro">
        <h1 className="impact-title">Resource & Impact Analysis</h1>
        <p className="impact-subtitle">
          {data.scenario} · Brenner et al. (2026){' '}
          <a href={`https://doi.org/${data.doi}`} target="_blank" rel="noreferrer">doi:{data.doi}</a>
        </p>
      </header>

      <div className="impact-kpis">
        <KpiCard label="Batch duration" value={fmt(batch.duration_days, 1, 'd')} sub={fmt(batch.duration_h, 0, 'h')} />
        <KpiCard label="Product / batch" value={fmt(batch.product_kg, 0, 'kg')} sub="DS-102 packaged" />
        <KpiCard label="Medium water + CIP rinse" value={fmt(mediumAndRinseKg == null ? null : mediumAndRinseKg / 1000, 1, 't')} sub="Reported per batch" />
      </div>

      <div className="impact-grid">
        <section className="impact-card">
          <h2 className="impact-card__title">Reported energy</h2>
          <div className="prop-grid">
            <div className="prop-row"><span className="prop-row__key">V-110 storage cooling (main scenario)</span><span className="prop-row__val">{fmt(energy.media_storage_cooling_kWh ?? energy.media_prep_kWh, 2, 'kWh')}</span></div>
            <div className="prop-row"><span className="prop-row__key">Standalone STR expansion (separate scenario)</span><span className="prop-row__val">{fmt(energy.standalone_str_expansion_kWh, 2, 'kWh')}</span></div>
          </div>
          <p className="impact-note">Main scenario electricity total and stage electricity breakdown are unavailable.</p>
        </section>

        <section className="impact-card">
          <h2 className="impact-card__title">CO₂ quantities</h2>
          <div className="prop-grid">
            <div className="prop-row"><span className="prop-row__key">Steam supply emissions (illustrative)</span><span className="prop-row__val">{fmt(co2.steam_supply_estimate_kg ?? co2.steam_kg, 1, 'kg')}</span></div>
            <div className="prop-row"><span className="prop-row__key">CO₂ supplied in synthetic air (estimated)</span><span className="prop-row__val">{fmt(co2.aeration_supply_kg, 1, 'kg')}</span></div>
            <div className="prop-row"><span className="prop-row__key">CO₂ generated in production reactor (modeled)</span><span className="prop-row__val">{fmt(co2.modeled_production_co2_kg, 1, 'kg')}</span></div>
          </div>
          <p className="impact-note">
            {steamFactor != null && `The steam estimate assumes ${steamFactor} kg CO₂ per kg of steam. `}
            A full carbon footprint is unavailable.
          </p>
        </section>

        <section className="impact-card impact-card--wide">
          <h2 className="impact-card__title">Material consumption per batch</h2>
          <table className="impact-table">
            <thead>
              <tr>
                <th>Component</th>
                <th>Concentration</th>
                <th>Mass / batch</th>
                <th>Route</th>
              </tr>
            </thead>
            <tbody>
              {materials.raw_materials.map((m) => (
                <tr key={m.id}>
                  <td>{m.name}</td>
                  <td>{m.concentration_g_L ? `${fmt(m.concentration_g_L, 4)} g/L` : '—'}</td>
                  <td className="mono">{m.mass_kg_per_batch < 1 ? m.mass_kg_per_batch.toExponential(2) : fmt(m.mass_kg_per_batch, 2)} kg</td>
                  <td>{m.route || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="impact-card">
          <h2 className="impact-card__title">CIP utilities (Table 8)</h2>
          <div className="prop-grid">
            {Object.entries(materials.cip_per_batch).map(([k, v]) => (
              <div key={k} className="prop-row">
                <span className="prop-row__key">{k.replace(/_/g, ' ').toUpperCase()}</span>
                <span className="prop-row__val">{fmt(v, 0, 'kg')}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="impact-card impact-card--wide">
          <h2 className="impact-card__title">By process stage</h2>
          <table className="impact-table">
            <thead>
              <tr>
                <th>Stage</th>
                <th>Medium water (kg)</th>
                <th>Medium inputs incl. water (kg)</th>
                <th>CIP rinse water (kg)</th>
                <th>CIP solutions (kg)</th>
              </tr>
            </thead>
            <tbody>
              {by_stage.map((row) => (
                <tr key={String(row.stage)}>
                  <td>{row.stage}</td>
                  <td className="mono">{fmt(row.medium_water_kg, 0)}</td>
                  <td className="mono">{fmt(row.medium_inputs_kg, 0)}</td>
                  <td className="mono">{fmt(row.cip_rinse_water_kg, 0)}</td>
                  <td className="mono">{fmt(row.cip_solutions_kg, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  )
}

function KpiCard({ label, value, sub, accent }: { label: string; value: string; sub: string; accent?: boolean }) {
  return (
    <div className={`impact-kpi${accent ? ' impact-kpi--accent' : ''}`}>
      <div className="impact-kpi__label">{label}</div>
      <div className="impact-kpi__value">{value}</div>
      <div className="impact-kpi__sub">{sub}</div>
    </div>
  )
}

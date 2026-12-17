import type { MassBalance } from '../types/factory'

interface Props {
  balance: MassBalance
  equipmentTag: string
}

export function MassBalanceView({ balance, equipmentTag }: Props) {
  const inputBlock = Object.entries(balance.inputs)
    .map(([k, v]) => `     ${k.padEnd(14)} ${v.toLocaleString('de-DE')} kg`)
    .join('\n')
  const outputBlock = Object.entries(balance.outputs)
    .map(([k, v]) => `     ${k.padEnd(14)} ${v.toLocaleString('de-DE')} kg`)
    .join('\n')

  const diagram = `                        INPUT
                          │
        ┌─────────────────┴─────────────────┐
${inputBlock}
        └─────────────────┬─────────────────┘
                          ▼
                    ${equipmentTag}
                          │
        ┌─────────────────┴─────────────────┐
${outputBlock}
        └───────────────────────────────────┘`

  return (
    <div className="balance-view">
      <h2 style={{ fontSize: 20, fontWeight: 500, marginBottom: 24, textAlign: 'center' }}>
        {equipmentTag} · Mass Balance
      </h2>
      {balance.basis && <p>{balance.basis}</p>}
      <div className="balance-layout">
        {inputBlock && outputBlock && <pre className="balance-diagram">{diagram}</pre>}
        <div className="closure-list">
          {Object.entries(balance.closure).map(([key, val]) => (
            <div key={key} className="closure-item">
              <div className="closure-item__label">{key} closure</div>
              <div className="closure-item__value">{val == null ? 'Unavailable' : `${val.toLocaleString('de-DE', { maximumFractionDigits: 2 })} %`}</div>
            </div>
          ))}
          {balance.residual_kg != null && (
            <div className="closure-item">
              <div className="closure-item__label">Mass residual (in − out)</div>
              <div className="closure-item__value">
                {balance.residual_kg.toLocaleString('de-DE', { maximumFractionDigits: 2 })} kg
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

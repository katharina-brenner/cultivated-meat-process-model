export interface ProcessArea {
  id: string
  name: string
  x: number
  y: number
  width: number
  height: number
  equipment_tags: string[]
  description?: string
}

export interface Equipment {
  tag: string
  name: string
  area_id: string
  equipment_type: string
  x: number
  y: number
  width: number
  height: number
  properties: Record<string, string | number | null>
  phenomena: string[]
  operations?: string[]
}

export interface RawMaterial {
  id: string
  name: string
  mass_kg_per_batch: number
  concentration_g_L: number
  category: string
  sterilization: string
  route: string
  properties: Record<string, string | number>
}

export interface ProcessStream {
  tag: string
  name: string
  from_tag: string
  to_tag: string
  area_id: string
  properties: Record<string, number | string>
  composition: Record<string, number>
  materials?: Record<string, number>
}

export interface Phenomenon {
  id: string
  name: string
  equipment_tag: string
  equation: string
  description: string
  parameters: Record<string, string | number>
  live_values: Record<string, number>
  diagram: string[]
}

export interface MassBalance {
  equipment_tag: string
  inputs: Record<string, number>
  outputs: Record<string, number>
  closure: Record<string, number | null>
  residual_kg?: number | null
  basis?: string | null
}

export interface FactoryModel {
  schema_version?: string
  plant: Record<string, string | number>
  daily_product_kg: number
  batch?: { duration_h: number; product_kg: number; scenario: string }
  areas: ProcessArea[]
  equipment: Equipment[]
  streams: ProcessStream[]
  raw_materials: RawMaterial[]
  phenomena: Phenomenon[]
  mass_balances: Record<string, MassBalance>
  utilities?: Record<string, unknown>
}

export interface ImpactSummary {
  schema_version?: string
  citation: string
  doi: string
  scenario: string
  batch: { duration_h: number | null; duration_days: number | null; product_kg: number | null }
  energy: {
    electricity_kWh_per_batch: number | null
    media_storage_cooling_kWh?: number | null
    media_prep_kWh?: number | null
    standalone_str_expansion_kWh?: number | null
  }
  materials: {
    raw_materials: RawMaterial[]
    total_media_kg_per_batch: number
    cip_per_batch: Record<string, number | null>
    medium_and_cip_rinse_water_kg_per_batch?: number | null
  }
  co2: {
    total_kg_per_batch: number | null
    steam_supply_estimate_kg?: number | null
    steam_kg?: number | null
    aeration_supply_kg: number | null
    modeled_production_co2_kg?: number | null
    assumptions: { steam_emission_factor_kgCO2_per_kg?: number | null } | null
  }
  by_stage: Array<{
    stage: string
    medium_water_kg?: number | null
    medium_inputs_kg?: number | null
    cip_rinse_water_kg?: number | null
    cip_solutions_kg?: number | null
  }>
}

export type AppPage = 'factory' | 'impact' | 'guide'

export type ViewLevel = 'factory' | 'area' | 'equipment' | 'phenomenon'

export interface NavState {
  level: ViewLevel
  areaId?: string
  equipmentTag?: string
  phenomenonId?: string
  streamTag?: string
}

export interface Breadcrumb {
  label: string
  action?: () => void
}

export type SacMonthInput = { ordinario_ars:number; extras_ars:number; cerrado:boolean };
export type SacMonth = {
  mes:string; cantidad_pagos:number; semanal_ars:number|null; fuente_semanal:string;
  proyectado_ordinario_ars:number|null; registrado:(SacMonthInput & {total_ars:number})|null;
  real_ars:number|null; computable_estimado_ars:number|null; base_ahorro_mes_ars?:number|null; estado:string;
};
export type SacBudgetEmployee = {
  employee_id:string; nombre:string; local:string; razon_social:string; anio:number; semestre:number;
  fijo_ars:number|null; fuente_fijo:string; dinamico_ars:number|null;
  ahorro_ars:number|null; ahorro_base_habitual_ars:number|null; ahorro_extra_max_ars:number;
  ahorro_base_ars:number|null; ahorro_mes_mayor?:string|null; ahorro_estado_mayor?:string; ahorro_mayor_cerrado_ars?:number|null; ahorro_meta_cerrada_ars?:number|null; ahorro_mensual_ars:number|null; ahorro_diario_ars:number|null; ahorro_semanal_ars:number|null;
  mayor_proyectado_ars:number|null; mayor_registrado_ars:number|null; mes_mayor:string|null;
  fijo_mensual_ars:number|null; dinamico_mensual_ars:number|null;
  fijo_diario_ars:number|null; dinamico_diario_ars:number|null;
  fijo_semanal_ars:number|null; dinamico_semanal_ars:number|null;
  meses_cerrados:number; meses_sin_dato:number; meses:SacMonth[];
};
export type SacBudgetResponse = { mes:string; hoy:string; items:SacBudgetEmployee[]; referencias_sql:number };

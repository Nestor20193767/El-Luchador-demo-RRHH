export type LegajoTab = 'personales' | 'laborales' | 'salud' | 'documentos';
export type LegajoIssue = {categoria:string; detalle:string; tab:LegajoTab};
export type LegajoQualityRow = {
  employee_id:string; local:string; razon_social:string; estado:'completo'|'pendiente'|'sin_verificar';
  sin_verificar_documentos:boolean; documentos_vencidos:number; pendientes:LegajoIssue[]; alertas:LegajoIssue[];
};
export type LegajoTotals = {total:number; completos:number; pendientes:number; sin_verificar:number; por_vencer:number; documentos_vencidos:number; observaciones:number};
export type LegajoQuality = LegajoTotals & {
  fecha:string; registros_excluidos:number; excluidos_ids:string[]; documentos_disponibles:boolean;
  categorias:{key:string;label:string;items:number;trabajadores:number}[];
  por_sucursal:(LegajoTotals & {local:string;razon_social:string})[];
  items:LegajoQualityRow[];
};

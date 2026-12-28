import type { CoverageSlot } from '../types/planner';

export type CoverageLevel = 'closed' | 'success' | 'warning' | 'danger';
export type CoverageSummary = {
  minutes: number; confirmedMinutes: number; projectedMinutes: number;
  missingConfirmedHours: number; missingProjectedHours: number; conditionalHours: number;
  peakConfirmed: number; peakProjected: number; level: CoverageLevel;
  worst: CoverageSlot | undefined;
};
export const areaKey = (c: CoverageSlot) => `${c.local}|${c.area}`;
export const percent = (part:number, whole:number) => whole ? 100 * part / whole : null;
export function summarizeCoverage(slots: CoverageSlot[]): CoverageSummary {
  let minutes=0,confirmedMinutes=0,projectedMinutes=0,missingConfirmedHours=0,missingProjectedHours=0,peakConfirmed=0,peakProjected=0;
  let worst:CoverageSlot|undefined;
  for(const c of slots){
    const duration=Math.max(0,c.fin-c.inicio);
    if(!duration)continue;
    minutes+=duration;
    if(!c.deficit_confirmado)confirmedMinutes+=duration;
    if(!c.deficit_proyectado)projectedMinutes+=duration;
    missingConfirmedHours+=duration*c.deficit_confirmado/60;
    missingProjectedHours+=duration*c.deficit_proyectado/60;
    peakConfirmed=Math.max(peakConfirmed,c.deficit_confirmado);
    peakProjected=Math.max(peakProjected,c.deficit_proyectado);
    if(!worst||c.deficit_proyectado>worst.deficit_proyectado||(c.deficit_proyectado===worst.deficit_proyectado&&c.deficit_confirmado>worst.deficit_confirmado))worst=c;
  }
  return {minutes,confirmedMinutes,projectedMinutes,missingConfirmedHours,missingProjectedHours,conditionalHours:Math.max(0,missingConfirmedHours-missingProjectedHours),peakConfirmed,peakProjected,level:!minutes?'closed':peakProjected?'danger':peakConfirmed?'warning':'success',worst};
}
export function clipCoverage(slots:CoverageSlot[], start:number, end:number):CoverageSlot[]{
  return slots.filter(c=>c.inicio<end&&c.fin>start).map(c=>({...c,inicio:Math.max(start,c.inicio),fin:Math.min(end,c.fin)}));
}
export function groupCoverage(slots:CoverageSlot[]){
  const groups=new Map<string,CoverageSlot[]>();
  for(const c of slots){const k=areaKey(c);if(!groups.has(k))groups.set(k,[]);groups.get(k)!.push(c);}
  return [...groups.entries()].map(([key,rows])=>({key,rows,local:rows[0].local,area:rows[0].area,razon_social:rows[0].razon_social,...summarizeCoverage(rows)}));
}
export type AreaCoverage = ReturnType<typeof groupCoverage>[number];
export function mergeCoverage(slots:CoverageSlot[]):CoverageSlot[]{
  const signature=(c:CoverageSlot)=>JSON.stringify([c.fecha,c.local,c.area,c.minimo,c.confirmados,c.proyectados,[...c.nombres].sort(),[...(c.nombres_extra||[])].sort(),[...c.simulados].sort(),[...c.ausentes].sort()]);
  const out:CoverageSlot[]=[];
  for(const c of [...slots].sort((a,b)=>a.fecha.localeCompare(b.fecha)||a.inicio-b.inicio)){
    const prev=out[out.length-1];
    if(prev&&prev.fin===c.inicio&&signature(prev)===signature(c))prev.fin=c.fin;
    else out.push({...c});
  }
  return out;
}

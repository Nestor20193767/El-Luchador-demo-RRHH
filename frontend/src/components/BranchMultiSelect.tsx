import React from 'react';
export const BRANCHES=['Entrada','Ruta 26','Colectora','Savio'];
export function BranchMultiSelect({options=BRANCHES,value,onChange,label='Sucursales'}:{options?:string[];value:string[]|null;onChange:(value:string[]|null)=>void;label?:string}){
  const checked=value===null?options:options.filter(b=>value.includes(b));
  const all=checked.length===options.length;
  return <details className="relative text-xs">
    <summary className="cursor-pointer rounded-md border border-slate-300 dark:border-slate-700 px-3 py-1.5 font-medium"><span>{label}: {all?'Todas':checked.length?checked.join(', '):'Ninguna'}</span></summary>
    <div className="absolute right-0 z-30 mt-1 min-w-48 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-3 shadow-lg space-y-2">
      <label className="flex items-center gap-2"><input type="checkbox" checked={all} onChange={()=>onChange(all?[]:null)}/> Todas</label>
      {options.map(b=><label key={b} className="flex items-center gap-2"><input type="checkbox" checked={checked.includes(b)} onChange={()=>{const next=checked.includes(b)?checked.filter(x=>x!==b):[...checked,b];onChange(next.length===options.length?null:next)}}/>{b}</label>)}
    </div>
  </details>;
}

import React,{useState} from 'react';
import {Input,Select} from './ui/primitives';
const normalize=(s:string)=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase('es');
export function EmployeeSelect({value,onChange,options,placeholder='Seleccionar trabajador',disabled=false}:{value:string;onChange:(v:string)=>void;options:{id:string;label:string}[];placeholder?:string;disabled?:boolean}){
  const [search,setSearch]=useState('');
  const tokens=normalize(search).trim().split(/\s+/).filter(Boolean);
  const visible=options.filter(o=>o.id===value||tokens.every(t=>normalize(o.label+' '+o.id).includes(t)));
  return <div className="space-y-1 min-w-0">
    <Input disabled={disabled} aria-label="Buscar trabajador por nombre o ID" placeholder="Buscar por nombre o ID…" value={search} onChange={e=>setSearch(e.target.value)} className="w-full text-xs"/>
    <Select disabled={disabled} aria-label="Trabajador" value={value} onChange={e=>onChange(e.target.value)} className="w-full"><option value="">{placeholder}</option>{visible.map(o=><option key={o.id} value={o.id}>{o.label}</option>)}</Select>
    {!visible.length&&<p className="text-xs text-slate-500">Sin coincidencias.</p>}
  </div>;
}

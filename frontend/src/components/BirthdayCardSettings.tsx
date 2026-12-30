import React,{useEffect,useState} from 'react';
import {api} from '../lib/api';
import {Button,Input} from './ui/primitives';
import {toast} from 'sonner';

export function BirthdayCardSettings(){
  const [card,setCard]=useState<{mime:string;image:string}|null>(null);
  const [file,setFile]=useState<File|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState(false);
  useEffect(()=>{let live=true;api.getBirthdayCard().then(r=>{if(live)setCard(r.card)}).catch(()=>{if(live)setError(true)});return()=>{live=false}},[]);
  async function save(){
    if(!file)return;
    if(!['image/jpeg','image/png'].includes(file.type)||file.size>1048576){toast.error('Elige una imagen PNG o JPG de hasta 1 MB.');return}
    setBusy(true);
    try{
      const encoded=await new Promise<string>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file)});
      const r=await api.saveBirthdayCard({mime:file.type,image:encoded});setCard(r.card);setFile(null);setError(false);toast.success('Tarjeta guardada en Blob Storage; no se enviaron notificaciones.');
    }catch(e:any){toast.error(e.message||'No se pudo guardar')}finally{setBusy(false)}
  }
  return <details className="mb-3 rounded-lg border border-violet-500/30 p-3">
    <summary className="cursor-pointer text-xs font-semibold">Tarjeta predeterminada de cumpleaños {card?'· Guardada en Blob Storage':''}</summary>
    <div className="mt-3 flex flex-wrap items-start gap-3">
      {card&&<img className="max-w-full w-40 rounded-md object-contain" src={'data:'+card.mime+';base64,'+card.image} alt="Tarjeta predeterminada de cumpleaños"/>}
      <div className="space-y-2"><p className="text-xs text-slate-500">Sube el diseño de la empresa para reutilizarlo. Se guarda en Azure Blob Storage (sin recargar la base SQL). Envío automático por WhatsApp aún desactivado.</p>
      {error&&<p className="text-xs text-amber-500">No se pudo consultar la tarjeta existente.</p>}
      <Input type="file" accept="image/png,image/jpeg" onChange={e=>setFile(e.target.files?.[0]||null)}/>
      <Button size="sm" disabled={!file||busy} onClick={save}>{busy?'Guardando…':'Guardar tarjeta'}</Button></div>
    </div>
  </details>;
}

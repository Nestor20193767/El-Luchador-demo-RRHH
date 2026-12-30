import React, { useEffect, useState } from 'react';
import { CalendarDays, History, Wallet, Plus, RefreshCcw } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import type { GlobalFilters } from '../types/rrhh';
import type { MovementKind, TrackingConcept, TrackingItem, TrackingResponse } from '../types/provisionTracking';
import { Badge, Button, Card, InfoTip, Input, Select } from './ui/primitives';
import { FinancialFundingReview } from './FinancialFundingReview';

const concepts: Record<TrackingConcept, string> = {
  sac:'Aguinaldo (SAC)', cargas_sociales:'Cargas sociales (sin ART)',
  vacaciones_liquidez:'Vacaciones · liquidez', art:'ART (si está informada)',
};
const keys=Object.keys(concepts) as TrackingConcept[];
const branches=['Entrada','Ruta 26','Colectora','Savio'];
const owner:Record<string,string>={'Entrada':'Misión','Savio':'Misión','Ruta 26':'Il Comendatori','Colectora':'Il Comendatori'};
const types:Record<MovementKind|'reversion',string>={ahorro:'Ahorro registrado',pago:'Pago con reserva',retiro:'Retiro de reserva',reversion:'Reversión'};
const cash=(n:number|null|undefined)=>n==null?'—':new Intl.NumberFormat('es-AR',{style:'currency',currency:'ARS',minimumFractionDigits:2}).format(n/100);
const dateAR=(s:string)=>s.split('-').reverse().join('/');
const currentAR=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/Argentina/Buenos_Aires',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).filter(p=>['year','month','day'].includes(p.type)).reduce((a,p)=>({...a,[p.type]:p.value}),{} as Record<string,string>);
function todayAR(){const p=currentAR();return p.year+'-'+p.month+'-'+p.day;}
function errorText(e:unknown){const msg=e instanceof Error?e.message:String(e);try{return JSON.parse(msg).detail||msg;}catch{return msg;}}
function uuid(){return crypto.randomUUID();}
function Money({value,className=''}:{value:number|null|undefined;className?:string}){
  return <span className={'whitespace-nowrap font-mono tabular-nums '+className}>{cash(value)}</span>;
}

export function ProvisionTrackingPanel({filters}:{filters:GlobalFilters}){
  const [month,setMonth]=useState(()=>todayAR().slice(0,7));
  const [data,setData]=useState<TrackingResponse|null>(null);
  const [revision,setRevision]=useState(0);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [scope,setScope]=useState(branches.includes(filters.local)?filters.local:'Todas');
  const [company,setCompany]=useState(owner[filters.local]|| (Object.values(owner).includes(filters.razon_social)?filters.razon_social:'Todas'));
  const [branch,setBranch]=useState(branches.includes(filters.local)?filters.local:(branches.find(b=>owner[b]===filters.razon_social)||branches[0]));
  const [concept,setConcept]=useState<TrackingConcept>('sac');
  const [kind,setKind]=useState<MovementKind>('ahorro');
  const [movementDate,setMovementDate]=useState(todayAR);
  const [amount,setAmount]=useState('');
  const [note,setNote]=useState('');
  const [requestId,setRequestId]=useState('');
  const [reverseRequest,setReverseRequest]=useState<{original:string;id:string;nota:string}|null>(null);
  const [deadline,setDeadline]=useState('');
  const [tab,setTab]=useState<'dia'|'semana'|'movimientos'>('dia');
  const [sacDates,setSacDates]=useState<{year:number;junio:string;diciembre:string;pendiente_enero:boolean}|null>(null);
  const [savingSac,setSavingSac]=useState(false);

  useEffect(()=>{
    api.getSacDates().then(r=>{
      setSacDates({
        year:r.year,
        junio:r.current?.junio||`${r.year}-06-30`,
        diciembre:r.current?.diciembre||`${r.year}-12-18`,
        pendiente_enero:Boolean(r.pendiente_enero),
      });
    }).catch(()=>{});
  },[]);
  useEffect(()=>{
    if(branches.includes(filters.local)){
      setScope(filters.local);setBranch(filters.local);setCompany(owner[filters.local]);
    }else{
      setScope('Todas');setCompany(Object.values(owner).includes(filters.razon_social)?filters.razon_social:'Todas');
      setBranch(branches.find(b=>owner[b]===filters.razon_social)||branches[0]);
    }
  },[filters.local,filters.razon_social]);
  useEffect(()=>{
    let active=true;
    setLoading(true);setError('');setData(null);
    api.getProvisionTracking(month).then(r=>{if(active){setData(r);setMovementDate(r.corte);}})
      .catch(e=>{if(active)setError(errorText(e));}).finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false;};
  },[month,revision]);
  const selected=data?.items.find(x=>x.local===branch&&x.concepto===concept);
  useEffect(()=>{setDeadline(selected?.objetivo?.fecha_limite||selected?.fecha_limite_sugerida||'');},[selected]);
  const scoped=data?.items.filter(x=>(scope==='Todas'||x.local===scope)&&(company==='Todas'||owner[x.local]===company))||[];
  const resetMovement=()=>{setAmount('');setNote('');setRequestId('');setReverseRequest(null);};
  function choose(local:string,c:TrackingConcept){setBranch(local);setConcept(c);resetMovement();}
  const refresh=()=>setRevision(v=>v+1);
  const run=async(fn:()=>Promise<unknown>,message:string)=>{
    setBusy(true);
    try{await fn();toast.success(message);refresh();return true;}
    catch(e){toast.error(errorText(e));return false;}
    finally{setBusy(false);}
  };
  const capture=async()=>{
    if(!selected||selected.referencia.centavos==null||!deadline)return;
    let reason='';
    if(selected.objetivo){
      const text=window.prompt('La nueva versión recalculará la meta de todos los días de este mes y los acumulados posteriores. Los movimientos de ahorro no cambian. Indica el motivo:');
      if(!text?.trim())return;reason=text.trim();
    }else if(!window.confirm('¿Fijar la meta del mes completo con los salarios y tasas de referencia actuales y fecha límite de ahorro '+dateAR(deadline)+'? Los días anteriores también tendrán meta; no se crearán movimientos de dinero.'))return;
    await run(()=>api.captureProvisionTarget({local:branch,concepto:concept,mes:month,
      version:selected.objetivo?.version||0,centavos:selected.referencia.centavos!,motivo:reason,confirmar:true,fecha_limite:deadline}),'Meta mensual fijada');
  };
  const saveMovement=async(e:React.FormEvent)=>{
    e.preventDefault();
    if(!selected||!amount.trim()||!note.trim())return;
    const id=requestId||uuid();setRequestId(id);
    const ok=await run(()=>api.registerProvisionMovement({id,local:branch,concepto:concept,fecha:movementDate,
      tipo:kind,importe:amount.trim().replace(',','.'),nota:note.trim()}),'Movimiento registrado en Azure SQL');
    if(ok)resetMovement();
  };
  const reverse=async(id:string)=>{
    if(!selected)return;
    const pending=reverseRequest?.original===id?reverseRequest:null;
    const reason=pending?.nota||window.prompt('Motivo de la corrección. Se conservará el original y la reversión en el historial.');
    if(!reason?.trim())return;
    const payload={original:id,id:pending?.id||uuid(),nota:reason.trim()};
    setReverseRequest(payload);
    const ok=await run(()=>api.reverseProvisionMovement(id,{id:payload.id,local:branch,concepto:concept,nota:payload.nota}),'Movimiento revertido');
    if(ok)setReverseRequest(null);
  };
  const total=(rows:TrackingItem[],field:'meta_mes'|'saldo_reserva'|'pendiente'|'sugerido_restante')=>{
    const nums=rows.map(r=>r[field]).filter((v):v is number=>v!==null);
    return nums.length?nums.reduce((a,b)=>a+b,0):null;
  };
  const td='border-t border-slate-200 p-2 dark:border-slate-800';
  const th='p-2 text-xs font-semibold text-slate-500';
  return <div className="space-y-4">
    <Card className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="flex items-center gap-2 text-lg font-bold"><Wallet className="h-5 w-5 text-blue-500"/> Seguimiento del ahorro</h2>
          <p className="text-sm text-slate-500">Registrá lo que efectivamente separás y consultá cuánto falta para cada compromiso.</p></div>
        <Badge variant="outline">Registro manual · SQL</Badge>
      </div>
      <div className="mt-4 rounded-xl border border-blue-500/30 bg-blue-500/[0.05] p-4">
        <h3 className="font-bold">Cómo usar el seguimiento de ahorro</h3>
        <p className="mt-1 text-sm text-slate-500">Las provisiones indican cuánto deberías reunir. Aquí llevás el control de cuánto separaste realmente, sin mover dinero desde la plataforma.</p>
        <ol className="mt-3 grid gap-3 sm:grid-cols-2">
          {[
            ['1. Elegí qué vas a ahorrar','Seleccioná el mes, la sucursal y el concepto. Por ejemplo: Entrada → Aguinaldo. En el resumen, pulsá Ver detalle.'],
            ['2. Fijá la meta mensual','Revisá el importe de referencia y elegí hasta qué día querés reunirlo. Pulsá Fijar meta mensual: el sistema reparte esa meta entre los días desde el 1 hasta el límite elegido.'],
            ['3. Registrá el dinero separado','Cada día, consultá Por ahorrar hoy. Si separaste dinero, prepará el registro o ingresá el importe real en Registrar movimiento → Ahorro registrado. Confirmá y se guarda en SQL.'],
            ['4. Consultá y cerrá el ciclo','Revisá el saldo registrado y el faltante acumulado. Cuando pagues con la reserva, registrá Pago con reserva. Al fin del mes patronal o semestre SAC podés cerrar el ciclo para conservar su historial.'],
          ].map(([title,detail])=><li key={title} className="rounded-lg border border-slate-200 bg-white/70 p-3 dark:border-slate-700 dark:bg-slate-900/60"><p className="text-sm font-semibold">{title}</p><p className="mt-1 text-xs leading-relaxed text-slate-500">{detail}</p></li>)}
        </ol>
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer font-semibold text-blue-600 dark:text-blue-300">Ver ejemplo y significado de los importes</summary>
          <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">Ejemplo ilustrativo: fijás una meta de $300.000 en un mes de 30 días con límite el día 30. La meta diaria es $10.000; si el día 1 solo separaste $6.000, al iniciar el día 2 faltan $14.000 ($10.000 del día más $4.000 anteriores). Registrá únicamente el dinero real que hayas separado.</p>
          <dl className="mt-2 space-y-2 text-xs text-slate-600 dark:text-slate-300">
            <div><dt className="font-semibold">Meta del mes</dt><dd>Cuánto decidiste guardar en ese mes; no es el dinero que ya tenés.</dd></div>
            <div><dt className="font-semibold">Saldo reservado</dt><dd>Ahorros registrados menos pagos y retiros, incluyendo saldo anterior que siga disponible.</dd></div>
            <div><dt className="font-semibold">Faltante acumulado / Por ahorrar hoy</dt><dd>Cuánto falta para cumplir las metas fijadas hasta el día de corte. Si no fijaste una meta, todavía no se calcula un faltante.</dd></div>
            <div><dt className="font-semibold">Pago con reserva</dt><dd>Dinero utilizado para pagar el concepto; disminuye el saldo disponible. Un retiro es dinero que salió sin pagar el concepto.</dd></div>
          </dl>
        </details>
      </div>
      {sacDates&&(
        <div className="mt-4 rounded-xl border border-blue-500/25 bg-blue-500/[0.04] p-3.5 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-xs font-bold text-slate-900 dark:text-white">
                Fechas previstas de pago SAC {sacDates.year} (Junio y Diciembre)
              </div>
              <div className="text-[11px] text-slate-500">
                Confirmá las fechas de planificación de cada cuota. No se ejecutan pagos ni se consulta ninguna cuenta bancaria.
              </div>
            </div>
            {sacDates.pendiente_enero&&<Badge variant="warning">Pendiente de enero: cargar fechas SAC</Badge>}
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-xs text-slate-500">
              1ª Cuota SAC (Junio)
              <Input type="date" className="mt-1 block" value={sacDates.junio} onChange={e=>setSacDates({...sacDates,junio:e.target.value})}/>
            </label>
            <label className="text-xs text-slate-500">
              2ª Cuota SAC (Diciembre)
              <Input type="date" className="mt-1 block" value={sacDates.diciembre} onChange={e=>setSacDates({...sacDates,diciembre:e.target.value})}/>
            </label>
            <Button
              size="sm"
              disabled={savingSac}
              onClick={async()=>{
                setSavingSac(true);
                try{
                  const r=await api.saveSacDates({year:sacDates.year,junio:sacDates.junio,diciembre:sacDates.diciembre});
                  setSacDates({...sacDates,pendiente_enero:Boolean(r.pendiente_enero)});
                  toast.success(`Fechas previstas del SAC ${sacDates.year} guardadas`);
                  refresh();
                }catch(e:any){toast.error(e.message||'Error al guardar fechas SAC');}
                finally{setSavingSac(false);}
              }}
            >
              {savingSac?'Guardando...':'Guardar fechas SAC'}
            </Button>
          </div>
        </div>
      )}
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <label className="text-xs text-slate-500">Mes<Input className="mt-1 block" type="month" min="2000-01" max={(data?.hoy||todayAR()).slice(0,7)} value={month} disabled={busy} onChange={e=>{if(e.target.value){setMonth(e.target.value);resetMovement();}}}/></label>
        <label className="text-xs text-slate-500">Razón social operativa<Select className="mt-1 block" value={company} disabled={busy} onChange={e=>{setCompany(e.target.value);setScope('Todas');if(e.target.value!=='Todas'&&owner[branch]!==e.target.value)choose(branches.find(b=>owner[b]===e.target.value)||branches[0],concept);}}>
          <option value="Todas">Todas</option><option>Misión</option><option>Il Comendatori</option></Select></label>
        <label className="text-xs text-slate-500">Resumen por sucursal<Select className="mt-1 block" value={scope} disabled={busy} onChange={e=>{setScope(e.target.value);if(e.target.value!=='Todas')choose(e.target.value,concept);}}>
          <option value="Todas">Todas</option>{branches.filter(b=>company==='Todas'||owner[b]===company).map(b=><option key={b}>{b}</option>)}</Select></label>
        <Button variant="outline" disabled={loading||busy} onClick={refresh}><RefreshCcw className="h-4 w-4"/> Actualizar</Button>
        {data&&<span className="pb-2 text-xs text-slate-500">Al corte: {dateAR(data.corte)}</span>}
      </div>
      <p className="mt-3 text-xs text-slate-500">Se utiliza la sucursal completa, sin filtrar por área ni situación registral. Las metas son estimaciones, no liquidaciones de nómina ni saldos bancarios.</p>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/[0.05] px-3.5 py-2.5 text-xs text-emerald-700 dark:text-emerald-300">
        <span>
          <b>Recordatorio automático de carga en Mercado Pago (Correo + WhatsApp):</b> puedes elegir el día, horario de Argentina y destinatarios desde <b>Configuración → Alerta MP</b> (queda trazado en Auditoría con el usuario conectado).
        </span>
      </div>
    </Card>
    {error&&<Card className="p-4 text-sm text-rose-600 dark:text-rose-400">{error} <Button size="sm" variant="outline" onClick={refresh}>Reintentar</Button></Card>}
    {loading&&<Card className="p-4 text-sm text-slate-500">Consultando metas y movimientos...</Card>}
    {data&&selected&&<>
      <Card className="p-5">
        <h3 className="flex items-center gap-2 font-bold">
          Resumen consolidado por concepto
          <InfoTip
            title="Cómo funciona el Seguimiento de Ahorro"
            text="Cada concepto se sigue por separado (Aguinaldo SAC, Cargas sociales (sin ART), Vacaciones y ART). Si fijás una meta mensual de SAC en una sucursal y registrás lo que realmente apartaste, el sistema calcula automáticamente cuánto te falta hasta la fecha límite."
            align="left"
            position="bottom"
          />
        </h3>
        <p className="mt-1 text-xs text-slate-500">Los faltantes se suman por separado: el excedente de un local no cubre a otro. “—” significa que no hay una meta calculable o fijada.</p>
        <div className="mt-3 overflow-x-auto"><table className="min-w-[780px] w-full text-sm text-left">
          <thead><tr>{['Concepto','Metas fijadas / mes','Saldo registrado','Faltante acumulado','Por ahorrar al corte','Metas fijadas'].map(h=><th className={th} key={h}>{h}</th>)}</tr></thead>
          <tbody>{keys.map(c=>{const rows=scoped.filter(r=>r.concepto===c);return <tr key={c}>
            <td className={td+' font-semibold'}>{concepts[c]}</td>
            {(['meta_mes','saldo_reserva','pendiente','sugerido_restante'] as const).map(k=><td className={td} key={k}><Money value={total(rows,k)}/></td>)}
            <td className={td}><Badge variant={rows.length&&rows.every(r=>r.objetivo)?'success':'warning'}>{rows.filter(r=>r.objetivo).length}/{rows.length} locales</Badge></td>
          </tr>;})}</tbody>
        </table></div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {branches.filter(b=>scoped.some(r=>r.local===b)).map(b=>{const rows=scoped.filter(r=>r.local===b);const isMision=owner[b]==='Misión';return <div key={b} className={'rounded-2xl border border-t-4 p-3.5 dark:bg-[#0F172A] '+(isMision?'border-slate-200 border-t-blue-500 dark:border-slate-800 dark:border-t-blue-500':'border-slate-200 border-t-orange-500 dark:border-slate-800 dark:border-t-orange-500')}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-base font-extrabold">{b}</p>
                <span className={'text-[10px] font-bold '+(isMision?'text-blue-600 dark:text-blue-400':'text-orange-600 dark:text-orange-400')}>{owner[b]}</span>
              </div>
              <Badge variant={rows.every(r=>r.objetivo)?'success':'warning'}>{rows.filter(r=>r.objetivo).length}/{rows.length} metas</Badge>
            </div>
            <p className="mt-2 flex items-center gap-1 text-xs text-slate-500">
              Por ahorrar al corte (metas fijadas)
              <InfoTip title={`Por ahorrar · ${b}`} text="Monto restante a separar según las metas que ya fijaste para esta sucursal. Si no fijaste meta todavía, hacé clic en 'Ver detalle' en la tabla de abajo." align="right"/>
            </p>
            <p className="text-lg font-bold text-blue-600 dark:text-blue-400"><Money value={total(rows,'sugerido_restante')}/></p>
            <p className="mt-1 text-xs text-slate-500">Saldo registrado: {cash(total(rows,'saldo_reserva'))}</p>
            <p className="text-xs text-slate-500">Meta mensual: {cash(total(rows,'meta_mes'))}</p>
          </div>;})}
        </div>
        <p className="mt-2 text-xs text-slate-500">Las tarjetas suman reservas distintas (incluida la liquidez vacacional); no son el costo laboral adicional.</p>
        <div className="mt-4 overflow-x-auto"><table className="min-w-[890px] w-full text-left text-sm">
          <thead><tr>{['Sucursal','Concepto','Meta del mes','Saldo reservado','Faltante al corte','Acción'].map(h=><th key={h} className={th}>{h}</th>)}</tr></thead>
          <tbody>{scoped.map(r=><tr key={r.local+r.concepto} className={r.local===branch&&r.concepto===concept?'bg-blue-50/70 dark:bg-blue-500/10':''}>
            <td className={td}>{r.local}</td><td className={td}>{concepts[r.concepto]}</td>
            <td className={td}>{r.objetivo?<Money value={r.meta_mes}/>:<Badge variant="warning">Sin fijar</Badge>}</td>
            <td className={td}><Money value={r.saldo_reserva}/></td><td className={td}><Money value={r.pendiente}/></td>
            <td className={td}><Button variant="outline" size="sm" disabled={busy} onClick={()=>{choose(r.local,r.concepto);document.getElementById('detalle-ahorro')?.scrollIntoView({behavior:'smooth',block:'start'});}}>Ver detalle</Button></td>
          </tr>)}</tbody>
        </table></div>
      </Card>
      <Card className="p-5">
        <div id="detalle-ahorro" className="scroll-mt-24 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="flex items-center gap-2 font-bold">
              <CalendarDays className="h-4 w-4 text-blue-500"/> Detalle de provisión · {branch} · {concepts[concept]}
              <InfoTip
                title="Detalle diario de tu reserva"
                text="Elegí la sucursal y el concepto con los botones de abajo. La tarjeta verde indica cuánto falta registrar como ahorro hoy para ir al día."
                align="left"
                position="bottom"
              />
            </h3>
            <p className="text-xs text-slate-500">Azul: Misión (Entrada, Savio) · Naranja: Il Comendatori (Ruta 26, Colectora)</p>
          </div>
        </div>

        {/* Selectores visuales tipo píldora para Sucursal y Concepto */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/80 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-900/50">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-[11px] font-bold uppercase text-slate-400">Sucursal:</span>
            {branches.map(b=>{
              const isMision=owner[b]==='Misión';
              const active=b===branch;
              return (
                <button
                  key={b}
                  type="button"
                  disabled={busy}
                  onClick={()=>choose(b,concept)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-bold transition-colors cursor-pointer ${
                    active
                      ? isMision
                        ? 'bg-blue-600 text-white shadow-xs'
                        : 'bg-orange-600 text-white shadow-xs'
                      : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {b}
                </button>
              );
            })}
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-[11px] font-bold uppercase text-slate-400">Concepto:</span>
            {keys.map(c=>{
              const active=c===concept;
              const isSac=c==='sac';
              return (
                <button
                  key={c}
                  type="button"
                  disabled={busy}
                  onClick={()=>choose(branch,c)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                    active
                      ? isSac
                        ? 'bg-emerald-600 text-white shadow-xs'
                        : 'bg-blue-600 text-white shadow-xs'
                      : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {isSac ? '★ Aguinaldo (SAC)' : concepts[c]}
                </button>
              );
            })}
          </div>
        </div>

        {!selected.objetivo&&<div className="mt-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-700 dark:text-amber-300"><b>Primer paso:</b> fijá la meta mensual en el recuadro de abajo. Hasta entonces no hay una cuota diaria ni faltante calculado.</div>}
        {/* Hero de Acción del Día (3 tarjetas protagonistas) */}
        {(() => {
          const pct = selected.meta_mes && selected.meta_mes > 0
            ? Math.min(100, Math.max(0, Math.round((selected.saldo_reserva / selected.meta_mes) * 100)))
            : 0;
          const faltaHoy = selected.sugerido_restante ?? 0;
          const alDia = selected.pendiente != null && selected.pendiente <= 0 && selected.objetivo != null;
          return (
            <div className="mt-4 grid gap-3 lg:grid-cols-3">
              <div className="rounded-2xl border border-emerald-500/40 bg-emerald-500/[0.08] p-4">
                <div className="flex items-center justify-between gap-1">
                  <span className="text-xs font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-300">
                    Por ahorrar hoy ({dateAR(data.corte)})
                  </span>
                  <InfoTip
                    title="Ahorro sugerido para hoy"
                    text="Cuánto falta separar para alcanzar la meta acumulada al corte, incluyendo atrasos y descontando aportes registrados. No es una consulta bancaria."
                    align="left"
                  />
                </div>
                <p className="mt-1.5 text-2xl font-extrabold text-emerald-700 dark:text-emerald-300">
                  <Money value={selected.sugerido_restante} />
                </p>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] text-emerald-700/80 dark:text-emerald-300/80">
                    Cuota del día: {cash(selected.dias.find(d=>d.fecha===data.corte)?.meta)}
                  </span>
                  {faltaHoy > 0 && (
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={()=>{
                        setKind('ahorro');
                        setRequestId('');
                        setMovementDate(data.corte);
                        setAmount((faltaHoy / 100).toFixed(2).replace('.', ','));
                        setNote(`Ahorro diario ${concepts[concept]} ${branch} (${dateAR(data.corte)})`);
                        toast.info('Importe sugerido preparado. Confirmá solo lo que realmente separaste.');
                        document.getElementById('registrar-ahorro')?.scrollIntoView({behavior:'smooth',block:'start'});
                      }}
                    >
                      <Plus className="h-3.5 w-3.5"/> Preparar registro de ahorro
                    </Button>
                  )}
                </div>
              </div>

              <div className="rounded-2xl border border-blue-500/30 bg-blue-500/[0.06] p-4">
                <div className="flex items-center justify-between gap-1">
                  <span className="text-xs font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
                    Saldo acumulado en reserva
                  </span>
                  <InfoTip
                    title="Saldo registrado manualmente"
                    text="Suma de ahorros registrados menos pagos y retiros cargados en esta reserva. La barra compara el saldo disponible con la meta mensual; puede incluir saldo anterior."
                    align="center"
                  />
                </div>
                <p className="mt-1.5 text-2xl font-extrabold text-blue-700 dark:text-blue-300">
                  <Money value={selected.saldo_reserva} />
                </p>
                <div className="mt-2">
                  <div className="mb-1 flex justify-between text-[11px] text-slate-600 dark:text-slate-300">
                    <span>Avance meta mensual ({pct}%)</span>
                    <span className="font-mono">{cash(selected.meta_mes)}</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                    <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              </div>

              <div className={`rounded-2xl border p-4 ${alDia ? 'border-emerald-500/30 bg-emerald-500/[0.04]' : 'border-amber-500/40 bg-amber-500/[0.08]'}`}>
                <div className="flex items-center justify-between gap-1">
                  <span className="text-xs font-bold uppercase tracking-wide text-slate-700 dark:text-slate-200">
                    Estado al corte
                  </span>
                  <InfoTip
                    title="Faltante o excedente acumulado"
                    text="Compara lo que deberías llevar ahorrado hasta hoy contra tu saldo registrado. Si dice Al día o Excedente, vas sobrada."
                    align="right"
                  />
                </div>
                <p className={`mt-1.5 text-2xl font-extrabold ${alDia ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-700 dark:text-amber-300'}`}>
                  {alDia ? 'Al día' : <Money value={selected.pendiente} />}
                </p>
                <p className="mt-2 text-[11px] text-slate-600 dark:text-slate-400">
                  {selected.objetivo
                    ? `Meta acumulada al corte: ${cash(selected.meta_acumulada)} · Excedente: ${cash(selected.excedente)}`
                    : 'Aún no fijaste la meta de este mes (fijala en el bloque de abajo).'}
                </p>
              </div>
            </div>
          );
        })()}

        <FinancialFundingReview key={selected.local+'|'+selected.concepto+'|'+data.corte} item={selected} cutoff={data.corte} canReconcile={data.modo==='sqlite_local_manual'} onSaved={refresh}/>

        {/* Métricas secundarias con InfoTip */}
        <div className="mt-3 grid gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
          {[
            ['Meta mensual fijada',selected.meta_mes,'Referencia actual: '+cash(selected.referencia.centavos),'Objetivo total del mes congelado al fijar la meta.'],
            ['Sugerido al inicio del día',selected.sugerido_inicio,'Incluye faltantes anteriores','Lo que había que juntar al arrancar hoy (cuota del día + atraso previo).'],
            ['Objetivo del día de corte',selected.dias.find(d=>d.fecha===data.corte)?.meta,'Importe diario de la meta mensual','Cuota diaria uniforme desde el día 1 hasta la fecha límite elegida.'],
            ['Pagos con reserva',selected.pagos_acumulados,'No se descuentan dos veces del objetivo','Pagos efectivos ya realizados usando fondos de esta reserva (ej. pago de aguinaldo).'],
          ].map(([title,value,detail,tip])=><div key={String(title)} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <div className="flex items-center justify-between gap-1">
              <p className="text-xs text-slate-500">{title}</p>
              <InfoTip title={String(title)} text={String(tip)} align="right"/>
            </div>
            <p className="mt-1 text-base font-bold text-slate-900 dark:text-white"><Money value={value as number|null|undefined}/></p>
            <p className="mt-0.5 text-[11px] text-slate-500">{detail}</p>
          </div>)}
        </div>
        <div className="mt-4 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div><h4 className="font-semibold">Meta de {month}</h4><p className="text-xs text-slate-500">
              {selected.objetivo?'Versión '+selected.objetivo.version+' · límite '+dateAR(selected.objetivo.fecha_limite)+' · '+selected.objetivo.base.con_base+'/'+selected.objetivo.base.trabajadores+' trabajadores con base':'Aún no fijada. La referencia en vivo no genera faltantes.'}
            </p></div>
            <div className="flex flex-wrap items-end gap-2">
              <label className="text-xs text-slate-500">Fecha límite de ahorro
                <Input className="mt-1 block" type="date" min={month+'-01'} max={month+'-'+String(selected.dias.length).padStart(2,'0')} value={deadline} disabled={busy} onChange={e=>setDeadline(e.target.value)}/>
              </label>
              <Button disabled={busy||selected.referencia.centavos==null||!deadline||!deadline.startsWith(month+'-')} onClick={capture}>{selected.objetivo?'Revisar / actualizar meta':'Fijar meta mensual'}</Button>
            </div>
          </div>
          <p className="mt-2 text-xs text-slate-500">La meta mensual se reparte del día 1 hasta la fecha límite elegida, incluyendo fines de semana. Después siguen pendientes los importes no reservados. {concept==='sac'&&month.endsWith('-12')?'Se propone el 18 de diciembre según el ejemplo de Cecilia; es una fecha de planificación editable, no una fecha legal confirmada.':''}</p>
          {selected.referencia.vacation_cash_summary&&<div className="mt-3 rounded-lg border border-violet-500/30 p-3 text-xs"><b className="text-violet-500">Meta dinámica al {dateAR(selected.referencia.vacation_cash_summary.fecha_objetivo)}: {selected.referencia.vacation_cash_summary.objetivo_ars==null?'—':cash(Math.round(selected.referencia.vacation_cash_summary.objetivo_ars*100))}</b><p className="mt-1 text-slate-500">{selected.referencia.vacation_cash_summary.con_meta} con cálculo · {selected.referencia.vacation_cash_summary.pendientes} pendientes. Se actualiza con el legajo; no cambia los objetivos ya fijados ni los movimientos reales registrados.</p></div>}
          <p className="mt-2 text-xs text-slate-500">Referencia vigente: {selected.referencia.con_base}/{selected.referencia.trabajadores} empleados con base · {selected.referencia.sin_salario} sin salario · {selected.referencia.sin_empleador} sin empleador · {selected.referencia.sin_dias_vacaciones} sin días de vacaciones · {selected.referencia.sin_art} sin ART.</p>
          <p className="mt-1 text-xs text-slate-500">{selected.referencia.con_base_remunerativa??0} con base patronal remunerativa declarada · {selected.referencia.con_bruto_sin_desglose??0} con bruto sin desglose · {selected.referencia.con_base_total_provisional??0} con sueldo total provisional. Las metas ya fijadas solo cambian mediante revisión confirmada.</p>
          {selected.objetivo&&<p className="mt-2 text-xs text-slate-500">Base fijada: {Object.entries(selected.objetivo.base.tasas).map(([entity,r])=>entity+' '+r.patronal_pct+'% (ART '+(r.art_pct??'sin informar')+(r.art_pct==null?'':'%')+')').join(' · ')}. El método del SAC queda guardado en la versión capturada. Las metas anteriores mantienen su base original hasta que se revisen y confirmen.</p>}
          {selected.referencia.sin_base>0&&<p className="mt-2 text-xs text-amber-700 dark:text-amber-300">Proyección parcial: no se inventan importes de trabajadores sin base.</p>}
          {selected.versiones.length>0&&<details className="mt-3 text-xs">
            <summary className="cursor-pointer font-semibold text-slate-600 dark:text-slate-300">Historial de versiones ({selected.versiones.length})</summary>
            <div className="mt-2 space-y-1">{[...selected.versiones].reverse().map(v=><p key={v.version}>v{v.version} · {cash(v.centavos)} · límite {dateAR(v.fecha_limite)} · {v.creado_en.slice(0,10)} · {v.motivo||'Captura inicial'}</p>)}</div>
          </details>}
        </div>
        <div className="mt-3 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
          <div className="flex flex-wrap justify-between gap-2"><h4 className="font-semibold">Ciclo de control: {dateAR(selected.ciclo.inicio)} – {dateAR(selected.ciclo.fin)}</h4>
            <span className="text-xs text-slate-500">{concept==='sac'?'Semestral':concept==='vacaciones_liquidez'?'Control anual octubre–septiembre':'Mensual'}</span></div>
          <div className="mt-2 grid gap-2 text-sm sm:grid-cols-3"><p>Meta fijada al corte: <b>{cash(selected.ciclo.meta_al_corte)}</b></p><p>Aporte neto del ciclo: <b>{cash(selected.ciclo.aporte_neto)}</b></p><p>Pagos del ciclo: <b>{cash(selected.ciclo.pagos)}</b></p></div>
          <p className="mt-2 text-xs text-slate-500">El ciclo es un agrupamiento presupuestario. Al cambiar de mes o ciclo, el saldo y los faltantes anteriores no se reinician.</p>
          {!!selected.ciclo.meses_sin_objetivo.length&&<p className="mt-2 text-xs text-amber-700 dark:text-amber-300">Meses del ciclo sin meta fijada: {selected.ciclo.meses_sin_objetivo.join(', ')}. No se presume ahorro ni deuda en esos meses.</p>}
          {!!selected.meses_sin_objetivo.length&&<p className="mt-1 text-xs text-amber-700 dark:text-amber-300">Huecos en el seguimiento: {selected.meses_sin_objetivo.join(', ')}.</p>}
        </div>
        {concept==='vacaciones_liquidez'&&<p className="mt-3 text-xs text-slate-500">La referencia de caja usa el sueldo habitual por días de vacaciones, dividido por el plazo configurado en cada legajo. La meta diaria se distribuye por los días reales del mes o hasta la fecha límite registrada. No es liquidación legal ni costo adicional.</p>}
        {concept==='cargas_sociales'&&<p className="mt-3 text-xs text-slate-500">La meta vigente excluye el desembolso patronal previsto del personal identificado no registrado sin base de recibo. Para los demás se usa la tasa vigente sobre base remunerativa declarada o provisional. Las metas capturadas y movimientos anteriores se conservan. ART se sigue por separado. Validar F.931 y tasas con el contador.</p>}
      </Card>
      <Card className="p-5">
        <h3 id="registrar-ahorro" className="scroll-mt-24 flex items-center gap-2 font-bold"><Plus className="h-4 w-4 text-blue-500"/> Registrar movimiento · {branch} · {concepts[concept]}</h3>
        <p className="mt-1 text-xs text-slate-500">Registra solo importes efectivamente separados, pagados desde esa reserva o retirados de ella. Para un saldo inicial real, usa Ahorro registrado con una nota explicativa. No se ejecutan transferencias.</p>
        <form onSubmit={saveMovement} className="mt-3 grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <label className="text-xs text-slate-500">Tipo<Select className="mt-1 w-full" value={kind} disabled={busy} onChange={e=>{setKind(e.target.value as MovementKind);setRequestId('');}}>
            {(['ahorro','pago','retiro'] as MovementKind[]).map(k=><option key={k} value={k}>{types[k]}</option>)}</Select></label>
          <label className="text-xs text-slate-500">Fecha<Input type="date" className="mt-1 w-full" required min={month+'-01'} max={data.corte} value={movementDate} disabled={busy} onChange={e=>{setMovementDate(e.target.value);setRequestId('');}}/></label>
          <label className="text-xs text-slate-500">Importe ARS<Input className="mt-1 w-full" inputMode="decimal" placeholder="0,00" required value={amount} disabled={busy} onChange={e=>{setAmount(e.target.value);setRequestId('');}}/></label>
          <label className="text-xs text-slate-500">Nota / referencia<Input className="mt-1 w-full" required maxLength={500} value={note} disabled={busy} onChange={e=>{setNote(e.target.value);setRequestId('');}}/></label>
          <Button type="submit" disabled={busy||!amount.trim()||!note.trim()}>Guardar movimiento</Button>
        </form>
        <p className="mt-2 text-xs text-slate-500">Ahorros brutos: {cash(selected.ahorro_acumulado)} · Retiros: {cash(selected.retiros_acumulados)} · Aportes netos: {cash(selected.financiado_acumulado)} · Pagos: {cash(selected.pagos_acumulados)}.</p>
      </Card>
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3"><h3 className="flex items-center gap-2 font-bold"><History className="h-4 w-4 text-blue-500"/> Historial de {month}</h3>
          <div className="flex gap-1">{([['dia','Por día'],['semana','Por semana'],['movimientos','Movimientos']] as const).map(([key,label])=><Button key={key} size="sm" variant={tab===key?'primary':'outline'} onClick={()=>setTab(key)}>{label}</Button>)}</div>
        </div>
        <div className="mt-3 overflow-x-auto">
          {tab==='dia'&&<table className="min-w-[920px] w-full text-sm text-left"><thead><tr>{['Día','Meta día','Sugerido inicio','Ahorro','Pago','Retiro','Meta acumulada','Saldo','Faltante'].map(h=><th key={h} className={th}>{h}</th>)}</tr></thead>
            <tbody>{selected.dias.map(d=><tr key={d.fecha} className={d.fecha===data.corte?'bg-blue-50 dark:bg-blue-500/10':d.fecha>data.corte?'opacity-50':''}>
              <td className={td}>{dateAR(d.fecha)} {d.fecha>data.corte&&<span className="text-xs text-slate-500">Plan</span>}</td>
              {[d.meta,d.sugerido_inicio,d.ahorro,d.pago,d.retiro,d.meta_acumulada,d.saldo,d.pendiente].map((v,i)=><td className={td} key={i}><Money value={v}/></td>)}
            </tr>)}</tbody></table>}
          {tab==='semana'&&<table className="min-w-[730px] w-full text-sm text-left"><thead><tr>{['Semana (días del mes)','Meta programada','Ahorro','Pago','Retiro','Faltante acumulado al cierre/corte'].map(h=><th key={h} className={th}>{h}</th>)}</tr></thead>
            <tbody>{selected.semanas.map(w=><tr key={w.inicio}><td className={td}>{dateAR(w.inicio)} – {dateAR(w.fin)}</td>{[w.meta,w.ahorro,w.pago,w.retiro,w.pendiente].map((v,i)=><td key={i} className={td}><Money value={v}/></td>)}</tr>)}</tbody></table>}
          {tab==='movimientos'&&<table className="min-w-[700px] w-full text-sm text-left"><thead><tr>{['Fecha efectiva','Tipo','Importe','Nota','Acción'].map(h=><th key={h} className={th}>{h}</th>)}</tr></thead>
            <tbody>{selected.movimientos.map(m=><tr key={m.id} className={m.revertido?'opacity-50':''}>
              <td className={td}>{dateAR(m.fecha)}<p className="text-xs text-slate-500">Registro {m.creado_en.slice(0,10)} UTC</p></td><td className={td}>{types[m.tipo]} {m.revertido&&<Badge variant="warning">Revertido</Badge>}</td>
              <td className={td}><Money value={m.centavos}/></td><td className={td+' max-w-[350px] break-words'}>{m.nota}{m.reversa_de&&<p className="text-xs text-slate-500">Revierte {m.reversa_de.slice(0,8)}</p>}</td>
              <td className={td}>{!m.revertido&&m.tipo!=='reversion'&&<Button variant="outline" size="sm" disabled={busy} onClick={()=>reverse(m.id)}>Revertir</Button>}</td>
            </tr>)}</tbody></table>}
          {tab==='movimientos'&&!selected.movimientos.length&&<p className="p-4 text-sm text-slate-500">No hay movimientos registrados en este mes.</p>}
        </div>
      </Card>
    </>}
  </div>;
}

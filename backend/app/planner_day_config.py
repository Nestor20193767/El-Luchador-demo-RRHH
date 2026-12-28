"""Calendar and branch/date operating configuration for planning only.

National calendar: Law 27.399 and verified additional national resolutions.
Holiday identity and operating decisions are independent. No external network,
implicit closures, payroll changes, or speculative tourist dates.
"""
from datetime import date, timedelta
from functools import lru_cache
import re

LAW = "https://www.argentina.gob.ar/normativa/nacional/ley-27399-281835/texto"
SOURCE = "https://www.argentina.gob.ar/feriados"
TOURISM_2026 = "https://www.argentina.gob.ar/normativa/nacional/resolución-164-2025-421799/texto"
EXTRA_2026 = "https://www.argentina.gob.ar/normativa/nacional/norma-430580/texto"
WEEKEND_DECREE = "https://www.argentina.gob.ar/normativa/nacional/416911/texto"
VERIFIED_THROUGH = "2026-12-27"
DEFAULT = {"mode":"normal","desde":"","hasta":"","nota":""}
MODES = {"normal","cerrado","medio_dia","alta_demanda"}


def easter(year):
    """Gregorian Easter (Meeus/Jones/Butcher)."""
    a=year%19; b,c=divmod(year,100); d,e=divmod(b,4)
    f=(b+8)//25; g=(b-f+1)//3; h=(19*a+b-d-g+15)%30
    i,k=divmod(c,4); l=(32+2*e+2*i-h-k)%7
    m=(a+11*h+22*l)//451
    month,rest=divmod(h+l-7*m+114,31)
    return date(year,month,rest+1)


@lru_cache(maxsize=32)
def national_calendar(year):
    """Statutory national dates; local/religious days not universally applicable excluded.

    For weekends the nominal date is shown as subject to official change.
    As-of 27 Dec 2026, no verified 2027 tourist dates are assumed.
    """
    if not 2018<=year<=2100:
        return {}
    result={}
    def add(d,name,kind="feriado",source=LAW,pending=False):
        result.setdefault(d.isoformat(),[]).append({"nombre":name,"tipo":kind,"fuente":source,
                                                   "traslado_pendiente":pending})
    for month,day,name in [(1,1,"Año Nuevo"),(3,24,"Memoria por la Verdad y la Justicia"),
                           (4,2,"Veteranos y caídos en Malvinas"),(5,1,"Día del Trabajo"),
                           (5,25,"Revolución de Mayo"),(6,20,"Día de la Bandera"),
                           (7,9,"Independencia"),(12,8,"Inmaculada Concepción"),(12,25,"Navidad")]:
        add(date(year,month,day),name)
    pascua=easter(year)
    for offset,name,kind in [(-48,"Carnaval (lunes)","feriado"),(-47,"Carnaval (martes)","feriado"),
                             (-3,"Jueves Santo","no_laborable"),(-2,"Viernes Santo","feriado")]:
        add(pascua+timedelta(days=offset),name,kind)
    for month,day,name in [(6,17,"Martín Miguel de Güemes"),(8,17,"José de San Martín"),
                           (10,12,"Diversidad Cultural"),(11,20,"Soberanía Nacional")]:
        nominal=date(year,month,day)
        weekday=nominal.weekday()
        delta=-weekday if weekday in (1,2) else 7-weekday if weekday in (3,4) else 0
        add(nominal+timedelta(days=delta),name,source=WEEKEND_DECREE if weekday>=5 else LAW,pending=weekday>=5)
    if year==2026:
        for month,day in [(3,23),(7,10),(12,7)]:
            add(date(year,month,day),"Día no laborable con fines turísticos","turistico",TOURISM_2026)
        add(date(year,11,9),"Visita oficial del Papa León XIV",source=EXTRA_2026)
    return result


def holiday_events(day):
    return [dict(v) for v in national_calendar(day.year).get(day.isoformat(),[])]


def minute(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{2}:\d{2}",value):
        raise ValueError("Formato de hora HH:MM.")
    h,m=map(int,value.split(":"))
    if h>24 or m>59 or (h==24 and m):raise ValueError("Hora fuera de rango.")
    return h*60+m


def normalize_config(value):
    if not isinstance(value,dict) or value.get("mode") not in MODES:
        raise ValueError("Tipo de día inválido.")
    mode=value["mode"]
    note=value.get("nota","")
    if not isinstance(note,str) or len(note)>500:raise ValueError("Nota inválida (máximo 500 caracteres).")
    a,b="",""
    if mode=="medio_dia":
        a,b=value.get("desde"),value.get("hasta")
        if not 0<=minute(a)<minute(b)<=1440:raise ValueError("La apertura debe ser anterior al cierre.")
    return {"mode":mode,"desde":a,"hasta":b,"nota":note.strip()}


def day_config(state,branch,day):
    raw=(state.get("planner_day_configs") or {}).get(f"{day.isoformat()}|{branch}")
    if raw is None:return {**DEFAULT,"configurado":False}
    return {**normalize_config(raw),"configurado":True}


def saved_configs(state,branch,dates):
    return {d.isoformat():{k:v for k,v in day_config(state,branch,d).items() if k!="configurado"}
            for d in dates if day_config(state,branch,d)["configurado"]}


def merge_configs(state,branch,dates,requested,not_before=None):
    """Only the selected week's dates and branch may be edited; never rewrite history."""
    old=saved_configs(state,branch,dates)
    requested=requested if requested is not None else {}
    if not isinstance(requested,dict) or set(requested)-{d.isoformat() for d in dates}:
        raise ValueError("La configuración incluye fechas fuera de la semana.")
    result=dict(old)
    for iso,value in requested.items():
        cfg=normalize_config(value)
        if not_before and date.fromisoformat(iso)<not_before:
            if cfg!=old.get(iso,DEFAULT):
                raise ValueError(f"No se puede modificar una fecha pasada ({iso}).")
            continue
        result[iso]=cfg
    return result


def with_configs(state,branch,configs):
    return {**state,"planner_day_configs":{**(state.get("planner_day_configs") or {}),
            **{f"{iso}|{branch}":cfg for iso,cfg in configs.items()}}}


def configured_window(config,ordinary):
    """Reduced hours are the intersection of the branch exception and ordinary area hours."""
    mode=config["mode"]
    if mode=="cerrado":return (0,0)
    if mode=="medio_dia":
        a=max(ordinary[0],minute(config["desde"])); b=min(ordinary[1],minute(config["hasta"]))
        return (a,b) if a<b else (0,0)
    return ordinary


def clip_ranges(ranges,window):
    lo,hi=window
    return [[max(a,lo),min(b,hi)] for a,b in ranges if max(a,lo)<min(b,hi)]


def calendar_metadata(dates,rules,state):
    return {d.isoformat():{"feriados":holiday_events(d),"sucursales":{branch:day_config(state,branch,d) for branch in rules}}
            for d in dates}

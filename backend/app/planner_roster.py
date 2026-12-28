"""Current roster identity checks. PDF names and templates are never new personnel."""
from collections import Counter
import hashlib
import json
import re
import unicodedata


def norm(value):
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", text))


def unique_name_match(name, records):
    # Do not identify a person from a surname, an empty name or a partial token.
    key = norm(name)
    if len(key.split()) < 2:
        return None
    exact = [v for k,v in records.items() if norm(k) == key]
    if exact:
        return exact[0] if len(exact) == 1 else None
    # A known abbreviated first-name/surname key can match a longer current
    # name, never the reverse and never more than one seed.
    full = key.split()
    hits=[]
    for k,v in records.items():
        short=norm(k).split()
        if len(short)<2 or short[0]!=full[0] or len(short)>=len(full):
            continue
        it=iter(full)
        if all(any(token==part for token in it) for part in short):
            hits.append(v)
    return hits[0] if len(hits)==1 else None


def _doc(emp):
    dni = re.sub(r"\D", "", str(emp.get("dni") or ""))
    cuil = re.sub(r"\D", "", str(emp.get("cuil") or ""))
    return (dni.lstrip("0") if len(dni) in (7,8) and int(dni) else
            cuil[2:10].lstrip("0") if len(cuil)==11 and int(cuil[2:10]) else "")


def fingerprint(emp):
    identity = [str(emp.get(k) or "") for k in ("id","local","razon_social")] + [norm(emp.get("nombre")), _doc(emp)]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()


def roster_snapshot(employees, rules, state):
    active = [e for e in employees if e.get("estado_laboral") != "Desvinculado"]
    ids = Counter(str(e.get("id") or "") for e in active)
    docs = Counter(_doc(e) for e in active if _doc(e))
    names = Counter((e.get("local"),norm(e.get("nombre"))) for e in active)
    decisions = state.get("planner_roster_decisions") or {}
    rows = {}
    for e in active:
        eid = str(e.get("id") or "")
        name = str(e.get("nombre") or "").strip()
        local = e.get("local") or ""
        status = e.get("estado_validacion")
        decision = decisions.get(eid) or {}
        stale = bool(decision and decision.get("fingerprint") != fingerprint(e))
        if stale:
            decision = {}
        reason = ""
        if not eid or ids[eid] > 1:
            reason = "ID ausente o duplicado"
        elif e.get("planner_provisional") or status in ("Sin identificar","Posible duplicado") or not norm(name) or re.search(r"sin (nombre|identificar)|por confirmar|^produccion [0-9]+$|^unfilled|^pendiente$",norm(name)):
            reason = "Identidad provisional, no identificada o duplicada"
        elif _doc(e) and docs[_doc(e)] > 1:
            reason = "Documento duplicado en el padrón activo"
        elif names[(local,norm(name))] > 1 and not _doc(e):
            reason = "Nombre repetido sin documento que lo distinga"
        elif local not in rules or not e.get("razon_social") or e.get("razon_social") != rules[local].get("razon_social"):
            reason = "Sucursal o razón social no coincide"
        if reason:
            disposition = "bloqueado"
        elif decision.get("action") == "excluir":
            disposition, reason = "excluido", decision.get("motivo") or "Excluido por revisión del padrón"
        elif stale:
            disposition, reason = "pendiente", "Cambió la identidad o sucursal desde la última revisión"
        elif decision.get("action") == "confirmar" or status == "Validado":
            disposition, reason = "habilitado", "Padrón confirmado"
        else:
            disposition, reason = "pendiente", "Confirma que pertenece al padrón actual de la sucursal"
        rows[eid] = {"employee_id":eid,"nombre":name or eid,"local":local,"razon_social":e.get("razon_social",""),
                     "area":e.get("unidad_negocio",""),"estado":disposition,"motivo":reason,
                     "decision":decision.get("action"),"fingerprint":fingerprint(e)}
    return rows

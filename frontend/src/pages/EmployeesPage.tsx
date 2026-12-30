import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  BarChart3,
  Briefcase,
  Camera,
  CheckCircle2,
  Download,
  FileText,
  History,
  Paperclip,
  Plus,
  Search,
  ShieldCheck,
  Shirt,
  Trash2,
  Upload,
  User,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { mergeImagesToSingleFile } from '../lib/imageMerge';
import { formatARS, formatDateAR } from '../lib/utils';
import type { DocumentControl } from '../types/documentation';
import type { Employee, GlobalFilters } from '../types/rrhh';
import { Badge, Button, Card, Drawer, Input, Select, Skeleton } from '../components/ui/primitives';
import { EmployeeInsightsTab } from '../components/EmployeeInsightsTab';
import { PatronalProfilePanel } from '../components/PatronalProfilePanel';
import { EmployeeLaborSummary } from '../components/EmployeeLaborSummary';
import { LegajoQualityPanel, LegajoStatus, matchesLegajoFilter, useLegajoQuality } from '../components/LegajoQualityPanel';

type ModalTab = 'personales' | 'insights' | 'perfil' | 'laborales' | 'salud' | 'documentos' | 'uniformes' | 'historial';

const DOC_CATEGORIES = [
  'DNI',
  'Constancia CUIL',
  'Contrato',
  'Libreta Sanitaria',
  'Carnet de Manipulación',
  'Licencia de conducir',
  'Habilitación',
  'Póliza ART',
  'Obra Social',
  'Certificado Médico',
  'Apercibimiento disciplinario',
  'Recibo Firmado',
  'Otro',
];

const DEFAULT_UNITS = [
  'Carnicería',
  'Verdulería',
  'Cajas / Facturación',
  'Fiambrería',
  'Producción / Avícola',
  'Almacén',
  'Mantenimiento',
  'Reparto / Logística',
  'Administración y Dirección',
];

export function EmployeesPage({
  filters,
  anonymize = false,
  initialSelected,
  onClearInitial,
  onDataChanged,
}: {
  filters: GlobalFilters;
  anonymize?: boolean;
  initialSelected?: Employee | null;
  onClearInitial?: () => void;
  onDataChanged?: () => void;
}) {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [loading, setLoading] = useState(true);
  const listRequest=useRef(0);
  const [listError,setListError]=useState(false);
  const [search, setSearch] = useState('');
  const [branchFilter,setBranchFilter]=useState('Todas');
  const directoryRef=useRef<HTMLDivElement>(null);
  const [unitFilter, setUnitFilter] = useState('Todas');
  const [statusFilter, setStatusFilter] = useState('Todos');
  const [docFilter, setDocFilter] = useState('Todos');
  const [qualityRevision,setQualityRevision]=useState(0);
  const quality=useLegajoQuality(filters,qualityRevision);
  const qualityById=new Map(quality.data?.items.map(r=>[r.employee_id,r])||[]);
  const excludedIds=new Set(quality.data?.excluidos_ids||[]);
  const refreshQuality=()=>{setQualityRevision(n=>n+1);onDataChanged?.();};
  const [regFilter, setRegFilter] = useState('Todos');

  const [selected, setSelected] = useState<Employee | null>(initialSelected || null);
  const [activeTab, setActiveTab] = useState<ModalTab>('personales');
  const [saving, setSaving] = useState(false);

  // Form state for employee fields
  const [form, setForm] = useState({
    cuil: '',
    domicilio: '',
    celular: '',
    art_aseguradora: '',
    art_poliza: '',
    art_vencimiento: '',
    obra_social: '',
    prepaga: '',
    estado_laboral: 'Activo',
    contacto_emergencia: '',
  });

  // Full profile editable state (PDF Datos de los trabajadores v2)
  const [profileForm, setProfileForm] = useState({
    nombre_oficial: '',
    numero_legajo:'',
    puesto_ficha: '',
    areas_funcionales: '',
    experiencia_previa: '',
    actividades_text: '',
    sugerencias_trabajador: '',
    vacaciones_2027: '',
    observaciones_pdf: '',
    email: '',
    letra_balanza: '',
    nombre: '',
    primer_nombre: '',
    segundo_nombre: '',
    primer_apellido: '',
    segundo_apellido: '',
    nombres: '',
    apellidos: '',
    apodo: '',
    sucursales_adicionales: [] as string[],
    dni: '',
    fecha_nacimiento: '',
    telefono_fijo: '',
    local: '',
    unidad_negocio: '',
    rol: '',
    fecha_ingreso: '',
    fecha_antiguedad_reconocida: '',
    mensual_ars: '',
    semanal_ars: '',
    frecuencia_pago:'heredar',
    meses_ahorro_vacaciones:'12',
    situacion_registral: 'Pendiente de confirmar',
    modalidad_contratacion: 'Sin registrar',
    salario_recibo_ars: '',
    salario_informal_ars: '',
    franco_fijo: '',
    estado_validacion: 'Pendiente',
    calle: '',
    numero: '',
    departamento: '',
    localidad: '',
    codigo_postal: '',
    contacto_emergencia_nombre: '',
    contacto_emergencia_celular: '',
    turno_preferido: 'Rotativo / Flexible',
    disponible_horas_extra: 'Sí',
  });
  const profileBaseline = useRef<{ id: string; values: typeof profileForm } | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);

  // ART payment simulator
  const [artDiasSim, setArtDiasSim] = useState(15);

  // Per-employee Documents, Uniforms, History
  const [docs, setDocs] = useState<any[]>([]);
  const legajoRequest = useRef(0);
  const [documentControls, setDocumentControls] = useState<DocumentControl[]>([]);
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [mergePhotos, setMergePhotos] = useState(true);
  const [uploadCat, setUploadCat] = useState('DNI');
  const [uploadVenc, setUploadVenc] = useState('');
  const [uploading, setUploading] = useState(false);
  const [quickUploadingCat, setQuickUploadingCat] = useState<string | null>(null);
  const [quickCameraQueue, setQuickCameraQueue] = useState<Record<string, File[]>>({});
  const [catalogUnits, setCatalogUnits] = useState<string[]>(DEFAULT_UNITS);
  const [catalogRoles, setCatalogRoles] = useState<string[]>([]);

  useEffect(() => {
    api
      .getDynamicCatalogs()
      .then((res) => {
        if (Array.isArray(res.unidades) && res.unidades.length > 0) {
          setCatalogUnits(Array.from(new Set([...DEFAULT_UNITS, ...res.unidades])));
        }
        if (Array.isArray(res.roles)) {
          setCatalogRoles(res.roles);
        }
      })
      .catch(() => {});
  }, [employees.length]);

  const [uniforms, setUniforms] = useState<any[]>([]);
  const [uniFecha, setUniFecha] = useState(() => new Date().toISOString().slice(0, 10));
  const [uniItems, setUniItems] = useState<{ tipo_epp: string; talle: string; cantidad: number; otro: string }[]>([
    { tipo_epp: 'Pantalón', talle: 'L', cantidad: 1, otro: '' },
  ]);
  const [savingUni, setSavingUni] = useState(false);
  const UNIFORM_CATALOG = [
    'Pantalón',
    'Remera',
    'Chomba',
    'Buzo / Campera',
    'Delantal',
    'Campera térmica',
    'Calzado de seguridad / Botas',
    'Guantes de corte / EPP',
    'Cofia / Gorra',
    'Otro (especificar)',
  ];
  const UNIFORM_SIZES = ['', 'XS', 'S', 'M', 'L', 'XL', 'XXL', 'XXXL', '36', '37', '38', '39', '40', '41', '42', '43', '44', '45', '46'];
  const ALL_BRANCHES = ['Entrada', 'Savio', 'Ruta 26', 'Colectora'];

  const [history, setHistory] = useState<any[]>([]);
  const [histClase, setHistClase] = useState('Traslado');
  const [histFecha, setHistFecha] = useState(() => new Date().toISOString().slice(0, 10));
  const [histDetalle, setHistDetalle] = useState('');
  const [histSancion, setHistSancion] = useState(false);

  useEffect(() => {
    if (initialSelected) {
      setSelected(initialSelected);
      onClearInitial?.();
    }
  }, [initialSelected]);

  const load = () => {
    const id=++listRequest.current;
    setLoading(true);setListError(false);
    api
      .getEmployees({ ...filters, search })
      .then((res) => {if(id===listRequest.current)setEmployees(res.items)})
      .catch(()=>{if(id===listRequest.current){setEmployees([]);setListError(true)}})
      .finally(() => {if(id===listRequest.current)setLoading(false)});
  };

  useEffect(() => {
    setLoading(true);
    const t = setTimeout(load, 180);
    return () => {clearTimeout(t);listRequest.current++;};
  }, [filters.razon_social, filters.local, filters.unidad, search]);

  const loadEmployeeExtras = (empId: string) => {
    const requestId = ++legajoRequest.current;
    api.getEmployeeDocuments(empId).then((r) => {
      if(requestId !== legajoRequest.current)return;
      setDocs(r.items || []);
      setDocumentControls(r.controles_documentales || []);
    }).catch(() => {});
    api.getEmployeeUniforms(empId).then((r) => {if(requestId===legajoRequest.current)setUniforms(r.items || [])}).catch(() => {});
    api.getEmployeeHistory(empId).then((r) => {if(requestId===legajoRequest.current)setHistory(r.items || [])}).catch(() => {});
  };

  useEffect(() => {
    if (selected) {
      setDocs([]);setDocumentControls([]);setUploadFiles([]);setUploadVenc('');
      setActiveTab('personales');
      setForm({
        cuil: selected.cuil === 'Sin registrar' ? '' : selected.cuil,
        domicilio: selected.domicilio === 'Sin registrar' ? '' : selected.domicilio,
        celular: selected.celular || '',
        art_aseguradora: selected.art_aseguradora === 'Sin registrar' ? '' : selected.art_aseguradora,
        art_poliza: selected.art_poliza === 'Sin registrar' ? '' : selected.art_poliza,
        art_vencimiento: selected.art_vencimiento || '',
        obra_social: selected.obra_social === 'Sin registrar' ? '' : selected.obra_social,
        prepaga: selected.prepaga === 'Sin registrar' ? '' : selected.prepaga,
        estado_laboral: selected.estado_laboral || 'Activo',
        contacto_emergencia: selected.contacto_emergencia === 'Sin registrar' ? '' : selected.contacto_emergencia,
      });
      const sAny = selected as any;
      const acts: string[] = Array.isArray(sAny.actividades_responsabilidades)
        ? sAny.actividades_responsabilidades
        : [];
      const initialProfile = {
        numero_legajo:selected.numero_legajo||'',
        nombre_oficial: sAny.nombre_oficial || selected.nombre || '',
        puesto_ficha: sAny.puesto_ficha || selected.rol || '',
        areas_funcionales: sAny.areas_funcionales || selected.unidad_negocio || '',
        experiencia_previa: sAny.experiencia_previa || '',
        actividades_text: acts.join('\n'),
        sugerencias_trabajador: sAny.sugerencias_trabajador || '',
        vacaciones_2027: sAny.vacaciones_2027 || '',
        observaciones_pdf: sAny.observaciones_pdf || '',
        email: sAny.email || '',
        letra_balanza: sAny.letra_balanza || '',
        nombre: selected.nombre || '',
        primer_nombre: sAny.primer_nombre || selected.nombre?.split(' ')[0] || '',
        segundo_nombre: sAny.segundo_nombre || '',
        primer_apellido: sAny.primer_apellido || (selected.nombre?.includes(' ') ? selected.nombre.split(' ').slice(-1)[0] : '') || '',
        segundo_apellido: sAny.segundo_apellido || '',
        nombres: sAny.nombres || selected.nombre?.split(' ').slice(0, -1).join(' ') || selected.nombre || '',
        apellidos: sAny.apellidos || (selected.nombre?.includes(' ') ? selected.nombre.split(' ').slice(-1)[0] : '') || '',
        apodo: sAny.apodo || '',
        sucursales_adicionales: Array.isArray(sAny.sucursales_adicionales) ? sAny.sucursales_adicionales : [],
        dni: selected.dni === 'Sin registrar' ? '' : selected.dni || '',
        fecha_nacimiento: selected.fecha_nacimiento || '',
        telefono_fijo: sAny.telefono_fijo || '',
        local: selected.local || 'Entrada',
        unidad_negocio: selected.unidad_negocio || 'Carnicería',
        rol: selected.rol || '',
        fecha_ingreso: selected.fecha_ingreso || '',
        fecha_antiguedad_reconocida: selected.fecha_antiguedad_reconocida || '',
        mensual_ars: selected.mensual_ars != null ? String(selected.mensual_ars) : '',
        semanal_ars:selected.semanal_ars&&selected.semanal_ars>0?String(selected.semanal_ars):'',
        frecuencia_pago:selected.frecuencia_pago||'heredar',
        meses_ahorro_vacaciones:String(selected.meses_ahorro_vacaciones??12),
        situacion_registral: sAny.situacion_registral || 'Pendiente de confirmar',
        modalidad_contratacion: sAny.modalidad_contratacion || 'Sin registrar',
        salario_recibo_ars: sAny.salario_recibo_ars != null ? String(sAny.salario_recibo_ars) : '',
        salario_informal_ars: sAny.salario_informal_ars != null ? String(sAny.salario_informal_ars) : '',
        franco_fijo: sAny.franco_fijo || '',
        estado_validacion: sAny.estado_validacion || 'Pendiente',
        calle: sAny.calle || '',
        numero: sAny.numero || '',
        departamento: sAny.departamento || '',
        localidad: sAny.localidad || selected.localidad || '',
        codigo_postal: sAny.codigo_postal || '',
        contacto_emergencia_nombre: sAny.contacto_emergencia_nombre || '',
        contacto_emergencia_celular: sAny.contacto_emergencia_celular || '',
        turno_preferido: sAny.turno_preferido || 'Rotativo / Flexible',
        disponible_horas_extra: sAny.disponible_horas_extra || 'Sí',
      };
      profileBaseline.current = {id: selected.id, values: initialProfile};
      setProfileForm(initialProfile);
      loadEmployeeExtras(selected.id);
    }
    return()=>{legajoRequest.current++;};
  }, [selected?.id]);

  const handleSave = async (confirmarDomicilio = false) => {
    if (!selected) return;
    setSaving(true);
    try {
      const updated = await api.updateEmployee(selected.id, {
        ...form,
        art_vencimiento: form.art_vencimiento || null,
        confirmar_domicilio: confirmarDomicilio,
        rol: filters.role,
      });
      setSelected(updated);
      setEmployees((prev) => prev.map((e) => (e.id === updated.id ? updated : e)));
      refreshQuality();
      toast.success(
        confirmarDomicilio
          ? `Domicilio confirmado para ${updated.nombre}`
          : `Legajo ${updated.id} actualizado correctamente`
      );
    } catch (err: any) {
      toast.error(err.message || 'No se pudo actualizar el legajo');
    } finally {
      setSaving(false);
    }
  };

  const handleUploadDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || uploadFiles.length === 0 || anonymize) return;
    setUploading(true);
    try {
      const allImages = uploadFiles.length >= 2 && uploadFiles.every((f) => f.type.startsWith('image/'));
      let toUpload: File[] = uploadFiles;
      if (allImages && mergePhotos) {
        const merged = await mergeImagesToSingleFile(uploadFiles, `${uploadCat}_${selected.id}`);
        toUpload = [merged];
      }
      for (const file of toUpload) {
        const fd = new FormData();
        fd.append('file', file);
        fd.append('categoria', uploadCat);
        if (uploadVenc) fd.append('fecha_vencimiento', uploadVenc);
        fd.append('rol', filters.role);
        await api.uploadEmployeeDocument(selected.id, fd);
      }
      toast.success(
        allImages && mergePhotos
          ? `${uploadFiles.length} fotos unidas en 1 documento (${uploadCat}) y subidas al legajo ${selected.id}`
          : `${toUpload.length} archivo${toUpload.length > 1 ? 's' : ''} subido${toUpload.length > 1 ? 's' : ''} al legajo ${selected.id}`
      );
      setUploadFiles([]);
      setUploadVenc('');
      loadEmployeeExtras(selected.id);
      refreshQuality();
    } catch (err: any) {
      loadEmployeeExtras(selected.id);refreshQuality();
      toast.error(err.message || 'Error al subir el documento');
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteDoc = async (docId: string) => {
    if (!selected || anonymize) return;
    await api.deleteEmployeeDocument(selected.id, docId);
    toast.success('Documento eliminado');
    loadEmployeeExtras(selected.id);
    refreshQuality();
  };

  const uploadQuickFilesForCategory = async (categoria: string, files: File[]) => {
    if (!selected || files.length === 0 || anonymize) return;
    setQuickUploadingCat(categoria);
    try {
      const allImages = files.length >= 2 && files.every((f) => f.type.startsWith('image/'));
      const toUpload: File[] = allImages
        ? [await mergeImagesToSingleFile(files, `${categoria}_${selected.id}`)]
        : files;
      for (const file of toUpload) {
        const fd = new FormData();
        fd.append('file', file);
        fd.append('categoria', categoria);
        fd.append('rol', filters.role);
        await api.uploadEmployeeDocument(selected.id, fd);
      }
      toast.success(
        allImages
          ? `${files.length} fotos unidas y guardadas en ${categoria}`
          : `${toUpload.length} archivo${toUpload.length > 1 ? 's' : ''} guardado${toUpload.length > 1 ? 's' : ''} en ${categoria}`
      );
      setQuickCameraQueue((prev) => {
        const next = { ...prev };
        delete next[categoria];
        return next;
      });
      loadEmployeeExtras(selected.id);
      refreshQuality();
    } catch (err: any) {
      toast.error(err?.message || `No se pudo subir ${categoria}`);
    } finally {
      setQuickUploadingCat(null);
    }
  };

  const renderInlineDocButtons = (categoria: string) => {
    if (!selected || anonymize) return null;
    const queued = quickCameraQueue[categoria] || [];
    const existingCount = docs.filter((d) => (d.categoria || '').toLowerCase() === categoria.toLowerCase()).length;
    const busy = quickUploadingCat === categoria;
    return (
      <span className="inline-flex flex-wrap items-center gap-1">
        {existingCount > 0 && (
          <span
            title={`${existingCount} archivo(s) cargado(s) en ${categoria}`}
            className="rounded-md bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-bold text-emerald-600 dark:text-emerald-400"
          >
            ✓ {existingCount}
          </span>
        )}
        <label
          title={`Subir archivo(s) de ${categoria}`}
          className={`inline-flex cursor-pointer items-center gap-1 rounded-md border border-blue-500/30 bg-blue-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-blue-600 transition hover:bg-blue-500/20 dark:text-blue-400 ${busy ? 'pointer-events-none opacity-60' : ''}`}
        >
          <Paperclip className="h-2.5 w-2.5" />
          <span>{busy ? '...' : 'Subir'}</span>
          <input
            type="file"
            multiple
            accept=".pdf,.png,.jpg,.jpeg,.webp"
            className="hidden"
            onChange={(e) => {
              const picked = Array.from(e.target.files || []);
              e.target.value = '';
              if (picked.length > 0) void uploadQuickFilesForCategory(categoria, picked);
            }}
          />
        </label>
        <label
          title={`Tomar 1 o varias fotos de ${categoria} (ej. frente y dorso)`}
          className={`inline-flex cursor-pointer items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-600 transition hover:bg-emerald-500/20 dark:text-emerald-400 ${busy ? 'pointer-events-none opacity-60' : ''}`}
        >
          <Camera className="h-2.5 w-2.5" />
          <span>{queued.length > 0 ? `+Foto (${queued.length})` : 'Foto'}</span>
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={(e) => {
              const picked = Array.from(e.target.files || []);
              e.target.value = '';
              if (picked.length > 0) {
                setQuickCameraQueue((prev) => ({
                  ...prev,
                  [categoria]: [...(prev[categoria] || []), ...picked],
                }));
              }
            }}
          />
        </label>
        {queued.length > 0 && (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => void uploadQuickFilesForCategory(categoria, queued)}
              className="inline-flex cursor-pointer items-center gap-1 rounded-md bg-emerald-600 px-1.5 py-0.5 text-[10px] font-bold text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              <Upload className="h-2.5 w-2.5" />
              {queued.length > 1 ? `Unir y subir (${queued.length})` : 'Guardar foto'}
            </button>
            <button
              type="button"
              onClick={() =>
                setQuickCameraQueue((prev) => {
                  const next = { ...prev };
                  delete next[categoria];
                  return next;
                })
              }
              className="cursor-pointer rounded px-1 text-[10px] font-bold text-slate-400 hover:text-rose-500"
              title="Descartar fotos pendientes"
            >
              ×
            </button>
          </>
        )}
      </span>
    );
  };

  const handleAddHistory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !histDetalle.trim()) return;
    await api.createEmployeeHistory(selected.id, {
      clase_evento: histClase==='Apercibimiento disciplinario'?histClase:histSancion ? 'Sanción disciplinaria' : histClase,
      fecha: histFecha,
      detalle: histDetalle.trim(),
      es_sancion: histSancion||histClase==='Apercibimiento disciplinario',
      rol: filters.role,
    });
    toast.success(histSancion ? 'Sanción registrada en historial' : 'Evento laboral registrado');
    setHistDetalle('');
    setHistSancion(false);
    loadEmployeeExtras(selected.id);
  };

  // Client-side advanced filters
  const units = ['Todas', ...Array.from(new Set(employees.map((e) => e.unidad_negocio)))];
  const filteredEmployees = employees.filter((e) => {
    if (branchFilter !== 'Todas' && e.local !== branchFilter) return false;
    if (unitFilter !== 'Todas' && e.unidad_negocio !== unitFilter) return false;
    if (statusFilter !== 'Todos' && e.estado_laboral !== statusFilter) return false;
    if (docFilter !== 'Todos' && (!quality.data || !matchesLegajoFilter(qualityById.get(e.id),excludedIds.has(e.id),docFilter))) return false;
    if (regFilter !== 'Todos' && ((e as any).situacion_registral || 'Pendiente de confirmar') !== regFilter) {
      return false;
    }
    return true;
  });

  // ART payment simulator values
  const jornalArt = selected?.mensual_ars ? selected.mensual_ars / 30 : 0;
  const diasEmpleador = Math.min(artDiasSim, 10);
  const diasAseguradora = Math.max(0, artDiasSim - 10);

  const TABS: { id: ModalTab; label: string; icon: React.ElementType }[] = [
    { id: 'personales', label: 'Personales', icon: User },
    { id: 'perfil', label: 'Perfil Completo', icon: FileText },
    { id: 'laborales', label: 'Laborales', icon: Briefcase },
    { id: 'salud', label: 'Salud & ART', icon: ShieldCheck },
    { id: 'documentos', label: `Documentos (${docs.length})`, icon: Paperclip },
    { id: 'uniformes', label: 'Uniformes', icon: Shirt },
    { id: 'historial', label: 'Historial y sanciones', icon: History },
    { id: 'insights', label: 'Insights & Costos', icon: BarChart3 },
  ];

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Badge variant="primary">Legajo Digital Integral</Badge>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white">
            Directorio y Fichas de Personal
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Haz clic en cualquier trabajador para abrir su ficha completa en 8 pestañas (datos personales, perfil, laborales, ART, documentos, uniformes en lote, historial e Insights &amp; Costos).
          </p>
        </div>
      </div>

      <LegajoQualityPanel
        data={quality.data}
        error={quality.error}
        retry={quality.retry}
        filter={docFilter}
        employeeNames={Object.fromEntries(
          employees.map((e) => [e.id, anonymize ? `Trabajador ${e.id}` : e.nombre])
        )}
        onEmployee={id=>{const e=employees.find(x=>x.id===id);if(e)setSelected(e);else api.getEmployeeById(id).then(setSelected).catch(()=>toast.error('No se pudo abrir el legajo'))}}
        onBranch={(b)=>{setBranchFilter(b);setDocFilter('pendiente');setSearch('');setUnitFilter('Todas');setStatusFilter('Todos');setRegFilter('Todos');requestAnimationFrame(()=>directoryRef.current?.scrollIntoView({behavior:'smooth',block:'start'}));}}
        onFilter={(v) => {
          setDocFilter(v);
          setSearch('');
          setUnitFilter('Todas');
          setStatusFilter('Todos');
          setRegFilter('Todos');
          if(!quality.data?.categorias.some(c=>c.key===v))requestAnimationFrame(()=>directoryRef.current?.scrollIntoView({behavior:'smooth',block:'start'}));
        }}
      />
      {/* Barra de filtros avanzados */}
      <div ref={directoryRef}/><Card className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar nombre, DNI, legajo, rol..."
            className="pl-9"
          />
        </div>
        <Select value={unitFilter} onChange={(e) => setUnitFilter(e.target.value)}>
          {units.map((u) => (
            <option key={u} value={u}>
              {u === 'Todas' ? 'Todas las Unidades' : u}
            </option>
          ))}
        </Select>
        <Select aria-label="Sucursal principal" value={branchFilter} onChange={e=>setBranchFilter(e.target.value)}>
          <option value="Todas">Todas las sucursales</option>
          {[...new Set(employees.map(e=>e.local))].sort().map(b=><option key={b} value={b}>{b}</option>)}
        </Select>
        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="Todos">Todos los Estados</option>
          <option value="Activo">Activo</option>
          <option value="Licencia">Licencia</option>
          <option value="Desvinculado">Desvinculado</option>
        </Select>
        <Select value={docFilter} onChange={(e) => setDocFilter(e.target.value)}>
          <option value="Todos">Documentación: Todos</option>
          <option value="completo">Legajos completos</option>
          <option value="pendiente">Con pendientes</option>
          <option value="sin_verificar">Documentación sin verificar</option>
          <option value="por_vencer">Documentos por vencer</option>
          <option value="vencidos">Documentos vencidos</option>
          <option value="excluidos">Padrón por revisar</option>
          {quality.data?.categorias.map(c=><option key={c.key} value={c.key}>{c.label}</option>)}
          {docFilter!=='Todos'&&!['completo','pendiente','sin_verificar','por_vencer','vencidos','excluidos'].includes(docFilter)&&!quality.data?.categorias.some(c=>c.key===docFilter)&&<option value={docFilter}>Categoría seleccionada</option>}
        </Select>
        <Select value={regFilter} onChange={(e) => setRegFilter(e.target.value)}>
          <option value="Todos">Registración: Todos</option>
          <option value="Formal (En blanco)">Formal (En blanco)</option>
          <option value="Informal (En negro)">Informal (En negro)</option>
          <option value="Mixto (Recibo + Adicional)">Mixto (Recibo + Adic.)</option>
          <option value="Pendiente de confirmar">Pendiente de confirmar</option>
        </Select>
      </Card>

      <div className="flex items-center justify-between gap-2 text-xs text-slate-500"><span>{loading?'Consultando directorio…':`${filteredEmployees.length} registros visibles de ${employees.length}`}. Los filtros del directorio no cambian los indicadores generales.</span>{docFilter!=='Todos'&&<button type="button" className="text-blue-500 underline" onClick={()=>setDocFilter('Todos')}>Quitar filtro de legajos</button>}</div>
      {docFilter!=='Todos'&&!quality.data&&<p className="text-sm text-amber-600">Esperando la verificación de legajos; no se muestran resultados sin datos.</p>}
      {listError&&<p className="text-sm text-rose-500">No se pudo consultar el directorio. <button type="button" onClick={load} className="underline">Reintentar</button></p>}
      {!listError&&!loading&&filteredEmployees.length===0&&quality.data&&<p className="text-sm text-slate-500">No hay registros que coincidan con los filtros seleccionados.</p>}
      <Card className="overflow-hidden">
        {/* Vista Mobile: Tarjetas limpias */}
        <div className="divide-y divide-slate-200/70 md:hidden dark:divide-slate-800/70">
          {loading
            ? Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="p-4">
                  <Skeleton className="h-16 w-full" />
                </div>
              ))
            : filteredEmployees.map((emp) => (
                <button
                  key={emp.id}
                  type="button"
                  onClick={() => setSelected(emp)}
                  className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-blue-50/50 dark:hover:bg-blue-500/10 cursor-pointer"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-blue-600 dark:text-blue-400">
                        {emp.id}
                      </span>
                      <span className="truncate text-sm font-bold text-slate-900 dark:text-white">
                        {anonymize ? `Trabajador ${emp.id}` : emp.nombre}
                      </span>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      {emp.local} · {emp.unidad_negocio} ({emp.rol})
                    </div>
                    <div className="mt-2"><LegajoStatus row={qualityById.get(emp.id)} excluded={excludedIds.has(emp.id)} available={!!quality.data}/></div>
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="font-mono text-xs font-bold text-slate-900 dark:text-white">
                      {formatARS(emp.costo_laboral?.bruto??emp.mensual_ars)}
                    </div>
                    <Badge variant="success" className="mt-1 text-[10px]">
                      {emp.dias_vacaciones_lct ?? '—'}d LCT
                    </Badge>
                  </div>
                </button>
              ))}
        </div>

        {/* Vista Desktop: Tabla */}
        <div className="hidden overflow-x-auto md:block">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Trabajador</th>
                <th className="px-4 py-3">Sucursal / Razón</th>
                <th className="px-4 py-3">Unidad / Puesto</th>
                <th className="px-4 py-3">Legajo</th>
                <th className="px-4 py-3">Antigüedad</th>
                <th className="px-4 py-3">Vac. LCT</th>
                <th className="px-4 py-3 text-right">Mensual Ref.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
              {loading
                ? Array.from({ length: 8 }).map((_, i) => (
                    <tr key={i}>
                      <td colSpan={8} className="px-4 py-3">
                        <Skeleton className="h-8 w-full" />
                      </td>
                    </tr>
                  ))
                : filteredEmployees.map((emp) => (
                    <tr
                      key={emp.id}
                      onClick={() => setSelected(emp)}
                      className="cursor-pointer transition-colors hover:bg-blue-50/60 dark:hover:bg-blue-500/10"
                    >
                      <td className="px-4 py-3 font-mono text-xs font-semibold text-blue-600 dark:text-blue-400">
                        {emp.id}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-1.5 font-semibold text-slate-900 dark:text-white">
                          <span>{anonymize ? `Trabajador ${emp.id}` : emp.nombre}</span>
                          {!anonymize && (emp as any).apodo && (
                            <span className="rounded-md bg-blue-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-blue-600 dark:text-blue-400">
                              “{(emp as any).apodo}”
                            </span>
                          )}
                          {Array.isArray((emp as any).sucursales_adicionales) && (emp as any).sucursales_adicionales.length > 0 && (
                            <span className="rounded-md bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:text-emerald-300">
                              Multisucursal (+{(emp as any).sucursales_adicionales.length})
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          DNI: {anonymize ? '••••••••' : emp.dni || 'Sin registrar'}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-800 dark:text-slate-200">{emp.local}</div>
                        <div className="text-xs text-slate-500">{emp.razon_social}</div>
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant="outline">{emp.unidad_negocio}</Badge>
                        <div className="mt-1 text-xs text-slate-500">{emp.rol}</div>
                      </td>
                      <td className="px-4 py-3 min-w-[140px]">
                        <LegajoStatus row={qualityById.get(emp.id)} excluded={excludedIds.has(emp.id)} available={!!quality.data}/>
                        <p className="mt-1 text-xs text-slate-500">{qualityById.get(emp.id)?.pendientes.slice(0,2).map(i=>i.detalle).join(' · ')}</p>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-700 dark:text-slate-300">
                        {emp.antiguedad_texto}
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant="success">{emp.dias_vacaciones_lct ?? '—'} días</Badge>
                      </td>
                      <td className="px-4 py-3 text-right font-mono text-xs font-semibold tabular-nums text-slate-900 dark:text-white">
                        {formatARS(emp.costo_laboral?.bruto??emp.mensual_ars)}
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Modal Centrado Amplio de 6 Pestañas por Empleado */}
      <Drawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected ? (anonymize ? `Trabajador ${selected.id}` : selected.nombre) : ''}
        subtitle={
          selected ? `${selected.id} · Legajo ${selected.numero_legajo||selected.legajo_interno||"pendiente"} · ${selected.rol} · ${selected.local} (${selected.razon_social})` : ''
        }
      >
        {selected && (
          <div className="space-y-5">
            {/* Identificación prominente de Razón Social y Sucursal */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/80 px-3.5 py-2 dark:border-slate-800 dark:bg-slate-900/60">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span
                  className={`rounded-lg px-2.5 py-1 text-xs font-extrabold tracking-wide ${
                    selected.razon_social === 'Misión'
                      ? 'bg-blue-600 text-white'
                      : 'bg-orange-600 text-white'
                  }`}
                >
                  {selected.razon_social || 'Razón Social'}
                </span>
                <span className="font-semibold text-slate-700 dark:text-slate-200">{selected.local}</span>
                <span className="text-slate-400">·</span>
                <span className="text-slate-500">{selected.unidad_negocio}</span>
              </div>
              <Badge variant={selected.estado_laboral === 'Activo' ? 'success' : 'warning'}>
                {selected.estado_laboral || 'Activo'}
              </Badge>
            </div>

            {qualityById.get(selected.id)&&<Card className="p-3 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-bold">Estado del legajo</h3><LegajoStatus row={qualityById.get(selected.id)} available={!!quality.data}/></div>
              {qualityById.get(selected.id)?.sin_verificar_documentos&&<p className="text-xs text-amber-600">Documentación sin verificar.</p>}
              {[...qualityById.get(selected.id)!.pendientes,...qualityById.get(selected.id)!.alertas].map((issue,i)=><button key={i} type="button" onClick={()=>setActiveTab(issue.tab)} className="block text-left text-xs text-blue-600 dark:text-blue-400 hover:underline">{issue.detalle} →</button>)}
              {qualityById.get(selected.id)?.estado==='completo'&&!qualityById.get(selected.id)?.alertas.length&&<p className="text-xs text-emerald-600">Sin observaciones según el control administrativo.</p>}
            </Card>}
            {/* Tabs horizontales */}
            <div className="flex flex-nowrap gap-1.5 overflow-x-auto border-b border-slate-200 pb-3 dark:border-slate-800">
              {TABS.map((t) => {
                const Icon = t.icon;
                const active = activeTab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setActiveTab(t.id)}
                    className={`flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                      active
                        ? 'bg-blue-600 text-white shadow-xs'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800/80 dark:text-slate-300 dark:hover:bg-slate-700'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {t.label}
                  </button>
                );
              })}
            </div>

            {/* TAB INSIGHTS & COSTOS MICRO */}
            {activeTab === 'insights' && (
              <EmployeeInsightsTab employeeId={selected.id} role={filters.role} />
            )}

            {/* TAB 1: PERSONALES (EDICIÓN COMPLETA) */}
            {activeTab === 'personales' && (
              <div className="space-y-4">
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                  <div className="mb-2 text-xs font-bold text-slate-700 dark:text-slate-200">
                    Nombres y Apellidos (1 o 2 nombres · 1 o 2 apellidos)
                  </div>
                  <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-slate-500">Primer Nombre</label>
                      <Input
                        value={profileForm.primer_nombre}
                        onChange={(e) => setProfileForm({ ...profileForm, primer_nombre: e.target.value })}
                        placeholder="Ej. Rubén"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-slate-500">Segundo Nombre (opc.)</label>
                      <Input
                        value={profileForm.segundo_nombre}
                        onChange={(e) => setProfileForm({ ...profileForm, segundo_nombre: e.target.value })}
                        placeholder="Ej. Sebastián"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-slate-500">Primer Apellido</label>
                      <Input
                        value={profileForm.primer_apellido}
                        onChange={(e) => setProfileForm({ ...profileForm, primer_apellido: e.target.value })}
                        placeholder="Ej. Pérez"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-slate-500">Segundo Apellido (opc.)</label>
                      <Input
                        value={profileForm.segundo_apellido}
                        onChange={(e) => setProfileForm({ ...profileForm, segundo_apellido: e.target.value })}
                        placeholder="Ej. Gómez"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-slate-500">Apodo / Cómo le dicen</label>
                      <Input
                        value={profileForm.apodo}
                        onChange={(e) => setProfileForm({ ...profileForm, apodo: e.target.value })}
                        placeholder="Ej. Seba"
                      />
                    </div>
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                      <label className="text-xs font-medium text-slate-500">DNI</label>
                      {renderInlineDocButtons('DNI')}
                    </div>
                    <Input
                      value={profileForm.dni}
                      onChange={(e) => setProfileForm({ ...profileForm, dni: e.target.value })}
                      placeholder="Ej. 25192840"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">
                      Fecha de Nacimiento {selected.edad ? `(${selected.edad} años)` : '(para cumpleaños)'}
                    </label>
                    <Input
                      type="date"
                      value={profileForm.fecha_nacimiento}
                      onChange={(e) => setProfileForm({ ...profileForm, fecha_nacimiento: e.target.value })}
                    />
                  </div>
                  <div>
                    <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                      <label className="text-xs font-medium text-slate-500">CUIL</label>
                      {renderInlineDocButtons('Constancia CUIL')}
                    </div>
                    <Input value={form.cuil} onChange={(e) => setForm({ ...form, cuil: e.target.value })} placeholder="20-XXXXXXXX-X" />
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Correo Electrónico</label>
                    <Input
                      type="email"
                      value={profileForm.email}
                      onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })}
                      placeholder="empleado@outlook.com"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Celular (WhatsApp)</label>
                    <Input value={form.celular} onChange={(e) => setForm({ ...form, celular: e.target.value })} placeholder="+54 9 11..." />
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Teléfono Fijo (opcional)</label>
                    <Input
                      value={profileForm.telefono_fijo}
                      onChange={(e) => setProfileForm({ ...profileForm, telefono_fijo: e.target.value })}
                      placeholder="Ej. 0348-..."
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Contacto Emergencia — Nombre</label>
                    <Input
                      value={profileForm.contacto_emergencia_nombre}
                      onChange={(e) => setProfileForm({ ...profileForm, contacto_emergencia_nombre: e.target.value })}
                      placeholder="Nombre y parentesco"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Contacto Emergencia — Celular</label>
                    <Input
                      value={profileForm.contacto_emergencia_celular}
                      onChange={(e) => setProfileForm({ ...profileForm, contacto_emergencia_celular: e.target.value })}
                      placeholder="Ej. 11-5555-1234"
                    />
                  </div>
                </div>

                {/* Domicilio Argentino estructurado en 5 campos */}
                <div className="space-y-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                      Domicilio Actual (Última confirmación: {formatDateAR(selected.ultima_confirmacion_domicilio)})
                    </label>
                    <Button type="button" variant="outline" size="sm" onClick={() => handleSave(true)} disabled={saving}>
                      <CheckCircle2 className="h-4 w-4 text-emerald-500" /> Confirmar Domicilio
                    </Button>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-6">
                    <div className="sm:col-span-2">
                      <label className="mb-0.5 block text-[11px] text-slate-500">Calle</label>
                      <Input value={profileForm.calle} onChange={(e) => setProfileForm({ ...profileForm, calle: e.target.value })} placeholder="Ej. Av. Villanueva" />
                    </div>
                    <div>
                      <label className="mb-0.5 block text-[11px] text-slate-500">Número</label>
                      <Input value={profileForm.numero} onChange={(e) => setProfileForm({ ...profileForm, numero: e.target.value })} placeholder="Ej. 1420" />
                    </div>
                    <div>
                      <label className="mb-0.5 block text-[11px] text-slate-500">Depto (opc.)</label>
                      <Input value={profileForm.departamento} onChange={(e) => setProfileForm({ ...profileForm, departamento: e.target.value })} placeholder="Ej. 2B" />
                    </div>
                    <div>
                      <label className="mb-0.5 block text-[11px] text-slate-500">Localidad</label>
                      <Input value={profileForm.localidad} onChange={(e) => setProfileForm({ ...profileForm, localidad: e.target.value })} placeholder="Ing. Maschwitz" />
                    </div>
                    <div>
                      <label className="mb-0.5 block text-[11px] text-slate-500">Código Postal</label>
                      <Input value={profileForm.codigo_postal} onChange={(e) => setProfileForm({ ...profileForm, codigo_postal: e.target.value })} placeholder="Ej. 1623" />
                    </div>
                  </div>
                </div>

                {/* Tipificación de Recurso para Planificación Semanal */}
                <div className="grid gap-3 sm:grid-cols-2 rounded-xl border border-blue-500/20 bg-blue-500/[0.03] p-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">Modalidad / Turno Preferido</label>
                    <Select
                      value={profileForm.turno_preferido}
                      onChange={(e) => setProfileForm({ ...profileForm, turno_preferido: e.target.value })}
                    >
                      <option value="Rotativo / Flexible">Rotativo / Flexible</option>
                      <option value="Solo Mañana">Solo Mañana</option>
                      <option value="Solo Tarde">Solo Tarde</option>
                      <option value="Solo Cortado">Solo Cortado</option>
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">¿Disponible para Horario Corrido / Horas Extra?</label>
                    <Select
                      value={profileForm.disponible_horas_extra}
                      onChange={(e) => setProfileForm({ ...profileForm, disponible_horas_extra: e.target.value })}
                    >
                      <option value="Sí">Sí — Disponible para refuerzos / HE</option>
                      <option value="No">No — Solo su turno habitual</option>
                    </Select>
                  </div>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <Button
                    disabled={saving || savingProfile}
                    onClick={async () => {
                      if (!selected) return;
                      const nombresJoined = `${profileForm.primer_nombre.trim()} ${profileForm.segundo_nombre.trim()}`.trim();
                      const apellidosJoined = `${profileForm.primer_apellido.trim()} ${profileForm.segundo_apellido.trim()}`.trim();
                      await api.updateEmployeeProfile(selected.id, {
                        nombre: `${nombresJoined} ${apellidosJoined}`.trim() || profileForm.nombre,
                        primer_nombre: profileForm.primer_nombre.trim(),
                        segundo_nombre: profileForm.segundo_nombre.trim(),
                        primer_apellido: profileForm.primer_apellido.trim(),
                        segundo_apellido: profileForm.segundo_apellido.trim(),
                        nombres: nombresJoined,
                        apellidos: apellidosJoined,
                        apodo: profileForm.apodo,
                        dni: profileForm.dni,
                        fecha_nacimiento: profileForm.fecha_nacimiento || null,
                        email: profileForm.email,
                        telefono_fijo: profileForm.telefono_fijo,
                        calle: profileForm.calle,
                        numero: profileForm.numero,
                        departamento: profileForm.departamento,
                        localidad: profileForm.localidad,
                        codigo_postal: profileForm.codigo_postal,
                        contacto_emergencia_nombre: profileForm.contacto_emergencia_nombre,
                        contacto_emergencia_celular: profileForm.contacto_emergencia_celular,
                        turno_preferido: profileForm.turno_preferido,
                        disponible_horas_extra: profileForm.disponible_horas_extra,
                        rol_usuario: filters.role,
                      });
                      await handleSave(false);
                    }}
                  >
                    {saving ? 'Guardando...' : 'Guardar Todos los Datos Personales'}
                  </Button>
                </div>
              </div>
            )}

            {/* TAB 1B: PERFIL COMPLETO (SIN RESUMIR — PDF + EDITABLE) */}
            {activeTab === 'perfil' && (
              <div className="space-y-4">
                <div className="rounded-xl border border-blue-500/25 bg-blue-500/[0.04] p-3.5 text-xs text-slate-600 dark:text-slate-300">
                  Ficha completa sin resumir cotejada con <strong>Datos de los trabajadores v2</strong>. Puedes completar o actualizar cualquier campo y guardarlo directamente en el legajo.
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Nombre Oficial</label>
                    <Input
                      value={profileForm.nombre_oficial}
                      onChange={(e) => setProfileForm({ ...profileForm, nombre_oficial: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Puesto según Ficha</label>
                    <Input
                      value={profileForm.puesto_ficha}
                      onChange={(e) => setProfileForm({ ...profileForm, puesto_ficha: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Áreas Funcionales</label>
                    <Input
                      value={profileForm.areas_funcionales}
                      onChange={(e) => setProfileForm({ ...profileForm, areas_funcionales: e.target.value })}
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">
                    Experiencia Laboral Previa
                  </label>
                  <textarea
                    rows={2}
                    value={profileForm.experiencia_previa}
                    onChange={(e) => setProfileForm({ ...profileForm, experiencia_previa: e.target.value })}
                    placeholder="Detalle de experiencia laboral previa del trabajador..."
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-blue-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">
                    Actividades y Responsabilidades Completas (una por línea — sin resumir)
                  </label>
                  <textarea
                    rows={8}
                    value={profileForm.actividades_text}
                    onChange={(e) => setProfileForm({ ...profileForm, actividades_text: e.target.value })}
                    placeholder="Escribe o completa las actividades y responsabilidades diarias (una por línea)..."
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs leading-relaxed text-slate-900 outline-none focus:border-blue-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">
                      Sugerencias del Trabajador
                    </label>
                    <textarea
                      rows={3}
                      value={profileForm.sugerencias_trabajador}
                      onChange={(e) => setProfileForm({ ...profileForm, sugerencias_trabajador: e.target.value })}
                      placeholder="Sugerencias o solicitudes expresadas por el trabajador..."
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-blue-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">
                      Observaciones de Auditoría / Identidad
                    </label>
                    <textarea
                      rows={3}
                      value={profileForm.observaciones_pdf}
                      onChange={(e) => setProfileForm({ ...profileForm, observaciones_pdf: e.target.value })}
                      placeholder="Observaciones administrativas, discrepancias o notas..."
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-blue-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-100"
                    />
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Número de legajo oficial (planilla)</label>
                    <Input inputMode="numeric" value={profileForm.numero_legajo} onChange={e=>setProfileForm({...profileForm,numero_legajo:e.target.value})} placeholder="Pendiente de confirmar"/>
                    <p className="text-xs text-slate-500">Referencia interna automática: {selected.legajo_interno||selected.id}. No sustituye el número oficial.</p>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">
                      Vacaciones 2027 (Cronograma)
                    </label>
                    <Input
                      value={profileForm.vacaciones_2027}
                      onChange={(e) => setProfileForm({ ...profileForm, vacaciones_2027: e.target.value })}
                      placeholder="Ej. 08/03/2027 al 21/03/2027"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">
                      Correo Electrónico (Envío de horarios)
                    </label>
                    <Input
                      type="email"
                      value={profileForm.email}
                      onChange={(e) => setProfileForm({ ...profileForm, email: e.target.value })}
                      placeholder="empleado@outlook.com"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">
                      Letra Vendedor en Balanza (POS)
                    </label>
                    <Select
                      value={profileForm.letra_balanza}
                      onChange={(e) => setProfileForm({ ...profileForm, letra_balanza: e.target.value })}
                      className="w-full"
                    >
                      <option value="">Sin asignar</option>
                      <option value="A">Letra A</option>
                      <option value="B">Letra B</option>
                      <option value="C">Letra C</option>
                      <option value="D">Letra D</option>
                    </Select>
                  </div>
                </div>

                <div className="flex justify-end pt-2">
                  <Button
                    disabled={savingProfile}
                    onClick={async () => {
                      if (!selected) return;
                      setSavingProfile(true);
                      try {
                        await api.updateEmployeeProfile(selected.id, {
                          numero_legajo:profileForm.numero_legajo,
                          nombre_oficial: profileForm.nombre_oficial,
                          puesto_ficha: profileForm.puesto_ficha,
                          areas_funcionales: profileForm.areas_funcionales,
                          experiencia_previa: profileForm.experiencia_previa,
                          actividades_responsabilidades: profileForm.actividades_text,
                          sugerencias_trabajador: profileForm.sugerencias_trabajador,
                          vacaciones_2027: profileForm.vacaciones_2027,
                          observaciones_pdf: profileForm.observaciones_pdf,
                          email: profileForm.email,
                          letra_balanza: profileForm.letra_balanza,
                          rol_usuario: filters.role,
                        });
                        toast.success('Perfil completo actualizado en el legajo');
                        load();
                        refreshQuality();
                      } catch (err: any) {
                        toast.error(err.message || 'No se pudo guardar el perfil completo');
                      } finally {
                        setSavingProfile(false);
                      }
                    }}
                  >
                    {savingProfile ? 'Guardando...' : 'Guardar Perfil Completo'}
                  </Button>
                </div>
              </div>
            )}

            {/* TAB 2: LABORALES, REGISTRACIÓN (BLANCO/NEGRO) & REINGRESOS */}
            {activeTab === 'laborales' && (
              <div className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Sucursal (Razón Social auto)</label>
                    <Select
                      value={profileForm.local}
                      onChange={(e) => setProfileForm({ ...profileForm, local: e.target.value })}
                      className="w-full"
                    >
                      <option value="Entrada">Entrada (Misión)</option>
                      <option value="Savio">Savio (Misión)</option>
                      <option value="Ruta 26">Ruta 26 (Il Comendatori)</option>
                      <option value="Colectora">Colectora (Il Comendatori)</option>
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Unidad de Negocio</label>
                    <Select
                      value={profileForm.unidad_negocio}
                      onChange={(e) => setProfileForm({ ...profileForm, unidad_negocio: e.target.value })}
                      className="w-full"
                    >
                      {Array.from(new Set([...catalogUnits, profileForm.unidad_negocio].filter(Boolean))).map((u) => (
                        <option key={u} value={u}>
                          {u}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Puesto / Rol</label>
                    <Input
                      list="roles-catalogo-legajo"
                      value={profileForm.rol}
                      onChange={(e) => setProfileForm({ ...profileForm, rol: e.target.value })}
                    />
                    <datalist id="roles-catalogo-legajo">
                      {catalogRoles.map((r) => (
                        <option key={r} value={r} />
                      ))}
                    </datalist>
                  </div>
                </div>

                {/* Cobertura Multisucursal */}
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-900/50">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                        Sucursales Adicionales (Multisucursal)
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Sueldo y SAC imputan solo a la sucursal base ({profileForm.local}); aquí indicás otras sucursales donde también presta servicio.
                      </div>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        const others = ALL_BRANCHES.filter((b) => b !== profileForm.local);
                        setProfileForm((p) => ({
                          ...p,
                          sucursales_adicionales: p.sucursales_adicionales.length === others.length ? [] : others,
                        }));
                      }}
                    >
                      {profileForm.sucursales_adicionales.length === ALL_BRANCHES.length - 1 ? 'Solo base' : 'Todas las sucursales'}
                    </Button>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {ALL_BRANCHES.map((b) => {
                      const isBase = b === profileForm.local;
                      const active = isBase || profileForm.sucursales_adicionales.includes(b);
                      return (
                        <button
                          key={b}
                          type="button"
                          disabled={isBase}
                          onClick={() =>
                            setProfileForm((p) => ({
                              ...p,
                              sucursales_adicionales: p.sucursales_adicionales.includes(b)
                                ? p.sucursales_adicionales.filter((x) => x !== b)
                                : [...p.sucursales_adicionales, b],
                            }))
                          }
                          className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                            isBase
                              ? 'bg-blue-600 text-white cursor-default'
                              : active
                              ? 'bg-emerald-600 text-white cursor-pointer'
                              : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 cursor-pointer'
                          }`}
                        >
                          {isBase ? `★ ${b} (Base)` : active ? `✓ ${b}` : `+ ${b}`}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Bloque de Situación Registral (Ley Argentina) */}
                {filters.role !== 'Supervisor de Área' && (
                  <div className="space-y-3 rounded-xl border border-amber-500/30 bg-amber-500/[0.04] p-3.5">
                    <div className="text-xs font-bold text-slate-900 dark:text-white">
                      Situación Registral y Remuneración (Ley Argentina)
                    </div>
                    <div className="grid gap-3 sm:grid-cols-3">
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">Situación Registral</label>
                        <Select
                          value={profileForm.situacion_registral}
                          onChange={(e) => setProfileForm({ ...profileForm, situacion_registral: e.target.value })}
                          className="w-full text-xs"
                        >
                          <option value="Pendiente de confirmar">Pendiente de confirmar</option>
                          <option value="Formal (En blanco)">Formal (En blanco)</option>
                          <option value="Informal (En negro)">Informal (En negro)</option>
                          <option value="Mixto (Recibo + Adicional)">Mixto (Recibo + Adicional)</option>
                        </Select>
                      </div>
                      <div>
                        <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                          <label className="text-[11px] font-medium text-slate-500">Modalidad Contratación</label>
                          {renderInlineDocButtons('Contrato')}
                        </div>
                        <Select
                          value={profileForm.modalidad_contratacion}
                          onChange={(e) => setProfileForm({ ...profileForm, modalidad_contratacion: e.target.value })}
                          className="w-full text-xs"
                        >
                          <option value="Sin registrar">Sin registrar</option>
                          <option value="Tiempo indeterminado">Tiempo indeterminado</option>
                          <option value="Período de prueba">Período de prueba</option>
                          <option value="A plazo fijo">A plazo fijo</option>
                          <option value="Eventual / Temporada">Eventual / Temporada</option>
                          <option value="Eventual / Franquero">Eventual / Franquero</option>
                          <option value="Monotributo">Monotributo</option>
                        </Select>
                      </div>
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">Sueldo Mensual Total (ARS)</label>
                        <Input
                          type="number"
                          value={profileForm.mensual_ars}
                          onChange={(e) => setProfileForm({ ...profileForm, mensual_ars: e.target.value })}
                          className="text-xs"
                        />
                      </div>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
<label className="text-xs text-slate-500">Sueldo semanal explícito (ARS)
                      <Input className="mt-1 w-full" type="number" min="0" step="0.01" value={profileForm.semanal_ars} onChange={e=>setProfileForm({...profileForm,semanal_ars:e.target.value})} placeholder="Vacío: semanal Excel o mensual / 4"/>
                    </label>
                    <label className="text-xs text-slate-500">Frecuencia de pago
                      <Select className="mt-1 w-full" value={profileForm.frecuencia_pago} onChange={e=>setProfileForm({...profileForm,frecuencia_pago:e.target.value})}>
                        <option value="heredar">Según sucursal</option><option value="semanal">Semanal</option><option value="quincenal">Quincenal (15 y fin de mes)</option><option value="mensual">Mensual fijo</option>
                      </Select>
                    </label>
                    </div>
                    <label className="block text-xs text-slate-500">Plazo máximo de ahorro vacacional
                      <Select className="mt-1 w-full" value={profileForm.meses_ahorro_vacaciones} onChange={e=>setProfileForm({...profileForm,meses_ahorro_vacaciones:e.target.value})}>
                        {Array.from({length:12},(_,i)=>i+1).map(n=><option key={n} value={String(n)}>{n} {n===1?'mes':'meses'}</option>)}
                      </Select>
                      <span className="mt-1 block">Desde 2027, se limita a los meses disponibles antes del 1 de octubre. No modifica las vacaciones asignadas ni las metas históricas ya registradas.</span>
                    </label>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                          <label className="text-[11px] font-medium text-slate-500">
                            Salario en Recibo / En Blanco (ARS)
                          </label>
                          {renderInlineDocButtons('Recibo Firmado')}
                        </div>
                        <Input
                          type="number"
                          value={profileForm.salario_recibo_ars}
                          onChange={(e) => setProfileForm({ ...profileForm, salario_recibo_ars: e.target.value })}
                          placeholder="Ej. 1000000"
                          className="text-xs"
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Adicional Fuera de Recibo (ARS)
                        </label>
                        <Input
                          type="number"
                          value={profileForm.salario_informal_ars}
                          onChange={(e) => setProfileForm({ ...profileForm, salario_informal_ars: e.target.value })}
                          placeholder="Ej. 600000"
                          className="text-xs"
                        />
                      </div>
                    </div>
                  </div>
                )}

                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Fecha de Ingreso</label>
                    <Input
                      type="date"
                      value={profileForm.fecha_ingreso}
                      onChange={(e) => setProfileForm({ ...profileForm, fecha_ingreso: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Antigüedad reconocida (opcional)</label>
                    <Input type="date" value={profileForm.fecha_antiguedad_reconocida}
                      onChange={e=>setProfileForm({...profileForm,fecha_antiguedad_reconocida:e.target.value})}/>
                    <p className="mt-1 text-[11px] text-slate-500">Solo si existe antigüedad reconocida distinta al ingreso. {selected.fecha_antiguedad_recibo?'Recibo: '+selected.fecha_antiguedad_recibo:'Vacío: usa documentación disponible o fecha de ingreso.'}</p>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Franco Semanal Fijo</label>
                    <Select
                      value={profileForm.franco_fijo}
                      onChange={(e) => setProfileForm({ ...profileForm, franco_fijo: e.target.value })}
                      className="w-full"
                    >
                      <option value="">Según plantilla / Rotativo</option>
                      <option value="Rotativo">Rotativo</option>
                      <option value="Lunes">Lunes</option>
                      <option value="Martes">Martes</option>
                      <option value="Miércoles">Miércoles</option>
                      <option value="Jueves">Jueves</option>
                      <option value="Viernes">Viernes</option>
                      <option value="Sábado">Sábado</option>
                      <option value="Domingo">Domingo</option>
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Validación de Identidad</label>
                    <Select
                      value={profileForm.estado_validacion}
                      onChange={(e) => setProfileForm({ ...profileForm, estado_validacion: e.target.value })}
                      className="w-full"
                    >
                      <option value="Validado">Validado</option>
                      <option value="Pendiente">Pendiente</option>
                      <option value="Sin identificar">Sin identificar (no cuenta cobertura)</option>
                      <option value="Posible duplicado">Posible duplicado</option>
                    </Select>
                  </div>
                </div>

                <div className="flex justify-end pt-1">
                  <Button
                    disabled={savingProfile}
                    onClick={async () => {
                      if (!selected) return;
                      setSavingProfile(true);
                      try {
                        const employeeId = selected.id;
                        const baseline = profileBaseline.current;
                        if (!baseline || baseline.id !== employeeId) throw new Error('Volvé a abrir el legajo antes de guardar.');
                        const laborValues = {
                          local: profileForm.local,
                          sucursales_adicionales: profileForm.sucursales_adicionales.filter((b) => b !== profileForm.local),
                          unidad_negocio: profileForm.unidad_negocio,
                          rol: profileForm.rol,
                          fecha_ingreso: profileForm.fecha_ingreso,
                          fecha_antiguedad_reconocida: profileForm.fecha_antiguedad_reconocida,
                          mensual_ars: profileForm.mensual_ars,
                          semanal_ars: profileForm.semanal_ars === '' ? 0 : profileForm.semanal_ars,
                          frecuencia_pago:profileForm.frecuencia_pago,
                          meses_ahorro_vacaciones:Number(profileForm.meses_ahorro_vacaciones),
                          situacion_registral: profileForm.situacion_registral,
                          modalidad_contratacion: profileForm.modalidad_contratacion,
                          salario_recibo_ars: profileForm.salario_recibo_ars,
                          salario_informal_ars: profileForm.salario_informal_ars,
                          franco_fijo: profileForm.franco_fijo,
                          estado_validacion: profileForm.estado_validacion,
                        };
                        const changedKeys = (Object.keys(laborValues) as (keyof typeof laborValues)[])
                          .filter(key => JSON.stringify(profileForm[key]) !== JSON.stringify(baseline.values[key]));
                        if (!changedKeys.length) {
                          toast.success('No hay cambios laborales pendientes');
                          return;
                        }
                        const changes = Object.fromEntries(changedKeys.map(key => [key, laborValues[key]]));
                        await api.updateEmployeeProfile(employeeId, {...changes, rol_usuario: filters.role});
                        if (profileBaseline.current?.id === employeeId) {
                          profileBaseline.current = {id: employeeId, values: {
                            ...baseline.values, ...Object.fromEntries(changedKeys.map(key => [key, profileForm[key]])),
                          }};
                        }
                        toast.success('Datos laborales y situación registral guardados');
                        // Refresh the open legajo as well as the directory, without resetting other edits.
                        api.getEmployeeById(employeeId).then(updated => {
                          setSelected(current => current?.id === employeeId ? updated : current);
                          setEmployees(prev => prev.map(e => e.id === employeeId ? updated : e));
                        }).catch(() => {});
                        load();
                        refreshQuality();
                      } catch (err: any) {
                        toast.error(err.message || 'Error al guardar datos laborales');
                      } finally {
                        setSavingProfile(false);
                      }
                    }}
                  >
                    {savingProfile ? 'Guardando...' : 'Guardar Datos Laborales & Registración'}
                  </Button>
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <div className="text-[11px] uppercase text-slate-400">Antigüedad</div>
                    <div className="mt-1 font-mono text-xs font-semibold">{selected.antiguedad_texto}</div>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <div className="text-[11px] uppercase text-slate-400">Reingreso 1 / Reingreso 2</div>
                    <div className="mt-1 font-mono text-xs font-semibold">
                      {formatDateAR(selected.fecha_reingreso_1)} / {formatDateAR(selected.fecha_reingreso_2)}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <div className="text-[11px] uppercase text-slate-400">Vacaciones LCT</div>
                    <div className="mt-1 font-mono text-sm font-semibold text-emerald-500">
                      {selected.dias_vacaciones_lct ?? '—'} días corridos
                    </div>
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Estado Laboral</label>
                    <Select value={form.estado_laboral} onChange={(e) => setForm({ ...form, estado_laboral: e.target.value })} className="w-full">
                      <option value="Activo">Activo</option>
                      <option value="Licencia">Licencia</option>
                      <option value="Desvinculado">Desvinculado</option>
                    </Select>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <div className="text-[11px] uppercase text-slate-400">Jornada / Días Laborables</div>
                    <div className="mt-1 text-xs font-semibold">
                      {selected.jornada_horaria || 'Sin registrar'} · {selected.dias_laborables || 'Estándar'}
                    </div>
                  </div>
                </div>

                <EmployeeLaborSummary employee={selected}/>
                {filters.role!=='Supervisor de Área'&&<PatronalProfilePanel key={selected.id} employee={selected} role={filters.role} onSaved={()=>{const id=selected.id;load();api.getEmployeeById(id).then(updated=>setSelected(current=>current?.id===id?updated:current)).catch(()=>{});refreshQuality();}}/>}

                <div className="flex justify-end">
                  <Button onClick={() => handleSave(false)} disabled={saving}>
                    {saving ? 'Guardando...' : 'Guardar Estado Laboral'}
                  </Button>
                </div>
              </div>
            )}

            {/* TAB 3: SALUD & ART */}
            {activeTab === 'salud' && (
              <div className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Aseguradora ART</label>
                    <Input value={form.art_aseguradora} onChange={(e) => setForm({ ...form, art_aseguradora: e.target.value })} placeholder="Ej. Prevención ART" />
                  </div>
                  <div>
                    <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                      <label className="text-xs font-medium text-slate-500">Nro. Póliza ART</label>
                      {renderInlineDocButtons('Póliza ART')}
                    </div>
                    <Input value={form.art_poliza} onChange={(e) => setForm({ ...form, art_poliza: e.target.value })} placeholder="Ej. POL-2026-001" />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-500">Vencimiento Póliza ART</label>
                    <Input type="date" value={form.art_vencimiento} onChange={(e) => setForm({ ...form, art_vencimiento: e.target.value })} />
                  </div>
                  <div>
                    <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                      <label className="text-xs font-medium text-slate-500">Obra Social / Prepaga</label>
                      {renderInlineDocButtons('Obra Social')}
                    </div>
                    <Input value={form.obra_social} onChange={(e) => setForm({ ...form, obra_social: e.target.value })} placeholder="Ej. OSECAC" />
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-900/50">
                  <span className="font-medium text-slate-600 dark:text-slate-300">
                    Certificados Médicos / Apto Físico / Licencias
                  </span>
                  {renderInlineDocButtons('Certificado Médico')}
                </div>

                {/* Simulador pago ART (10 días empleador / resto ART) */}
                <div className="rounded-xl border border-blue-500/20 bg-blue-500/5 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-blue-600 dark:text-blue-400">
                      Simulador de Pago por Licencia ART (Ley 24.557)
                    </span>
                    <div className="flex items-center gap-2 text-xs">
                      <span>Días:</span>
                      <Input
                        type="number"
                        min={1}
                        max={180}
                        value={artDiasSim}
                        onChange={(e) => setArtDiasSim(Math.max(1, Number(e.target.value)))}
                        className="h-7 w-20 text-xs"
                      />
                    </div>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2 text-xs">
                    <div className="rounded-lg bg-white/70 p-2.5 dark:bg-slate-900/70">
                      <div className="text-slate-500">A cargo Empleador (hasta 10d): <b>{diasEmpleador}d</b></div>
                      <div className="mt-1 font-mono font-bold">{formatARS(jornalArt * diasEmpleador)}</div>
                    </div>
                    <div className="rounded-lg bg-white/70 p-2.5 dark:bg-slate-900/70">
                      <div className="text-slate-500">A cargo Aseguradora ART: <b>{diasAseguradora}d</b></div>
                      <div className="mt-1 font-mono font-bold text-emerald-500">{formatARS(jornalArt * diasAseguradora)}</div>
                    </div>
                  </div>
                </div>

                <div className="flex justify-end">
                  <Button onClick={() => handleSave(false)} disabled={saving}>
                    {saving ? 'Guardando...' : 'Guardar Cobertura ART'}
                  </Button>
                </div>
              </div>
            )}

            {/* TAB 4: DOCUMENTOS (AZURE BLOB STORAGE) */}
            {activeTab === 'documentos' && anonymize && <Card className="p-4 text-sm text-slate-500">Los archivos personales no se muestran en modo privacidad.</Card>}
            {activeTab === 'documentos' && !anonymize && (
              <div className="space-y-4">
                {documentControls.length>0&&<div className="grid gap-2 sm:grid-cols-2">
                  {documentControls.map(c=><div key={c.categoria_key} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1.5">
                    <div className="flex flex-wrap justify-between items-center gap-1"><b>{c.categoria}</b><Badge variant={c.estado==='Vencida'?'danger':c.estado==='Vigente'?'success':c.estado==='No requerido'?'outline':'warning'}>{c.estado}</Badge></div>
                    <p>Vencimiento: {c.fecha_vencimiento?formatDateAR(c.fecha_vencimiento):'Sin informar'}</p>
                    {c.clases&&<p>Clases: {c.clases}</p>}
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <span className="text-[11px] text-slate-500">{c.archivos} archivos</span>
                      {renderInlineDocButtons(c.categoria)}
                    </div>
                  </div>)}
                </div>}
                <form onSubmit={handleUploadDoc} className="space-y-3 rounded-xl border border-dashed border-blue-500/40 bg-blue-500/5 p-4">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-500">Categoría</label>
                      <Select value={uploadCat} onChange={(e) => setUploadCat(e.target.value)} className="w-full">
                        {DOC_CATEGORIES.map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </Select>
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-500">Vencimiento (opcional)</label>
                      <Input type="date" value={uploadVenc} onChange={(e) => setUploadVenc(e.target.value)} />
                    </div>
                  </div>

                  {/* Botones grandes mobile-first: Elegir varios archivos o Tomar foto con cámara */}
                  <div className="grid gap-2 sm:grid-cols-2">
                    <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-blue-500/40 bg-white px-3 py-2.5 text-xs font-semibold text-blue-600 transition-colors hover:bg-blue-50 dark:bg-slate-900 dark:text-blue-400 dark:hover:bg-slate-800">
                      <Paperclip className="h-4 w-4" />
                      Elegir archivo(s) (PDF / Fotos)
                      <input
                        type="file"
                        multiple
                        accept=".pdf,.png,.jpg,.jpeg,.webp"
                        className="hidden"
                        onChange={(e) => {
                          const list = Array.from(e.target.files || []);
                          if (list.length) setUploadFiles((prev) => [...prev, ...list]);
                          e.target.value = '';
                        }}
                      />
                    </label>

                    <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3 py-2.5 text-xs font-semibold text-emerald-700 transition-colors hover:bg-emerald-500/20 dark:text-emerald-300">
                      <Camera className="h-4 w-4" />
                      Tomar foto con cámara
                      <input
                        type="file"
                        accept="image/*"
                        capture="environment"
                        className="hidden"
                        onChange={(e) => {
                          const list = Array.from(e.target.files || []);
                          if (list.length) setUploadFiles((prev) => [...prev, ...list]);
                          e.target.value = '';
                        }}
                      />
                    </label>
                  </div>

                  {uploadFiles.length > 0 && (
                    <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-2.5 text-xs dark:border-slate-800 dark:bg-slate-900/70">
                      <div className="flex items-center justify-between text-[11px] text-slate-500">
                        <span>{uploadFiles.length} archivo{uploadFiles.length > 1 ? 's' : ''} listo{uploadFiles.length > 1 ? 's' : ''} (puedes agregar frente y dorso)</span>
                        <button type="button" onClick={() => setUploadFiles([])} className="text-rose-500 hover:underline cursor-pointer">
                          Limpiar
                        </button>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {uploadFiles.map((f, i) => (
                          <span key={`${f.name}-${i}`} className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2 py-1 text-[11px] font-medium dark:bg-slate-800">
                            <span className="max-w-[160px] truncate">{f.name}</span>
                            <button
                              type="button"
                              onClick={() => setUploadFiles((prev) => prev.filter((_, idx) => idx !== i))}
                              className="text-slate-400 hover:text-rose-500 cursor-pointer"
                            >
                              ×
                            </button>
                          </span>
                        ))}
                      </div>
                      {uploadFiles.length >= 2 && uploadFiles.every((f) => f.type.startsWith('image/')) && (
                        <label className="flex items-center gap-2 pt-1 text-xs font-semibold text-emerald-700 dark:text-emerald-300 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={mergePhotos}
                            onChange={(e) => setMergePhotos(e.target.checked)}
                          />
                          Unir las {uploadFiles.length} fotos en 1 solo documento (ideal para DNI frente + dorso)
                        </label>
                      )}
                    </div>
                  )}

                  <div className="flex justify-end">
                    <Button type="submit" size="sm" className="w-full sm:w-auto" disabled={uploading || uploadFiles.length === 0}>
                      <Upload className="h-3.5 w-3.5" />{' '}
                      {uploading
                        ? 'Subiendo...'
                        : uploadFiles.length >= 2 && uploadFiles.every((f) => f.type.startsWith('image/')) && mergePhotos
                        ? `Unir ${uploadFiles.length} fotos y subir como 1 documento`
                        : `Subir ${uploadFiles.length || ''} archivo${uploadFiles.length === 1 ? '' : 's'}`}
                    </Button>
                  </div>
                </form>

                {docs.length === 0 ? (
                  <div className="rounded-xl border border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800">
                    Aún no hay archivos adjuntos para este trabajador. Sube un PDF o imagen arriba.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {docs.map((d) => (
                      <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                        <div>
                          <div className="flex items-center gap-2">
                            <Badge variant="primary">{d.categoria}</Badge>
                            <span className="font-semibold text-slate-900 dark:text-white">{d.nombre_archivo}</span>
                          </div>
                          <div className="mt-1 text-[11px] text-slate-500">
                            Subido: {d.fecha_subida} · {Math.round((d.tamano_bytes || 0) / 1024)} KB
                            {d.fecha_vencimiento ? ` · Vence: ${formatDateAR(d.fecha_vencimiento)}` : ''}
                            {d.almacenamiento === 'local' ? ' · Archivo local' : ''}
                          </div>
                        </div>
                        <div className="flex gap-1.5">
                          <a href={d.download_url} target="_blank" rel="noreferrer">
                            <Button type="button" size="sm" variant="outline">
                              <Download className="h-3.5 w-3.5" /> Ver
                            </Button>
                          </a>
                          <Button type="button" size="sm" variant="ghost" onClick={() => handleDeleteDoc(d.id)}>
                            <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* TAB 5: UNIFORMES / EPP (CATÁLOGO ESTRUCTURADO + ENTREGA EN LOTE) */}
            {activeTab === 'uniformes' && (
              <div className="space-y-4">
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!selected) return;
                    const cleanItems = uniItems
                      .map((it) => ({
                        tipo_epp: it.tipo_epp === 'Otro (especificar)' ? it.otro.trim() || 'Otro EPP' : it.tipo_epp,
                        talle: it.talle,
                        cantidad: Math.max(1, Number(it.cantidad) || 1),
                      }))
                      .filter((it) => it.tipo_epp);
                    if (!cleanItems.length) return;
                    setSavingUni(true);
                    try {
                      await api.addEmployeeUniformsBatch(selected.id, {
                        fecha: uniFecha,
                        items: cleanItems,
                        rol: filters.role,
                      });
                      toast.success(`Entrega registrada (${cleanItems.length} prenda${cleanItems.length > 1 ? 's' : ''} · ${formatDateAR(uniFecha)})`);
                      setUniItems([{ tipo_epp: 'Pantalón', talle: 'L', cantidad: 1, otro: '' }]);
                      loadEmployeeExtras(selected.id);
                    } catch (err: any) {
                      toast.error(err.message || 'No se pudo registrar la entrega');
                    } finally {
                      setSavingUni(false);
                    }
                  }}
                  className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50"
                >
                  <div className="flex flex-wrap items-end justify-between gap-2">
                    <div>
                      <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-200">
                        Fecha de entrega (todas las prendas de abajo se guardan en esta fecha)
                      </label>
                      <Input type="date" className="w-44" value={uniFecha} onChange={(e) => setUniFecha(e.target.value)} required />
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          setUniItems([
                            { tipo_epp: 'Pantalón', talle: 'L', cantidad: 2, otro: '' },
                            { tipo_epp: 'Remera', talle: 'L', cantidad: 2, otro: '' },
                            { tipo_epp: 'Delantal', talle: '', cantidad: 1, otro: '' },
                          ])
                        }
                      >
                        + Kit Uniforme Completo
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          setUniItems((prev) => [...prev, { tipo_epp: 'Remera', talle: 'L', cantidad: 1, otro: '' }])
                        }
                      >
                        <Plus className="h-3.5 w-3.5" /> Agregar otra prenda
                      </Button>
                    </div>
                  </div>

                  <div className="space-y-2">
                    {uniItems.map((it, idx) => (
                      <div key={idx} className="grid items-end gap-2 rounded-xl border border-slate-200 bg-white p-2.5 sm:grid-cols-12 dark:border-slate-800 dark:bg-[#0F172A]">
                        <div className="sm:col-span-5">
                          <label className="mb-0.5 block text-[11px] text-slate-500">Prenda / EPP (catálogo)</label>
                          <Select
                            value={it.tipo_epp}
                            onChange={(e) =>
                              setUniItems((prev) => prev.map((x, i) => (i === idx ? { ...x, tipo_epp: e.target.value } : x)))
                            }
                            className="w-full text-xs"
                          >
                            {UNIFORM_CATALOG.map((opt) => (
                              <option key={opt} value={opt}>{opt}</option>
                            ))}
                          </Select>
                          {it.tipo_epp === 'Otro (especificar)' && (
                            <Input
                              className="mt-1.5 text-xs"
                              placeholder="Especificar prenda..."
                              value={it.otro}
                              onChange={(e) =>
                                setUniItems((prev) => prev.map((x, i) => (i === idx ? { ...x, otro: e.target.value } : x)))
                              }
                              required
                            />
                          )}
                        </div>
                        <div className="sm:col-span-3">
                          <label className="mb-0.5 block text-[11px] text-slate-500">Talle (opcional)</label>
                          <Select
                            value={it.talle}
                            onChange={(e) =>
                              setUniItems((prev) => prev.map((x, i) => (i === idx ? { ...x, talle: e.target.value } : x)))
                            }
                            className="w-full text-xs"
                          >
                            {UNIFORM_SIZES.map((sz) => (
                              <option key={sz || 'none'} value={sz}>{sz || 'Sin talle'}</option>
                            ))}
                          </Select>
                        </div>
                        <div className="sm:col-span-2">
                          <label className="mb-0.5 block text-[11px] text-slate-500">Cant.</label>
                          <Input
                            type="number"
                            min={1}
                            max={20}
                            value={it.cantidad}
                            onChange={(e) =>
                              setUniItems((prev) => prev.map((x, i) => (i === idx ? { ...x, cantidad: Number(e.target.value) } : x)))
                            }
                            required
                          />
                        </div>
                        <div className="flex justify-end sm:col-span-2">
                          {uniItems.length > 1 && (
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              onClick={() => setUniItems((prev) => prev.filter((_, i) => i !== idx))}
                            >
                              <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                            </Button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="flex justify-end">
                    <Button type="submit" size="sm" disabled={savingUni}>
                      <Plus className="h-3.5 w-3.5" />{' '}
                      {savingUni ? 'Guardando...' : `Registrar entrega (${uniItems.length} ítem${uniItems.length > 1 ? 's' : ''})`}
                    </Button>
                  </div>
                </form>

                {uniforms.length === 0 ? (
                  <div className="rounded-xl border border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800">
                    Sin entregas de uniformes o EPP registradas todavía.
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {Object.entries(
                      uniforms.reduce<Record<string, any[]>>((acc, u) => {
                        const k = u.fecha || 'Sin fecha';
                        (acc[k] ||= []).push(u);
                        return acc;
                      }, {})
                    ).map(([fechaGrp, list]) => (
                      <div key={fechaGrp} className="rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                        <div className="mb-1.5 flex items-center justify-between border-b border-slate-100 pb-1.5 dark:border-slate-800">
                          <span className="font-bold text-slate-800 dark:text-slate-100">
                            Entrega {formatDateAR(fechaGrp)}
                          </span>
                          <Badge variant="outline">{list.length} ítem{list.length > 1 ? 's' : ''}</Badge>
                        </div>
                        <div className="space-y-1">
                          {list.map((u) => (
                            <div key={u.id} className="flex items-center justify-between">
                              <span className="font-medium text-slate-900 dark:text-white">
                                {u.cantidad} × {u.tipo_epp}
                              </span>
                              <span className="text-[11px] text-slate-400">Por: {u.registrado_por}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* TAB 6: HISTORIAL & SANCIONES */}
            {activeTab === 'historial' && (
              <div className="space-y-4">
                <form onSubmit={handleAddHistory} className="grid gap-3 rounded-xl border border-slate-200 p-4 sm:grid-cols-12 dark:border-slate-800">
                  <div className="sm:col-span-3">
                    <label className="mb-1 block text-xs text-slate-500">Evento</label>
                    <Select value={histClase} onChange={(e) => setHistClase(e.target.value)} className="w-full" disabled={histSancion}>
                      <option value="Traslado">Traslado</option>
                      <option value="Reingreso">Reingreso</option>
                      <option value="Baja">Baja</option>
                      <option value="Comunicación formal">Comunicación formal</option>
                      <option value="Apercibimiento disciplinario">Apercibimiento disciplinario</option>
                      <option value="Otro">Otro</option>
                    </Select>
                  </div>
                  <div className="sm:col-span-3">
                    <label className="mb-1 block text-xs text-slate-500">Fecha</label>
                    <Input type="date" value={histFecha} onChange={(e) => setHistFecha(e.target.value)} required />
                  </div>
                  <div className="sm:col-span-4">
                    <label className="mb-1 block text-xs text-slate-500">Detalle</label>
                    <Input value={histDetalle} onChange={(e) => setHistDetalle(e.target.value)} placeholder="Descripción del evento..." required />
                  </div>
                  <div className="flex items-end sm:col-span-2">
                    <Button type="submit" size="sm" className="w-full">
                      <Plus className="h-3.5 w-3.5" /> Agregar
                    </Button>
                  </div>
                  <label className="flex items-center gap-2 text-xs text-rose-500 sm:col-span-12 cursor-pointer">
                    <input type="checkbox" checked={histSancion} onChange={(e) => setHistSancion(e.target.checked)} />
                    Registrar como sanción disciplinaria (acceso administrativo restringido)
                  </label>
                </form>

                {history.length === 0 ? (
                  <div className="rounded-xl border border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800">
                    Sin eventos registrados en el historial laboral. Los apercibimientos firmados pueden adjuntarse en Documentos.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {history.map((h) => (
                      <div key={`${h.origen}-${h.id}`} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                        <div>
                          <div className="flex items-center gap-2">
                            <Badge variant={h.es_sancion ? 'danger' : h.origen === 'Solicitudes' ? 'success' : 'outline'}>
                              {h.clase_evento}
                            </Badge>
                            <span className="font-mono text-[11px] text-slate-500">{formatDateAR(h.fecha)}</span>
                          </div>
                          {h.detalle && <p className="mt-1 text-slate-700 dark:text-slate-300">{h.detalle}</p>}
                        </div>
                        <span className="text-[11px] text-slate-400">{h.origen}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </Drawer>
    </motion.div>
  );
}

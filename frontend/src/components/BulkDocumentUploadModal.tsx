import React, { useEffect, useState } from 'react';
import { CheckCircle2, FileUp, Trash2, Upload, AlertTriangle, Camera } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import type { Employee } from '../types/rrhh';
import { Badge, Button, Drawer, Input, Select } from './ui/primitives';

const BULK_CATEGORIES = [
  'Libreta Sanitaria',
  'DNI',
  'Carnet de Manipulación',
  'Licencia de Conducir',
  'Póliza ART',
  'Alta AFIP / Recibo',
  'Otro',
];

function normalizeText(s: string): string {
  return (s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function guessEmployeeId(filename: string, employees: Employee[]): string {
  const clean = normalizeText(filename.replace(/\.[^.]+$/, ''));
  if (!clean) return '';
  // 1. Coincidencia por DNI (7-8 dígitos)
  const dniMatch = clean.match(/\b\d{7,8}\b/);
  if (dniMatch) {
    const byDni = employees.find((e) => (e.dni || '').replace(/\D/g, '') === dniMatch[0]);
    if (byDni) return byDni.id;
  }
  // 2. Coincidencia por apellido, apodo o nombre
  let bestId = '';
  let bestScore = 0;
  for (const e of employees) {
    const anyE = e as any;
    const tokens = [
      ...normalizeText(e.nombre).split(' '),
      ...normalizeText(anyE.primer_nombre || '').split(' '),
      ...normalizeText(anyE.segundo_nombre || '').split(' '),
      ...normalizeText(anyE.primer_apellido || '').split(' '),
      ...normalizeText(anyE.segundo_apellido || '').split(' '),
      ...normalizeText(anyE.apellidos || '').split(' '),
      ...normalizeText(anyE.apodo || '').split(' '),
    ].filter((t) => t.length >= 3);
    let score = 0;
    for (const t of new Set(tokens)) {
      if (clean.includes(t)) score += t.length;
    }
    if (score > bestScore) {
      bestScore = score;
      bestId = e.id;
    }
  }
  return bestScore >= 4 ? bestId : '';
}

interface BulkRow {
  id: string;
  file: File;
  employee_id: string;
  fecha_vencimiento: string;
  status: 'pending' | 'uploading' | 'done' | 'error';
  errorMsg?: string;
}

export function BulkDocumentUploadModal({
  open,
  onClose,
  role,
  onUploaded,
}: {
  open: boolean;
  onClose: () => void;
  role: string;
  onUploaded: () => void;
}) {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [categoria, setCategoria] = useState('Libreta Sanitaria');
  const [defaultVenc, setDefaultVenc] = useState('');
  const [rows, setRows] = useState<BulkRow[]>([]);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (!open) return;
    api
      .getEmployees({})
      .then((r) => setEmployees((r.items || []).filter((e) => (e.estado_laboral || 'Activo') !== 'Desvinculado')))
      .catch(() => {});
  }, [open]);

  const addFiles = (fileList: FileList | null) => {
    if (!fileList || !fileList.length) return;
    const next: BulkRow[] = Array.from(fileList).map((file, idx) => ({
      id: `${Date.now()}-${idx}-${file.name}`,
      file,
      employee_id: guessEmployeeId(file.name, employees),
      fecha_vencimiento: defaultVenc,
      status: 'pending',
    }));
    setRows((prev) => [...prev, ...next]);
  };

  const handleUploadAll = async () => {
    const ready = rows.filter((r) => r.status !== 'done' && r.employee_id);
    if (!ready.length) {
      toast.error('Asigna al menos un trabajador a los archivos pendientes.');
      return;
    }
    setUploading(true);
    let okCount = 0;
    let errCount = 0;
    for (const r of ready) {
      setRows((prev) => prev.map((x) => (x.id === r.id ? { ...x, status: 'uploading', errorMsg: undefined } : x)));
      try {
        const fd = new FormData();
        fd.append('file', r.file);
        fd.append('categoria', categoria);
        if (r.fecha_vencimiento) fd.append('fecha_vencimiento', r.fecha_vencimiento);
        fd.append('rol', role);
        await api.uploadEmployeeDocument(r.employee_id, fd);
        okCount++;
        setRows((prev) => prev.map((x) => (x.id === r.id ? { ...x, status: 'done' } : x)));
      } catch (e: any) {
        errCount++;
        setRows((prev) =>
          prev.map((x) => (x.id === r.id ? { ...x, status: 'error', errorMsg: e?.message || 'Error al subir' } : x))
        );
      }
    }
    setUploading(false);
    if (okCount > 0) {
      toast.success(`${okCount} archivo${okCount > 1 ? 's' : ''} subido${okCount > 1 ? 's' : ''} y sincronizado${okCount > 1 ? 's' : ''} correctamente.`);
      onUploaded();
    }
    if (errCount > 0) {
      toast.error(`${errCount} archivo${errCount > 1 ? 's' : ''} no pudieron subirse. Revisa el detalle en rojo.`);
    }
  };

  const pendingValid = rows.filter((r) => r.status !== 'done' && r.employee_id).length;

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title="Carga Masiva de Documentos (Libretas Sanitarias, DNI y Habilitaciones)"
      subtitle="Arrastra varios PDF o fotos a la vez: el sistema detecta al trabajador por nombre, apodo o DNI y sincroniza vencimientos."
    >
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
              Tipo de documento para este lote
            </label>
            <Select value={categoria} onChange={(e) => setCategoria(e.target.value)} className="w-full" disabled={uploading}>
              {BULK_CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
              Vencimiento por defecto (opcional, editable por fila)
            </label>
            <Input
              type="date"
              value={defaultVenc}
              disabled={uploading}
              onChange={(e) => {
                const v = e.target.value;
                setDefaultVenc(v);
                setRows((prev) => prev.map((r) => (r.status === 'pending' && !r.fecha_vencimiento ? { ...r, fecha_vencimiento: v } : r)));
              }}
            />
          </div>
        </div>

        {/* Zona Drag & Drop + Cámara directa en celular */}
        <div className="grid gap-3 sm:grid-cols-3">
          <label
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              addFiles(e.dataTransfer.files);
            }}
            className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-blue-500/40 bg-blue-500/[0.04] p-5 text-center transition-colors hover:border-blue-500 hover:bg-blue-500/[0.08] sm:col-span-2"
          >
            <FileUp className="h-7 w-7 text-blue-500" />
            <div className="text-sm font-bold text-slate-800 dark:text-white">
              Arrastra archivos o toca para seleccionar varios
            </div>
            <div className="text-xs text-slate-500">
              PDF, JPG, PNG o WEBP (hasta 10 MB c/u). Si el nombre tiene apellido o DNI, se asigna solo.
            </div>
            <input
              type="file"
              multiple
              accept=".pdf,.png,.jpg,.jpeg,.webp"
              className="hidden"
              disabled={uploading}
              onChange={(e) => {
                addFiles(e.target.files);
                e.target.value = '';
              }}
            />
          </label>

          <label className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-emerald-500/40 bg-emerald-500/[0.06] p-5 text-center transition-colors hover:border-emerald-500 hover:bg-emerald-500/[0.1]">
            <Camera className="h-7 w-7 text-emerald-500" />
            <div className="text-sm font-bold text-emerald-700 dark:text-emerald-300">
              Tomar foto con cámara
            </div>
            <div className="text-xs text-slate-500">
              Abre la cámara del celular para escanear DNI o Libreta al instante.
            </div>
            <input
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              disabled={uploading}
              onChange={(e) => {
                addFiles(e.target.files);
                e.target.value = '';
              }}
            />
          </label>
        </div>

        {rows.length > 0 && (
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>{rows.length} archivo{rows.length > 1 ? 's' : ''} en cola</span>
              <button
                type="button"
                disabled={uploading}
                onClick={() => setRows([])}
                className="text-rose-500 hover:underline cursor-pointer"
              >
                Limpiar lista
              </button>
            </div>
            <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
              {rows.map((r) => (
                <div
                  key={r.id}
                  className="grid items-center gap-2 rounded-xl border border-slate-200 bg-white p-2.5 text-xs sm:grid-cols-12 dark:border-slate-800 dark:bg-[#0F172A]"
                >
                  <div className="min-w-0 sm:col-span-4">
                    <div className="truncate font-semibold text-slate-800 dark:text-slate-100" title={r.file.name}>
                      {r.file.name}
                    </div>
                    <div className="text-[10px] text-slate-400">{Math.round(r.file.size / 1024)} KB</div>
                    {r.errorMsg && <div className="text-[10px] text-rose-500">{r.errorMsg}</div>}
                  </div>
                  <div className="sm:col-span-4">
                    <Select
                      value={r.employee_id}
                      disabled={uploading || r.status === 'done'}
                      onChange={(e) =>
                        setRows((prev) => prev.map((x) => (x.id === r.id ? { ...x, employee_id: e.target.value } : x)))
                      }
                      className="w-full text-xs"
                    >
                      <option value="">— Seleccionar trabajador —</option>
                      {employees.map((e) => (
                        <option key={e.id} value={e.id}>
                          {e.nombre} {(e as any).apodo ? `("${(e as any).apodo}") ` : ''}· {e.local}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div className="sm:col-span-3">
                    <Input
                      type="date"
                      value={r.fecha_vencimiento}
                      disabled={uploading || r.status === 'done'}
                      onChange={(e) =>
                        setRows((prev) =>
                          prev.map((x) => (x.id === r.id ? { ...x, fecha_vencimiento: e.target.value } : x))
                        )
                      }
                      className="text-xs"
                    />
                  </div>
                  <div className="flex items-center justify-end gap-1 sm:col-span-1">
                    {r.status === 'done' ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                    ) : r.status === 'error' ? (
                      <AlertTriangle className="h-4 w-4 text-rose-500" />
                    ) : r.status === 'uploading' ? (
                      <Badge variant="primary">...</Badge>
                    ) : (
                      <button
                        type="button"
                        disabled={uploading}
                        onClick={() => setRows((prev) => prev.filter((x) => x.id !== r.id))}
                        className="rounded p-1 text-slate-400 hover:text-rose-500 cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-col-reverse gap-2 border-t border-slate-200 pt-3 sm:flex-row sm:items-center sm:justify-end dark:border-slate-800">
          <Button variant="outline" className="w-full sm:w-auto" onClick={onClose} disabled={uploading}>
            Cerrar
          </Button>
          <Button className="w-full sm:w-auto" onClick={handleUploadAll} disabled={uploading || pendingValid === 0}>
            <Upload className="h-4 w-4" />
            {uploading ? 'Subiendo lote...' : `Subir ${pendingValid} archivo${pendingValid === 1 ? '' : 's'}`}
          </Button>
        </div>
      </div>
    </Drawer>
  );
}

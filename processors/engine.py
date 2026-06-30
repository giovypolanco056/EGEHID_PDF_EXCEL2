# -*- coding: utf-8 -*-
"""
processors/engine.py

Motor de procesamiento por lotes.
Se ejecuta en un hilo separado para no bloquear la UI.
Comunica progreso y resultados mediante callbacks.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime
from typing import Callable, Optional

from processors.factory import get_processor
from processors.generador_excel import obtener_documentos_existentes
from utils.files import collect_pdfs, validate_pdf, safe_output_path
from utils.logger import get_logger

log = get_logger()

_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"


@dataclass
class ProcessResult:
    """Resultado completo de un lote de procesamiento."""
    total: int = 0
    exitosos: int = 0
    omitidos: int = 0        # duplicados no sobreescritos
    fallidos: int = 0
    advertencias: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    excel_path: Optional[Path] = None
    output_dir: Optional[Path] = None


# Tipo del callback de progreso: (actual, total, mensaje)
ProgressCallback = Callable[[int, int, str], None]
# Tipo del callback de duplicado: (nombre_pdf, numero_doc, fecha) → bool
DuplicateCallback = Callable[[str, str, str], bool]


def run_batch(
    type_id: str,
    pdf_paths: list[str],
    output_dir: Optional[str],
    on_progress: ProgressCallback,
    on_duplicate: DuplicateCallback,
    on_done: Callable[[ProcessResult], None],
    on_error: Callable[[str], None],
) -> threading.Thread:
    """
    Lanza el procesamiento en un hilo de fondo.
    Devuelve el Thread iniciado (útil para join si se necesita).
    """
    def _run():
        try:
            result = _process(
                type_id, pdf_paths, output_dir,
                on_progress, on_duplicate,
            )
            on_done(result)
        except Exception as exc:
            log.exception("Error inesperado en el motor de procesamiento")
            on_error(str(exc))

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return t


def _process(
    type_id: str,
    raw_paths: list[str],
    output_dir_raw: Optional[str],
    on_progress: ProgressCallback,
    on_duplicate: DuplicateCallback,
) -> ProcessResult:

    result = ProcessResult()
    processor = get_processor(type_id)

    # Resolver carpeta de salida
    out_dir = Path(output_dir_raw) if output_dir_raw else _OUTPUT_DIR / type_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # Nombre del Excel de salida (con timestamp para no sobreescribir)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_name = f"{type_id}_{ts}.xlsx"
    excel_path = out_dir / excel_name
    result.output_dir = out_dir

    # Recolectar PDFs
    pdfs = collect_pdfs(raw_paths)
    result.total = len(pdfs)
    if not pdfs:
        raise ValueError("No se encontraron archivos PDF en la selección.")

    on_progress(0, result.total, "Validando archivos…")

    # Primera pasada: validar y extraer
    documentos_ok: list[dict] = []
    for i, pdf_path in enumerate(pdfs, 1):
        on_progress(i - 1, result.total, f"Leyendo {pdf_path.name}…")

        ok, err = validate_pdf(pdf_path)
        if not ok:
            msg = f"{pdf_path.name}: {err}"
            result.errores.append(msg)
            result.fallidos += 1
            log.error(msg)
            continue

        try:
            doc = processor.procesar_pdf(
                pdf_path,
                on_warning=lambda w: result.advertencias.append(w),
            )
            documentos_ok.append(doc)
        except Exception as exc:
            msg = f"{pdf_path.name}: {exc}"
            result.errores.append(msg)
            result.fallidos += 1
            log.error(msg, exc_info=True)

    if not documentos_ok:
        raise ValueError(
            "Ningún PDF pudo procesarse correctamente. "
            "Revisa el log para más detalles."
        )

    # Segunda pasada: detectar duplicados vs Excel existente
    on_progress(result.total, result.total, "Verificando duplicados…")

    vistos: set[str] = set(obtener_documentos_existentes(str(excel_path)))
    documentos_finales: list[dict] = []

    for doc in documentos_ok:
        enc  = doc["encabezado"]
        num  = str(enc.get("numero_documento") or "")
        fecha = enc.get("fecha_documento")
        fecha_str = fecha.strftime("%Y-%m-%d") if hasattr(fecha, "strftime") else str(fecha or "")
        clave = f"{num}|{fecha_str}"
        nombre = doc["ruta_pdf"].name

        if clave in vistos:
            sobreescribir = on_duplicate(nombre, num, fecha_str)
            if sobreescribir:
                doc["_sobreescribir"] = True
                documentos_finales.append(doc)
                log.info(f"Sobreescribiendo duplicado: {nombre}")
            else:
                result.omitidos += 1
                log.info(f"Duplicado omitido: {nombre}")
        else:
            vistos.add(clave)
            documentos_finales.append(doc)

    if not documentos_finales:
        raise ValueError(
            "Todos los documentos eran duplicados y fueron omitidos. "
            "No se generó el Excel."
        )

    # Generar Excel
    on_progress(result.total, result.total, "Generando Excel…")
    processor.generar_excel(documentos_finales, str(excel_path))

    result.exitosos = len(documentos_finales) - result.omitidos
    result.excel_path = excel_path
    log.info(
        f"Lote completado — exitosos={result.exitosos} "
        f"omitidos={result.omitidos} fallidos={result.fallidos}"
    )
    return result

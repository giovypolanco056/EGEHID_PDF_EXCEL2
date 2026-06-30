# -*- coding: utf-8 -*-
"""
processors/factory.py

Fábrica de procesadores.
Devuelve el procesador correcto dado un tipo de documento.
Para agregar un nuevo tipo: importar la clase e incluirla en _MAP.
"""

from processors.base import BaseProcessor
from processors.nota_credito import (
    FacturaProcessor,
    NotaCreditoProcessor,
    NotaDebitoProcessor,
    Tipo3Processor,
    Tipo4Processor,
    Tipo5Processor,
    Tipo6Processor,
)

_MAP: dict[str, type[BaseProcessor]] = {
    "factura":      FacturaProcessor,
    "nota_credito": NotaCreditoProcessor,
    "nota_debito":  NotaDebitoProcessor,
    "tipo3":        Tipo3Processor,
    "tipo4":        Tipo4Processor,
    "tipo5":        Tipo5Processor,
    "tipo6":        Tipo6Processor,
}


def get_processor(type_id: str) -> BaseProcessor:
    cls = _MAP.get(type_id)
    if cls is None:
        raise ValueError(f"Tipo de documento desconocido: '{type_id}'")
    return cls()

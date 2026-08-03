#!/usr/bin/env python3
"""
cleanup.py
==========
Dos tareas en una pasada:

  1. Renombra los archivos .py en src/ingest/:
       decomposer.py          → decomposer.py
       diagnostico.py         → diagnostico.py
       hydrator.py            → hydrator.py
       notebook_export.py     → notebook_export.py
       prepare_hydration.py → prepare_hydration.py
       ranker.py              → ranker.py
       renamer.py             → renamer.py
       source_expander.py  → source_expander.py
       validator.py        → validator.py
       build.py                   → (ya tiene nombre correcto, se omite)

  2. Dentro de cada .py renombrado, reemplaza cualquier mención
     a los nombres viejos por los nuevos (comentarios, strings,
     mensajes de consola, referencias a python ANA_xxx.py, etc.)

USO:
    python cleanup.py           # dry-run: muestra qué haría sin tocar nada
    python cleanup.py --apply   # ejecuta los cambios reales

Ejecutar desde dentro de energy-knowledge-base/
"""

import sys
import re
from pathlib import Path

# ─── CONFIGURACIÓN ────────────────────────────────────────────────────────────

DRY_RUN  = "--apply" not in sys.argv
SRC_DIR  = Path("src/ingest")

# Mapa completo: nombre viejo → nombre nuevo
RENAME_MAP = {
    "decomposer.py":            "decomposer.py",
    "diagnostico.py":           "diagnostico.py",
    "hydrator.py":              "hydrator.py",
    "notebook_export.py":       "notebook_export.py",
    "prepare_hydration.py": "prepare_hydration.py",
    "prepare_hydration.py":     "prepare_hydration.py",
    "ranker.py":                "ranker.py",
    "renamer.py":               "renamer.py",
    "source_expander.py":    "source_expander.py",
    "source_expander.py":       "source_expander.py",
    "validator.py":          "validator.py",
    "build.py":              "build.py",
    "setup.py":                     "build.py",
}

# Para reemplazos de contenido: patrón viejo → texto nuevo
# El orden importa: primero los más específicos
CONTENT_REPLACEMENTS = [
    # Referencias con "python " delante (mensajes de consola, docstrings)
    (r"python\s+decomposer\.py",            "python decomposer.py"),
    (r"python\s+diagnostico\.py",           "python diagnostico.py"),
    (r"python\s+hydrator\.py",              "python hydrator.py"),
    (r"python\s+notebook_export\.py",       "python notebook_export.py"),
    (r"python\s+prepare_hydration[^.]*\.py","python prepare_hydration.py"),
    (r"python\s+ranker\.py",                "python ranker.py"),
    (r"python\s+renamer\.py",               "python renamer.py"),
    (r"python\s+source_expander[^.]*\.py",  "python source_expander.py"),
    (r"python\s+validator[^.]*\.py",        "python validator.py"),
    (r"python\s+ANA_setup[^.]*\.py",            "python build.py"),
    (r"python\s+setup\.py",                     "python build.py"),

    # Nombres de archivo solos (en strings, comentarios, docstrings)
    (r"decomposer\.py",            "decomposer.py"),
    (r"diagnostico\.py",           "diagnostico.py"),
    (r"hydrator\.py",              "hydrator.py"),
    (r"notebook_export\.py",       "notebook_export.py"),
    (r"prepare_hydration[^.]*\.py","prepare_hydration.py"),
    (r"ranker\.py",                "ranker.py"),
    (r"renamer\.py",               "renamer.py"),
    (r"source_expander[^.]*\.py",  "source_expander.py"),
    (r"validator[^.]*\.py",        "validator.py"),
    (r"ANA_setup[^.]*\.py",            "build.py"),

    # Nombres sin extensión (por si aparecen así en algún comentario)
    (r"\bANA_decomposer\b",            "decomposer"),
    (r"\bANA_diagnostico\b",           "diagnostico"),
    (r"\bANA_hydrator\b",              "hydrator"),
    (r"\bANA_notebook_export\b",       "notebook_export"),
    (r"\bANA_prepare_hydration\b",     "prepare_hydration"),
    (r"\bANA_ranker\b",                "ranker"),
    (r"\bANA_renamer\b",               "renamer"),
    (r"\bANA_source_expander\b",       "source_expander"),
    (r"\bANA_validator\b",             "validator"),
    (r"\bANA_setup_v3\b",              "build"),
]

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def aplicar_reemplazos(contenido: str) -> tuple[str, list]:
    """
    Aplica todos los reemplazos de contenido.
    Retorna (contenido_nuevo, lista_de_cambios_encontrados).
    """
    cambios = []
    for patron, reemplazo in CONTENT_REPLACEMENTS:
        nuevo, n = re.subn(patron, reemplazo, contenido)
        if n > 0:
            cambios.append(f"    {n}x  '{patron}'  →  '{reemplazo}'")
            contenido = nuevo
    return contenido, cambios


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    modo = "DRY-RUN (sin cambios reales)" if DRY_RUN else "⚡ APLICANDO CAMBIOS"
    print("=" * 65)
    print(f"  cleanup.py — Renombrado + Actualización de referencias")
    print(f"  Modo: {modo}")
    print("=" * 65)

    if DRY_RUN:
        print("\n  💡 Para aplicar: python cleanup.py --apply\n")

    if not SRC_DIR.exists():
        print(f"\n❌ No se encontró: {SRC_DIR}")
        print("   Ejecutá este script desde dentro de energy-knowledge-base/")
        return

    archivos = sorted(SRC_DIR.glob("*.py"))
    if not archivos:
        print(f"\n❌ No hay archivos .py en {SRC_DIR}")
        return

    archivos_renombrados = 0
    archivos_con_cambios = 0
    errores = 0

    for archivo in archivos:
        nombre_viejo = archivo.name
        nombre_nuevo = RENAME_MAP.get(nombre_viejo, nombre_viejo)
        hay_renombre  = nombre_nuevo != nombre_viejo
        ruta_nueva    = archivo.parent / nombre_nuevo

        print(f"\n{'─'*65}")
        if hay_renombre:
            print(f"  📄 {nombre_viejo}  →  {nombre_nuevo}")
        else:
            print(f"  📄 {nombre_viejo}  (nombre ya correcto)")

        # Leer contenido
        try:
            contenido_original = archivo.read_text(encoding="utf-8")
        except Exception as e:
            print(f"  ❌ No se pudo leer: {e}")
            errores += 1
            continue

        # Aplicar reemplazos de contenido
        contenido_nuevo, cambios = aplicar_reemplazos(contenido_original)
        hay_cambios_contenido = contenido_nuevo != contenido_original

        if cambios:
            print(f"  ✏️  Reemplazos en contenido:")
            for c in cambios:
                print(c)
        else:
            print(f"  ✔  Sin referencias antiguas en el contenido")

        if not DRY_RUN:
            # Escribir contenido actualizado en el archivo original
            if hay_cambios_contenido:
                try:
                    archivo.write_text(contenido_nuevo, encoding="utf-8")
                    archivos_con_cambios += 1
                except Exception as e:
                    print(f"  ❌ Error al escribir contenido: {e}")
                    errores += 1
                    continue

            # Renombrar
            if hay_renombre:
                try:
                    if ruta_nueva.exists():
                        print(f"  ⚠️  Destino ya existe, saltando renombre: {nombre_nuevo}")
                    else:
                        archivo.rename(ruta_nueva)
                        archivos_renombrados += 1
                except Exception as e:
                    print(f"  ❌ Error al renombrar: {e}")
                    errores += 1
        else:
            if hay_renombre:
                archivos_renombrados += 1
            if hay_cambios_contenido:
                archivos_con_cambios += 1

    print(f"\n{'='*65}")
    if DRY_RUN:
        print(f"  DRY-RUN completado")
        print(f"  Archivos a renombrar:          {archivos_renombrados}")
        print(f"  Archivos con refs. a actualizar: {archivos_con_cambios}")
        print(f"\n  Ejecutá con --apply para aplicar los cambios reales.")
    else:
        print(f"  ✅ Archivos renombrados:        {archivos_renombrados}")
        print(f"  ✅ Archivos con refs. actualizadas: {archivos_con_cambios}")
        print(f"  ❌ Errores:                     {errores}")
    print(f"{'='*65}\n")


if __name__ == "__main__":
    main()

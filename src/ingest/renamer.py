#!/usr/bin/env python3
"""
ANA Renamer — Renombrado Unívoco de Archivos Existentes
========================================================
Aplica la regla de nombres únicos a toda la estructura ANA_Research_v3/:
  NINGÚN archivo puede llamarse igual que otro en todo el proyecto.
  Cada archivo lleva en su nombre la ruta de sus carpetas padre.

Convención:
  {CAPA}_{categoria}_{subcarpeta}_{NOMBRE_SEMANTICO}.{ext}

Ejemplos ANTES → DESPUÉS:
  1_DISCOVERY/10_Geopolitica_de_la_Energia/ChatGPT/INSTRUCCIONES.md
    → 1_DISCOVERY_10_Geopolitica_de_la_Energia_ChatGPT_INSTRUCCIONES.md

  4_HYDRATION/07_Transicion_Energetica_hydration/Gemini/documento-gemini.md
    → 4_HYDRATION_07_Transicion_Energetica_hydration_Gemini_documento.md

  4_HYDRATION/07_Transicion_Energetica_hydration/DOCUMENTO_FINAL.md
    → 4_HYDRATION_07_Transicion_Energetica_hydration_DOCUMENTO_FINAL.md

  2_VALIDATION/reports/REPORTE_01_Tecnologias_Energeticas.md
    → 2_VALIDATION_reports_REPORTE_01_Tecnologias_Energeticas.md

  PROMPTS/01_DISCOVERY_PROMPT.md
    → PROMPTS_01_DISCOVERY_PROMPT.md

Uso:
  python renamer.py           # dry-run: muestra qué haría
  python renamer.py --apply   # ejecuta el renombrado real
"""

import sys
import re
from pathlib import Path

# ─────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────
BASE_DIR = Path(".")
DRY_RUN  = "--apply" not in sys.argv

# Archivos raíz que NO se tocan (ya son únicos en la raíz)
ROOT_SKIP = {
    "README.md", "ANA_index.json",
    "hydrator.py", "notebook_export.py",
    "prepare_hydration.py", "ranker.py",
    "validator.py", "renamer.py",
    "build.py",
}

# Archivos que NO se renombran en ningún lado
ALWAYS_SKIP = {
    ".gitkeep", ".gitignore", ".DS_Store",
}

# Extensiones binarias que no se renombran
BINARY_EXT = {".zip", ".json", ".png", ".jpg", ".jpeg", ".gif", ".svg"}


# ─────────────────────────────────────────────
# CONSTRUCCIÓN DEL NUEVO NOMBRE
# ─────────────────────────────────────────────
def build_unique_name(file_path: Path) -> str | None:
    """
    Construye el nombre único para un archivo dado su path relativo a BASE_DIR.
    Retorna None si el archivo no necesita renombrarse.
    """
    rel = file_path.relative_to(BASE_DIR)
    parts = list(rel.parts)   # ej: ['1_DISCOVERY', '01_Tecnologias_Energeticas', 'Claude', 'INSTRUCCIONES.md']

    if len(parts) < 2:
        # Archivo en la raíz → no tocar
        return None

    filename  = parts[-1]
    stem      = Path(filename).stem
    ext       = Path(filename).suffix

    if filename in ALWAYS_SKIP:
        return None
    if ext in BINARY_EXT:
        return None

    # Construir prefijo con todas las carpetas padre
    parent_parts = parts[:-1]   # todo menos el filename

    # Limpiar cada parte del path para el nombre:
    # eliminar caracteres que no sean alfanuméricos, guion o punto
    clean_parts = [re.sub(r'[^\w\-]', '_', p) for p in parent_parts]

    # Limpiar el stem del archivo:
    # "documento-gemini" → "documento"   (quitar el sufijo de IA del stem)
    # "respuesta-chatgpt" → "respuesta"
    # "INSTRUCCIONES" → "INSTRUCCIONES"
    # "DOCUMENTO_FINAL" → "DOCUMENTO_FINAL"
    clean_stem = re.sub(
        r'[-_](claude|chatgpt|deepseek|grok|gemini)$',
        '',
        stem,
        flags=re.IGNORECASE
    )

    new_name = "_".join(clean_parts) + "_" + clean_stem + ext
    return new_name


# ─────────────────────────────────────────────
# CARPETAS A PROCESAR
# ─────────────────────────────────────────────
TARGET_DIRS = [
    "1_DISCOVERY",
    "2_VALIDATION/reports",
    "4_HYDRATION",
    "PROMPTS",
]


def collect_renames() -> list[tuple[Path, Path]]:
    """Recorre los directorios objetivo y construye la lista de renombrados."""
    renames = []
    seen_new_names = {}   # new_name → original path (para detectar colisiones)

    for target in TARGET_DIRS:
        target_path = BASE_DIR / target
        if not target_path.exists():
            continue

        for f in sorted(target_path.rglob("*")):
            if not f.is_file():
                continue
            if f.name in ROOT_SKIP or f.name in ALWAYS_SKIP:
                continue
            if f.suffix in BINARY_EXT:
                continue

            new_name = build_unique_name(f)
            if new_name is None:
                continue
            if new_name == f.name:
                continue   # ya tiene el nombre correcto

            new_path = f.parent / new_name

            # Detectar colisión
            if new_name in seen_new_names:
                print(f"  ⚠️  COLISIÓN: '{new_name}' ya asignado a {seen_new_names[new_name]}")
                print(f"             conflicto con: {f}")
                continue

            seen_new_names[new_name] = f
            renames.append((f, new_path))

    return renames


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    mode_label = "DRY-RUN (sin cambios)" if DRY_RUN else "⚡ APLICANDO CAMBIOS REALES"

    print("=" * 70)
    print(f"  ANA Renamer — Nombres Únicos por Ruta")
    print(f"  Modo: {mode_label}")
    print("=" * 70)

    if DRY_RUN:
        print("\n  💡 Para ejecutar de verdad: python renamer.py --apply\n")

    renames = collect_renames()

    if not renames:
        print("\n  ✅ Nada que renombrar — todos los archivos ya tienen nombres únicos.")
        return

    print(f"\n  Archivos a renombrar: {len(renames)}\n")
    print(f"  {'ANTES':<60}  →  DESPUÉS")
    print(f"  {'-'*60}     {'-'*40}")

    errors   = 0
    executed = 0

    for old_path, new_path in renames:
        rel_old = old_path.relative_to(BASE_DIR)
        print(f"  {str(rel_old):<60}  →  {new_path.name}")

        if not DRY_RUN:
            try:
                if new_path.exists():
                    print(f"    ⚠️  DESTINO YA EXISTE — saltando: {new_path.name}")
                    errors += 1
                    continue
                old_path.rename(new_path)
                executed += 1
            except Exception as e:
                print(f"    ❌ ERROR: {e}")
                errors += 1

    print(f"\n{'=' * 70}")
    if DRY_RUN:
        print(f"  DRY-RUN completado — {len(renames)} renombrados pendientes")
        print(f"  Ejecutá con --apply para aplicar los cambios")
    else:
        print(f"  ✅ Renombrados: {executed} | Errores: {errors}")
    print(f"{'=' * 70}\n")


if __name__ == "__main__":
    main()

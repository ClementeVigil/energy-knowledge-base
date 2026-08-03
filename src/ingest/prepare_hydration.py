#!/usr/bin/env python3
"""
ANA Prepare Hydration v3.0
Combina el HYDRATION_PROMPT con el bloque TOP 5 del ranking y genera
un archivo listo para copiar y pegar en cualquier IA.

Uso: python prepare_hydration.py
     (ejecutar desde dentro de ANA_Research_v3/)

Para cada categoría que tenga ranking disponible genera:
    PROMPTS/PROMPTS_{XX}_HYDRATION_PROMPT_READY.md

Ese archivo es el que copiás y pegás directamente en la IA.

Nombres de archivo ÚNICOS:
  Input  ranking:  3_RANKING/3_RANKING_{slug}_ranking.md  (nuevo estándar)
                   {cat_id}_*ranking.md                   (legacy, fallback)
  Output prompt:   PROMPTS/PROMPTS_{cat_id}_HYDRATION_PROMPT_READY.md
"""

import re
from pathlib import Path

# ─────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────
BASE_DIR     = Path(".")
PROMPTS_DIR  = BASE_DIR / "PROMPTS"
RANKING_DIR  = BASE_DIR / "3_RANKING"


# ─────────────────────────────────────────────
# NOMBRES ÚNICOS
# ─────────────────────────────────────────────
def unique_prompt_ready_name(cat_id: str) -> str:
    """
    Nombre único para el prompt de hydration listo para usar.
    Ejemplo: PROMPTS_01_HYDRATION_PROMPT_READY.md
    """
    return f"PROMPTS_{cat_id}_HYDRATION_PROMPT_READY.md"


def find_ranking_file(cat_id: str) -> Path | None:
    """
    Busca el archivo de ranking para una categoría.
    Acepta tanto el nuevo nombre único (3_RANKING_{slug}_ranking.md)
    como el nombre legacy ({cat_id}_*ranking.md).
    """
    # Primero buscar con el nuevo estándar: 3_RANKING_{cat_id}_*_ranking.md
    for f in RANKING_DIR.glob(f"3_RANKING_{cat_id}_*_ranking.md"):
        return f

    # Fallback legacy: {cat_id}_*ranking.md
    for f in RANKING_DIR.glob(f"{cat_id}_*ranking.md"):
        return f

    return None


# ─────────────────────────────────────────────
# EXTRACCIÓN DEL BLOQUE TOP 5
# ─────────────────────────────────────────────
def extract_top5_block(ranking_md: str) -> str:
    """
    Extrae el bloque 'PARA COPIAR EN HYDRATION PROMPT' del ranking.
    Si no encuentra el bloque formateado, extrae los top 5 recursos
    directamente de la tabla de ranking.
    """
    # Buscar bloque explícito generado por el ranker
    match = re.search(
        r'(##.*?PARA COPIAR.*?```.*?```)',
        ranking_md,
        re.DOTALL | re.IGNORECASE
    )
    if match:
        block = match.group(1)
        block = re.sub(r'```', '', block).strip()
        return block

    # Fallback: extraer URLs de la tabla TOP 10 y tomar las 5 primeras
    urls = re.findall(r'\|\s*#?\d+\s*\|[^|]+\|[^|]+\|[^|]+\|[^|]+\|\s*\[([^\]]+)\]\((https?://[^\)]+)\)', ranking_md)
    if not urls:
        urls_plain = re.findall(r'https?://[^\s\)\]"\'\\,]+', ranking_md)
        urls_plain = list(dict.fromkeys(urls_plain))[:5]
        if urls_plain:
            lines = ["## RECURSOS TOP — INCLUIR EN ANÁLISIS", ""]
            for i, url in enumerate(urls_plain, 1):
                lines.append(f"{i}. {url}")
            return "\n".join(lines)
        return ""

    top5 = urls[:5]
    lines = ["## RECURSOS TOP — INCLUIR EN ANÁLISIS", ""]
    for i, (_, url) in enumerate(top5, 1):
        lines.append(f"{i}. {url}")
    return "\n".join(lines)


# ─────────────────────────────────────────────
# COMBINACIÓN DE PROMPT + TOP 5
# ─────────────────────────────────────────────
def build_ready_prompt(hydration_prompt: str, top5_block: str, cat_id: str, cat_name: str) -> str:
    """Combina el hydration prompt con el bloque TOP 5."""
    separator = """
---

## 📌 RECURSOS VALIDADOS PARA ESTE ANÁLISIS

Los siguientes recursos fueron descubiertos por múltiples IAs y validados
automáticamente por el sistema ANA. Úsalos como fuentes primarias del documento.
Podés citarlos, analizarlos y referenciarlos directamente en el texto.

"""
    return hydration_prompt.rstrip() + separator + top5_block + "\n\n---\n*ANA v3.0 | Hydration Ready | " + cat_id + " " + cat_name + "*\n"


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    print("=" * 65)
    print("  ANA Prepare Hydration v3.0")
    print("=" * 65)

    if not PROMPTS_DIR.exists():
        print("\n❌ No se encontró la carpeta PROMPTS/")
        print("   Ejecutá este script desde dentro de ANA_Research_v3/")
        return

    if not RANKING_DIR.exists():
        print("\n❌ No se encontró la carpeta 3_RANKING/")
        print("   Primero ejecutá: python ranker.py")
        return

    hydration_prompts = sorted(PROMPTS_DIR.glob("*_HYDRATION_PROMPT.md"))

    if not hydration_prompts:
        print("\n❌ No se encontraron archivos HYDRATION_PROMPT.md en PROMPTS/")
        return

    generated = 0
    skipped   = 0

    for prompt_path in hydration_prompts:
        filename = prompt_path.stem   # ej: "01_HYDRATION_PROMPT"
        cat_id   = filename.split("_")[0]  # ej: "01"

        # ── BÚSQUEDA COMPATIBLE: nuevo estándar + legacy ──
        ranking_path = find_ranking_file(cat_id)

        if not ranking_path:
            print(f"  ⏭️  [{cat_id}] Sin ranking disponible — saltando")
            skipped += 1
            continue

        hydration_text = prompt_path.read_text(encoding="utf-8")
        ranking_text   = ranking_path.read_text(encoding="utf-8")

        cat_name_match = re.search(r'ANA Ranking Report — (.+)', ranking_text)
        cat_name = cat_name_match.group(1).strip() if cat_name_match else cat_id

        top5_block = extract_top5_block(ranking_text)

        if not top5_block:
            print(f"  ⚠️  [{cat_id}] No se pudo extraer el bloque TOP 5 del ranking")
            skipped += 1
            continue

        ready_prompt = build_ready_prompt(hydration_text, top5_block, cat_id, cat_name)

        # ── NOMBRE ÚNICO para el prompt ready ──
        output_filename = unique_prompt_ready_name(cat_id)
        output_path = PROMPTS_DIR / output_filename
        output_path.write_text(ready_prompt, encoding="utf-8")

        resource_count = len(re.findall(r'^\d+\.', top5_block, re.MULTILINE))

        print(f"  ✅ [{cat_id}] {cat_name:<40} → {resource_count} recursos → {output_filename}")
        generated += 1

    print(f"\n{'=' * 65}")
    if generated == 0:
        print("  ⚠️  No se generó ningún prompt.")
        print("  Verificá que ranker.py haya corrido correctamente.")
    else:
        print(f"  ✅ {generated} prompts listos en PROMPTS/")
        print(f"  ⏭️  {skipped} categorías sin ranking todavía")
        print(f"\n  🚀 PRÓXIMO PASO:")
        print(f"     1. Abrí PROMPTS/PROMPTS_01_HYDRATION_PROMPT_READY.md")
        print(f"     2. Seleccioná todo el contenido (Ctrl+A)")
        print(f"     3. Pegalo en ChatGPT / Claude / Gemini / etc.")
        print(f"     4. Guardá la respuesta en:")
        print(f"        4_HYDRATION/01_Tecnologias_Energeticas_hydration/[IA]/documento.md")
        print(f"     5. Luego corré: python hydrator.py")
    print(f"{'=' * 65}\n")


if __name__ == "__main__":
    main()

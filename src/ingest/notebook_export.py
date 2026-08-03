#!/usr/bin/env python3
"""
ANA Notebook Export v3.0
Toma los documentos finales de 4_HYDRATION/ y los convierte al formato
óptimo para importar en NotebookLM.

Funciones:
  - Limpia y normaliza Markdown
  - Añade metadata visible al inicio del documento
  - Optimiza estructura de títulos para NotebookLM
  - Verifica que links estén bien formateados
  - Genera índice de todos los documentos
  - Produce paquete ZIP listo para NotebookLM

Nombres de archivo ÚNICOS:
  Busca tanto DOCUMENTO_FINAL.md (legacy) como
  4_HYDRATION_*_DOCUMENTO_FINAL.md (nuevo estándar).

Input:  4_HYDRATION/[categoría]_hydration/4_HYDRATION_{cat}_hydration_DOCUMENTO_FINAL.md
Output: 5_NOTEBOOK_READY/5_NOTEBOOK_READY_{categoria}_analysis.md
        5_NOTEBOOK_READY/5_NOTEBOOK_READY_INDEX.md
        5_NOTEBOOK_READY/5_NOTEBOOK_READY_ANA_NotebookLM_Pack.zip

Uso: python notebook_export.py
     (ejecutar desde dentro de ANA_Research_v3/)
"""

import re
import json
import zipfile
from pathlib import Path
from datetime import datetime

# ─────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────
BASE_DIR      = Path(".")
HYDRATION_DIR = BASE_DIR / "4_HYDRATION"
NOTEBOOK_DIR  = BASE_DIR / "5_NOTEBOOK_READY"
NOTEBOOK_DIR.mkdir(parents=True, exist_ok=True)

MIN_WORDS_EXPORT = 1500


# ─────────────────────────────────────────────
# NOMBRES ÚNICOS
# ─────────────────────────────────────────────
def unique_analysis_name(cat_slug: str) -> str:
    """
    Nombre único para el análisis exportado a 5_NOTEBOOK_READY.
    Ejemplo: 5_NOTEBOOK_READY_07_Transicion_Energetica_analysis.md
    """
    return f"5_NOTEBOOK_READY_{cat_slug}_analysis.md"


# ─────────────────────────────────────────────
# BÚSQUEDA DE DOCUMENTO FINAL (compatible legacy + nuevo estándar)
# ─────────────────────────────────────────────
def find_final_doc(cat_hydration_dir: Path) -> Path | None:
    """
    Busca el documento final en una carpeta de hydration.
    Acepta tanto el nombre legacy (DOCUMENTO_FINAL.md) como el
    nombre único nuevo (4_HYDRATION_*_DOCUMENTO_FINAL.md).
    """
    # Preferir el nombre único nuevo
    for f in cat_hydration_dir.glob("4_HYDRATION_*_DOCUMENTO_FINAL.md"):
        return f
    # Fallback legacy
    legacy = cat_hydration_dir / "DOCUMENTO_FINAL.md"
    if legacy.exists():
        return legacy
    return None


# ─────────────────────────────────────────────
# FUNCIONES DE LIMPIEZA MARKDOWN
# ─────────────────────────────────────────────
def strip_yaml_frontmatter(text: str) -> tuple:
    if text.startswith("---"):
        end = text.find("---", 3)
        if end != -1:
            frontmatter = text[3:end].strip()
            body = text[end + 3:].strip()
            return frontmatter, body
    return "", text


def parse_frontmatter(fm_text: str) -> dict:
    meta = {}
    for line in fm_text.split("\n"):
        if ":" in line:
            key, _, val = line.partition(":")
            meta[key.strip()] = val.strip().strip('"')
    return meta


def clean_markdown(text: str) -> str:
    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)
    text = re.sub(r'\n{4,}', '\n\n\n', text)
    text = re.sub(r'^(#{1,4})\s+', lambda m: m.group(1) + ' ', text, flags=re.MULTILINE)
    text = re.sub(r'^[\*\-]\s+', '- ', text, flags=re.MULTILINE)
    text = re.sub(r'\[([^\]]+)\]\(\s*\)', r'\1', text)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    return text.strip()


def normalize_headings(text: str) -> str:
    lines = text.split("\n")
    normalized = []

    heading_levels = []
    for line in lines:
        m = re.match(r'^(#{1,6})\s', line)
        if m:
            heading_levels.append(len(m.group(1)))

    if not heading_levels:
        return text

    min_level = min(heading_levels)
    offset = max(0, min_level - 1)

    for line in lines:
        m = re.match(r'^(#{1,6})\s+(.+)', line)
        if m:
            current_level = len(m.group(1))
            new_level     = max(1, current_level - offset)
            normalized.append('#' * new_level + ' ' + m.group(2))
        else:
            normalized.append(line)

    return "\n".join(normalized)


def build_notebooklm_header(meta: dict, cat_name: str, word_count: int) -> str:
    quality   = meta.get("quality", "N/A")
    words_str = meta.get("words", str(word_count))
    citations = meta.get("citations", "N/A")
    source_ia = meta.get("primary_source", "ANA System")
    generated = meta.get("generated", datetime.now().strftime("%Y-%m-%d"))
    sections  = meta.get("sections", "N/A")

    header = f"""# Análisis Estratégico: {cat_name}

> **Sistema:** ANA Research System v3.0 — Knowledge Synthesis Architecture
> **Generado:** {generated} | **Fuente primaria:** {source_ia}
> **Extensión:** {words_str} palabras | **Citas:** {citations} | **Secciones:** {sections}/8
> **Calidad:** {quality}
> **Uso:** Documento analítico para NotebookLM — Investigación en RRII y Geopolítica Energética

---

"""
    return header


def count_words_approx(text: str) -> int:
    return len(re.findall(r'\b\w+\b', text))


def verify_and_format_links(text: str) -> tuple:
    url_pattern = re.compile(r'https?://[^\s\)\]>"\'\\,]+')
    urls = url_pattern.findall(text)
    unique_urls = list(set(urls))
    return text, unique_urls


# ─────────────────────────────────────────────
# EXPORTACIÓN POR CATEGORÍA
# ─────────────────────────────────────────────
def export_category(final_doc_path: Path) -> dict:
    """Exporta un documento final al formato NotebookLM."""
    text     = final_doc_path.read_text(encoding="utf-8", errors="ignore")
    fm_text, body = strip_yaml_frontmatter(text)
    meta     = parse_frontmatter(fm_text)

    cat_slug = final_doc_path.parent.name.replace("_hydration", "")
    cat_parts = cat_slug.split("_")
    cat_name  = meta.get("title", " ".join(cat_parts[1:]) if len(cat_parts) > 1 else cat_slug)
    cat_name  = cat_name.replace("Análisis Estratégico: ", "")

    word_count = count_words_approx(body)

    if word_count < MIN_WORDS_EXPORT:
        print(f"  ⚠️  {cat_slug}: {word_count} palabras — muy corto para exportar")
        return {"status": "skipped", "reason": "too_short", "words": word_count, "category": cat_name}

    body_clean  = clean_markdown(body)
    body_norm   = normalize_headings(body_clean)
    body_final, urls = verify_and_format_links(body_norm)

    header = build_notebooklm_header(meta, cat_name, word_count)

    references_section = ""
    if urls:
        references_section = "\n\n---\n\n## 📎 Referencias y Links\n\n"
        for i, url in enumerate(sorted(set(urls))[:30], 1):
            references_section += f"{i}. <{url}>\n"

    output = header + body_final + references_section

    # ── NOMBRE ÚNICO para el archivo de análisis exportado ──
    output_filename = unique_analysis_name(cat_slug)
    output_path     = NOTEBOOK_DIR / output_filename
    output_path.write_text(output, encoding="utf-8")

    final_words = count_words_approx(output)
    print(f"  ✅ {cat_slug:<45} → {final_words:>5} palabras → {output_filename}")

    return {
        "status":     "exported",
        "category":   cat_name,
        "slug":       cat_slug,
        "filename":   output_filename,
        "path":       str(output_path),
        "words":      final_words,
        "urls_found": len(urls),
    }


# ─────────────────────────────────────────────
# ÍNDICE Y PAQUETE
# ─────────────────────────────────────────────
def generate_index(exports: list) -> str:
    successful  = [e for e in exports if e["status"] == "exported"]
    total_words = sum(e["words"] for e in successful)

    lines = [
        "# ANA NotebookLM — Índice de Documentos",
        f"**Generado:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**Sistema:** ANA Research System v3.0",
        "",
        f"## Estadísticas",
        f"- Documentos exportados: **{len(successful)}/12**",
        f"- Total de palabras: **{total_words:,}**",
        f"- Promedio por documento: **{total_words // max(len(successful), 1):,} palabras**",
        "",
        "---",
        "",
        "## Documentos disponibles para NotebookLM",
        "",
        "| # | Categoría | Palabras | Archivo |",
        "|---|-----------|----------|---------|",
    ]

    for i, e in enumerate(successful, 1):
        lines.append(f"| {i} | {e['category']} | {e['words']:,} | `{e['filename']}` |")

    lines += [
        "",
        "---",
        "",
        "## Instrucciones de importación en NotebookLM",
        "",
        "1. Abre [NotebookLM](https://notebooklm.google.com)",
        "2. Crea un nuevo Notebook o abre uno existente",
        "3. Haz clic en **+ Add source**",
        "4. Selecciona **Upload file**",
        "5. Importa los archivos `.md` de esta carpeta",
        "6. Recomendación: agrupar documentos temáticamente (máximo 10-15 por Notebook)",
        "",
        "### Grupos de Notebooks sugeridos",
        "",
        "**Notebook 1 — Tecnologías y Mercados**",
        "- 01 Tecnologías Energéticas",
        "- 02 Infraestructura Energética",
        "- 03 Mercados Energéticos",
        "- 06 Finanzas e Inversión",
        "",
        "**Notebook 2 — Geopolítica y Transición**",
        "- 07 Transición Energética",
        "- 10 Geopolítica de la Energía",
        "- 05 Política y Regulación",
        "- 04 Empresas e Industria",
        "",
        "**Notebook 3 — Datos e Innovación**",
        "- 08 Datos Energéticos",
        "- 09 Ecosistema de Innovación",
        "- 11 Expertos y Redes",
        "- 12 Consumo y Demanda",
        "",
        "---",
        "*ANA Research System v3.0 | Exportación para NotebookLM*"
    ]

    return "\n".join(lines)


def create_zip_package(exports: list) -> Path:
    successful = [e for e in exports if e["status"] == "exported"]
    if not successful:
        return None

    # ── NOMBRE ÚNICO para el ZIP ──
    zip_path = NOTEBOOK_DIR / "5_NOTEBOOK_READY_ANA_NotebookLM_Pack.zip"

    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for export in successful:
            doc_path = Path(export["path"])
            if doc_path.exists():
                zf.write(doc_path, doc_path.name)
        index_path = NOTEBOOK_DIR / "5_NOTEBOOK_READY_INDEX.md"
        if index_path.exists():
            zf.write(index_path, "5_NOTEBOOK_READY_INDEX.md")

    return zip_path


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    print("=" * 65)
    print("  ANA Notebook Export v3.0 — NotebookLM Ready Format")
    print("=" * 65)

    if not HYDRATION_DIR.exists():
        print(f"\n❌ No se encontró 4_HYDRATION/")
        print("   Ejecuta primero: python hydrator.py")
        return

    # Buscar documentos finales (nuevo nombre único o legacy)
    hydration_cats = sorted([
        d for d in HYDRATION_DIR.iterdir()
        if d.is_dir() and d.name.endswith("_hydration")
    ])

    final_docs = []
    for cat_dir in hydration_cats:
        doc = find_final_doc(cat_dir)
        if doc:
            final_docs.append(doc)

    if not final_docs:
        print("\n⚠️  No se encontraron documentos finales.")
        print("   Ejecuta primero: python hydrator.py")
        return

    print(f"\n  Documentos encontrados: {len(final_docs)}")
    print(f"\n{'─' * 65}")

    exports = []
    for doc_path in final_docs:
        result = export_category(doc_path)
        exports.append(result)

    # ── NOMBRE ÚNICO para el índice ──
    index_md   = generate_index(exports)
    index_path = NOTEBOOK_DIR / "5_NOTEBOOK_READY_INDEX.md"
    index_path.write_text(index_md, encoding="utf-8")

    zip_path = create_zip_package(exports)

    successful  = [e for e in exports if e["status"] == "exported"]
    total_words = sum(e["words"] for e in successful)

    print(f"\n{'=' * 65}")
    print("  ✅ EXPORTACIÓN COMPLETA")
    print(f"  📁 Directorio: {NOTEBOOK_DIR.resolve()}")
    print(f"  📄 Documentos: {len(successful)}/12")
    print(f"  📝 Palabras totales: {total_words:,}")
    print(f"  📋 Índice: 5_NOTEBOOK_READY_INDEX.md")
    if zip_path and zip_path.exists():
        size_mb = zip_path.stat().st_size / (1024 * 1024)
        print(f"  📦 Paquete ZIP: 5_NOTEBOOK_READY_ANA_NotebookLM_Pack.zip ({size_mb:.1f} MB)")
    print(f"\n  🚀 LISTO PARA IMPORTAR EN NotebookLM")
    print(f"     → Abre notebooklm.google.com")
    print(f"     → Sube los archivos .md de 5_NOTEBOOK_READY/")
    print(f"     → O importa el ZIP completo")
    print(f"{'=' * 65}\n")


if __name__ == "__main__":
    main()

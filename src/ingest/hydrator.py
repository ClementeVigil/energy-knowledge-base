#!/usr/bin/env python3
"""
ANA Hydrator v3.0
Gestiona el proceso de hydration: consolida documentos analíticos
generados por múltiples IAs y produce el documento final para NotebookLM.

Funciones:
  - Detecta documentos de hydration completados por cada IA
  - Evalúa calidad y extensión de cada documento
  - Fusiona y consolida el mejor documento o una síntesis de varios
  - Genera DOCUMENTO_FINAL con nombre único en 4_HYDRATION/[categoría]/
  - Prepara documentos para exportación a 5_NOTEBOOK_READY/

Nombres de archivo ÚNICOS:
  - Documentos de IA: 4_HYDRATION_{cat}_hydration_{IA}_documento.md
  - Documento final: 4_HYDRATION_{cat}_hydration_DOCUMENTO_FINAL.md
  - INSTRUCCIONES:   4_HYDRATION_{cat}_hydration_{IA}_INSTRUCCIONES.md

Input:  4_HYDRATION/[categoría]_hydration/[IA]/documento-[ia].md
        (acepta cualquier nombre .md, ej: documento-gemini.md, documento-chatgpt.md)
Output: 4_HYDRATION/[categoría]_hydration/4_HYDRATION_{cat}_hydration_DOCUMENTO_FINAL.md
        4_HYDRATION/4_HYDRATION_HYDRATION_STATUS.md (resumen de estado)

Uso: python hydrator.py
     (ejecutar desde dentro de ANA_Research_v3/)
"""

import re
import json
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# ─────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────
BASE_DIR       = Path(".")
HYDRATION_DIR  = BASE_DIR / "4_HYDRATION"
NOTEBOOK_DIR   = BASE_DIR / "5_NOTEBOOK_READY"
RANKING_DIR    = BASE_DIR / "3_RANKING"

NOTEBOOK_DIR.mkdir(parents=True, exist_ok=True)

IAS = ["Claude", "ChatGPT", "Deepseek", "Grok", "Gemini"]

# Archivos que nunca son documentos de hydration
IGNORED_FILES = {
    "instrucciones.md",
    "readme.md",
    "documento_final.md",
}

MIN_WORDS      = 3000
OPTIMAL_WORDS  = 5000
MAX_WORDS      = 8000

REQUIRED_SECTIONS = [
    "introducción",
    "panorama",
    "análisis",
    "papers",
    "datasets",
    "actores",
    "geopolítica",
    "conclusiones",
]


# ─────────────────────────────────────────────
# NOMBRES ÚNICOS
# ─────────────────────────────────────────────
def unique_documento_final_name(cat_hydration_dir_name: str) -> str:
    """
    Nombre único para el DOCUMENTO_FINAL de una categoría.
    Ejemplo: 4_HYDRATION_07_Transicion_Energetica_hydration_DOCUMENTO_FINAL.md
    """
    return f"4_HYDRATION_{cat_hydration_dir_name}_DOCUMENTO_FINAL.md"


def unique_ia_documento_name(cat_hydration_dir_name: str, ia: str) -> str:
    """
    Nombre único para el documento de una IA dentro de hydration.
    Ejemplo: 4_HYDRATION_07_Transicion_Energetica_hydration_Gemini_documento.md
    """
    return f"4_HYDRATION_{cat_hydration_dir_name}_{ia}_documento.md"


def unique_instrucciones_name(cat_hydration_dir_name: str, ia: str) -> str:
    """
    Nombre único para las instrucciones de una IA dentro de hydration.
    Ejemplo: 4_HYDRATION_07_Transicion_Energetica_hydration_Gemini_INSTRUCCIONES.md
    """
    return f"4_HYDRATION_{cat_hydration_dir_name}_{ia}_INSTRUCCIONES.md"


# ─────────────────────────────────────────────
# BÚSQUEDA FLEXIBLE DE ARCHIVO DE DOCUMENTO
# ─────────────────────────────────────────────
def find_document_file(ia_dir: Path) -> Path | None:
    """
    Busca el documento de hydration dentro de una carpeta de IA.
    Acepta cualquier .md que no sea un archivo del sistema.
    Ignora también los archivos con nombre único ya generados (INSTRUCCIONES).
    """
    candidates = []
    for f in ia_dir.glob("*.md"):
        name_lower = f.name.lower()
        if name_lower in IGNORED_FILES:
            continue
        # Ignorar archivos de instrucciones (tengan el nombre que tengan)
        if "instrucciones" in name_lower:
            continue
        candidates.append(f)

    if not candidates:
        return None

    if len(candidates) == 1:
        return candidates[0]

    # Si hay varios, priorizar el que tenga "documento" en el nombre
    for f in candidates:
        if "documento" in f.name.lower():
            return f

    # Fallback: el más reciente
    return max(candidates, key=lambda f: f.stat().st_mtime)


def count_words(text: str) -> int:
    return len(re.findall(r'\b\w+\b', text))


def count_citations(text: str) -> int:
    patterns = [
        r'\(\d{4}\)',
        r'\b\w+\s+et al\.',
        r'doi:10\.\S+',
        r'\[\d+\]',
        r'https?://\S+',
    ]
    total = 0
    for p in patterns:
        total += len(re.findall(p, text, re.IGNORECASE))
    return total


def detect_sections(text: str) -> list:
    text_lower = text.lower()
    found = []
    for sec in REQUIRED_SECTIONS:
        if sec in text_lower:
            found.append(sec)
    return found


def count_data_points(text: str) -> int:
    patterns = [
        r'\d+[\.,]?\d*\s*%',
        r'\$\s*\d+',
        r'\d+\s*(GW|MW|TW|TWh|MWh)',
        r'\d{4}\s*[-–]\s*\d{4}',
        r'\d+\s*millones|\d+\s*billion',
    ]
    total = 0
    for p in patterns:
        total += len(re.findall(p, text, re.IGNORECASE))
    return total


def evaluate_document(doc_path: Path) -> dict:
    if doc_path is None or not doc_path.exists():
        return {"status": "missing", "score": 0}

    text      = doc_path.read_text(encoding="utf-8", errors="ignore")
    words     = count_words(text)
    citations = count_citations(text)
    sections  = detect_sections(text)
    data_pts  = count_data_points(text)

    score = 0

    if words >= MIN_WORDS:
        score += 20
    if words >= OPTIMAL_WORDS:
        score += 20
    if words <= MAX_WORDS:
        score += 5

    section_score = len(sections) * 5
    score += section_score

    if citations >= 10:
        score += 15
    elif citations >= 5:
        score += 8

    if data_pts >= 10:
        score += 10
    elif data_pts >= 5:
        score += 5

    if words < 1000:
        score = max(0, score - 30)

    quality = "EXCELENTE" if score >= 80 else \
              "BUENO"      if score >= 60 else \
              "REGULAR"    if score >= 40 else \
              "INSUFICIENTE"

    return {
        "status":           "found",
        "path":             str(doc_path),
        "score":            score,
        "quality":          quality,
        "words":            words,
        "citations":        citations,
        "sections_found":   sections,
        "sections_missing": [s for s in REQUIRED_SECTIONS if s not in sections],
        "data_points":      data_pts,
        "text":             text,
    }


# ─────────────────────────────────────────────
# CONSOLIDACIÓN DE DOCUMENTOS
# ─────────────────────────────────────────────
def select_best_document(evaluations: dict) -> tuple:
    valid = {ia: ev for ia, ev in evaluations.items()
             if ev["status"] == "found" and ev["words"] >= MIN_WORDS}

    if not valid:
        return None, None

    best_ia = max(valid, key=lambda ia: valid[ia]["score"])
    return best_ia, valid[best_ia]


def build_hydration_header(cat_name: str, best_ia: str, evaluation: dict, evaluations: dict) -> str:
    others_summary = []
    for ia, ev in evaluations.items():
        if ia != best_ia and ev["status"] == "found":
            others_summary.append(f"{ia} ({ev['words']} palabras, score: {ev['score']})")

    header = f"""---
title: "Análisis Estratégico: {cat_name}"
system: "ANA Research System v3.0"
layer: "4_HYDRATION → 5_NOTEBOOK_READY"
generated: "{datetime.now().strftime('%Y-%m-%d %H:%M')}"
primary_source: "{best_ia}"
quality: "{evaluation['quality']}"
words: {evaluation['words']}
citations: {evaluation['citations']}
sections: {len(evaluation['sections_found'])}/8
data_points: {evaluation['data_points']}
other_sources_evaluated: {len([e for e in evaluations.values() if e['status'] == 'found']) - 1}
---

"""
    return header


def generate_supplement_section(evaluations: dict, best_ia: str) -> str:
    supplement_lines = [
        "\n\n---\n",
        "## 🔄 Perspectivas Complementarias de Otras IAs\n",
        "*Esta sección agrega hallazgos únicos de otros modelos no incluidos en el documento principal.*\n",
    ]

    added_anything = False
    for ia, ev in evaluations.items():
        if ia == best_ia or ev["status"] != "found":
            continue
        if ev["words"] < 500:
            continue

        text = ev.get("text", "")
        unique_paragraphs = []
        for para in text.split("\n\n"):
            if len(para) > 200 and any(kw in para.lower() for kw in
                                        ["según", "datos muestran", "estudio", "informe",
                                         "research", "análisis", "porcentaje", "%", "GW", "MW"]):
                unique_paragraphs.append(para.strip())

        if unique_paragraphs:
            supplement_lines.append(f"\n### Perspectiva de {ia}\n")
            for para in unique_paragraphs[:2]:
                supplement_lines.append(para + "\n")
            added_anything = True

    if not added_anything:
        return ""

    return "\n".join(supplement_lines)


def consolidate_category(cat_hydration_dir: Path) -> dict:
    """Consolida los documentos de hydration de una categoría."""
    cat_dir_name = cat_hydration_dir.name   # ej: "07_Transicion_Energetica_hydration"
    cat_name     = cat_dir_name.replace("_hydration", "").replace("_", " ")
    evaluations  = {}

    print(f"\n  📖 Evaluando documentos en: {cat_dir_name}")

    for ia in IAS:
        ia_dir   = cat_hydration_dir / ia
        doc_path = find_document_file(ia_dir) if ia_dir.exists() else None
        evaluation = evaluate_document(doc_path) if doc_path else {"status": "missing", "score": 0}
        evaluations[ia] = evaluation

        status_icon = "✅" if evaluation["status"] == "found" else "⏳"
        if evaluation["status"] == "found":
            filename = Path(evaluation["path"]).name
            print(f"     {status_icon} {ia:<10} | {evaluation['words']:>5} palabras | "
                  f"score: {evaluation['score']:>3} | {evaluation['quality']} | {filename}")
        else:
            print(f"     {status_icon} {ia:<10} | pendiente")

    best_ia, best_eval = select_best_document(evaluations)

    if best_ia is None:
        print(f"     ⚠️  Ningún documento cumple el mínimo de {MIN_WORDS} palabras")
        return {
            "category": cat_name,
            "status": "INCOMPLETE",
            "evaluations": {ia: {k: v for k, v in ev.items() if k != "text"}
                           for ia, ev in evaluations.items()}
        }

    header     = build_hydration_header(cat_name, best_ia, best_eval, evaluations)
    body       = best_eval["text"]
    supplement = generate_supplement_section(evaluations, best_ia)

    final_doc = header + body + supplement

    # ── NOMBRE ÚNICO para el documento final ──
    final_filename = unique_documento_final_name(cat_dir_name)
    final_path = cat_hydration_dir / final_filename
    final_path.write_text(final_doc, encoding="utf-8")

    print(f"     💾 {final_filename} → {count_words(final_doc)} palabras totales | fuente: {best_ia}")

    return {
        "category":     cat_name,
        "status":       "COMPLETE",
        "best_ia":      best_ia,
        "best_score":   best_eval["score"],
        "best_quality": best_eval["quality"],
        "final_words":  count_words(final_doc),
        "final_path":   str(final_path),
        "final_filename": final_filename,
        "evaluations":  {ia: {k: v for k, v in ev.items() if k != "text"}
                        for ia, ev in evaluations.items()}
    }


# ─────────────────────────────────────────────
# REPORTE DE ESTADO
# ─────────────────────────────────────────────
def generate_status_report(results: list) -> str:
    complete   = [r for r in results if r["status"] == "COMPLETE"]
    incomplete = [r for r in results if r["status"] == "INCOMPLETE"]

    lines = [
        "# ANA Hydration Status Report",
        f"**Generado:** {datetime.now().isoformat()}",
        "",
        f"## Resumen",
        f"- Categorías completas: **{len(complete)}/12**",
        f"- Categorías incompletas: **{len(incomplete)}/12**",
        "",
        "---",
        "",
        "## ✅ Categorías Completas",
        "",
        "| Categoría | Fuente | Score | Calidad | Palabras | Archivo Final |",
        "|-----------|--------|-------|---------|----------|---------------|",
    ]

    for r in complete:
        lines.append(
            f"| {r['category']} | {r['best_ia']} | {r['best_score']} | {r['best_quality']} | {r['final_words']} | `{r.get('final_filename', 'DOCUMENTO_FINAL.md')}` |"
        )

    if incomplete:
        lines += [
            "",
            "## ⏳ Categorías Incompletas",
            "",
        ]
        for r in incomplete:
            lines.append(f"- **{r['category']}** — Sin documentos que cumplan el mínimo de {MIN_WORDS} palabras")
            for ia, ev in r["evaluations"].items():
                if ev["status"] == "found":
                    lines.append(f"  - {ia}: {ev['words']} palabras (score: {ev['score']})")
                else:
                    lines.append(f"  - {ia}: pendiente")

    lines += [
        "",
        "---",
        f"*Siguiente paso: `python notebook_export.py`*"
    ]

    return "\n".join(lines)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    print("=" * 65)
    print("  ANA Hydrator v3.0 — Document Consolidation")
    print("=" * 65)

    if not HYDRATION_DIR.exists():
        print(f"\n❌ No se encontró el directorio 4_HYDRATION/")
        print("   Ejecuta primero: python build.py")
        return

    hydration_cats = sorted([
        d for d in HYDRATION_DIR.iterdir()
        if d.is_dir() and d.name.endswith("_hydration")
    ])

    if not hydration_cats:
        print("\n⚠️  No se encontraron carpetas de hydration.")
        return

    all_results = []

    for cat_dir in hydration_cats:
        result = consolidate_category(cat_dir)
        all_results.append(result)

    # ── NOMBRE ÚNICO para el status report ──
    status_report = generate_status_report(all_results)
    status_path   = HYDRATION_DIR / "4_HYDRATION_HYDRATION_STATUS.md"
    status_path.write_text(status_report, encoding="utf-8")

    results_json = HYDRATION_DIR / "4_HYDRATION_hydration_results.json"
    results_json.write_text(
        json.dumps(all_results, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    complete_count = sum(1 for r in all_results if r["status"] == "COMPLETE")

    print(f"\n{'=' * 65}")
    print("  ✅ HYDRATION CONSOLIDADA")
    print(f"  📊 Completas: {complete_count}/{len(all_results)}")
    print(f"  📁 Status:   4_HYDRATION_HYDRATION_STATUS.md")
    print(f"  🔜 Siguiente: python notebook_export.py")
    print(f"{'=' * 65}\n")


if __name__ == "__main__":
    main()

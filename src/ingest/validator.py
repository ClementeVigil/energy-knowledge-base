#!/usr/bin/env python3
"""
ANA Validator v3.0
Valida URLs, DOIs y calidad de fuentes en el pipeline ANA v3.

Mejoras sobre v2.1:
  - Busca en 1_DISCOVERY/ (nueva estructura v3)
  - Validación real de DOIs via doi.org
  - Detección de tipo de institución para scoring
  - Reporte por capa del pipeline
  - Exporta recursos_validados.json para ranker.py
  - Compatible con v2 (también busca en directorios numéricos)
  - Nombres de archivo ÚNICOS: incluyen la ruta de carpetas padre

Uso: python validator.py
     (ejecutar desde dentro de ANA_Research_v3/)
"""

import os
import re
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime

# ─────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────
BASE_DIR      = Path(".")
DISCOVERY_DIR = BASE_DIR / "1_DISCOVERY"
VALIDATION_DIR = BASE_DIR / "2_VALIDATION"
REPORTS_DIR   = VALIDATION_DIR / "reports"

REPORTS_DIR.mkdir(parents=True, exist_ok=True)

IAS = ["Claude", "ChatGPT", "Deepseek", "Grok", "Gemini"]

IGNORED_FILES = {"instrucciones.md", "readme.md"}

URL_PATTERN    = re.compile(r'https?://[^\s\)\]>"\'\\,]+')
DOI_PATTERN    = re.compile(r'doi:10\.\S+|https?://doi\.org/10\.\S+', re.IGNORECASE)
SEARCH_PATTERN = re.compile(r'Búsqueda sugerida[:\*\s]+`([^`]+)`', re.IGNORECASE)

# Instituciones de alta calidad para scoring
HIGH_QUALITY_DOMAINS = {
    "iea.org", "irena.org", "eia.gov", "worldbank.org", "imf.org",
    "nature.com", "science.org", "ieee.org", "springer.com", "elsevier.com",
    "arxiv.org", "ssrn.com", "jstor.org", "sciencedirect.com",
    "oxfordacademic.com", "cambridge.org", "mit.edu", "stanford.edu",
    "rmi.org", "chathamhouse.org", "iiss.org", "brookings.edu",
    "bnef.com", "woodmac.com", "mckinsey.com", "weforum.org",
    "ourworldindata.org", "globalenergymonitor.org", "ember-climate.org",
    "nrel.gov", "energy.gov", "doi.org",
}

STATUS_ICONS = {
    "OK":        "✅",
    "REDIRECT":  "⚠️ ",
    "NOT_FOUND": "❌",
    "ERROR":     "🔴",
    "TIMEOUT":   "⏱️ ",
    "SKIPPED":   "⏭️ ",
    "DOI_OK":    "📄✅",
    "DOI_FAIL":  "📄❌",
}


# ─────────────────────────────────────────────
# NOMBRES ÚNICOS
# ─────────────────────────────────────────────
def unique_report_name(cat_dir_name: str) -> str:
    """
    Nombre único para el reporte de validación de una categoría.
    Patrón: 2_VALIDATION_reports_REPORTE_{cat}.md
    """
    return f"2_VALIDATION_reports_REPORTE_{cat_dir_name}.md"


# ─────────────────────────────────────────────
# FUNCIONES DE VALIDACIÓN
# ─────────────────────────────────────────────
def find_response_file(ia_dir: Path):
    """Busca archivo de respuesta en una carpeta de IA."""
    for f in ia_dir.glob("*.md"):
        if f.name.lower() not in IGNORED_FILES and not f.name.upper().startswith("PROMPT"):
            return f
    return None


def check_url(url: str, timeout: int = 10) -> tuple:
    """Verifica si una URL responde correctamente."""
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 ANA-Validator/3.0",
                "Accept": "text/html,application/xhtml+xml,*/*",
            }
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = resp.getcode()
            return ("OK", code) if code == 200 else ("REDIRECT", code)
    except urllib.error.HTTPError as e:
        return ("NOT_FOUND", e.code) if e.code == 404 else ("ERROR", e.code)
    except urllib.error.URLError:
        return ("TIMEOUT", 0)
    except Exception:
        return ("ERROR", 0)


def validate_doi(doi_str: str, timeout: int = 10) -> tuple:
    """Valida un DOI via doi.org."""
    doi_clean = re.sub(r'^doi:', '', doi_str, flags=re.IGNORECASE)
    doi_clean = re.sub(r'^https?://doi\.org/', '', doi_clean)
    url = f"https://doi.org/{doi_clean}"
    status, code = check_url(url, timeout)
    return status, code, url


def is_high_quality_domain(url: str) -> bool:
    """Verifica si la URL pertenece a una institución de alta calidad."""
    try:
        from urllib.parse import urlparse
        domain = urlparse(url).netloc.lower()
        domain = domain.replace("www.", "")
        return any(hq in domain for hq in HIGH_QUALITY_DOMAINS)
    except Exception:
        return False


def extract_resources(content: str) -> dict:
    """Extrae URLs, DOIs y búsquedas de un archivo markdown."""
    urls = list(set(URL_PATTERN.findall(content)))
    doi_urls = [u for u in urls if "doi.org" in u]
    plain_urls = [u for u in urls if "doi.org" not in u]
    dois_text = list(set(DOI_PATTERN.findall(content)))

    return {
        "urls":     plain_urls,
        "doi_urls": doi_urls,
        "dois":     dois_text,
        "searches": list(set(SEARCH_PATTERN.findall(content))),
    }


# ─────────────────────────────────────────────
# VALIDACIÓN POR CATEGORÍA
# ─────────────────────────────────────────────
def validate_category(cat_dir: Path) -> dict:
    """Valida todos los recursos de una categoría del discovery."""
    results = {
        "category":  cat_dir.name,
        "timestamp": datetime.now().isoformat(),
        "ias": {}
    }

    for ia in IAS:
        ia_dir = cat_dir / ia
        if not ia_dir.exists():
            results["ias"][ia] = {"status": "PENDIENTE", "archivo": None, "resources": []}
            continue

        response_file = find_response_file(ia_dir)
        if not response_file:
            results["ias"][ia] = {"status": "PENDIENTE", "archivo": None, "resources": []}
            continue

        content   = response_file.read_text(encoding="utf-8", errors="ignore")
        extracted = extract_resources(content)
        ia_results = []

        print(f"  🔍 {ia:<10} [{response_file.name}] → "
              f"{len(extracted['urls'])} URLs | "
              f"{len(extracted['dois'])} DOIs | "
              f"{len(extracted['doi_urls'])} DOI-URLs")

        for url in extracted["urls"]:
            if len(url) > 500 or " " in url:
                ia_results.append({
                    "url": url, "status": "SKIPPED", "code": 0,
                    "type": "url", "high_quality": False
                })
                continue

            status, code = check_url(url)
            hq = is_high_quality_domain(url)
            icon = STATUS_ICONS.get(status, "❓")
            hq_badge = "⭐" if hq else ""
            print(f"    {icon}{hq_badge} [{code}] {url[:80]}")
            ia_results.append({
                "url": url, "status": status, "code": code,
                "type": "url", "high_quality": hq
            })
            time.sleep(0.3)

        for doi in extracted["dois"]:
            status, code, resolved_url = validate_doi(doi)
            icon = "📄✅" if status == "OK" else "📄❌"
            print(f"    {icon} DOI: {doi[:60]}")
            ia_results.append({
                "url": resolved_url, "status": f"DOI_{status}",
                "code": code, "type": "doi",
                "original_doi": doi, "high_quality": True
            })
            time.sleep(0.4)

        results["ias"][ia] = {
            "status":         "COMPLETADO",
            "archivo":        response_file.name,
            "total_urls":     len(extracted["urls"]),
            "total_dois":     len(extracted["dois"]),
            "total_searches": len(extracted["searches"]),
            "resources":      ia_results,
            "searches":       extracted["searches"],
            "dois":           extracted["dois"],
        }

    return results


# ─────────────────────────────────────────────
# GENERACIÓN DE REPORTES
# ─────────────────────────────────────────────
def generate_markdown_report(results: dict) -> str:
    """Genera reporte Markdown con los resultados de validación."""
    cat = results["category"]
    ts  = results["timestamp"]

    totals = {"OK": 0, "REDIRECT": 0, "NOT_FOUND": 0, "ERROR": 0, "TIMEOUT": 0, "DOI_OK": 0, "DOI_FAIL": 0}
    hq_count = 0
    for ia_data in results["ias"].values():
        for r in ia_data.get("resources", []):
            s = r["status"]
            if s in totals:
                totals[s] += 1
            elif "DOI_OK" in s:
                totals["DOI_OK"] += 1
            elif "DOI_" in s:
                totals["DOI_FAIL"] += 1
            if r.get("high_quality"):
                hq_count += 1

    lines = [
        f"# ANA Validation Report v3.0 — {cat}",
        f"**Generado:** {ts}",
        "",
        "## Resumen Global",
        f"| ✅ OK | ⚠️ Redirect | ❌ No encontrado | 🔴 Error | ⏱️ Timeout | 📄✅ DOI OK | 📄❌ DOI Fail | ⭐ Alta calidad |",
        f"|------|------------|-----------------|---------|----------|-----------|------------|--------------|",
        f"| {totals['OK']} | {totals['REDIRECT']} | {totals['NOT_FOUND']} | {totals['ERROR']} | {totals['TIMEOUT']} | {totals['DOI_OK']} | {totals['DOI_FAIL']} | {hq_count} |",
        "",
        "---",
        "",
    ]

    for ia, data in results["ias"].items():
        lines.append(f"## 🤖 {ia}")

        if data["status"] == "PENDIENTE":
            lines.append("⏳ **Sin respuesta aún.** Guarda el archivo y vuelve a correr.")
            lines.append("")
            continue

        lines.append(f"**Archivo:** `{data['archivo']}`  ")
        lines.append(f"URLs: {data['total_urls']} | DOIs: {data['total_dois']} | Búsquedas sugeridas: {data['total_searches']}")
        lines.append("")

        if data["resources"]:
            lines.append("| Estado | Código | Tipo | ⭐ | URL / DOI |")
            lines.append("|--------|--------|------|---|-----------|")
            for r in data["resources"]:
                icon     = STATUS_ICONS.get(r["status"], "❓")
                url_disp = r["url"][:90] + "..." if len(r["url"]) > 90 else r["url"]
                hq_star  = "⭐" if r.get("high_quality") else ""
                rtype    = r.get("type", "url")
                lines.append(f"| {icon} {r['status']} | {r['code']} | {rtype} | {hq_star} | {url_disp} |")

        if data["searches"]:
            lines.append("")
            lines.append("### 🔎 Búsquedas sugeridas")
            for s in data["searches"]:
                lines.append(f"- `{s}`")

        if data["dois"]:
            lines.append("")
            lines.append("### 📄 DOIs encontrados")
            for d in data["dois"]:
                lines.append(f"- `{d}`")

        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


# ─────────────────────────────────────────────
# EXPORTAR PARA RANKER
# ─────────────────────────────────────────────
def export_for_ranker(all_results: list):
    """Exporta recursos validados en formato optimizado para ranker.py."""
    flat_resources = []

    for cat_result in all_results:
        cat_name = cat_result["category"]
        for ia, data in cat_result["ias"].items():
            if data["status"] != "COMPLETADO":
                continue
            for r in data.get("resources", []):
                flat_resources.append({
                    "category": cat_name,
                    "ia": ia,
                    "url": r["url"],
                    "status": r["status"],
                    "code": r["code"],
                    "type": r.get("type", "url"),
                    "high_quality": r.get("high_quality", False),
                    "original_doi": r.get("original_doi", ""),
                })

    output = {
        "generated": datetime.now().isoformat(),
        "total_resources": len(flat_resources),
        "resources": flat_resources
    }

    export_path = VALIDATION_DIR / "recursos_validados.json"
    export_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n  📦 Exportado para ranker: {export_path.name} ({len(flat_resources)} recursos)")
    return export_path


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    print("=" * 65)
    print("  ANA Validator v3.0")
    print("=" * 65)

    if DISCOVERY_DIR.exists():
        cat_dirs = sorted([d for d in DISCOVERY_DIR.iterdir() if d.is_dir()])
        print(f"\n  Modo: ANA v3 | Buscando en 1_DISCOVERY/")
    else:
        cat_dirs = sorted([
            d for d in BASE_DIR.iterdir()
            if d.is_dir() and d.name[:2].isdigit()
        ])
        print(f"\n  Modo: ANA v2 compatible | Buscando en directorios numéricos")

    if not cat_dirs:
        print("\n❌ No se encontraron carpetas de categorías.")
        print("   Ejecuta este script desde dentro de ANA_Research_v3/")
        return

    found_any   = False
    all_results = []

    for cat_dir in cat_dirs:
        has_response = any(
            find_response_file(cat_dir / ia)
            for ia in IAS
            if (cat_dir / ia).exists()
        )

        if not has_response:
            print(f"⏭️  Saltando {cat_dir.name} — sin respuestas")
            continue

        print(f"\n📁 {cat_dir.name}")
        found_any = True
        results   = validate_category(cat_dir)
        all_results.append(results)

        report_md   = generate_markdown_report(results)
        # ── NOMBRE ÚNICO: incluye la capa y la carpeta de reports ──
        report_filename = unique_report_name(cat_dir.name)
        report_path = REPORTS_DIR / report_filename
        report_path.write_text(report_md, encoding="utf-8")
        print(f"  💾 Reporte: {report_filename}")

    if not found_any:
        print("\n⚠️  No se encontró ningún archivo de respuesta.")
        return

    if all_results:
        index_path = VALIDATION_DIR / "ANA_validation_index.json"
        index_path.write_text(
            json.dumps(all_results, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        export_for_ranker(all_results)

    print(f"\n{'=' * 65}")
    print("  ✅ VALIDACIÓN COMPLETA")
    print(f"  📁 Reportes en: {REPORTS_DIR.resolve()}")
    print(f"  🔜 Siguiente paso: python ranker.py")
    print(f"{'=' * 65}\n")


if __name__ == "__main__":
    main()

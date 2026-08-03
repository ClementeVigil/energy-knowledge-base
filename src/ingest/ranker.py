#!/usr/bin/env python3
"""
ANA Ranker v3.0
Evalúa y rankea los recursos descubiertos por calidad académica y utilidad
para generar documentos analíticos de hydration.

Sistema de scoring:
  DOI presente              → +5
  URL de alta calidad       → +4
  PDF descargable           → +3
  URL activa (OK)           → +3
  Institución reconocida    → +3
  Tipo paper/informe        → +2
  DOI validado exitosamente → +3 (bonus)
  Múltiples IAs coinciden   → +2 por IA adicional (corroboración)

Nombres de archivo ÚNICOS: incluyen prefijo de capa y categoría.

Input:  2_VALIDATION/recursos_validados.json
Output: 3_RANKING/3_RANKING_{categoria}_ranked.json
        3_RANKING/3_RANKING_{categoria}_ranking.md
        3_RANKING/3_RANKING_GLOBAL.md

Uso: python ranker.py
     (ejecutar desde dentro de ANA_Research_v3/)
"""

import json
import re
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from collections import defaultdict

# ─────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────
BASE_DIR       = Path(".")
VALIDATION_DIR = BASE_DIR / "2_VALIDATION"
RANKING_DIR    = BASE_DIR / "3_RANKING"
RANKING_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILE = VALIDATION_DIR / "recursos_validados.json"

INSTITUTION_SCORES = {
    "iea.org": 5, "irena.org": 5, "eia.gov": 5,
    "nature.com": 5, "science.org": 5, "arxiv.org": 4, "ieee.org": 4,
    "springer.com": 4, "elsevier.com": 4, "sciencedirect.com": 4,
    "jstor.org": 4, "cambridge.org": 4, "oxford.ac.uk": 4,
    "oxfordacademic.com": 4, "mit.edu": 5, "stanford.edu": 5,
    "rmi.org": 4, "chathamhouse.org": 4, "brookings.edu": 4,
    "iiss.org": 4, "carnegieendowment.org": 4, "weforum.org": 3,
    "bnef.com": 4, "woodmac.com": 4, "mckinsey.com": 3,
    "lazard.com": 4, "spglobal.com": 3,
    "ourworldindata.org": 4, "globalenergymonitor.org": 4,
    "ember-climate.org": 4, "worldbank.org": 4,
    "nrel.gov": 5, "energy.gov": 4, "ec.europa.eu": 4,
    "doi.org": 3,
    "edu": 2, "ac.uk": 2, "ac.at": 2,
}

PDF_INDICATORS = [".pdf", "/pdf/", "filetype=pdf", "download", "publications"]

PAPER_KEYWORDS = ["doi.org", "arxiv.org", "scholar", "pubmed", "ssrn",
                  "researchgate", "sciencedirect", "ieee.org", "springer",
                  "nature.com", "elsevier"]

REPORT_KEYWORDS = ["report", "publication", "whitepaper", "brief", "analysis",
                   "iea.org", "irena.org", "eia.gov", "rmi.org"]


# ─────────────────────────────────────────────
# NOMBRES ÚNICOS
# ─────────────────────────────────────────────
def unique_ranking_json(slug: str) -> str:
    """Nombre único para el JSON de ranking de una categoría."""
    return f"3_RANKING_{slug}_ranked.json"


def unique_ranking_md(slug: str) -> str:
    """Nombre único para el reporte Markdown de ranking de una categoría."""
    return f"3_RANKING_{slug}_ranking.md"


# ─────────────────────────────────────────────
# FUNCIONES DE SCORING
# ─────────────────────────────────────────────
def get_domain(url: str) -> str:
    try:
        domain = urlparse(url).netloc.lower().replace("www.", "")
        return domain
    except Exception:
        return ""


def score_resource(resource: dict) -> dict:
    url     = resource.get("url", "")
    status  = resource.get("status", "")
    rtype   = resource.get("type", "url")
    hq      = resource.get("high_quality", False)
    doi     = resource.get("original_doi", "")
    domain  = get_domain(url)

    score    = 0
    reasons  = []

    if doi or rtype == "doi" or "doi.org" in url:
        score += 5
        reasons.append("DOI presente (+5)")

    if status == "OK":
        score += 3
        reasons.append("URL activa (+3)")
    elif "REDIRECT" in status:
        score += 1
        reasons.append("Redirect (+1)")

    if "DOI_OK" in status:
        score += 3
        reasons.append("DOI validado (+3)")

    inst_score = 0
    for inst_domain, pts in INSTITUTION_SCORES.items():
        if inst_domain in domain:
            inst_score = pts
            reasons.append(f"Institución reconocida '{inst_domain}' (+{pts})")
            break
    if inst_score == 0 and (".edu" in domain or ".ac." in domain):
        inst_score = 2
        reasons.append("Dominio académico (+2)")
    score += inst_score

    url_lower = url.lower()
    if any(ind in url_lower for ind in PDF_INDICATORS):
        score += 3
        reasons.append("PDF/descarga disponible (+3)")

    if any(kw in url_lower for kw in PAPER_KEYWORDS):
        score += 2
        reasons.append("Paper académico (+2)")
    elif any(kw in url_lower for kw in REPORT_KEYWORDS):
        score += 1
        reasons.append("Informe institucional (+1)")

    if status in ("ERROR", "NOT_FOUND", "TIMEOUT"):
        score -= 2
        reasons.append(f"URL no accesible ({status}) (-2)")

    if status == "SKIPPED":
        score = max(0, score - 3)
        reasons.append("URL omitida (-3)")

    return {
        **resource,
        "score": max(0, score),
        "score_reasons": reasons,
        "domain": domain,
    }


def deduplicate_and_aggregate(resources: list) -> list:
    url_groups = defaultdict(list)
    for r in resources:
        url_key = r["url"].rstrip("/").lower()
        url_groups[url_key].append(r)

    aggregated = []
    for url_key, group in url_groups.items():
        best = max(group, key=lambda x: x.get("score", 0))
        ias_that_found = list(set(r["ia"] for r in group))

        corroboration_bonus = max(0, len(ias_that_found) - 1) * 2
        if corroboration_bonus > 0:
            best = dict(best)
            best["score"] = best.get("score", 0) + corroboration_bonus
            best["score_reasons"] = best.get("score_reasons", []) + [
                f"Corroborado por {len(ias_that_found)} IAs (+{corroboration_bonus})"
            ]

        best["found_by_ias"] = ias_that_found
        best["corroboration_count"] = len(ias_that_found)
        aggregated.append(best)

    return sorted(aggregated, key=lambda x: x.get("score", 0), reverse=True)


# ─────────────────────────────────────────────
# RANKING POR CATEGORÍA
# ─────────────────────────────────────────────
def rank_category(cat_name: str, resources: list) -> dict:
    scored = [score_resource(r) for r in resources]
    ranked = deduplicate_and_aggregate(scored)

    return {
        "category": cat_name,
        "timestamp": datetime.now().isoformat(),
        "total_resources": len(ranked),
        "top_10": ranked[:10],
        "top_5_for_hydration": ranked[:5],
        "all_ranked": ranked,
    }


def generate_ranking_report(ranking: dict) -> str:
    cat   = ranking["category"]
    top10 = ranking["top_10"]

    lines = [
        f"# ANA Ranking Report — {cat}",
        f"**Generado:** {ranking['timestamp']}",
        f"**Total recursos evaluados:** {ranking['total_resources']}",
        "",
        "---",
        "",
        "## 🏆 TOP 10 RECURSOS",
        "",
        "| # | Score | IAs | Estado | Dominio | URL |",
        "|---|-------|-----|--------|---------|-----|",
    ]

    for i, r in enumerate(top10, 1):
        url_disp  = r["url"][:70] + "..." if len(r["url"]) > 70 else r["url"]
        ias_str   = ", ".join(r.get("found_by_ias", [r.get("ia", "?")]))
        medal     = ["🥇", "🥈", "🥉"][i - 1] if i <= 3 else f"#{i}"
        lines.append(
            f"| {medal} | **{r['score']}** | {ias_str} | {r['status']} | {r.get('domain','?')} | [{url_disp}]({r['url']}) |"
        )

    lines += [
        "",
        "---",
        "",
        "## 🎯 TOP 5 PARA HYDRATION",
        "",
        "Estos son los recursos recomendados para incluir en el HYDRATION PROMPT:",
        "",
    ]

    for i, r in enumerate(ranking["top_5_for_hydration"], 1):
        lines.append(f"### {i}. Score: {r['score']} | {r.get('domain','?')}")
        lines.append(f"**URL:** {r['url']}")
        if r.get("original_doi"):
            lines.append(f"**DOI:** {r['original_doi']}")
        lines.append(f"**Encontrado por:** {', '.join(r.get('found_by_ias', [r.get('ia', '?')]))}")
        lines.append(f"**Razones del score:** {' | '.join(r.get('score_reasons', []))}")
        lines.append("")

    lines += [
        "---",
        "",
        "## 📋 BLOQUE PARA COPIAR EN HYDRATION PROMPT",
        "",
        "```",
        "## RECURSOS TOP — INCLUIR EN ANÁLISIS",
        "",
    ]

    for i, r in enumerate(ranking["top_5_for_hydration"], 1):
        lines.append(f"{i}. {r['url']}")
        if r.get("original_doi"):
            lines.append(f"   DOI: {r['original_doi']}")
    lines += ["```", ""]

    return "\n".join(lines)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    print("=" * 65)
    print("  ANA Ranker v3.0 — Quality Scoring & Ranking")
    print("=" * 65)

    if not INPUT_FILE.exists():
        print(f"\n❌ No se encontró: {INPUT_FILE}")
        print("   Primero ejecuta: python validator.py")
        return

    data = json.loads(INPUT_FILE.read_text(encoding="utf-8"))
    resources = data.get("resources", [])

    if not resources:
        print("\n⚠️  No hay recursos para rankear.")
        return

    print(f"\n  Recursos a evaluar: {len(resources)}")

    by_category = defaultdict(list)
    for r in resources:
        by_category[r["category"]].append(r)

    all_rankings = []
    global_top = []

    for cat_name, cat_resources in sorted(by_category.items()):
        print(f"\n📊 Rankeando: {cat_name} ({len(cat_resources)} recursos)")
        ranking = rank_category(cat_name, cat_resources)
        all_rankings.append(ranking)
        global_top.extend(ranking["top_5_for_hydration"])

        slug = cat_name.replace(" ", "_").replace("/", "-")

        # ── NOMBRES ÚNICOS: prefijo 3_RANKING_ ──
        json_out = RANKING_DIR / unique_ranking_json(slug)
        json_out.write_text(
            json.dumps(ranking, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        md_out = RANKING_DIR / unique_ranking_md(slug)
        md_out.write_text(generate_ranking_report(ranking), encoding="utf-8")

        top1 = ranking["top_5_for_hydration"][0] if ranking["top_5_for_hydration"] else None
        if top1:
            print(f"  🥇 Top recurso: score={top1['score']} | {top1.get('domain','?')}")
        print(f"  💾 {unique_ranking_md(slug)}")

    global_top_sorted = sorted(global_top, key=lambda x: x.get("score", 0), reverse=True)

    global_report_lines = [
        "# ANA Ranking Global — Mejores recursos por categoría",
        f"**Generado:** {datetime.now().isoformat()}",
        "",
        "| Ranking | Score | Categoría | Dominio | URL |",
        "|---------|-------|-----------|---------|-----|",
    ]
    for i, r in enumerate(global_top_sorted[:20], 1):
        url_disp = r["url"][:60] + "..." if len(r["url"]) > 60 else r["url"]
        global_report_lines.append(
            f"| #{i} | **{r['score']}** | {r['category']} | {r.get('domain','?')} | [{url_disp}]({r['url']}) |"
        )

    # ── NOMBRE ÚNICO para el ranking global ──
    global_md = RANKING_DIR / "3_RANKING_GLOBAL.md"
    global_md.write_text("\n".join(global_report_lines), encoding="utf-8")

    print(f"\n{'=' * 65}")
    print("  ✅ RANKING COMPLETO")
    print(f"  📁 Rankings en: {RANKING_DIR.resolve()}")
    print(f"  🔜 Siguiente paso: ejecutar HYDRATION prompts con los top recursos")
    print(f"  🔜 Luego: python notebook_export.py")
    print(f"{'=' * 65}\n")


if __name__ == "__main__":
    main()

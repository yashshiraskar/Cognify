"""Blind evaluation output normalizer, rubric freeze checker, and score aggregator.

Strictly removes ALL system-identifying metadata from blind scoring outputs:
- No agent names, contributions, or role descriptions
- No conflict / disagreement sections (which reveal multi-agent architecture)
- No model names, provider info, cost, latency, or timing
- No internal graph/workflow metadata (revision_count, execution_log, degraded, errors)
- No baseline/graph labels
- No computed confidence score (omitted per Section 12 Clarifications)

Both baseline and graph undergo identical verifier post-processing before rendering.
System identity mappings are stored ONLY in a separate mapping file.
"""

import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

from app.schemas.report import DecisionReport

LEAKAGE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("multi_agent_term", re.compile(r"\b(multi[- ]agent|langgraph|sub[- ]agent)\b", re.I)),
    (
        "agent_role_term",
        re.compile(
            r"\b(devil'?s advocate|devils_advocate|planner node|judge ruling|strategist output)\b",
            re.I,
        ),
    ),
    (
        "baseline_term",
        re.compile(r"\b(single[- ]prompt|single[- ]pass|baseline model|baseline output)\b", re.I),
    ),
    (
        "model_or_provider",
        re.compile(
            r"\b(gemini|google genai|openai|anthropic|gpt-\d|claude)\b",
            re.I,
        ),
    ),
    (
        "internal_metadata",
        re.compile(
            r"\b(revision_count|revision round|execution_log|cost_usd|latency_ms|workflow graph)\b",
            re.I,
        ),
    ),
)

BLIND_SECTION_ORDER: tuple[str, ...] = (
    "summary",
    "recommendation",
    "rationale",
    "options",
    "claims",
    "assumptions",
    "risks_and_opportunities",
    "would_change_if",
    "limitations",
    "missing_evidence",
    "sources",
)


def compute_rubric_sha256(rubric_path: Path) -> str:
    content = rubric_path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()


def verify_rubric_frozen(rubric_path: Path, lock_path: Path) -> str:
    """Verify frozen rubric matches its recorded SHA-256 lock file."""
    current = compute_rubric_sha256(rubric_path)
    if not lock_path.exists():
        raise FileNotFoundError(f"Missing rubric freeze lock file: {lock_path}")
    expected = lock_path.read_text(encoding="utf-8").strip().split()[0]
    if current != expected:
        raise ValueError(
            f"Frozen rubric '{rubric_path.name}' was modified! "
            f"Expected sha256={expected}, got {current}."
        )
    return current


def normalize_for_blind_scoring(report: DecisionReport) -> dict[str, Any]:
    """Convert any post-processed DecisionReport into an identical anonymous format."""
    options = [
        {
            "id": o.id,
            "title": o.title,
            "summary": o.summary,
            "pros": list(o.pros),
            "cons": list(o.cons),
            "reversibility": o.reversibility,
            "time_horizon": o.time_horizon,
            "estimated_effort": o.estimated_effort,
            "source_ids": list(o.source_ids),
        }
        for o in sorted(report.options, key=lambda x: x.id)
    ]
    claims = [
        {
            "id": c.id,
            "text": c.text,
            "claim_type": c.claim_type,
            "source_ids": list(c.source_ids),
            "is_key_claim": c.is_key_claim,
        }
        for c in sorted(report.claims, key=lambda x: x.id)
    ]
    assumptions = [
        {
            "id": a.id,
            "text": a.text,
            "impact_if_wrong": a.impact_if_wrong,
            "severity": a.severity,
        }
        for a in sorted(report.assumptions, key=lambda x: x.id)
    ]
    risks = [
        {
            "id": r.id,
            "kind": r.kind,
            "title": r.title,
            "description": r.description,
            "severity": r.severity,
            "mitigation": r.mitigation,
        }
        for r in sorted(report.risks_and_opportunities, key=lambda x: x.id)
    ]
    sources = [
        {
            "source_id": s.source_id,
            "title": s.title,
            "excerpt": s.excerpt,
            "is_synthetic": s.is_synthetic,
        }
        for s in sorted(report.sources, key=lambda x: x.source_id)
    ]
    return {
        "summary": report.summary,
        "recommendation": report.recommendation,
        "rationale": report.rationale,
        "options": options,
        "claims": claims,
        "assumptions": assumptions,
        "risks_and_opportunities": risks,
        "would_change_if": list(report.would_change_if),
        "limitations": list(report.limitations),
        "missing_evidence": list(report.missing_evidence),
        "sources": sources,
    }


def build_blind_packet(
    *,
    case_reports: list[dict[str, Any]],
    seed: int = 20261228,
) -> tuple[dict[str, Any], dict[str, dict[str, str]]]:
    """Shuffle baseline/graph outputs per case reproducibly.

    Returns `(blind_packet, secret_mapping)` which MUST be written separately.
    """
    rng = random.Random(seed)
    blind_cases: list[dict[str, Any]] = []
    mapping: dict[str, dict[str, str]] = {}

    for entry in case_reports:
        case_id = entry["case_id"]
        pair = [
            ("baseline", normalize_for_blind_scoring(entry["baseline_report"])),
            ("graph", normalize_for_blind_scoring(entry["graph_report"])),
        ]
        rng.shuffle(pair)
        (first_sys, first_doc), (second_sys, second_doc) = pair

        mapping[case_id] = {"A": first_sys, "B": second_sys}
        blind_cases.append(
            {
                "case_id": case_id,
                "question": entry["question"],
                "context": entry.get("context", ""),
                "constraints": entry.get("constraints", []),
                "outputs": {
                    "A": first_doc,
                    "B": second_doc,
                },
            }
        )

    blind_packet = {
        "packet_version": "blind_v1",
        "section_order": list(BLIND_SECTION_ORDER),
        "cases": blind_cases,
    }
    return blind_packet, mapping


def render_blind_markdown(blind_packet: dict[str, Any]) -> str:
    """Render clean human-readable blind scoring packet without system clues."""
    lines = ["# Cognify Blind Scoring Packet", ""]
    for case in blind_packet["cases"]:
        lines.append(f"## {case['case_id']}")
        lines.append(f"**Question:** {case['question']}")
        if case.get("context"):
            lines.append(f"**Context:** {case['context']}")
        lines.append("")
        for label in ("A", "B"):
            doc = case["outputs"][label]
            lines.append(f"### Output {label}")
            lines.append(f"**Summary:** {doc['summary']}")
            lines.append(f"**Recommendation:** {doc['recommendation']}")
            lines.append(f"**Rationale:** {doc['rationale']}")
            lines.append("**Options:**")
            for opt in doc["options"]:
                cites = f" [{', '.join(opt['source_ids'])}]" if opt["source_ids"] else ""
                lines.append(f"- {opt['title']}{cites}: {opt['summary']}")
            lines.append("**Claims:**")
            for c in doc["claims"]:
                cites = f" [{', '.join(c['source_ids'])}]" if c["source_ids"] else ""
                key = " (key)" if c["is_key_claim"] else ""
                lines.append(f"- ({c['claim_type']}{key}) {c['text']}{cites}")
            lines.append("**Assumptions:**")
            for a in doc["assumptions"]:
                lines.append(f"- [{a['severity']}] {a['text']} (If wrong: {a['impact_if_wrong']})")
            lines.append("**Risks & Opportunities:**")
            for r in doc["risks_and_opportunities"]:
                lines.append(f"- [{r['kind']}/{r['severity']}] {r['title']}: {r['description']}")
            lines.append("**What Would Change This Recommendation:**")
            for item in doc["would_change_if"]:
                lines.append(f"- {item}")
            lines.append("**Limitations:**")
            for item in doc["limitations"]:
                lines.append(f"- {item}")
            lines.append("**Missing Evidence:**")
            for item in doc["missing_evidence"]:
                lines.append(f"- {item}")
            lines.append("**Sources:**")
            if doc["sources"]:
                for s in doc["sources"]:
                    tag = " [SYNTHETIC]" if s["is_synthetic"] else ""
                    lines.append(f"- [{s['source_id']}]{tag} {s['title']}: {s['excerpt']}")
            else:
                lines.append("- None.")
            lines.append("")
    return "\n".join(lines)


def aggregate_blind_scores(
    *,
    case_scores: list[dict[str, dict[str, int]]],
    mapping: dict[str, dict[str, str]],
    raw_invented_by_case: dict[str, dict[str, int]] | None = None,
) -> dict[str, Any]:
    """Unblind user 1-5 scores and compute honest Phase 2 gate metrics."""
    dimensions = ("risk_coverage", "assumption_handling", "citation_integrity")
    totals: dict[str, Any] = {"case_count": len(case_scores), "dimensions": {}}

    for dim in dimensions:
        base_vals: list[int] = []
        graph_vals: list[int] = []
        wins = ties = losses = baseline_fives = 0

        for row in case_scores:
            cid = row["case_id"]
            label_to_sys = mapping[cid]
            sys_to_score = {
                label_to_sys["A"]: row["A"][dim],
                label_to_sys["B"]: row["B"][dim],
            }
            b_score = sys_to_score["baseline"]
            g_score = sys_to_score["graph"]
            base_vals.append(b_score)
            graph_vals.append(g_score)
            if b_score == 5:
                baseline_fives += 1
            if g_score > b_score:
                wins += 1
            elif g_score == b_score:
                ties += 1
            else:
                losses += 1

        totals["dimensions"][dim] = {
            "baseline_mean": round(sum(base_vals) / len(base_vals), 3) if base_vals else 0.0,
            "graph_mean": round(sum(graph_vals) / len(graph_vals), 3) if graph_vals else 0.0,
            "graph_wins": wins,
            "ties": ties,
            "graph_losses": losses,
            "baseline_score_5_count": baseline_fives,
            "winnable_cases": len(base_vals) - baseline_fives,
        }

    baseline_invented = 0
    graph_invented = 0
    for counts in (raw_invented_by_case or {}).values():
        baseline_invented += counts.get("baseline", 0)
        graph_invented += counts.get("graph", 0)

    totals["raw_invented_citations"] = {
        "baseline_total": baseline_invented,
        "graph_total": graph_invented,
    }
    totals["gate_status"] = (
        "PASS"
        if (
            totals["dimensions"]["risk_coverage"]["graph_wins"] >= 7
            and totals["dimensions"]["assumption_handling"]["graph_wins"] >= 7
            and baseline_invented == 0
            and graph_invented == 0
        )
        else "NOT_MET"
    )
    return totals


def _iter_strings(obj: Any, path: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(obj, str):
        found.append((path, obj))
    elif isinstance(obj, dict):
        for key, value in obj.items():
            found.extend(_iter_strings(value, f"{path}.{key}" if path else str(key)))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(_iter_strings(item, f"{path}[{idx}]"))
    return found


def audit_blind_leakage(blind_packet: dict[str, Any]) -> list[dict[str, str]]:
    """Flag potential architecture-identifying phrases in blind free-text fields.

    Does NOT delete or modify content — flags entries strictly for human review.
    """
    findings: list[dict[str, str]] = []
    for case in blind_packet.get("cases", []):
        cid = case["case_id"]
        for label in ("A", "B"):
            doc = case["outputs"][label]
            for field_path, text in _iter_strings(doc):
                # Skip source excerpts which are shared identically by both systems.
                if field_path.startswith("sources"):
                    continue
                for rule_name, pattern in LEAKAGE_PATTERNS:
                    match = pattern.search(text)
                    if match:
                        findings.append(
                            {
                                "case_id": cid,
                                "output_label": label,
                                "field": field_path,
                                "rule": rule_name,
                                "matched_term": match.group(0),
                            }
                        )
    return findings


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True), encoding="utf-8")

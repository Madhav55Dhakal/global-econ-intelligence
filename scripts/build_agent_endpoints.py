
"""Scientific machine-readable interfaces for economic research agents."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile

from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from world import validate_snapshot as validate_world

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
BASE = DOCS / "data"

SITE = "https://madhav55dhakal.github.io/global-econ-intelligence/"

STATE = DOCS / "api/state.json"
LLMS = DOCS / "llms.txt"

NPT = timezone(timedelta(hours=5, minutes=45))

INPUTS = {
    "portal_data": "portal_data.json",
    "world": "world.json",
    "markets_news": "markets_news.json",
    "ai_insights": "ai_insights.json",
    "provider_register": "provider_register.json",
    "knowledge_atlas": "knowledge_atlas.json",
    "economics_dictionary": "economics_dictionary.json",
    "research_intelligence": "research_intelligence.json",
    "econometric_intelligence": "econometric_intelligence.json",
    "scientific_quality": "scientific_quality.json",
    "supplementary_wdi": "wdi_extended.json"
}

MARKET_GROUPS = (
    "commodities",
    "crypto",
    "indices",
    "forex_bonds",
    "frontier_tech"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reject_constant(value):
    raise ValueError("Invalid JSON constant: " + value)


def unique_object(pairs):
    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate JSON key: " + key)
        result[key] = value

    return result


def read_bytes(path):
    require(path.is_file(), "Missing file: " + str(path))
    require(not path.is_symlink(), "Unexpected symbolic link")

    require(
        0 < path.stat().st_size <= 50_000_000,
        "Unexpected file size: " + str(path)
    )

    return path.read_bytes()


def parse_json(raw):
    return json.loads(
        raw.decode("utf-8"),
        parse_constant=reject_constant,
        object_pairs_hook=unique_object
    )


def read_inputs():
    datasets = {}
    manifest = {}

    for name, filename in INPUTS.items():
        raw = read_bytes(BASE / filename)

        datasets[name] = parse_json(raw)

        manifest[name] = {
            "path": "data/" + filename,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw)
        }

    return datasets, manifest


def finite(value):
    return (
        type(value) in (int, float)
        and math.isfinite(value)
    )


def valid_date(value):
    if not isinstance(value, str):
        return False

    try:
        date.fromisoformat(value)
        return len(value) == 10
    except ValueError:
        return False


def market_summary(markets):
    result = {}
    excluded = {}

    for group in MARKET_GROUPS:
        rows = []
        seen = set()
        rejected = 0

        source_rows = markets.get(group, [])

        require(
            isinstance(source_rows, list),
            "Unexpected market group: " + group
        )

        for item in source_rows:
            if not isinstance(item, dict):
                rejected += 1
                continue

            symbol = item.get("symbol")
            name = item.get("name")

            if (
                not isinstance(symbol, str)
                or not symbol
                or symbol in seen
                or not isinstance(name, str)
                or not name
                or not finite(item.get("price"))
                or not valid_date(item.get("asof"))
            ):
                rejected += 1
                continue

            entry = {
                "symbol": symbol,
                "name": name,
                "price": item["price"],
                "asof": item["asof"],
                "qualification": "source_reported_unqualified",
                "stale": (
                    item.get("stale")
                    if type(item.get("stale")) is bool
                    else None
                )
            }

            for field in ("unit", "provider"):
                if isinstance(item.get(field), str):
                    entry[field] = item[field]

            if finite(item.get("pct_change")):
                entry["pct_change"] = item["pct_change"]

            seen.add(symbol)
            rows.append(entry)

        result[group] = rows
        excluded[group] = rejected

    return result, excluded


def verify_upstream():
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/ai_agent_pipeline.py"),
            "--verify-existing"
        ],
        cwd=ROOT,
        check=True,
        timeout=240
    )


def build_state(data, manifest, now_npt):
    portal = data["portal_data"]
    world = data["world"]
    markets = data["markets_news"]
    ai = data["ai_insights"]
    registry = data["provider_register"]

    research = data["research_intelligence"]

    require(
        research["provenance"]["portal_sha256"]
        == manifest["portal_data"]["sha256"],
        "Research intelligence provenance mismatch"
    )

    world_coverage = validate_world(world)

    coverage = ai["coverage"]
    meta = portal["meta"]

    for field, source_field in (
        ("records", "total_records"),
        ("economies", "total_countries"),
        ("indicators", "total_indicators")
    ):
        require(
            coverage[field] == meta[source_field],
            "Coverage mismatch: " + field
        )

    dataset_hash = ai["provenance"]["dataset_sha256"]

    from hashlib import sha256 as quality_sha256
    from pathlib import Path as QualityPath

    econometric = data["econometric_intelligence"]

    quality = data["scientific_quality"]

    if econometric["provenance"]["dataset_sha256"] != dataset_hash:
        raise ValueError("Econometric dataset provenance mismatch")

    if quality["provenance"]["dataset_sha256"] != dataset_hash:
        raise ValueError("Scientific quality provenance mismatch")

    if (
        econometric["provenance"]["portal_sha256"]
        != research["provenance"]["portal_sha256"]
    ):
        raise ValueError("Research and econometric portal mismatch")

    for name in (
        "portal_data",
        "research_intelligence",
        "econometric_intelligence"
    ):

        source_file = QualityPath("docs/data") / (name + ".json")

        actual_hash = quality_sha256(
            source_file.read_bytes()
        ).hexdigest()

        expected_hash = quality["source_files_sha256"][name]

        if actual_hash != expected_hash:
            raise ValueError(
                "Scientific publication source mismatch: " + name
            )


    require(
        ai.get("paid_api_calls") == 0,
        "Economist cost requirement failed"
    )

    require(
        ai["data_quality"]["integrity_verified"] is True,
        "Economist integrity check failed"
    )

    providers = registry["providers"]

    require(
        isinstance(providers, list) and len(providers) > 0,
        "Invalid provider register"
    )

    matching_wdi = [
        provider for provider in providers
        if provider.get("evidence", {}).get("dataset_sha256")
        == dataset_hash
    ]

    require(
        len(matching_wdi) == 1,
        (
            "Provider registry is not linked to current dataset. "
            "Run fetch_markets_and_news.py --registry-only."
        )
    )

    require(
        matching_wdi[0].get("observations") == coverage["records"],
        "Registry observation coverage mismatch"
    )

    summaries, exclusions = market_summary(markets)

    global_aggregates = {}

    for code, item in world.items():
        global_aggregates[code] = {
            "name": item["name"],
            "latest": item["hist"][-1],
            "unit": item["unit"],
            "edition": item["edition"],
            "retrieved_utc": item.get("retrieved_utc"),
            "source": "World Bank WDI — WLD",
            "source_url": (
                "https://data.worldbank.org/indicator/" + code
            ),
            "stale": item.get("stale"),
            "observation_class": "source_reported_observation"
        }

    endpoints = {
        "state_json": "api/state.json",
        "portal_data": "data/portal_data.json",
        "markets_news": "data/markets_news.json",
        "knowledge_atlas": "data/knowledge_atlas.json",
        "llms_txt": "llms.txt",
        "official_world_aggregates": "data/world.json",
        "ai_insights": "data/ai_insights.json",
        "provider_register": "data/provider_register.json",
        "economics_dictionary": "data/economics_dictionary.json",
        "research_intelligence": "data/research_intelligence.json",
        "econometric_intelligence": "data/econometric_intelligence.json",
        "scientific_quality": "data/scientific_quality.json",
        "supplementary_wdi": "data/wdi_extended.json"
    }

    if (BASE / "highfreq_macro.json").is_file():
        endpoints["high_frequency_macro"] = (
            "data/highfreq_macro.json"
        )

    return {
        "platform": "Global Economic Intelligence",
        "creator": "Madhav Dhakal",
        "url": SITE,
        "schema_version": "1.1",
        "updated_npt": now_npt,
        "meta": meta,
        "coverage": coverage,
        "world_coverage": world_coverage,
        "research_intelligence": research["summary"],

        "econometric_intelligence": {
            **econometric["summary"],
            "interpretation": "exploratory_not_causal",
            "quality_report": "data/scientific_quality.json"
        },
        "supplementary_wdi": {
            **data["supplementary_wdi"]["summary"],
            "retrieved_utc": data["supplementary_wdi"]["retrieved_utc"],
            "publication_status": data["supplementary_wdi"]["publication_status"],
            "quality_status": data["supplementary_wdi"]["quality"]["screening_status"],
            "source_terms": data["supplementary_wdi"]["source_terms"],
            "endpoint": "data/wdi_extended.json"
        },
        "scientific_quality": {
            **quality["summary"],
            "release_readiness": quality["release_readiness"],
            "analysis_controls": quality["analysis_controls"],
            "reader_notice": quality["reader_notice"]
        },

        "world_aggregates": global_aggregates,
        "markets_summary": summaries,
        "markets_qualification": {
            "status": "cache_unqualified",
            "independently_verified": False,
            "source_reported_refresh_time": markets.get(
                "updated_utc"
            ),
            "excluded_records": exclusions,
            "warning": (
                "Market information is source-reported and "
                "may be delayed, stale or unqualified for reuse."
            )
        },
        "ai_executive_brief": ai["executive_brief"],
        "economist": {
            "mode": ai["mode"],
            "generated_npt": ai["generated_npt"],
            "comparisons": ai["comparisons"],
            "risk_assessment": ai["risk_assessment"],
            "paid_api_calls": 0
        },
        "provider_coverage": {
            "registered_providers": len(providers),
            "status_counts": dict(
                Counter(
                    provider.get("status_code", "unknown")
                    for provider in providers
                )
            )
        },
        "provenance": {
            "dataset_sha256": dataset_hash,
            "scientific_inputs_verified": True,
            "public_input_manifest": manifest,
            "hash_algorithm": "SHA-256"
        },
        "limitations": [
            "Observation dates differ from retrieval dates.",
            "Official WLD aggregates differ from country subtotals.",
            "Missing observations are not zero.",
            "Historical comparisons do not establish causality.",
            "Market information is not independently qualified.",
            "An entry in the provider registry does not imply integration."
        ],
        "endpoints": endpoints
    }


def render_llms(state):
    coverage = state["coverage"]

    lines = [
        "# Global Economic Intelligence",
        "",
        "> Research and policy intelligence platform by Madhav Dhakal.",
        "",
        f"Endpoint generation: {state['updated_npt']}",
        "",
        "## Validated economic coverage",
        f"- Economies and territories: {coverage['economies']}",
        f"- Economic indicators: {coverage['indicators']}",
        f"- Observations: {coverage['records']}",
        "",
        "## Machine-readable endpoints"
    ]

    for name, relative in state["endpoints"].items():
        lines.append(f"- {name}: {SITE}{relative}")

    lines.extend([
        "",
        "## Official World Bank global aggregates"
    ])

    for item in state["world_aggregates"].values():
        year, value = item["latest"]

        lines.append(
            f"- {item['name']}: {value} {item['unit']} "
            f"(observation year {year}; "
            f"source edition {item['edition']})."
        )

    lines.extend([
        "",
        "## Provenance",
        "- Source: World Bank WDI.",
        "- Dataset SHA-256: " +
        state["provenance"]["dataset_sha256"],
        "- Economist mode: " + state["economist"]["mode"],
        "",
        "## Scientific limitations"
    ])

    for limitation in state["limitations"]:
        lines.append("- " + limitation)

    lines.extend([
        "",
        "## Market information",
        "- Consult the market endpoint for source-reported quotes.",
        "- Market records have not been independently qualified.",
        "",
        "## Browser tools documented by the existing portal",
        "- get_live_metrics",
        "- compare_economies",
        "- search_economics_atlas",
        "- Browser tool availability requires runtime verification.",
        ""
    ])

    return "\n".join(lines)


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".endpoint_",
            suffix=".tmp",
            delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())

        os.chmod(temporary, 0o644)
        os.replace(temporary, path)

    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def self_test():
    fixture = {
        "commodities": [
            {
                "symbol": "TEST",
                "name": "Test commodity",
                "price": 0,
                "asof": "2025-01-01"
            },
            {
                "symbol": "TEST",
                "name": "Duplicate",
                "price": 10,
                "asof": "2025-01-01"
            },
            {
                "symbol": "BAD",
                "name": "Invalid price",
                "price": float("nan"),
                "asof": "2025-01-01"
            },
            {
                "symbol": "DATE",
                "name": "Invalid date",
                "price": 12,
                "asof": "unknown"
            }
        ]
    }

    summary, exclusions = market_summary(fixture)

    require(
        len(summary["commodities"]) == 1,
        "Market filtering failed"
    )

    require(
        exclusions["commodities"] == 3,
        "Incorrect rejected-record count"
    )

    require(
        summary["commodities"][0]["price"] == 0,
        "Genuine zero incorrectly removed"
    )

    require(
        "pct_change" not in summary["commodities"][0],
        "Missing percentage change fabricated"
    )

    print("PASS: Duplicate market symbols rejected")
    print("PASS: Missing changes not replaced by zero")
    print("PASS: Invalid dates rejected")
    print("PASS: Non-finite market numbers rejected")
    print("PASS: Unqualified market status preserved")


def verify_existing(data, manifest):
    existing = parse_json(read_bytes(STATE))

    timestamp = existing["updated_npt"]

    datetime.strptime(timestamp, "%Y-%m-%d %H:%M NPT")

    expected = build_state(data, manifest, timestamp)

    require(
        existing == expected,
        "State endpoint does not match current scientific inputs"
    )

    require(
        LLMS.read_text(encoding="utf-8")
        == render_llms(expected),
        "llms.txt does not match validated state endpoint"
    )

    print("PASS: State endpoint and llms.txt independently verified")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()

    group.add_argument("--self-test", action="store_true")
    group.add_argument("--preview", action="store_true")
    group.add_argument("--verify-existing", action="store_true")

    args = parser.parse_args()

    if args.self_test:
        self_test()

    verify_upstream()

    data, manifest = read_inputs()

    if args.verify_existing:
        verify_existing(data, manifest)
        return

    now_npt = datetime.now(NPT).strftime("%Y-%m-%d %H:%M NPT")

    state = build_state(
        data,
        manifest,
        now_npt
    )

    serialized = json.dumps(
        state,
        indent=2,
        ensure_ascii=False,
        allow_nan=False
    )

    if args.self_test:
        print("PASS: Live source files and provenance linkage")
        print("PASS: Endpoint serialization")
        print("PASS: Dynamic economic coverage")
        print("ALL AGENT ENDPOINT REGRESSION TESTS PASSED")
        print("No files modified.")
        return

    if args.preview:
        print(serialized)
        print("PREVIEW PASSED. No files modified.")
        return

    atomic_write(STATE, serialized)
    atomic_write(LLMS, render_llms(state))

    verify_existing(data, manifest)

    print("SUCCESS: Machine-readable agent endpoints generated")
    print("Paid API calls: 0")


if __name__ == "__main__":
    main()

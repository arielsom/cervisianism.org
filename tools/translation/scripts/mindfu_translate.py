#!/usr/bin/env python3
"""Formatting-preserving DOCX translation workflow for Mind-Fu.

Uses only the Python standard library. It translates at Word-paragraph level
while retaining each run node, so formatting remains attached to the closest
translated span.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
MC_NS = "http://schemas.openxmlformats.org/markup-compatibility/2006"
W_P = f"{{{W_NS}}}p"
W_R = f"{{{W_NS}}}r"
W_RPR = f"{{{W_NS}}}rPr"
W_B = f"{{{W_NS}}}b"
W_T = f"{{{W_NS}}}t"
TEXT_PART_RE = re.compile(r"^word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml$")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_config(root: Path):
    cfg = read_json(root / "config" / "languages.json")
    style = (root / "config" / "style-guide.md").read_text(encoding="utf-8")
    glossary = []
    with (root / "config" / "glossary.csv").open(encoding="utf-8-sig", newline="") as f:
        glossary.extend(csv.DictReader(f))
    return cfg, style, glossary


def content_parts(docx: Path):
    with zipfile.ZipFile(docx) as zf:
        for name in sorted(zf.namelist()):
            if TEXT_PART_RE.match(name):
                yield name, zf.read(name)


def extract_segments(docx: Path):
    segments = []
    for part, raw in content_parts(docx):
        root = ET.fromstring(raw)
        for p_index, paragraph in enumerate(root.iter(W_P), 1):
            nodes = list(paragraph.iter(W_T))
            spans = [node.text or "" for node in nodes]
            source = "".join(spans)
            if not source.strip():
                continue
            segments.append({
                "id": f"{part}#p{p_index}",
                "part": part,
                "paragraph": p_index,
                "source": source,
                "source_hash": sha(source),
                "spans": [{"index": i, "text": text} for i, text in enumerate(spans)],
            })
    return segments


def blank_targets(segments, language):
    return {
        "language": language,
        "instructions": "Translate every span text. Keep id and index values unchanged. Empty translated text is allowed only when wording moves to another span.",
        "translations": [
            {
                "id": s["id"],
                "source_hash": s["source_hash"],
                "source": s["source"],
                "spans": [{"index": x["index"], "source": x["text"], "text": ""} for x in s["spans"]],
            }
            for s in segments
        ],
    }


def prepare(source: Path, root: Path, languages):
    if not source.exists() or source.suffix.lower() != ".docx":
        raise SystemExit(f"Source must be an existing .docx file: {source}")
    try:
        with zipfile.ZipFile(source) as zf:
            if "word/document.xml" not in zf.namelist():
                raise SystemExit("The source is not a valid Word document.")
    except zipfile.BadZipFile as e:
        raise SystemExit("The source is not a valid .docx ZIP package.") from e
    segments = extract_segments(source)
    job = root / "jobs" / source.stem
    job.mkdir(parents=True, exist_ok=True)
    write_json(job / "segments.en.json", {"source": str(source.resolve()), "segments": segments})
    for lang in languages:
        target = job / f"targets.{lang}.json"
        if not target.exists():
            write_json(target, blank_targets(segments, lang))
    print(f"Prepared {len(segments)} translatable paragraphs in {job}")
    return job, segments


def glossary_for(glossary, lang):
    rows = []
    for row in glossary:
        target = (row.get(lang) or "").strip()
        if target:
            rows.append({
                "source": row["source"], "target": target,
                "status": row.get("status", "preferred"), "note": row.get("note", "")
            })
    return rows


def source_term_present(source_term: str, source_text: str) -> bool:
    """Match named capitalized terms exactly and ordinary terms case-insensitively."""
    flags = 0 if any(char.isupper() for char in source_term) else re.IGNORECASE
    return re.search(
        rf"(?<![^\W\d_]){re.escape(source_term)}(?![^\W\d_])",
        source_text,
        flags,
    ) is not None


def response_text(payload):
    if isinstance(payload.get("output_text"), str) and payload["output_text"]:
        return payload["output_text"]
    for item in payload.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text":
                return content.get("text", "")
    raise RuntimeError("The API response contained no output text.")


def call_openai(model, instructions, request_items, retries=4):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set. Use prepare mode for Codex/human translation, or set the key.")
    schema = {
        "type": "object",
        "properties": {
            "translations": {
                "type": "array",
                "items": {
                    "type": "object", "additionalProperties": False,
                    "properties": {
                        "id": {"type": "string"},
                        "spans": {"type": "array", "items": {
                            "type": "object", "additionalProperties": False,
                            "properties": {"index": {"type": "integer"}, "text": {"type": "string"}},
                            "required": ["index", "text"]
                        }}
                    }, "required": ["id", "spans"]
                }
            }
        }, "required": ["translations"], "additionalProperties": False
    }
    body = {
        "model": model,
        "store": False,
        "instructions": instructions,
        "input": json.dumps({"segments": request_items}, ensure_ascii=False),
        "text": {"format": {"type": "json_schema", "name": "word_translations", "strict": True, "schema": schema}},
    }
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses", data=data, method="POST",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return json.loads(response_text(json.loads(response.read().decode("utf-8"))))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")
            if e.code not in (429, 500, 502, 503, 504) or attempt == retries - 1:
                raise RuntimeError(f"OpenAI API error {e.code}: {detail}") from e
            time.sleep(2 ** attempt)
    raise RuntimeError("OpenAI API request failed after retries.")


def translation_instructions(language_name, style, glossary_rows):
    return f"""You are the senior translator for Mind-Fu. Translate English into {language_name}.
Translate each paragraph as a semantic whole, then distribute the translation across the same indexed Word spans. You may put an empty string in a span when syntax moves its words elsewhere, but return every index exactly once. Keep emphasis attached to the equivalent concept when possible. Preserve leading/trailing spaces, numbers, URLs, version labels, and punctuation intent. Do not add commentary.

STYLE GUIDE
{style}

GLOSSARY (JSON; locked entries are mandatory)
{json.dumps(glossary_rows, ensure_ascii=False)}"""


def translate_job(job: Path, root: Path, lang: str, force=False):
    cfg, style, glossary = load_config(root)
    if lang not in cfg["languages"]:
        raise SystemExit(f"Unknown language code: {lang}")
    source_segments = read_json(job / "segments.en.json")["segments"]
    target_path = job / f"targets.{lang}.json"
    targets = read_json(target_path) if target_path.exists() else blank_targets(source_segments, lang)
    existing = {x["id"]: x for x in targets["translations"]}
    memory_path = root / "jobs" / f"memory.{lang}.json"
    memory = read_json(memory_path) if memory_path.exists() else {}
    pending = []
    result = []
    for segment in source_segments:
        old = existing.get(segment["id"])
        complete = old and old.get("source_hash") == segment["source_hash"] and all("text" in x and (x["text"] != "" or x.get("source", "") == "") for x in old["spans"])
        cached = memory.get(segment["source_hash"])
        if not force and complete:
            result.append(old)
        elif not force and cached:
            item = dict(cached)
            item.update({"id": segment["id"], "source_hash": segment["source_hash"], "source": segment["source"]})
            result.append(item)
        else:
            pending.append(segment)

    instructions = translation_instructions(cfg["languages"][lang]["name"], style, glossary_for(glossary, lang))
    batch_size = int(cfg.get("batch_size", 20))
    translated_by_id = {}
    for start in range(0, len(pending), batch_size):
        batch = pending[start:start + batch_size]
        request_items = [{"id": s["id"], "source": s["source"], "spans": s["spans"]} for s in batch]
        response = call_openai(cfg["model"], instructions, request_items)
        translated_by_id.update({x["id"]: x for x in response["translations"]})
        print(f"Translated {min(start + len(batch), len(pending))}/{len(pending)} paragraphs into {lang}")

    for segment in pending:
        translated = translated_by_id.get(segment["id"])
        if not translated:
            raise RuntimeError(f"Missing API translation for {segment['id']}")
        got = {x["index"]: x["text"] for x in translated["spans"]}
        expected = {x["index"] for x in segment["spans"]}
        if set(got) != expected:
            raise RuntimeError(f"Span mismatch in {segment['id']}: expected {sorted(expected)}, got {sorted(got)}")
        item = {
            "id": segment["id"], "source_hash": segment["source_hash"], "source": segment["source"],
            "spans": [{"index": x["index"], "source": x["text"], "text": got[x["index"]]} for x in segment["spans"]],
        }
        result.append(item)
        memory[segment["source_hash"]] = {"spans": item["spans"]}

    order = {s["id"]: i for i, s in enumerate(source_segments)}
    result.sort(key=lambda x: order[x["id"]])
    write_json(target_path, {"language": lang, "translations": result})
    write_json(memory_path, memory)
    return target_path


def set_text(node, text):
    node.text = text
    if text.startswith(" ") or text.endswith(" "):
        node.set(f"{{{XML_NS}}}space", "preserve")
    else:
        node.attrib.pop(f"{{{XML_NS}}}space", None)


def run_is_bold(run) -> bool:
    rpr = run.find(W_RPR)
    bold = rpr.find(W_B) if rpr is not None else None
    return bold is not None and bold.get(f"{{{W_NS}}}val", "1").lower() not in ("0", "false", "off")


def semantic_bold_boundary(source_bold: str, source_rest: str, target: str) -> int | None:
    """Locate the equivalent end of an initial bold phrase in translated text."""
    source_label = source_bold.strip()
    remainder = source_rest.lstrip()
    label_names = {
        "summary", "what to expect", "troubleshooting",
        "results", "sensitivity", "skill", "stamina", "habit",
    }
    if (
        source_label.rstrip(":").casefold() in label_names
        or source_label.endswith(":")
        or remainder.startswith(":")
    ):
        boundary = target.find(":")
        if boundary < 0:
            return None
        boundary += 1
    else:
        sentence_count = len(re.findall(r"[.!?]", source_label))
        if sentence_count == 0 and remainder.startswith((".", "!", "?")):
            sentence_count = 1
        if sentence_count == 0:
            return None
        endings = list(re.finditer(r"[.!?](?:[»”\"])?", target))
        if len(endings) < sentence_count:
            return None
        boundary = endings[sentence_count - 1].end()
    while boundary < len(target) and target[boundary].isspace():
        boundary += 1
    return boundary


def align_initial_bold(paragraph, nodes, spans):
    """Align an initial bold run boundary with target-language punctuation."""
    bold_by_node = {}
    for run in paragraph.iter(W_R):
        bold = run_is_bold(run)
        for node in run.iter(W_T):
            bold_by_node[id(node)] = bold
    flags = [bold_by_node.get(id(node), False) for node in nodes]
    if not flags or not flags[0] or all(flags):
        return spans, False
    bold_count = 0
    for flag in flags:
        if not flag:
            break
        bold_count += 1
    source_bold = "".join((node.text or "") for node in nodes[:bold_count])
    source_rest = "".join((node.text or "") for node in nodes[bold_count:])
    target = "".join(spans[i] for i in range(len(nodes)))
    desired = semantic_bold_boundary(source_bold, source_rest, target)
    if desired is None:
        return spans, False
    boundaries = [0]
    for i in range(len(nodes)):
        boundaries.append(boundaries[-1] + len(spans[i]))
    if boundaries[bold_count] == desired:
        return spans, False
    boundaries[bold_count] = desired
    for i in range(bold_count - 1, -1, -1):
        boundaries[i] = min(boundaries[i], boundaries[i + 1])
    for i in range(bold_count + 1, len(boundaries)):
        boundaries[i] = max(boundaries[i], boundaries[i - 1])
    aligned = {
        i: target[boundaries[i]:boundaries[i + 1]]
        for i in range(len(nodes))
    }
    return aligned, True


def normalize_locked_term_case(source_text: str, spans, glossary_rows):
    """Restore the configured capitalization of locked named terms."""
    target = "".join(spans[i] for i in range(len(spans)))
    normalized = target
    for row in glossary_rows:
        if row["status"] != "locked" or not source_term_present(row["source"], source_text):
            continue
        normalized = re.sub(re.escape(row["target"]), row["target"], normalized, flags=re.IGNORECASE)
    if normalized == target:
        return spans, False
    boundaries = [0]
    for i in range(len(spans)):
        boundaries.append(boundaries[-1] + len(spans[i]))
    return {
        i: normalized[boundaries[i]:boundaries[i + 1]]
        for i in range(len(spans))
    }, True


def preserve_empty_troubleshooting_dash(source_text: str, nodes, spans):
    """Keep the source en dash when Troubleshooting has no following content."""
    match = re.fullmatch(r"\s*Troubleshooting\s*:\s*([\u2013\u2014-])\s*", source_text)
    if not match:
        return spans, False
    target = "".join(spans[i] for i in range(len(nodes)))
    if re.search(r"[\u2013\u2014-]\s*$", target):
        return spans, False
    adjusted = dict(spans)
    for i in range(len(nodes) - 1, -1, -1):
        adjusted[i] = adjusted[i].rstrip()
        if adjusted[i]:
            break
    dash_index = next(
        (i for i, node in enumerate(nodes) if re.search(r"[\u2013\u2014-]", node.text or "")),
        len(nodes) - 1,
    )
    adjusted[dash_index] = f"{adjusted[dash_index].rstrip()} {match.group(1)}"
    return adjusted, True


def translated_output_path(source: Path, root: Path, suffix: str) -> Path:
    """Replace a terminal English language marker instead of appending another one."""
    stem = re.sub(r"\s+-\s+EN$", "", source.stem, flags=re.IGNORECASE)
    if stem != source.stem:
        filename = f"{stem} - {suffix.upper()}.docx"
    else:
        filename = f"{source.stem}-{suffix}.docx"
    return root / "output" / filename


def register_part_namespaces(raw: bytes) -> dict[str, str]:
    """Register and return every namespace declaration from an OOXML part."""
    namespaces = {}
    for _, (prefix, uri) in ET.iterparse(io.BytesIO(raw), events=("start-ns",)):
        namespaces[prefix] = uri
        if prefix not in ("xml", "xmlns"):
            ET.register_namespace(prefix, uri)
    return namespaces


def restore_namespace_declarations(raw: bytes, namespaces: dict[str, str]) -> bytes:
    """Restore declarations that ElementTree drops when a prefix is attribute-only."""
    declarations = []
    for prefix, uri in namespaces.items():
        if prefix in ("xml", "xmlns"):
            continue
        name = f"xmlns:{prefix}" if prefix else "xmlns"
        if re.search(rb"\s" + re.escape(name.encode()) + rb"\s*=", raw):
            continue
        escaped_uri = uri.replace("&", "&amp;").replace('"', "&quot;")
        declarations.append(f' {name}="{escaped_uri}"'.encode())
    if not declarations:
        return raw
    declaration_end = raw.find(b"?>")
    root_start = raw.find(b"<", declaration_end + 2 if declaration_end >= 0 else 0)
    root_end = raw.find(b">", root_start)
    if root_start < 0 or root_end < 0:
        raise RuntimeError("Unable to locate XML root element")
    return raw[:root_end] + b"".join(declarations) + raw[root_end:]


def build(source: Path, job: Path, root: Path, lang: str):
    target_path = job / f"targets.{lang}.json"
    if not target_path.exists():
        raise SystemExit(f"Missing {target_path}; run prepare first.")
    targets = {x["id"]: x for x in read_json(target_path)["translations"]}
    cfg, _, glossary = load_config(root)
    glossary_rows = glossary_for(glossary, lang)
    suffix = cfg["languages"][lang]["suffix"]
    output = translated_output_path(source, root, suffix)
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "language": lang, "source": str(source), "output": str(output),
        "segments": 0, "errors": [], "warnings": [], "formatting_adjustments": [],
        "capitalization_adjustments": [], "punctuation_adjustments": [],
    }

    partial = output.with_suffix(".partial.docx")
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(partial, "w") as zout:
        for info in zin.infolist():
            raw = zin.read(info.filename)
            part = info.filename
            if TEXT_PART_RE.match(part):
                namespaces = register_part_namespaces(raw)
                tree = ET.ElementTree(ET.fromstring(raw))
                changed = False
                for p_index, paragraph in enumerate(tree.getroot().iter(W_P), 1):
                    nodes = list(paragraph.iter(W_T))
                    source_text = "".join(node.text or "" for node in nodes)
                    if not source_text.strip():
                        continue
                    seg_id = f"{part}#p{p_index}"
                    item = targets.get(seg_id)
                    if not item:
                        report["errors"].append(f"Missing translation: {seg_id}")
                        continue
                    if item.get("source_hash") != sha(source_text):
                        report["errors"].append(f"Stale translation: {seg_id}")
                        continue
                    spans = {x["index"]: x.get("text", "") for x in item["spans"]}
                    if set(spans) != set(range(len(nodes))) or not any(text.strip() for text in spans.values()):
                        report["errors"].append(f"Incomplete span translation: {seg_id}")
                        continue
                    spans, adjusted = normalize_locked_term_case(source_text, spans, glossary_rows)
                    if adjusted:
                        report["capitalization_adjustments"].append(seg_id)
                    spans, adjusted = preserve_empty_troubleshooting_dash(source_text, nodes, spans)
                    if adjusted:
                        report["punctuation_adjustments"].append(seg_id)
                    spans, adjusted = align_initial_bold(paragraph, nodes, spans)
                    if adjusted:
                        report["formatting_adjustments"].append(seg_id)
                    target_text = "".join(spans[i] for i in range(len(nodes)))
                    if target_text.strip() == source_text.strip() and any(ch.isalpha() for ch in source_text):
                        report["warnings"].append(f"Possibly untranslated: {seg_id}")
                    for i, node in enumerate(nodes):
                        set_text(node, spans[i])
                    changed = True
                    report["segments"] += 1
                if changed:
                    ET.register_namespace("w", W_NS)
                    raw = ET.tostring(tree.getroot(), encoding="utf-8", xml_declaration=True)
                    raw = restore_namespace_declarations(raw, namespaces)
            zout.writestr(info, raw)
    if report["errors"]:
        partial.unlink(missing_ok=True)
        write_json(root / "qa" / f"{source.stem}-{lang}-report.json", report)
        raise SystemExit("Build stopped because translations are missing or stale. See the QA report.")
    partial.replace(output)

    structural_qa(output)
    source_map = {s["id"]: s["source"] for s in read_json(job / "segments.en.json")["segments"]}
    for row in glossary_rows:
        if row["status"] != "locked":
            continue
        for seg_id, source_text in source_map.items():
            if not source_term_present(row["source"], source_text):
                continue
            translated = targets.get(seg_id, {})
            raw_spans = {x["index"]: x.get("text", "") for x in translated.get("spans", [])}
            normalized_spans, _ = normalize_locked_term_case(source_text, raw_spans, glossary_rows)
            target_text = "".join(normalized_spans[i] for i in range(len(normalized_spans)))
            target_found = (
                row["target"] in target_text
                if any(char.isupper() for char in row["source"])
                else row["target"].casefold() in target_text.casefold()
            )
            if not target_found:
                report["warnings"].append(f"Locked glossary term '{row['target']}' not found: {seg_id}")
    write_json(root / "qa" / f"{source.stem}-{lang}-report.json", report)
    print(f"Built {output}")
    return output


def structural_qa(docx: Path):
    with zipfile.ZipFile(docx) as zf:
        names = set(zf.namelist())
        required = {"[Content_Types].xml", "_rels/.rels", "word/document.xml"}
        missing = required - names
        if missing:
            raise RuntimeError(f"Broken DOCX package; missing: {sorted(missing)}")
        for name in names:
            if name.endswith(".xml"):
                raw = zf.read(name)
                root = ET.fromstring(raw)
                ignorable = root.get(f"{{{MC_NS}}}Ignorable", "").split()
                if ignorable:
                    declared = {
                        prefix
                        for _, (prefix, _) in ET.iterparse(io.BytesIO(raw), events=("start-ns",))
                    }
                    missing_prefixes = set(ignorable) - declared
                    if missing_prefixes:
                        raise RuntimeError(
                            f"Broken OOXML namespace declarations in {name}; missing: {sorted(missing_prefixes)}"
                        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run", "build-all"):
        p = sub.add_parser(name)
        p.add_argument("--source", type=Path, required=True)
        p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
        p.add_argument("--languages", nargs="+", default=["fr", "es"])
        p.add_argument("--force", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    source = args.source.resolve()
    job, _ = prepare(source, root, args.languages)
    if args.command == "prepare":
        return
    if args.command == "run":
        for lang in args.languages:
            translate_job(job, root, lang, args.force)
    for lang in args.languages:
        build(source, job, root, lang)


if __name__ == "__main__":
    main()

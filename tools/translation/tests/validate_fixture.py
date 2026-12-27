import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from docx import Document

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

from scripts.mindfu_translate import translated_output_path

source = root / "input" / "Mind-Fu-workflow-sample.docx"
outputs = [root / "output" / "Mind-Fu-workflow-sample-fr.docx", root / "output" / "Mind-Fu-workflow-sample-es.docx"]
language_config = json.loads((root / "config" / "languages.json").read_text(encoding="utf-8"))
assert language_config["model"] == "gpt-5.6-terra", "Unexpected translation API model"
named_source = root / "input" / "Mind-Fu - Application I - v0.2.1 - EN.docx"
assert translated_output_path(named_source, root, "fr").name == "Mind-Fu - Application I - v0.2.1 - FR.docx"
assert translated_output_path(named_source, root, "es").name == "Mind-Fu - Application I - v0.2.1 - ES.docx"
assert translated_output_path(source, root, "fr").name == "Mind-Fu-workflow-sample-fr.docx"

def package_shape(path):
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        for name in names:
            if name.endswith(".xml"):
                ET.fromstring(zf.read(name))
        return names

source_names = package_shape(source)
source_doc = Document(source)
source_counts = (len(source_doc.paragraphs), len(source_doc.tables), len(source_doc.sections))

for output in outputs:
    lang = output.stem.rsplit("-", 1)[-1]
    assert package_shape(output) == source_names, f"Package parts changed: {output.name}"
    doc = Document(output)
    counts = (len(doc.paragraphs), len(doc.tables), len(doc.sections))
    assert counts == source_counts, f"Document structure changed: {output.name}"
    manager_runs = [run for paragraph in doc.paragraphs for run in paragraph.runs if "manager" in run.text or "responsable" in run.text]
    assert any(run.bold for run in manager_runs), f"Bold manager run was not preserved: {output.name}"

    expected_bold = {
        "fr": {"Rien ne se passe.", "Résumé :"},
        "es": {"No pasa nada.", "Resumen:"},
    }[lang]
    actual_bold = {
        "".join(run.text for run in paragraph.runs if run.bold).rstrip()
        for paragraph in doc.paragraphs
        if any(run.bold for run in paragraph.runs)
    }
    assert expected_bold <= actual_bold, (
        f"Initial bold boundary was not aligned semantically: {output.name}; "
        f"missing {sorted(expected_bold - actual_bold)}"
    )

    text = "\n".join(paragraph.text for paragraph in doc.paragraphs)
    expected_names = {
        "fr": "Exploration Corporelle, Dialogue Intérieur et Ligne de Basse",
        "es": "Exploración Corporal, Diálogo Interior y Línea de Bajo",
    }[lang]
    assert expected_names in text, f"Named-term capitalization was not preserved: {output.name}"
    expected_empty_troubleshooting = {
        "fr": "En cas de difficulté : –",
        "es": "Si tienes dificultades: –",
    }[lang]
    assert expected_empty_troubleshooting in text, f"Empty troubleshooting dash was not preserved: {output.name}"
    expected_domains = {
        "fr": "Le Modèle des 3 Domaines relie le Domaine Psychologique, le Domaine Subtil et le Domaine Physique.",
        "es": "El Modelo de los 3 Dominios conecta el Dominio Psicológico, el Dominio Sutil y el Dominio Físico.",
    }[lang]
    assert expected_domains in text, f"3 Domains terminology was not preserved: {output.name}"
    expected_variant = {
        "fr": "Voir Reconnaître les Sensations Subtiles ci-dessus.",
        "es": "Consulta Reconocer las Sensaciones Sutiles más arriba.",
    }[lang]
    assert expected_variant in text, f"Technique-name capitalization variant was not normalized: {output.name}"
    expected_anticipation = {
        "fr": "quelque chose que vous aurez plaisir à retrouver",
        "es": "algo que tengas ganas de retomar",
    }[lang]
    assert expected_anticipation in text, f"Anticipation wording was not preserved: {output.name}"
    expected_breathing = {
        "fr": "Respiration de complexité croissante",
        "es": "Respiración Cada Vez Más Compleja",
    }[lang]
    assert expected_breathing in text, f"Breathing exercise name was not preserved: {output.name}"

for lang in ("fr", "es"):
    report_path = root / "qa" / f"Mind-Fu-workflow-sample-{lang}-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    glossary_warnings = [warning for warning in report["warnings"] if warning.startswith("Locked glossary term")]
    assert not glossary_warnings, f"Unexpected glossary warning in {report_path.name}: {glossary_warnings}"

print("Fixture validation passed: structure and formatting are preserved, with no glossary warnings.")

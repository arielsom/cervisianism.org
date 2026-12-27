# Changelog

All notable workflow changes are recorded here.

## 1.0.11

- Moved the Word translation workflow to `tools/translation/` in the cervisianism.org repository.
- Added clean-checkout fixture instructions and Git exclusions for manuscript inputs and generated working files.

## 1.0.10 — 2026-09-23

- Made Spanish translations of `feedback` contextual instead of forcing `retroalimentación` in every sentence.
- Added preferred Spanish guidance for `manager` and `look forward to`.
- Updated `Increasingly complex breathing` to the more natural `Respiración Cada Vez Más Compleja`.
- Clarified that named Spanish techniques, exercises, and models retain capitalization while ordinary headings use sentence case.
- Added French and Spanish regression coverage for the new terminology decisions.

## 1.0.9 — 2026-09-18

- Aligned the glossary source names with `Inner Dialog` and `Bass Line` in the v0.3 English source.
- Standardized the translated exercise name as `Ligne de Basse` in French and `Línea de Bajo` in Spanish.
- Added French and Spanish regression coverage for both corrected source keys and their capitalization.

## 1.0.8 — 2026-09-09

- Replaced a terminal `- EN` source-language marker with `- FR` or `- ES` when naming translated documents.
- Prevented redundant output names such as `- EN-fr.docx` while preserving the existing naming convention for sources without a language marker.

## 1.0.7 — 2026-09-09

- Preserved title-style capitalization for named techniques and notions such as `Exploration Corporelle` and `Dialogue Intérieur`.
- Preserved the source en dash when an otherwise empty troubleshooting label would look truncated without it.
- Added French and Spanish regression coverage for named-term capitalization and empty troubleshooting labels.

## 1.0.6 — 2026-09-09

- Realigned initial bold phrases with their semantic punctuation boundary during DOCX reconstruction.
- Prevented the last word of a bold lead-in from becoming normal and the first word of the following sentence from becoming bold.
- Added French and Spanish regression coverage for bold sentences and bold labels followed by normal text.

## 1.0.5 — 2026-09-09

- Removed the obsolete locked `Boss` terminology after the English source adopted ordinary lowercase `manager`.
- Updated the French and Spanish regression fixture so `manager` is translated naturally while its run formatting remains preserved.

## 1.0.4 — 2026-09-09

- Preserved all Word XML namespace prefixes during translated DOCX reconstruction.
- Extended structural QA to reject packages whose `mc:Ignorable` prefixes are undeclared.
- Fixed translated documents that passed XML validation but were reported as corrupted by Microsoft Word.

## 1.0.3 — 2026-09-09

- Updated the optional automatic translation model from `gpt-5.4-mini` to `gpt-5.6-terra`.
- Added regression coverage for the configured API model.

## 1.0.2 — 2026-09-09

- Renamed the `Subtle Sweeping` technique to `Sweeping`, translated as `Balayage` in French and `Barrido` in Spanish.
- Made locked-term source matching case-sensitive for capitalized names so ordinary lowercase words such as `boss` and `sweeping` do not produce false glossary warnings.
- Added regression coverage for capitalized conceptual names versus ordinary lowercase words.

## 1.0.1 — 2026-09-09

- Expanded the French and Spanish glossary for stress-related pain concepts, named techniques, exercises, and recurring section labels.
- Kept `feedback` in English in French and standardized Spanish on `retroalimentación`.
- Distinguished concrete `experiment` terminology from the broader process of `experimentation`.
- Clarified that locked `Boss` applies only to the capitalized Mind-Fu role.
- Extended the regression fixture to cover feedback, experiments, stress-related pain, subtle sensations, and subtle matter.

## 1.0.0 — 2026-09-09

- Established a durable Mind-Fu translation project.
- Added English-to-French and English-to-Spanish workflows.
- Added maintained glossary and language-specific style guidance.
- Added OpenAI Responses API and manual Codex/human translation modes.
- Added translation memory, stale-segment detection, locked-term checks, and structural DOCX validation.
- Added Word fixtures covering headings, runs, lists, tables, sections, and footers.

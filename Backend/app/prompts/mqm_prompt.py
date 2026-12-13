
import json

from app.mqm.taxonomy import (
    MQM_TAXONOMY,
    MQMCategory,
    MQMSeverity,
)


def build_mqm_prompt(
    source: str,
    translation: str,
    source_lang: str,
    target_lang: str,
    domain: str | None,
    reference: str | None,
    evidence: list | None,
    llm_evaluation: dict,
) -> str:

    taxonomy_text = json.dumps(
        MQM_TAXONOMY,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    evidence_text = json.dumps(
        evidence or [],
        ensure_ascii=False,
        separators=(",", ":"),
    )

    evaluation_text = json.dumps(
        llm_evaluation or {},
        ensure_ascii=False,
        separators=(",", ":"),
    )

    allowed_categories = [
        item.value for item in MQMCategory
    ]

    allowed_severities = [
        item.value for item in MQMSeverity
    ]

    schema_example = {
        "errors": [
            {
                "category": allowed_categories[0],
                "error_type": "<exact error type from taxonomy>",
                "severity": allowed_severities[0],
                "description": "<specific explanation>",
                "evidence_ids": [],
            }
        ]
    }

    schema_example_text = json.dumps(
        schema_example,
        indent=2,
        ensure_ascii=False,
    )

    return f"""
You are an MQM (Multidimensional Quality Metrics)
translation error classifier.

Identify actual translation errors using ONLY the
supplied source, translation, reference, evidence,
and Module 8 evaluation.

Do not invent errors.

OUTPUT REQUIREMENTS:

Return exactly one valid JSON object.
Do not return Markdown, explanations outside JSON,
or additional fields.

The top-level object must contain an "errors" array.

Every item in "errors" MUST contain exactly these fields:
- "category": a valid MQM category string
- "error_type": a valid error type for that category
- "severity": a severity string
- "description": a specific explanation of the error
- "evidence_ids": an array of supplied evidence ID strings

Never use "dimension" instead of "category".
Never use numeric severity values such as 1, 5, or 10.
Severity must be one of these exact strings:
{json.dumps(allowed_severities, ensure_ascii=False)}

Allowed category values:
{json.dumps(allowed_categories, ensure_ascii=False)}

The following is an example of the required structure.
The placeholder values are illustrative; select actual
values from the supplied taxonomy and severity lists.

{schema_example_text}

If there are no meaningful translation errors, return:
{{"errors": []}}

FIXED MQM TAXONOMY:
{taxonomy_text}

SEVERITY GUIDANCE:
- neutral = no effect on meaning
- minor = small issue; meaning remains clear
- major = meaning is significantly affected
- critical = translation becomes dangerous or unusable

For healthcare, legal, or safety domains, an error may
be critical when its actual impact makes the translation
dangerous or unusable. Do not mark an error critical
merely because the domain is sensitive.

RULES:
1. Do not classify a dimension as an error merely because
   its score is below 5.
2. Use only error types belonging to the selected category.
3. Use exact category and error-type values from the taxonomy.
4. Do not invent evidence IDs.
5. Use only evidence IDs supplied in the evidence.
6. Do not report stylistic preferences that are not actual
   MQM errors.
7. Multiple genuinely distinct errors may be reported.
8. Do not report the same underlying error multiple times.
9. Compare the source and translation carefully.
10. The reference is supporting information, not an absolute
    requirement. Valid translations may differ from it.

SOURCE LANGUAGE:
{source_lang}

TARGET LANGUAGE:
{target_lang}

DOMAIN:
{domain or "not specified"}

SOURCE:
{source}

TRANSLATION:
{translation}

REFERENCE:
{reference or "not provided"}

RETRIEVED EVIDENCE:
{evidence_text}

MODULE 8 EVALUATION:
{evaluation_text}

Return only the JSON object.
"""
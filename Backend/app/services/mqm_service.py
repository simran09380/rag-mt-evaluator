import json
import os
import re
from typing import Any

from llama_cpp import Llama

from app.mqm.classifier import classify_error, build_mqm_evaluation
from app.mqm.taxonomy import MQM_TAXONOMY
from app.prompts.mqm_prompt import build_mqm_prompt
from app.schemas.mqm_llm import MQMClassificationResult



# =========================================================
# MQM SERVICE
# =========================================================

class MQMService:
    """
    MQM error classifier using local Qwen.

    Supports:
        classify()       -> single record
        classify_batch() -> multiple records
    """

    def __init__(
        self,
        provider: str = "qwen",
        qwen_llm: Llama | None = None
    ):
        self.provider = provider.lower()

        if self.provider != "qwen":
            raise ValueError("Only 'qwen' provider is supported.")

        self.qwen_llm = qwen_llm

        self.batch_size = max(
            1,
            int(os.getenv("EVALUATION_BATCH_SIZE", "1")),
        )

        if self.qwen_llm is None:
            raise ValueError("In-process Qwen model was not provided.")

        self.model = os.getenv(
            "QWEN_MODEL_NAME",
            "Qwen3-1.7B-Q4_K_M"
        )

    # =====================================================
    # EXISTING SINGLE-RECORD CLASSIFICATION
    # =====================================================

    def classify(
        self,
        source: str,
        translation: str,
        source_lang: str,
        target_lang: str,
        domain: str | None = None,
        reference: str | None = None,
        evidence: list | None = None,
        llm_evaluation: dict | None = None,
    ) -> dict[str, Any]:

        prompt = build_mqm_prompt(
            source=source,
            translation=translation,
            source_lang=source_lang,
            target_lang=target_lang,
            domain=domain,
            reference=reference,
            evidence=evidence,
            llm_evaluation=llm_evaluation or {},
        )

        response_text = self._generate_response(prompt=prompt)


        parsed = self._parse_json(response_text)

        validated = MQMClassificationResult.model_validate(parsed)

        return self._build_validated_evaluation(
            validated=validated,
            evidence=evidence,
        )

    # =====================================================
    # NEW: BATCH CLASSIFICATION
    # =====================================================

    def classify_batch(self, records: list) -> dict:
        """
        Classify translation errors in batches.

        Each record must contain:
            record_id (or id)
            source
            translation (or hypothesis)
            source_lang
            target_lang

        Optional fields:
            domain
            reference
            evidence
            llm_evaluation

        Returns:
            {
                "record_1": {
                    "mqm_errors": [...],
                    ...
                },
                "record_2": {
                    "mqm_errors": [...],
                    ...
                }
            }

        Failed records return an error object rather than being
        silently assigned another record's classification.
        """

        if not records:
            return {}

        prepared_records = []
        seen_ids = set()

        for index, record in enumerate(records):
            item = dict(record)

            record_id = item.get("record_id", item.get("id"))

            if record_id is None:
                record_id = f"record_{index + 1}"

            record_id = str(record_id)

            if record_id in seen_ids:
                raise ValueError(
                    f"Duplicate record_id in batch: {record_id}"
                )

            seen_ids.add(record_id)

            item["record_id"] = record_id
            prepared_records.append(item)

        output = {}

        for start in range(
            0,
            len(prepared_records),
            self.batch_size,
        ):
            batch = prepared_records[
                start:start + self.batch_size
            ]

            batch_results = self._classify_batch_chunk(batch)
            output.update(batch_results)

        return output

    
    def _classify_batch_chunk(self, records: list) -> dict:
        """Classify records using local Qwen."""

        results = {}

        for record in records:
            record_id = record["record_id"]

            try:
                result = self.classify(
                    source=record.get("source", ""),
                    translation=record.get(
                        "translation",
                        record.get("hypothesis", ""),
                    ),
                    source_lang=record.get("source_lang", "Unknown"),
                    target_lang=record.get("target_lang", "Unknown"),
                    domain=record.get("domain"),
                    reference=record.get("reference"),
                    evidence=record.get("evidence", []),
                    llm_evaluation=record.get("llm_evaluation") or {},
                )

                results[record_id] = result

            except Exception as exc:
                results[record_id] = self._error_result(
                    f"{type(exc).__name__}: {exc}"
                )

        return results


   
    

    

    # =====================================================
    # SHARED PROVIDER REQUEST
    # =====================================================

    def _generate_response(self, prompt: str) -> str:

        if self.qwen_llm is None:
            raise RuntimeError("Qwen model is not initialized.")

        response = self.qwen_llm.create_chat_completion(
            messages=[
                {
                    "role": "user",
                    "content": (
                        "/no_think\n"
                        + prompt
                        + "\n\nReturn ONLY valid JSON. "
                        "Do not include reasoning or Markdown."
                    ),
                }
            ],
            temperature=0,
            max_tokens=1800,
        )

        choices = response.get("choices", [])

        if not choices:
            raise ValueError("Qwen returned no completion choices.")

        content = choices[0].get("message", {}).get("content") or ""

        if not content.strip():
            raise ValueError("Qwen returned an empty MQM response.")

        return content

    # =====================================================
    # MQM VALIDATION AND CONVERSION
    # =====================================================

    def _build_validated_evaluation(
        self,
        validated: MQMClassificationResult,
        evidence: list | None = None,
    ) -> dict[str, Any]:

        valid_evidence_ids = {
            item.get("id")
            for item in (evidence or [])
            if isinstance(item, dict) and item.get("id") is not None
        }

        mqm_errors = []

        for error in validated.errors:
            category = error.category.value
            error_type = error.error_type
            severity = error.severity.value

            if category not in MQM_TAXONOMY:
                raise ValueError(
                    f"Invalid MQM category: {category}"
                )

            if error_type not in MQM_TAXONOMY[category]:
                raise ValueError(
                    f"Invalid MQM error type '{error_type}' "
                    f"for category '{category}'."
                )

            invalid_ids = [
                evidence_id
                for evidence_id in error.evidence_ids
                if evidence_id not in valid_evidence_ids
            ]

            if invalid_ids:
                raise ValueError(
                    "MQM error contains invalid evidence IDs: "
                    f"{invalid_ids}"
                )

            mqm_errors.append(
                classify_error(
                    category=category,
                    error_type=error_type,
                    severity=severity,
                    description=error.description,
                    evidence_ids=error.evidence_ids,
                )
            )

        return build_mqm_evaluation(mqm_errors)

    # =====================================================
    # JSON PARSER
    # =====================================================

    @staticmethod
    def _parse_json(text: str) -> dict:
        """Parse JSON with optional Markdown fences or surrounding text."""

        text = text.strip()

        text = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()

        try:
            result = json.loads(text)

        except json.JSONDecodeError:
            # Find a complete outer JSON object if the model added
            # text before or after its JSON response.
            start = text.find("{")
            end = text.rfind("}")

            if start == -1 or end == -1 or end < start:
                raise ValueError(
                    "No complete JSON object found in model response."
                )

            result = json.loads(text[start:end + 1])

        if not isinstance(result, dict):
            raise ValueError(
                "MQM response must be a JSON object."
            )

        return result

    @staticmethod
    def _error_result(message: str) -> dict:
        return {
            "error": message,
            "supported_by_evidence": False,
        }
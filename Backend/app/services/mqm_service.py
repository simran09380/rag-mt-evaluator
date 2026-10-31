import json
import os
import re
from typing import Any, List

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from app.mqm.classifier import classify_error, build_mqm_evaluation
from app.mqm.taxonomy import MQM_TAXONOMY
from app.prompts.mqm_prompt import build_mqm_prompt
from app.schemas.mqm_llm import MQMClassificationResult


load_dotenv()


# =========================================================
# BATCH RESPONSE SCHEMAS
# =========================================================

class BatchMQMItem(BaseModel):
    record_id: str
    result: MQMClassificationResult


class BatchMQMResponse(BaseModel):
    results: List[BatchMQMItem] = Field(default_factory=list)


# =========================================================
# MQM SERVICE
# =========================================================

class MQMService:
    """
    MQM error classifier supporting Gemini and local Qwen.

    Supports both:
        classify()       -> single record
        classify_batch() -> multiple records per request
    """

    def __init__(self, provider: str = "gemini"):
        self.provider = provider.lower()

        if self.provider not in {"gemini", "qwen"}:
            raise ValueError(
                "provider must be either 'gemini' or 'qwen'."
            )

        self.client = None
        self.model = None

        self.batch_size = max(
            1,
            int(os.getenv("EVALUATION_BATCH_SIZE", "10")),
        )

        if self.provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY")

            if not api_key:
                raise ValueError(
                    "GEMINI_API_KEY is not set in the environment."
                )

            self.client = genai.Client(api_key=api_key)
            self.model = "gemini-3.5-flash-lite"

        else:
            self.model = os.getenv(
                "QWEN_API_MODEL",
                "qwen3.5-4b-local",
            )

            self.api_url = os.getenv(
                "QWEN_API_URL",
                "http://127.0.0.1:8081/v1/chat/completions",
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

        response_text = self._generate_response(
            prompt=prompt,
            schema=MQMClassificationResult,
        )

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
        """Build prompts and classify one batch."""

        prompts = {}

        for record in records:
            record_id = record["record_id"]

            prompts[record_id] = build_mqm_prompt(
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

        try:
            response_text = self._generate_response(
                prompt=self._build_batch_prompt(records, prompts),
                schema=BatchMQMResponse,
            )

            parsed = self._parse_json(response_text)

            batch_response = BatchMQMResponse.model_validate(parsed)

            return self._validate_batch_results(
                records=records,
                items=batch_response.results,
            )

        except Exception as exc:
            # If the provider fails for the batch, mark every record
            # in this batch as failed. Never invent MQM results.
            return {
                record["record_id"]: self._error_result(str(exc))
                for record in records
            }

    # =====================================================
    # BATCH PROMPT BUILDER
    # =====================================================

    def _build_batch_prompt(
        self,
        records: list,
        prompts: dict,
    ) -> str:
        sections = []

        for record in records:
            record_id = record["record_id"]

            sections.append(
                f"\n{'=' * 20}\n"
                f"RECORD ID: {record_id}\n"
                f"{'=' * 20}\n"
                f"{prompts[record_id]}"
            )

        return (
            "You are an expert Machine Translation Quality "
            "Assessment (MQM) error classifier.\n\n"
            "Classify each translation independently using its "
            "individual prompt and MQM taxonomy.\n\n"
            "Return one result for every supplied record ID. "
            "Preserve record IDs exactly. Do not combine errors "
            "between records.\n\n"
            "Return only valid JSON in this structure:\n"
            "{\n"
            '  "results": [\n'
            "    {\n"
            '      "record_id": "exact record ID",\n'
            '      "result": {\n'
            '        "errors": [\n'
            "          {\n"
            '            "category": "valid MQM category",\n'
            '            "error_type": "valid error type",\n'
            '            "severity": "valid MQM severity",\n'
            '            "description": "explanation of the error",\n'
            '            "evidence_ids": []\n'
            "          }\n"
            "        ]\n"
            "      }\n"
            "    }\n"
            "  ]\n"
            "}\n\n"
            "Rules:\n"
            "- Return valid JSON only; no Markdown or reasoning.\n"
            "- Use the categories, error types, and severity values "
            "permitted by each individual prompt.\n"
            "- Return an empty errors array when no errors are found.\n"
            "- Use only evidence IDs supplied for the corresponding "
            "record.\n"
            "- Never reuse another record's evidence IDs.\n"
            "- Do not invent record IDs.\n\n"
            "RECORDS:\n"
            + "\n".join(sections)
        )

    # =====================================================
    # BATCH RESULT VALIDATION
    # =====================================================

    def _validate_batch_results(
        self,
        records: list,
        items: list,
    ) -> dict:

        expected_ids = {
            record["record_id"]
            for record in records
        }

        record_lookup = {
            record["record_id"]: record
            for record in records
        }

        parsed_results = {}
        duplicates = set()

        for item in items:
            if isinstance(item, BaseModel):
                item = item.model_dump()

            if not isinstance(item, dict):
                continue

            record_id = item.get("record_id")

            if record_id is None:
                continue

            record_id = str(record_id)

            # Ignore unexpected IDs rather than assigning them
            # to an unrelated record.
            if record_id not in expected_ids:
                continue

            if record_id in parsed_results:
                duplicates.add(record_id)
                continue

            try:
                result_data = item.get("result")

                if result_data is None:
                    raise ValueError(
                        "Missing 'result' in batch response."
                    )

                validated = MQMClassificationResult.model_validate(
                    result_data
                )

                parsed_results[record_id] = (
                    self._build_validated_evaluation(
                        validated=validated,
                        evidence=record_lookup[record_id].get(
                            "evidence", []
                        ),
                    )
                )

            except Exception as exc:
                parsed_results[record_id] = self._error_result(
                    str(exc)
                )

        for record_id in duplicates:
            parsed_results[record_id] = self._error_result(
                f"{self.provider} returned duplicate results for "
                f"record {record_id}."
            )

        # Explicitly mark any records omitted by the model.
        for record_id in expected_ids:
            if record_id not in parsed_results:
                parsed_results[record_id] = self._error_result(
                    f"{self.provider} did not return a result for "
                    f"record {record_id}."
                )

        return parsed_results

    # =====================================================
    # SHARED PROVIDER REQUEST
    # =====================================================

    def _generate_response(
        self,
        prompt: str,
        schema=None,
    ) -> str:

        if self.provider == "gemini":
            if self.client is None:
                raise ValueError("GEMINI_API_KEY is not set.")

            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty MQM response."
                )

            return response.text

        response = requests.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a careful MQM translation error "
                            "classifier. Return only valid JSON. "
                            "Do not include reasoning or Markdown."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            prompt
                            + "\n\nReturn ONLY the JSON object. "
                            "Do not include reasoning or Markdown."
                        ),
                    },
                ],
                "temperature": 0,
                "max_tokens": 8192,
                "chat_template_kwargs": {
                    "enable_thinking": False,
                },
            },
            timeout=600,
        )

        if not response.ok:
            raise RuntimeError(
                f"Qwen MQM failed: HTTP {response.status_code} - "
                f"{response.text}"
            )

        response.raise_for_status()

        payload = response.json()
        choices = payload.get("choices", [])

        if not choices:
            raise ValueError(
                "Qwen returned no completion choices."
            )

        content = (
            choices[0].get("message", {}).get("content") or ""
        )

        if not content.strip():
            raise ValueError(
                "Qwen returned an empty MQM response. "
                f"Finish reason: {choices[0].get('finish_reason')}"
            )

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
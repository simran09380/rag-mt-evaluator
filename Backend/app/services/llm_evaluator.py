import json
import os
import re
from pathlib import Path
from typing import List, Optional

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from app.prompts.evaluation_prompt import build_evaluation_prompt
from app.schemas.llm_evaluation import LLMEvaluationResult


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


# ---------------------------------------------------------
# Batch response schemas
# ---------------------------------------------------------

class BatchEvaluationItem(BaseModel):
    record_id: str
    evaluation: LLMEvaluationResult


class BatchEvaluationResponse(BaseModel):
    results: List[BatchEvaluationItem] = Field(default_factory=list)


class LLMEvaluator:
    """Evaluate translations using Gemini and local Qwen."""

    def __init__(self, model: str = "gemini-3.5-flash-lite"):
        self.model = model

        self.batch_size = max(
            1,
            int(os.getenv("EVALUATION_BATCH_SIZE", "10")),
        )

        self.qwen_url = os.getenv(
            "QWEN_API_URL",
            "http://127.0.0.1:8081/v1/chat/completions",
        )

        self.qwen_model = os.getenv(
            "QWEN_API_MODEL",
            "qwen3.5-4b-local",
        )

        api_key = os.getenv("GEMINI_API_KEY")
        self.client = genai.Client(api_key=api_key) if api_key else None

    # =====================================================
    # EXISTING SINGLE-SENTENCE EVALUATION
    # =====================================================

    def evaluate(
        self,
        source: str,
        translation: str,
        source_lang: str,
        target_lang: str,
        domain: Optional[str] = None,
        reference: Optional[str] = None,
        evidence: Optional[list] = None,
        metrics: Optional[dict] = None,
        evaluation_instructions: Optional[str] = None,
    ) -> dict:

        prompt = build_evaluation_prompt(
            source=source,
            translation=translation,
            source_lang=source_lang,
            target_lang=target_lang,
            domain=domain,
            reference=reference,
            evidence=evidence,
            metrics=metrics,
            evaluation_instructions=evaluation_instructions,
        )

        valid_ids = self._get_valid_evidence_ids(evidence)

        return {
            "gemini": self._safe_evaluate(
                self._evaluate_gemini,
                prompt,
                valid_ids,
            ),
            "qwen": self._safe_evaluate(
                self._evaluate_qwen,
                prompt,
                valid_ids,
            ),
        }

    # =====================================================
    # NEW: BATCH EVALUATION
    # =====================================================

    def evaluate_batch(self, records: list) -> dict:
        """
        Evaluate multiple translation records in batches.

        Each record should contain:
            record_id (or id)
            source
            translation (or hypothesis)
            source_lang
            target_lang

        Optional fields:
            domain, reference, evidence, metrics,
            evaluation_instructions

        Returns:
            {
                "record_id_1": {
                    "gemini": {...},
                    "qwen": {...}
                },
                "record_id_2": {
                    "gemini": {...},
                    "qwen": {...}
                }
            }
        """

        if not records:
            return {}

        prepared_records = []
        used_ids = set()

        for index, record in enumerate(records):
            item = dict(record)

            record_id = item.get("record_id", item.get("id"))

            if record_id is None:
                record_id = f"record_{index + 1}"

            record_id = str(record_id)

            if record_id in used_ids:
                raise ValueError(
                    f"Duplicate record_id in batch: {record_id}"
                )

            used_ids.add(record_id)
            item["record_id"] = record_id

            prepared_records.append(item)

        output = {}

        # Split the input into batches of configured size.
        for start in range(0, len(prepared_records), self.batch_size):
            batch = prepared_records[
                start:start + self.batch_size
            ]

            batch_results = self._evaluate_batch_chunk(batch)
            output.update(batch_results)

        return output

    def _evaluate_batch_chunk(self, records: list) -> dict:
        """Evaluate one batch using Gemini and Qwen."""

        prompts = {}

        for record in records:
            record_id = record["record_id"]

            prompts[record_id] = build_evaluation_prompt(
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
                metrics=record.get("metrics"),
                evaluation_instructions=record.get(
                    "evaluation_instructions"
                ),
            )

        results = {
            record["record_id"]: {
                "gemini": None,
                "qwen": None,
            }
            for record in records
        }

        # Each provider receives one request for this batch.
        providers = (
            ("gemini", self._evaluate_gemini_batch),
            ("qwen", self._evaluate_qwen_batch),
        )

        for provider_name, evaluator in providers:
            try:
                provider_results = evaluator(records, prompts)

                for record in records:
                    record_id = record["record_id"]

                    result = provider_results.get(record_id)

                    if result is None:
                        result = self._error_result(
                            f"{provider_name} returned no result "
                            f"for record {record_id}."
                        )

                    results[record_id][provider_name] = result

            except Exception as exc:
                error_result = self._error_result(str(exc))

                for record in records:
                    results[record["record_id"]][
                        provider_name
                    ] = dict(error_result)

        return results

    # =====================================================
    # BATCH PROMPT BUILDER
    # =====================================================

    def _build_batch_prompt(self, records: list, prompts: dict) -> str:
        """
        Combine individual evaluation prompts into one batch prompt.
        The record IDs associate each result with its original sentence.
        """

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
            "You are evaluating a batch of machine translations.\n\n"
            "Evaluate every record independently. Do not combine the "
            "scores or evidence of different records.\n\n"
            "For each record, follow its evaluation instructions and "
            "evaluate all required dimensions.\n\n"
            "Return exactly one result for every supplied record ID.\n"
            "Preserve each record ID exactly as provided.\n"
            "Do not invent record IDs or omit records.\n\n"
            "Your response must match this JSON structure:\n"
            "{\n"
            '  "results": [\n'
            "    {\n"
            '      "record_id": "the exact record ID",\n'
            '      "evaluation": {\n'
            '        "accuracy": {"score": 1, "judgment": "...", '
            '"evidence_ids": []},\n'
            '        "fluency": {"score": 1, "judgment": "...", '
            '"evidence_ids": []},\n'
            '        "terminology": {"score": 1, "judgment": "...", '
            '"evidence_ids": []},\n'
            '        "named_entities": {"score": 1, "judgment": "...", '
            '"evidence_ids": []},\n'
            '        "factual_consistency": {"score": 1, '
            '"judgment": "...", "evidence_ids": []},\n'
            '        "style": {"score": 1, "judgment": "...", '
            '"evidence_ids": []},\n'
            '        "omissions": {"score": 1, "judgment": "...", '
            '"evidence_ids": []},\n'
            '        "additions": {"score": 1, "judgment": "...", '
            '"evidence_ids": []}\n'
            "      }\n"
            "    }\n"
            "  ]\n"
            "}\n\n"
            "Important:\n"
            "- Return valid JSON only. No Markdown or extra commentary.\n"
            "- Each evaluation must contain all eight dimensions.\n"
            "- Use the scoring rules from each individual prompt.\n"
            "- Use only evidence IDs provided for that specific record.\n"
            "- If no evidence supports a judgment, use an empty "
            "evidence_ids list.\n"
            "- Do not reuse evidence IDs from one record in another.\n\n"
            "RECORDS TO EVALUATE:\n"
            + "\n".join(sections)
        )

    # =====================================================
    # GEMINI BATCH EVALUATION
    # =====================================================

    def _evaluate_gemini_batch(
        self,
        records: list,
        prompts: dict,
    ) -> dict:

        if self.client is None:
            raise ValueError("GEMINI_API_KEY is not set.")

        batch_prompt = self._build_batch_prompt(records, prompts)

        response = self.client.models.generate_content(
            model=self.model,
            contents=batch_prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
                response_schema=BatchEvaluationResponse,
            ),
        )

        if not response.text:
            raise ValueError("Gemini returned an empty batch response.")

        try:
            parsed = BatchEvaluationResponse.model_validate_json(
                response.text
            )
        except ValidationError as exc:
            raise ValueError(
                f"Gemini batch schema validation failed: {exc}"
            ) from exc

        return self._validate_batch_results(
            records=records,
            items=parsed.results,
            provider="gemini",
            model_name=self.model,
        )

    # =====================================================
    # QWEN BATCH EVALUATION
    # =====================================================

    def _evaluate_qwen_batch(
        self,
        records: list,
        prompts: dict,
    ) -> dict:

        batch_prompt = self._build_batch_prompt(records, prompts)

        print(f"\n[QWEN] Starting batch evaluation")
        print(f"[QWEN] Number of records: {len(records)}")
        print(f"[QWEN] Prompt characters: {len(batch_prompt)}")
        print(f"[QWEN] Request URL: {self.qwen_url}")

        response = requests.post(
            self.qwen_url,
            json={
                "model": self.qwen_model,
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            batch_prompt
                            + "\n\nReturn ONLY the JSON object. "
                            "Do not include reasoning or Markdown."
                        ),
                    }
                ],
                "temperature": 0,
                "max_tokens": 8192,
                "chat_template_kwargs": {
                    "enable_thinking": False,
                },
            },
            timeout=600,
        )

        response.raise_for_status()
        print("[QWEN] HTTP status:", response.status_code)
        payload = response.json()

        choices = payload.get("choices", [])

        if not choices:
            raise ValueError("Qwen returned no choices for the batch.")

        message = choices[0].get("message") or {}
        content = message.get("content")

        if not content:
            raise ValueError(
                "Qwen returned empty batch content. "
                f"Finish reason: {choices[0].get('finish_reason')}"
            )

        raw_result = self._parse_json_response(content)

        if isinstance(raw_result, dict) and "results" in raw_result:
            items = raw_result["results"]
        else:
            raise ValueError(
                "Qwen batch response must contain a 'results' list."
            )

        if not isinstance(items, list):
            raise ValueError(
                "Qwen batch response 'results' must be a list."
            )

        return self._validate_batch_results(
            records=records,
            items=items,
            provider="qwen",
            model_name=self.qwen_model,
        )

    # =====================================================
    # BATCH RESULT VALIDATION
    # =====================================================

    def _validate_batch_results(
        self,
        records: list,
        items: list,
        provider: str,
        model_name: str,
    ) -> dict:
        """
        Validate each result separately.

        A missing, duplicated, or invalid result for one record will
        not silently be assigned to another record.
        """

        expected_ids = {
            record["record_id"]
            for record in records
        }

        output = {}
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

            if record_id not in expected_ids:
                continue

            if record_id in output:
                duplicates.add(record_id)
                continue

            try:
                evaluation_data = item.get("evaluation")

                if evaluation_data is None:
                    raise ValueError(
                        "Missing 'evaluation' in batch result."
                    )

                evaluation = LLMEvaluationResult.model_validate(
                    evaluation_data
                )

                output[record_id] = {
                    "evaluation": evaluation.model_dump(),
                    "model": model_name,
                    "supported_by_evidence": True,
                }

            except (ValidationError, ValueError, TypeError) as exc:
                output[record_id] = self._error_result(
                    f"Invalid evaluation for record {record_id}: {exc}"
                )

        # Invalidate duplicate IDs rather than choosing an arbitrary result.
        for record_id in duplicates:
            output[record_id] = self._error_result(
                f"{provider} returned duplicate results for "
                f"record {record_id}."
            )

        # Validate evidence IDs against each record's own evidence.
        record_lookup = {
            record["record_id"]: record
            for record in records
        }

        for record_id, result in list(output.items()):
            if result.get("evaluation") is None:
                continue

            record = record_lookup[record_id]
            valid_ids = self._get_valid_evidence_ids(
                record.get("evidence", [])
            )

            try:
                validated = self._validate_result(
                    result["evaluation"],
                    valid_ids,
                )

                result["evaluation"] = validated

            except (ValidationError, ValueError, TypeError) as exc:
                output[record_id] = self._error_result(
                    f"Evidence or schema validation failed for "
                    f"record {record_id}: {exc}"
                )

        # Mark omitted records explicitly.
        for record_id in expected_ids:
            if record_id not in output:
                output[record_id] = self._error_result(
                    f"{provider} did not return a result for "
                    f"record {record_id}."
                )

        return output

    # =====================================================
    # EXISTING PROVIDER METHODS
    # =====================================================

    def _evaluate_gemini(self, prompt, valid_ids):
        if self.client is None:
            raise ValueError("GEMINI_API_KEY is not set.")

        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
                response_schema=LLMEvaluationResult,
            ),
        )

        if not response.text:
            raise ValueError("Gemini returned an empty response.")

        try:
            data = LLMEvaluationResult.model_validate_json(
                response.text
            ).model_dump()
        except ValidationError as exc:
            raise ValueError(
                f"Gemini schema validation failed: {exc}"
            ) from exc

        data = self._validate_result(data, valid_ids)

        return {
            "evaluation": data,
            "model": self.model,
            "supported_by_evidence": True,
        }

    def _evaluate_qwen(self, prompt, valid_ids):
        qwen_prompt = (
            prompt
            + "\n\nReturn ONLY a valid JSON object. "
            "Do not include Markdown or reasoning. "
            "Every evaluation dimension must contain score, "
            "judgment, and evidence_ids. "
            "Use only evidence IDs supplied in the prompt."
        )

        response = requests.post(
            self.qwen_url,
            json={
                "model": self.qwen_model,
                "messages": [
                    {
                        "role": "user",
                        "content": qwen_prompt,
                    }
                ],
                "temperature": 0,
                "max_tokens": 1800,
                "chat_template_kwargs": {
                    "enable_thinking": False,
                },
            },
            timeout=300,
        )

        response.raise_for_status()
        payload = response.json()

        choices = payload.get("choices", [])

        if not choices:
            raise ValueError("Qwen returned no choices.")

        message = choices[0].get("message") or {}
        content = message.get("content")

        if not content:
            raise ValueError(
                "Qwen returned empty content. "
                f"Finish reason: {choices[0].get('finish_reason')}"
            )

        raw_result = self._parse_json_response(content)

        if isinstance(raw_result, dict) and "evaluation" in raw_result:
            raw_result = raw_result["evaluation"]

        data = self._validate_result(raw_result, valid_ids)

        return {
            "evaluation": data,
            "model": self.qwen_model,
            "supported_by_evidence": True,
        }

    # =====================================================
    # SHARED HELPERS
    # =====================================================

    def _safe_evaluate(self, evaluator, prompt, valid_ids):
        try:
            return evaluator(prompt, valid_ids)
        except Exception as exc:
            return self._error_result(str(exc))

    @staticmethod
    def _error_result(message: str) -> dict:
        return {
            "evaluation": None,
            "model": None,
            "supported_by_evidence": False,
            "error": message,
        }

    @staticmethod
    def _get_valid_evidence_ids(evidence) -> set:
        valid_ids = set()

        for item in evidence or []:
            if not isinstance(item, dict):
                continue

            evidence_id = item.get("id")

            if evidence_id is not None:
                valid_ids.add(evidence_id)

        return valid_ids

    def _validate_result(self, raw_result, valid_ids):
        result = LLMEvaluationResult.model_validate(raw_result)
        data = result.model_dump()

        for dimension, judgment in data.items():
            if not isinstance(judgment, dict):
                continue

            invalid_ids = [
                evidence_id
                for evidence_id in judgment.get("evidence_ids", [])
                if evidence_id not in valid_ids
            ]

            if invalid_ids:
                raise ValueError(
                    f"{dimension} contains invalid evidence IDs: "
                    f"{invalid_ids}"
                )

        return data

    @staticmethod
    def _parse_json_response(content: str) -> dict:
        """Parse a JSON object, including responses wrapped in code fences."""

        content = content.strip()

        content = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            content,
            flags=re.IGNORECASE,
        ).strip()

        start = content.find("{")
        end = content.rfind("}")

        if start == -1 or end == -1 or end < start:
            raise ValueError(
                "The model did not return a complete JSON object."
            )

        json_text = content[start:end + 1]

        try:
            result = json.loads(json_text)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Model returned malformed JSON: {exc}. "
                f"Response preview: {content[:500]}"
            ) from exc

        if not isinstance(result, dict):
            raise ValueError("The model response must be a JSON object.")

        return result
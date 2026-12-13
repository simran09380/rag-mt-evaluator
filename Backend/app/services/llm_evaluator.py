import json
import os
import re
from typing import  Optional
from app.prompts.evaluation_prompt import build_evaluation_prompt
from app.schemas.llm_evaluation import LLMEvaluationResult
from llama_cpp import Llama



class LLMEvaluator:
    """Evaluate translations using local Qwen."""

    def __init__(
        self,
        qwen_llm: Optional[Llama] = None
    ):
        self.batch_size = max(
            1,
            int(os.getenv("EVALUATION_BATCH_SIZE", "10"))
        )

        self.qwen_llm = qwen_llm

        self.qwen_model = os.getenv(
            "QWEN_MODEL_NAME",
            "Qwen3-1.7B-Q4_K_M"
        )

        if self.qwen_llm is None:
            raise ValueError("In-process Qwen model was not provided.")

        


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
            "qwen": self._safe_evaluate(
                self._evaluate_qwen,
                prompt,
                valid_ids,
            )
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
                    "qwen": {...}
                },
                "record_id_2": {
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
        """Evaluate one batch using local Qwen."""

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
                "qwen": None,
            }
            for record in records
        }

        # Process the batch using the local Qwen model.
        providers = (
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
                print(
                    f"[{provider_name.upper()}] "
                    f"Batch evaluation failed: "
                    f"{type(exc).__name__}: {exc}"
                )

                error_result = self._error_result(str(exc))
            

                for record in records:
                    results[record["record_id"]][
                        provider_name
                    ] = dict(error_result)

        return results

    
    # =====================================================
    # QWEN BATCH EVALUATION
    # =====================================================

    
    def _evaluate_qwen_batch(self, records: list, prompts: dict) -> dict:
        """
        Evaluate each record using the already loaded local Qwen model.
        Each record is evaluated independently.
        """

        if self.qwen_llm is None:
            raise ValueError("Qwen model is not loaded.")

        print("\n[QWEN] Starting batch evaluation")
        print(f"[QWEN] Number of records: {len(records)}")

        results = {}

        for index, record in enumerate(records, start=1):

            record_id = record["record_id"]

            print(
                f"[QWEN] Evaluating record "
                f"{index}/{len(records)}: {record_id}"
            )

            valid_ids = self._get_valid_evidence_ids(
                record.get("evidence", [])
            )

            try:
                result = self._evaluate_qwen(
                    prompts[record_id],
                    valid_ids
                )

                results[record_id] = result

            except Exception as exc:

                print(
                    f"[QWEN] Failed for {record_id}: "
                    f"{type(exc).__name__}: {exc}"
                )

                results[record_id] = self._error_result(str(exc))

        print("[QWEN] Batch evaluation completed.")

        return results

    # =====================================================
    # EXISTING PROVIDER METHODS
    # =====================================================
    
    def _evaluate_qwen(self, prompt, valid_ids):

        if self.qwen_llm is None:
            raise ValueError("Qwen model is not loaded.")

        qwen_prompt = (
            "/no_think\n"
            + prompt
            + "\n\nReturn ONLY a valid JSON object. "
            "Do not include Markdown or reasoning. "
            "Every evaluation dimension must contain score, "
            "judgment, and evidence_ids. "
            "Use only evidence IDs supplied in the prompt."
        )

        response = self.qwen_llm.create_chat_completion(
            messages=[
                {
                    "role": "user",
                    "content": qwen_prompt
                }
            ],
            temperature=0,
            max_tokens=1800
        )

        choices = response.get("choices", [])

        if not choices:
            raise ValueError("Qwen returned no choices.")

        content = choices[0].get("message", {}).get("content")

        if not content:
            raise ValueError("Qwen returned empty content.")

        print("[QWEN] Evaluation response received.")

        raw_result = self._parse_json_response(content)

        if isinstance(raw_result, dict) and "evaluation" in raw_result:
            raw_result = raw_result["evaluation"]

        data = self._validate_result(raw_result, valid_ids)

        return {
            "evaluation": data,
            "model": self.qwen_model,
            "supported_by_evidence": True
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
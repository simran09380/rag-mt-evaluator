from app.metrics.metric_engine import calculate_all_metrics
from app.ingestion.pipeline import ingest_dataset
from pipeline.preprocessing_pipeline import preprocess
from app.chunking.pipeline import build_chunks
from app.ingestion.validator import detect_dataset_type
from app.embeddings.embeddings import embed_chunks
from app.indexing.index_manager import IndexManager
from app.indexing.index_builder import build_indexes
from app.query_generation.pipeline import generate_queries
from app.retrieval.query_retrieval_service import QueryRetrievalService
from app.services.llm_evaluator import LLMEvaluator
from app.services.mqm_service import MQMService
from app.fusion.score_fusion import ScoreFusion

import uuid

index_manager = IndexManager()

def build_llm_evidence(retrieval_results, max_items=15):

    evidence = []
    seen = set()

    if not isinstance(retrieval_results, dict):
        return evidence

    for query_type, query_data in retrieval_results.items():

        if not isinstance(query_data, dict):
            continue

        results = query_data.get("results", [])

        if not isinstance(results, list):
            continue

        for result in results:

            if not isinstance(result, dict):
                continue

            source_text = result.get("source")

            translation_text = (
                result.get("target_text")
                or result.get("target")
            )

            if not translation_text:
                translation_text = None

            evidence_type = (
                result.get("chunk_type")
                or query_type
                or "retrieved"
            )

            relevance = result.get("relevance")

            chunk_id = result.get("chunk_id")

            dedupe_key = (
                chunk_id,
                source_text,
                translation_text,
                evidence_type
            )

            if dedupe_key in seen:
                continue

            seen.add(dedupe_key)

            evidence.append({
                "id": f"E{len(evidence) + 1}",
                "chunk_id": chunk_id,
                "source": source_text,
                "translation": translation_text,
                "type": evidence_type,

                # Module 6 reranking information
                "relevance": result.get("relevance"),
                "semantic_score": result.get("semantic_score"),
                "source_similarity": result.get("source_similarity"),
                "hypothesis_similarity": result.get("hypothesis_similarity"),
                "language_pair_score": result.get("language_pair_score"),
                "terminology_score": result.get("terminology_score"),
                "entity_score": result.get("entity_score"),
                "authority_score": result.get("authority_score"),
                "verification_score": result.get("verification_score"),
            })

            if len(evidence) >= max_items:
                return evidence

    return evidence

async def evaluate(
    file,
    source,
    hypothesis,
    reference,
    source_lang,
    target_lang,
    domain,
    llm_evaluator: LLMEvaluator,
    mqm_service: MQMService,
):

   
    # ==================================================
    # FILE INPUT
    # ==================================================
    if file:

        # -------------------------
        # MODULE 1: INGESTION
        # -------------------------
        dataset = ingest_dataset(file)

        dataset_type = detect_dataset_type(
            dataset["data"]
        )

        # ==================================================
        # TRANSLATION DATASET
        # ==================================================
        if dataset_type == "translation":

            processed_records = []
            term_records = []
            entity_records = []

            for record in dataset["data"]:

                # -------------------------
                # MODULE 2: PREPROCESSING
                # -------------------------
                preprocessing_result = preprocess(
                    record["source"],
                    record["hypothesis"],
                    source_lang=record.get("source_lang"),
                    target_lang=record.get("target_lang"),
                )
                record["preprocessing"] = preprocessing_result

                # -------------------------
                # MODULE 7: METRICS
                # -------------------------
                metric_results = calculate_all_metrics(
                    source=record["source"],
                    hypothesis=record["hypothesis"],
                    reference=record.get("reference")
                )

                record["metrics"] = metric_results

                

                processed_records.append(record)

                # -------------------------
                # TERMINOLOGY
                # -------------------------
                source_language = (
                    preprocessing_result["source_language"]
                )

                target_language = (
                    preprocessing_result["target_language"]
                )

                for term in preprocessing_result[
                    "source_terminology"
                ]:

                    term_records.append({
                        "term": term["term"],
                        "language": source_language,
                        "domain": record.get("domain", "general"),
                        "source_type": "extracted_terminology",
                        "authority": "unknown",
                        "document_id": record.get("document_id"),
                    })

                for term in preprocessing_result[
                    "target_terminology"
                ]:

                    term_records.append({
                        "term": term["term"],
                        "language": target_language,
                        "domain": record.get("domain", "general"),
                        "source_type": "extracted_terminology",
                        "authority": "unknown",
                        "document_id": record.get("document_id"),
                    })

                # -------------------------
                # NAMED ENTITIES
                # -------------------------
                for sentence_entities in preprocessing_result[
                    "source_entities"
                ]:

                    for entity in sentence_entities:

                        entity_records.append({
                            "entity": entity["entity"],
                            "label": entity["label"],
                            "language": source_language,
                            "domain": record.get("domain", "general"),
                            "source_type": (
                                "named_entity_extraction"
                            ),
                            "authority": "unknown",
                            "document_id": record.get("document_id"),
                        })

                for sentence_entities in preprocessing_result[
                    "target_entities"
                ]:

                    for entity in sentence_entities:

                        entity_records.append({
                            "entity": entity["entity"],
                            "label": entity["label"],
                            "language": target_language,
                            "domain": record.get("domain", "general"),
                            "source_type": (
                                "named_entity_extraction"
                            ),
                            "authority": "unknown",
                            "document_id": record.get("document_id"),
                        })

            # -------------------------
            # UPDATE DATA
            # -------------------------
            dataset["data"] = processed_records

            # -------------------------
            # MODULE 4: CHUNKING
            # -------------------------
            chunk_result = build_chunks(
                sentence_records=dataset["data"],
                term_records=term_records,
                entity_records=entity_records
            )

            embedded_chunks = embed_chunks(
                chunk_result["valid_chunks"]
            )

            chunk_result["valid_chunks"] = embedded_chunks

            build_indexes(
                embedded_chunks,
                index_manager
            )

            # ==================================================
            # MODULE 3 + MODULE 5: QUERY GENERATION + RETRIEVAL
            # ==================================================

            query_results = []
            evaluation_inputs = []
            record_lookup = {}

            
            score_fusion = ScoreFusion()

            print("\n========== CURRENT CHUNK DIAGNOSTIC ==========")

            if embedded_chunks:
                sample = embedded_chunks[0]

                print("Top-level keys:", list(sample.keys()))

                print("Document ID:", sample.get("document_id"))

                print("Metadata:", {
                    k: v for k, v in sample.get("metadata", {}).items()
                    if "embedding" not in k.lower()
                })

                print("Total chunks:", len(embedded_chunks))
            else:
                print("No embedded chunks found!")

            print("==============================================\n")
            query_retrieval_service = QueryRetrievalService(
                chunks=embedded_chunks,
                index_manager=index_manager
            )

            # First retrieve evidence for every record.
            # Then evaluate the records in batches.
            for index, record in enumerate(dataset["data"]):

                record_queries = generate_queries(
                    source_text=record["source"],
                    mt_output=record["hypothesis"],
                    source_lang=record.get("source_lang"),
                    target_lang=record.get("target_lang"),
                    domain=record.get("domain") or "general"
                )

                record_retrieval = (
                    query_retrieval_service.retrieve_generated_queries(
                        generated_queries=record_queries,
                        source_text=record["source"],
                        mt_output=record["hypothesis"],
                        query_metadata={
                            "language": record.get("source_lang"),
                            "domain": record.get("domain")
                        },
                        index_type="source",
                        top_k=5
                    )
                )

                evidence_items = build_llm_evidence(
                    record_retrieval,
                    max_items=5,
                )

                # Ensure every record has a stable, unique ID for batch mapping.
                record_id = str(
                    record.get("id")
                    if record.get("id") is not None
                    else f"record_{index + 1}"
                )

                if record_id in record_lookup:
                    record_id = f"{record_id}_{index + 1}"

                record_lookup[record_id] = {
                    "record": record,
                    "evidence": evidence_items,
                }

                query_results.append({
                    "record_id": record.get("id", record_id),
                    "queries": record_queries,
                    "retrieval": record_retrieval
                })

                evaluation_inputs.append({
                    "record_id": record_id,
                    "source": record["source"],
                    "translation": record["hypothesis"],
                    "source_lang": record.get("source_lang"),
                    "target_lang": record.get("target_lang"),
                    "domain": record.get("domain"),
                    "reference": record.get("reference"),
                    "evidence": evidence_items,
                    "metrics": record.get("metrics") or {},
                    "evaluation_instructions": None,
                })

            # ==================================================
            # MODULE 8: BATCH LLM EVALUATION
            # ==================================================

            # Evaluate all records through the shared Qwen model.
            # Each record is evaluated independently within configured batches.
            llm_batch_results = llm_evaluator.evaluate_batch(
                evaluation_inputs
            )

            # ==================================================
            # MODULE 9: BATCH MQM + MODULE 10: SCORE FUSION
            # ==================================================

            for record_id, context in record_lookup.items():
                record = context["record"]
                evidence_items = context["evidence"]

                llm_evaluations = llm_batch_results.get(
                    record_id,
                    {
                        
                        "qwen": {
                            "evaluation": None,
                            "model": None,
                            "supported_by_evidence": False,
                            "error": "No batch evaluation result returned.",
                        }
                    }
                )

                # Initialise result containers and prepare valid MQM inputs
                # for Qwen.
                mqm_evaluations = {}
                final_evaluations = {}
                for provider in ("qwen",):
                    provider_result = llm_evaluations.get(provider)

                    if (
                        not isinstance(provider_result, dict)
                        or provider_result.get("evaluation") is None
                    ):
                        error_message = (
                            provider_result.get(
                                "error",
                                "LLM evaluation failed; MQM was skipped.",
                            )
                            if isinstance(provider_result, dict)
                            else "Missing or invalid LLM evaluation result."
                        )

                        mqm_evaluations[provider] = {
                            "error": error_message
                        }
                        final_evaluations[provider] = {
                            "error": error_message
                        }
                        continue

                # Store LLM results now; MQM batch calls are performed
                # across the full dataset below.
                record["llm_evaluations"] = llm_evaluations
                record["mqm_evaluations"] = mqm_evaluations
                record["final_evaluations"] = final_evaluations

            # Collect all eligible records per provider and classify MQM
            # in batches across the entire dataset.
            for provider in ("qwen",):
                provider_mqm_inputs = []

                for record_id, context in record_lookup.items():
                    record = context["record"]
                    provider_result = (
                        record.get("llm_evaluations", {}).get(provider)
                    )

                    if (
                        not isinstance(provider_result, dict)
                        or provider_result.get("evaluation") is None
                    ):
                        continue

                    provider_mqm_inputs.append({
                        "record_id": record_id,
                        "source": record["source"],
                        "translation": record["hypothesis"],
                        "source_lang": record.get("source_lang"),
                        "target_lang": record.get("target_lang"),
                        "domain": record.get("domain"),
                        "reference": record.get("reference"),
                        "evidence": context["evidence"],
                        "llm_evaluation": provider_result["evaluation"],
                    })

                if not provider_mqm_inputs:
                    continue

                try:
                    current_mqm_service = mqm_service

                    provider_mqm_results = current_mqm_service.classify_batch(
                        provider_mqm_inputs
                    )
                except Exception as exc:
                    provider_mqm_results = {
                        item["record_id"]: {
                            "error": f"{type(exc).__name__}: {exc}"
                        }
                        for item in provider_mqm_inputs
                    }

                for item in provider_mqm_inputs:
                    record_id = item["record_id"]
                    context = record_lookup[record_id]
                    record = context["record"]

                    mqm_evaluation = provider_mqm_results.get(record_id)

                    if (
                        not isinstance(mqm_evaluation, dict)
                        or "error" in mqm_evaluation
                    ):
                        error_message = (
                            mqm_evaluation.get("error", "MQM batch returned "
                                "no result.")
                            if isinstance(mqm_evaluation, dict)
                            else "MQM batch returned no result."
                        )
                        record["mqm_evaluations"][provider] = {
                            "error": error_message
                        }
                        record["final_evaluations"][provider] = {
                            "error": (
                                "Final score was not calculated because "
                                "MQM evaluation failed."
                            )
                        }
                        continue

                    record["mqm_evaluations"][provider] = mqm_evaluation

                    try:
                        record["final_evaluations"][provider] = (
                            score_fusion.calculate_score(
                                metrics=record.get("metrics") or {},
                                llm_evaluation=record["llm_evaluations"][provider],
                                mqm_evaluation=mqm_evaluation,
                                evidence=context["evidence"],
                            )
                        )
                    except Exception as exc:
                        record["final_evaluations"][provider] = {
                            "error": f"{type(exc).__name__}: {exc}"
                        }

            dataset["chunks"] = chunk_result
            dataset["query_retrieval"] = query_results

            return dataset

    
        # ==================================================
        # PARAGRAPH / DOMAIN DOCUMENT
        # ==================================================
        elif dataset_type == "paragraph":

            paragraph_records = []

            for record in dataset["data"]:

                paragraph_records.append({
                    "text": record["text"],
                    "language": record["language"],
                    "domain": record.get("domain", "general"),
                    "source_type": record["source_type"],
                    "authority": record["authority"],
                    "document_id": record["document_id"],
                    "paragraph_id": record["paragraph_id"]
                })

            # -------------------------
            # MODULE 4: PARAGRAPH CHUNKING
            # -------------------------
            chunk_result = build_chunks(
                paragraph_records=paragraph_records
            )

            embedded_chunks = embed_chunks(
                chunk_result["valid_chunks"]
            )

            chunk_result["valid_chunks"] = embedded_chunks

            build_indexes(
                embedded_chunks,
                index_manager
            )

            
            dataset["chunks"] = chunk_result
            

            return dataset

        elif dataset_type == "section":

            section_records = []

            for record in dataset["data"]:

                section_records.append({
                    "text": record["text"],
                    "language": record["language"],
                    "domain": record.get("domain", "general"),
                    "source_type": record["source_type"],
                    "authority": record["authority"],
                    "document_id": record["document_id"],
                    "section_id": record["section_id"],
                    "section_title": record["section_title"]
                })

            chunk_result = build_chunks(
                section_records=section_records
            )

            embedded_chunks = embed_chunks(
                chunk_result["valid_chunks"]
            )

            chunk_result["valid_chunks"] = embedded_chunks

            build_indexes(
                embedded_chunks,
                index_manager
            )

            

            dataset["chunks"] = chunk_result
            

            return dataset

    # ==================================================
    # SINGLE SENTENCE INPUT
    # ==================================================

    preprocessing_result = preprocess(
            source,
            hypothesis,
            source_lang=source_lang,
            target_lang=target_lang,
        )

    sentence_record = {
        "id": 1,
        "source": source,
        "hypothesis": hypothesis,
        "reference": reference,
        "source_lang": source_lang,
        "target_lang": target_lang,
        "domain": domain,
        "document_id": str(uuid.uuid4()),
    }

    chunk_result = build_chunks(
        sentence_records=[sentence_record]
    )

    embedded_chunks = embed_chunks(
        chunk_result["valid_chunks"]
    )

    chunk_result["valid_chunks"] = embedded_chunks

    build_indexes(
            embedded_chunks,
            index_manager
        )

    # ==================================================
    # MODULE 3: QUERY GENERATION
    # ==================================================

    generated_queries = generate_queries(
        source_text=source,
        mt_output=hypothesis,
        source_lang=source_lang,
        target_lang=target_lang,
        domain=domain
    )

    # ==================================================
    # MODULE 5: HYBRID RETRIEVAL
    # ==================================================


    print("\n========== CURRENT CHUNK DIAGNOSTIC ==========")

    if embedded_chunks:
        sample = embedded_chunks[0]

        print("Top-level keys:", list(sample.keys()))

        print("Document ID:", sample.get("document_id"))

        print("Metadata:", {
            k: v for k, v in sample.get("metadata", {}).items()
            if "embedding" not in k.lower()
        })

        print("Total chunks:", len(embedded_chunks))
    else:
        print("No embedded chunks found!")

    print("==============================================\n")

    query_retrieval_service = QueryRetrievalService(
        chunks=embedded_chunks,
        index_manager=index_manager
    )

    retrieval_results = (
        query_retrieval_service.retrieve_generated_queries(
            generated_queries=generated_queries,
            source_text=source,
            mt_output=hypothesis,
            query_metadata={
                "language": source_lang,
                "domain": domain
            },
            index_type="source",
            top_k=5
        )
    )

    # ==================================================
    # MODULE 7: METRICS
    # ==================================================

    metric_results = calculate_all_metrics(
        source=source,
        hypothesis=hypothesis,
        reference=reference
    )

    
    
    
    # ==================================================
    # MODULE 8: EVIDENCE-GROUNDED LLM EVALUATION
    # ==================================================

    # Convert retrieval results into clean evidence.
    # qwen will receive the retrieved evidence.
    evidence_items = build_llm_evidence(
        retrieval_results
    )

    

    # Run both LLM evaluations using the same inputs.
    llm_evaluations = llm_evaluator.evaluate(
        source=source,
        translation=hypothesis,
        source_lang=source_lang,
        target_lang=target_lang,
        domain=domain,
        reference=reference,
        evidence=evidence_items,
        metrics=metric_results,
        evaluation_instructions=None
    )

    # ==================================================
    # MODULE 9: PROVIDER-SPECIFIC MQM EVALUATION
    # ==================================================

    mqm_evaluations = {}
    final_evaluations = {}

    score_fusion = ScoreFusion()

    for provider in ("qwen",):
        provider_result = llm_evaluations.get(provider)

        # Preserve the error if this provider's LLM evaluation failed.
        if (
            not isinstance(provider_result, dict)
            or provider_result.get("evaluation") is None
        ):
            error_result = (
                provider_result
                if isinstance(provider_result, dict)
                else {"error": "Missing or invalid LLM evaluation result."}
            )

            mqm_evaluations[provider] = {
                "error": error_result.get(
                    "error",
                    "LLM evaluation was unsuccessful; MQM was skipped."
                )
            }

            final_evaluations[provider] = {
                "error": error_result.get(
                    "error",
                    "Final score was not calculated because LLM evaluation failed."
                )
            }

            continue

        # Use the shared Qwen MQM service.
        try:
            current_mqm_service = mqm_service

            mqm_evaluation = current_mqm_service.classify(
                source=source,
                translation=hypothesis,
                source_lang=source_lang,
                target_lang=target_lang,
                domain=domain,
                reference=reference,
                evidence=evidence_items,
                llm_evaluation=provider_result["evaluation"],
            )

            mqm_evaluations[provider] = mqm_evaluation

        except Exception as exc:
            mqm_evaluations[provider] = {
                "error": f"{type(exc).__name__}: {exc}"
            }

            final_evaluations[provider] = {
                "error": "Final score was not calculated because MQM evaluation failed."
            }

            continue

        # ==================================================
        # MODULE 10: PROVIDER-SPECIFIC SCORE FUSION
        # ==================================================

        try:
            final_evaluations[provider] = (
                score_fusion.calculate_score(
                    metrics=metric_results,
                    llm_evaluation=provider_result,
                    mqm_evaluation=mqm_evaluation,
                    evidence=evidence_items,
                )
            )

        except Exception as exc:
            final_evaluations[provider] = {
                "error": f"{type(exc).__name__}: {exc}"
            }

    # ==================================================
    # FINAL RESPONSE
    # ==================================================

    return {
        "source": source,
        "hypothesis": hypothesis,
        "reference": reference,
        "preprocessing": preprocessing_result,
        "chunks": chunk_result,
        "queries": generated_queries,
        "retrieval": retrieval_results,
        "metrics": metric_results,
        "llm_evaluations": llm_evaluations,
        "mqm_evaluations": mqm_evaluations,
        "final_evaluations": final_evaluations,
    }

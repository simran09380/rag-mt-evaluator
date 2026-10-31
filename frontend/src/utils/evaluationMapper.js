function getQualityLabel(score) {
  if (typeof score !== "number") return "Not Available";
  if (score >= 90) return "Excellent";
  if (score >= 75) return "Good";
  if (score >= 60) return "Needs Review";
  return "Poor";
}

function scoreFromLLM(dimension) {
  if (!dimension || typeof dimension.score !== "number") {
    return 0;
  }

  return dimension.score * 20;
}

function getLLMDimensions(llm = {}) {
  return {
    accuracy: scoreFromLLM(llm.accuracy),
    fluency: scoreFromLLM(llm.fluency),
    terminology: scoreFromLLM(llm.terminology),
    named_entities: scoreFromLLM(llm.named_entities),
    factual_consistency: scoreFromLLM(llm.factual_consistency),
    style: scoreFromLLM(llm.style),
    omissions: scoreFromLLM(llm.omissions),
    additions: scoreFromLLM(llm.additions),
  };
}

function mapMQMToErrorAnalysis(mqm = {}) {
  const errors = Array.isArray(mqm?.errors) ? mqm.errors : [];

  // A provider failure is not the same as zero translation errors.
  if (mqm?.error) {
    return {
      status: "failed",
      error: mqm.error,
      total_errors: null,
      total_penalty: null,
      major_errors: null,
      minor_errors: null,
      categories: [],
      errors: [],
    };
  }

  return {
    status: "completed",
    total_errors: mqm?.total_errors ?? errors.length,
    total_penalty: mqm?.total_penalty ?? 0,
    major_errors: errors.filter(
      (error) =>
        String(error?.severity || "").toLowerCase() === "major"
    ).length,
    minor_errors: errors.filter(
      (error) =>
        String(error?.severity || "").toLowerCase() === "minor"
    ).length,
    categories: [],
    errors,
  };
}

function mapRetrievalToEvidence(retrieval) {
  if (!retrieval || typeof retrieval !== "object") {
    return [];
  }

  const allEvidence = [];

  Object.entries(retrieval).forEach(([queryType, queryData]) => {
    const results = queryData?.results;

    if (!Array.isArray(results)) return;

    results.forEach((item) => {
      allEvidence.push({
        id: item?.id || `temp-${allEvidence.length}`,
        title:
          item?.metadata?.source_type ||
          item?.chunk_type ||
          "Retrieved Evidence",
        content:
          item?.text ||
          item?.target ||
          item?.target_text ||
          item?.source ||
          "",
        relevance: Number(item?.relevance ?? 0),
        authority: Number(item?.authority_score ?? 0),
        used_for: queryType,
        query_type: queryType,
        chunk_type:
          item?.chunk_type ||
          item?.metadata?.chunk_type ||
          "",
        source: item?.source || "",
        target: item?.target || item?.target_text || "",
        semantic_score: Number(item?.semantic_score ?? 0),
        source_similarity: Number(item?.source_similarity ?? 0),
        hypothesis_similarity: Number(item?.hypothesis_similarity ?? 0),
        terminology_score: Number(item?.terminology_score ?? 0),
        entity_score: Number(item?.entity_score ?? 0),
        verification_score: Number(item?.verification_score ?? 0),
      });
    });
  });

  const uniqueEvidence = Array.from(
    new Map(
      allEvidence.map((item) => [
        `${item.title}-${item.content}`,
        item,
      ])
    ).values()
  );

  uniqueEvidence.sort((a, b) => b.relevance - a.relevance);

  return uniqueEvidence.slice(0, 3).map((item, index) => ({
    ...item,
    id: `E${index + 1}`,
  }));
}

function mapProviderResult(result, provider) {
  const llmResponse =
    result?.llm_evaluations?.[provider] ||
    result?.llm_evaluation_by_provider?.[provider] ||
    {};

  const llm = llmResponse?.evaluation || {};

  const mqm =
    result?.mqm_evaluations?.[provider] ||
    result?.mqm_evaluation_by_provider?.[provider] ||
    {};

  const finalEvaluation =
    result?.final_evaluations?.[provider] ||
    result?.final_evaluation_by_provider?.[provider] ||
    {};

  const finalScore =
    typeof finalEvaluation?.final_score === "number"
      ? finalEvaluation.final_score
      : null;

  return {
    provider,
    model: llmResponse?.model || provider,
    llm_evaluation: {
      ...llm,
      model: llmResponse?.model || provider,
      supported_by_evidence:
        llmResponse?.supported_by_evidence ?? false,
    },
    dimension_scores: getLLMDimensions(llm),
    mqm_evaluation: mqm,
    error_analysis: mapMQMToErrorAnalysis(mqm),
    final_evaluation: finalEvaluation,
    overall_score: finalScore,
    quality_label: getQualityLabel(finalScore),
    evaluation_status: {
      llm: llmResponse?.error ? "failed" : "completed",
      mqm: mqm?.error ? "failed" : "completed",
      final_score: finalEvaluation?.error
        ? "failed"
        : finalScore === null
          ? "unavailable"
          : "completed",
    },
  };
}

export function mapEvaluationResponse(result = {}) {
  const metrics = result?.metrics || {};
  const referenceMetrics = metrics?.reference_based || {};
  const referenceFreeMetrics = metrics?.reference_free || {};

  const retrievedEvidence = mapRetrievalToEvidence(result?.retrieval);

  const hasParallelResults = Boolean(
    result?.llm_evaluations ||
    result?.mqm_evaluations ||
    result?.final_evaluations ||
    result?.llm_evaluation_by_provider ||
    result?.final_evaluation_by_provider
  );

  const providerEvaluations = hasParallelResults
    ? {
        gemini: mapProviderResult(result, "gemini"),
        qwen: mapProviderResult(result, "qwen"),
      }
    : null;

  // Maintain compatibility with existing components that expect
  // a single evaluation. Gemini is the default when available.
  const primaryProvider = providerEvaluations
    ? providerEvaluations.gemini?.overall_score !== null
      ? "gemini"
      : providerEvaluations.qwen?.overall_score !== null
        ? "qwen"
        : "gemini"
    : null;

  const primary = primaryProvider
    ? providerEvaluations[primaryProvider]
    : null;

  // Support the old, single-provider backend response format.
  const legacyFinal = result?.final_evaluation || {};
  const legacyLLMResponse = result?.llm_evaluation || {};
  const legacyLLM = legacyLLMResponse?.evaluation || {};
  const legacyMQM = result?.mqm_evaluation || {};

  const finalEvaluation =
    primary?.final_evaluation || legacyFinal;

  const llmEvaluation =
    primary?.llm_evaluation || {
      ...legacyLLM,
      model: legacyLLMResponse?.model || null,
      supported_by_evidence:
        legacyLLMResponse?.supported_by_evidence ?? false,
    };

  const mqmEvaluation =
    primary?.mqm_evaluation || legacyMQM;

  const overallScore =
    primary?.overall_score ??
    (typeof legacyFinal?.final_score === "number"
      ? legacyFinal.final_score
      : 0);

  return {
    sentence_id: 1,

    source_language:
      result?.preprocessing?.source_language || "en",

    target_language:
      result?.preprocessing?.target_language || "hi",

    source_sentence: result?.source || "",
    machine_translation: result?.hypothesis || "",
    reference: result?.reference || "",

    overall_score: overallScore,
    quality_label: getQualityLabel(
      primary?.overall_score ??
        (typeof legacyFinal?.final_score === "number"
          ? legacyFinal.final_score
          : null)
    ),

    confidence: finalEvaluation?.confidence ?? null,

    traditional_metrics: {
      BLEU: referenceMetrics?.bleu ?? 0,
      chrF: referenceMetrics?.chrf ?? 0,
      "chrF++": referenceMetrics?.chrf_plus_plus ?? 0,
      METEOR: referenceMetrics?.meteor ?? 0,
      TER: referenceMetrics?.ter ?? 0,
      BERTScore: referenceMetrics?.bertscore ?? 0,
      COMET: referenceMetrics?.comet ?? 0,
    },

    reference_free_metrics: {
      multilingual_similarity:
        referenceFreeMetrics?.multilingual_similarity ?? 0,
      word_alignment_coverage:
        referenceFreeMetrics?.word_alignment_coverage ?? 0,
      entity_preservation:
        referenceFreeMetrics?.entity_preservation ?? 0,
      terminology_accuracy:
        referenceFreeMetrics?.terminology_accuracy ?? 0,
      length_ratio:
        referenceFreeMetrics?.length_ratio ?? 0,
      untranslated_token_ratio:
        referenceFreeMetrics?.untranslated_token_ratio ?? 0,
    },

    dimension_scores:
      primary?.dimension_scores || getLLMDimensions(legacyLLM),

    llm_evaluation: llmEvaluation,
    mqm_evaluation: mqmEvaluation,
    error_analysis: mapMQMToErrorAnalysis(mqmEvaluation),
    retrieved_evidence: retrievedEvidence,
    final_evaluation: finalEvaluation,

    // New fields for the Gemini vs Qwen comparison.
    provider_evaluations: providerEvaluations,
    llm_evaluations: result?.llm_evaluations || {},
    mqm_evaluations: result?.mqm_evaluations || {},
    final_evaluations: result?.final_evaluations || {},
    primary_provider: primaryProvider,

    // Keep the raw response for debugging and future components.
    raw_response: result,
  };
}

export function mapDatasetResults(datasetResult) {
  const records = Array.isArray(datasetResult?.data)
    ? datasetResult.data
    : [];

  return records.map((record) => {
    const geminiScore =
      record?.final_evaluations?.gemini?.final_score;

    const qwenScore =
      record?.final_evaluations?.qwen?.final_score;

    // Gemini primary; Qwen fallback
    const finalScore =
      typeof geminiScore === "number"
        ? geminiScore
        : typeof qwenScore === "number"
        ? qwenScore
        : null;

    const geminiErrors =
      record?.mqm_evaluations?.gemini?.total_errors;

    const qwenErrors =
      record?.mqm_evaluations?.qwen?.total_errors;

    const errorCount =
      typeof geminiErrors === "number"
        ? geminiErrors
        : typeof qwenErrors === "number"
        ? qwenErrors
        : null;

    return {
      sentence_id: record?.id,
      source: record?.source || "",
      translation: record?.hypothesis || "",
      reference: record?.reference || "",

      overall_score: finalScore,

      gemini_score:
        typeof geminiScore === "number" ? geminiScore : null,

      qwen_score:
        typeof qwenScore === "number" ? qwenScore : null,

      quality_label:
        finalScore === null
          ? "Not Available"
          : getQualityLabel(finalScore),

      error_count: errorCount,
      rawRecord: record,
    };
  });
}

export function mapDatasetRecordToEvaluation(
  record,
  datasetResult
) {
  if (!record) return null;

  // Reuse the single-sentence mapper so parallel-provider results
  // are handled consistently whenever present in the dataset record.
  const mapped = mapEvaluationResponse({
    ...record,
    retrieval: record?.retrieval,
    preprocessing: record?.preprocessing,
  });

  const recordRetrieval = Array.isArray(datasetResult?.query_retrieval)
    ? datasetResult.query_retrieval.find(
        (item) =>
          String(item?.record_id) === String(record?.id)
      )
    : null;

  const evidence = mapRetrievalToEvidence(
    recordRetrieval?.retrieval || record?.retrieval
  );

  return {
    ...mapped,
    sentence_id: record?.id,

    source_language:
      record?.source_lang ||
      record?.preprocessing?.source_language ||
      "en",

    target_language:
      record?.target_lang ||
      record?.preprocessing?.target_language ||
      "hi",

    source_sentence: record?.source || "",
    machine_translation: record?.hypothesis || "",
    reference: record?.reference || "",
    retrieved_evidence: evidence,
  };
}
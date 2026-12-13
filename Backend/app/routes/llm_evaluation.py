
from fastapi import APIRouter, Request

from app.schemas.llm_evaluation import LLMEvaluationRequest

router = APIRouter(
    prefix="/evaluate/llm",
    tags=["LLM Evaluation"]
)


@router.post("/")
def evaluate_with_llm(
    http_request: Request,
    payload: LLMEvaluationRequest
):
    evaluator = http_request.app.state.llm_evaluator

    result = evaluator.evaluate(
        source=payload.source,
        translation=payload.translation,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
        domain=payload.domain,
        reference=payload.reference,
        evidence=[
            item.model_dump()
            for item in payload.retrieved_evidence.evidence
        ],
        metrics=(
            payload.metrics.model_dump()
            if payload.metrics
            else None
        ),
        evaluation_instructions=payload.evaluation_instructions,
    )

    return result

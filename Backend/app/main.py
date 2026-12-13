
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from llama_cpp import Llama

from app.routes.query import router as query_router
from app.routes.evaluate import router as evaluate_router
from app.routes.llm_evaluation import router as llm_evaluation_router

from app.services.llm_evaluator import LLMEvaluator
from app.services.mqm_service import MQMService


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("\n[QWEN] Loading Qwen3-1.7B model...")

    qwen_model = Llama(
        model_path=r"D:\QwenModels\Qwen3-1.7B\Qwen3-1.7B-Q4_K_M.gguf",
        n_ctx=4096,
        n_threads=6,
        verbose=False
    )

    print("[QWEN] Model loaded successfully!")

    # Same Qwen instance for LLM evaluation
    app.state.llm_evaluator = LLMEvaluator(
        qwen_llm=qwen_model
    )

    # Same Qwen instance for MQM evaluation
    app.state.mqm_service = MQMService(
        provider="qwen",
        qwen_llm=qwen_model
    )

    print("[QWEN] LLM and MQM services initialized!")

    yield

    print("\n[QWEN] Shutting down model...")

    app.state.llm_evaluator = None
    app.state.mqm_service = None

    del qwen_model

    print("[QWEN] Model shutdown completed.")


app = FastAPI(
    title="RAG MT Evaluator",
    version="1.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(evaluate_router)
app.include_router(query_router)
app.include_router(llm_evaluation_router)

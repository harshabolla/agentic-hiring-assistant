import json
import os
import queue
import threading
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

import pymupdf
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from google.genai.errors import APIError
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, HumanMessage
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel, Field, ValidationError

from agent.candidate_metadata import CandidateMetadata
from agent.cv_reader import extract_pdf_text
from agent.metadata_extractor import extract_candidate_metadata


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

app = FastAPI(
    title="Hiring Assistant API",
    description="Agentic hiring assistant that evaluates candidates against job descriptions.",
    version="0.1.0",
)


class CandidateProfile(BaseModel):
    name: str
    skills: list[str]
    experience_years: float | None = Field(default=None, ge=0)
    location: str


class JobDescription(BaseModel):
    title: str
    required_skills: list[str]
    location: str
    minimum_experience_years: float | None = Field(default=None, ge=0)


class EvaluationRequest(BaseModel):
    candidate: CandidateProfile
    job: JobDescription


class EvaluationResponse(BaseModel):
    recommendation: Literal[
        "verify_missing_information",
        "review_documented_gaps",
        "review_documented_match",
    ]
    reasoning: str = Field(min_length=1)
    match_score: float | None = Field(ge=0, le=100)


FRONTEND_INDEX = Path(__file__).resolve().parents[1] / "frontend" / "index.html"


@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(FRONTEND_INDEX)


@app.get("/health")
def health_check():
    return {"status": "ok"}

MAX_PDF_BYTES = 8 * 1024 * 1024


def _validate_pdf_upload(
    file: UploadFile, job: str
) -> tuple[JobDescription, bytes]:
    try:
        job_description = JobDescription.model_validate_json(job)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Invalid job JSON.") from exc

    pdf_bytes = file.file.read(MAX_PDF_BYTES + 1)
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 8 MiB.")
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="Upload a PDF file.")

    return job_description, pdf_bytes


@app.post("/evaluate/pdf", response_model=EvaluationResponse)
def evaluate_pdf(
    response: Response,
    file: Annotated[UploadFile, File()],
    job: Annotated[str, Form()],
) -> EvaluationResponse:
    job_description, pdf_bytes = _validate_pdf_upload(file, job)

    with TemporaryDirectory() as temp_dir:
        pdf_path = Path(temp_dir) / "candidate.pdf"
        pdf_path.write_bytes(pdf_bytes)
        try:
            cv_text = extract_pdf_text(pdf_path)
        except (pymupdf.FileDataError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="Could not read text from the PDF.") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail="PDF text extraction is unavailable.") from exc

    metadata = extract_candidate_metadata(cv_text)
    return _evaluate(metadata, job_description, response)


class _ToolProgressHandler(BaseCallbackHandler):
    """Emit request-local tool lifecycle events without exposing raw arguments."""

    def __init__(self, on_event: Callable[[dict], None] | None) -> None:
        self._on_event = on_event
        self._lock = threading.Lock()
        self._active_tools: dict[str, str] = {}

    def on_tool_start(self, serialized, input_str, *, run_id, **kwargs) -> None:
        tool_name = (serialized or {}).get("name") or "tool"
        call_id = str(run_id)
        with self._lock:
            self._active_tools[call_id] = tool_name
        if self._on_event:
            self._on_event({
                "type": "progress",
                "stage": "tool_started",
                "status": "active",
                "call_id": call_id,
                "tool": tool_name,
                "message": f"Running tool: {tool_name}",
            })

    def on_tool_end(self, output, *, run_id, **kwargs) -> None:
        call_id = str(run_id)
        with self._lock:
            tool_name = self._active_tools.pop(call_id, "tool")
        if self._on_event:
            self._on_event({
                "type": "progress",
                "stage": "tool_finished",
                "status": "completed",
                "call_id": call_id,
                "tool": tool_name,
                "outcome": "success",
                "message": f"Tool finished: {tool_name} (success)",
            })

    def on_tool_error(self, error, *, run_id, **kwargs) -> None:
        call_id = str(run_id)
        with self._lock:
            tool_name = self._active_tools.pop(call_id, "tool")
        if self._on_event:
            self._on_event({
                "type": "progress",
                "stage": "tool_finished",
                "status": "failed",
                "call_id": call_id,
                "tool": tool_name,
                "outcome": "error",
                "message": f"Tool finished: {tool_name} (error)",
            })


def _run_evaluation(
    metadata: CandidateMetadata,
    job: JobDescription,
    on_event: Callable[[dict], None] | None = None,
) -> tuple[EvaluationResponse, str]:
    if not os.getenv("GOOGLE_API_KEY"):
        raise HTTPException(status_code=503, detail="Evaluation model is not configured.")

    from agent.graph import graph

    job_data = job.model_dump()
    if job.minimum_experience_years is None and job.title.strip().casefold() == "data scientist":
        job_data["minimum_experience_years"] = 2

    evidence = {
        "candidate": {
            "skills": metadata.technologies,
            "years_of_experience": metadata.years_of_experience,
        },
        "job": job_data,
    }

    run_config: dict = {"recursion_limit": 8}
    if on_event is not None:
        run_config["configurable"] = {"on_event": on_event}
        run_config["callbacks"] = [_ToolProgressHandler(on_event)]

    try:
        state = graph.invoke(
            {
                "messages": [HumanMessage(content=json.dumps(evidence))],
                "candidate_metadata": metadata,
            },
            config=run_config,
        )
    except GraphRecursionError as exc:
        raise HTTPException(status_code=502, detail="Evaluation exceeded the graph step limit.") from exc
    except (APIError, ChatGoogleGenerativeAIError) as exc:
        code = getattr(exc, "code", None) or getattr(exc.__cause__, "code", None)
        if code in {429, 503}:
            raise HTTPException(status_code=503, detail="Evaluation model is temporarily unavailable.") from exc
        raise HTTPException(status_code=502, detail="Evaluation model request failed.") from exc

    messages = state["messages"]
    final = messages[-1] if messages else None
    if not isinstance(final, AIMessage) or final.tool_calls:
        raise HTTPException(status_code=502, detail="The graph did not return a final answer.")

    content = final.content
    if isinstance(content, list):
        content = "".join(
            block["text"]
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )

    try:
        answer = EvaluationResponse.model_validate_json(content)
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail="The model returned an invalid evaluation.") from exc

    if on_event:
        on_event({
            "type": "progress",
            "stage": "response_validated",
            "status": "completed",
            "message": "Response validated",
        })

    return answer, state["evaluation_id"]


def _evaluate(metadata: CandidateMetadata, job: JobDescription, response: Response):
    answer, evaluation_id = _run_evaluation(metadata, job)
    response.headers["X-Evaluation-ID"] = evaluation_id
    return answer


@app.post("/evaluate/pdf/stream")
def evaluate_pdf_stream(
    file: Annotated[UploadFile, File()],
    job: Annotated[str, Form()],
):
    job_description, pdf_bytes = _validate_pdf_upload(file, job)
    event_queue: queue.Queue[dict | object] = queue.Queue()
    done_sentinel = object()

    def emit(event: dict) -> None:
        event_queue.put(event)

    def worker() -> None:
        current_stage = "upload_validated"
        try:
            emit({
                "type": "progress",
                "stage": "upload_validated",
                "status": "completed",
                "message": "Upload validated",
            })

            current_stage = "reading_pdf"

            def track_and_emit(event: dict) -> None:
                nonlocal current_stage
                stage = event.get("stage")
                if stage:
                    current_stage = stage
                emit(event)

            with TemporaryDirectory() as temp_dir:
                pdf_path = Path(temp_dir) / "candidate.pdf"
                pdf_path.write_bytes(pdf_bytes)
                try:
                    cv_text = extract_pdf_text(pdf_path, on_event=track_and_emit)
                except (pymupdf.FileDataError, ValueError) as exc:
                    raise HTTPException(status_code=422, detail="Could not read text from the PDF.") from exc
                except RuntimeError as exc:
                    raise HTTPException(status_code=503, detail="PDF text extraction is unavailable.") from exc

            current_stage = "metadata_extracted"
            metadata = extract_candidate_metadata(cv_text)
            emit({
                "type": "progress",
                "stage": "metadata_extracted",
                "status": "completed",
                "message": "Metadata extracted",
            })

            current_stage = "agent_evaluating"
            answer, evaluation_id = _run_evaluation(
                metadata, job_description, on_event=track_and_emit
            )
            emit({
                "type": "complete",
                "status": "completed",
                "recommendation": answer.recommendation,
                "reasoning": answer.reasoning,
                "match_score": answer.match_score,
                "evaluation_id": evaluation_id,
            })
        except HTTPException as exc:
            emit({
                "type": "error",
                "stage": current_stage,
                "status": "failed",
                "message": str(exc.detail),
            })
        except Exception:
            emit({
                "type": "error",
                "stage": current_stage,
                "status": "failed",
                "message": "Evaluation failed unexpectedly.",
            })
        finally:
            event_queue.put(done_sentinel)

    threading.Thread(target=worker, daemon=True).start()

    def stream_lines():
        while True:
            item = event_queue.get()
            if item is done_sentinel:
                break
            yield json.dumps(item) + "\n"

    return StreamingResponse(
        stream_lines(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/evaluate", response_model=EvaluationResponse)
def evaluate_candidate(request: EvaluationRequest, response: Response):
    profile = request.candidate
    name_parts = profile.name.split(maxsplit=1)
    metadata = CandidateMetadata(
        name=name_parts[0] if name_parts else None,
        surname=name_parts[1] if len(name_parts) == 2 else None,
        technologies=profile.skills,
        years_of_experience=profile.experience_years,
        location=profile.location,
    )
    return _evaluate(metadata, request.job, response)
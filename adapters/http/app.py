"""HTTP inbound adapter (TD-013): exposes the assess use case over FastAPI.

Run from the repository root:  uvicorn adapters.http.app:app --reload --port 8000
"""
import datetime
import io
from dataclasses import asdict, replace

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from adapters.http import settings
from adapters.http.schemas import Assessment, ErrorResponse, Health, RulesResponse
from adapters.input.multi_file_input import MultiFileInput
from adapters.output.dict_output import ENGINE_NAME, DictOutput
from domain.assess import assess_merchant
from main import build_pipeline

WEIGHT_KEYS = ("weight_if_passed", "weight_if_failed")
CSV_CONTENT_TYPES = {"text/csv", "application/csv", "application/vnd.ms-excel", "text/plain",
                     "application/octet-stream"}

app = FastAPI(
    title="QRIS Credit Scoring Engine API",
    version="1.0.0",
    description="Stateless HTTP adapter over the rule-based engine. All data is synthetic.",
)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"],
)

# Built once at startup, exactly as the CLI composition root does.
PIPELINE = build_pipeline(str(settings.ENGINE_CONFIG))
PIPELINE["output"] = DictOutput(scale_max=PIPELINE["scoring_cfg"]["scale_max"])


class ProfileOverridingInput:
    """Wraps the CSV input port and applies merchant profile fields sent with the request."""

    def __init__(self, inner, years_operated: float | None, location: str | None):
        self._inner, self._years, self._location = inner, years_operated, location

    def parse(self, source):
        transactions, profile = self._inner.parse(source)
        if self._years is not None:
            profile = replace(profile, years_operated=self._years)
        if self._location:
            profile = replace(profile, location=self._location)
        return transactions, profile


@app.get("/api/v1/health", response_model=Health, tags=["meta"])
def health():
    return {"status": "ok", "engine": ENGINE_NAME}


@app.get("/api/v1/rules", response_model=RulesResponse, tags=["engine"])
def rules():
    """The active rules, their weights and limits, and the decision thresholds (from config.json)."""
    from config.loader import load_config
    config = load_config(str(settings.ENGINE_CONFIG))
    return {
        "rules": [
            {
                "name": name,
                "weight_if_passed": params.get("weight_if_passed"),
                "weight_if_failed": params.get("weight_if_failed"),
                "limits": {k: v for k, v in params.items() if k not in WEIGHT_KEYS},
                "blocks_approval": not any(k in params for k in WEIGHT_KEYS),
            }
            for name, params in config["rules"].items()
        ],
        "scoring": config["scoring"],
    }


@app.post(
    "/api/v1/assessments", response_model=Assessment, tags=["engine"],
    responses={400: {"model": ErrorResponse}, 413: {"model": ErrorResponse},
               415: {"model": ErrorResponse}},
)
async def create_assessment(
    file: list[UploadFile] = File(..., description="One merchant's transaction CSV. Repeat the field to "
                                                   "combine exports of several payment apps."),
    as_of: str | None = Form(None, description="Assessment date YYYY-MM-DD; default today"),
    years_operated: float | None = Form(None, ge=0),
    location: str | None = Form(None),
):
    """Assess one merchant, from one CSV or several that are combined (TD-024). A CSV that cannot be assessed is a normal result (200,
    decision `not_assessed`), not an HTTP error (TD-014)."""
    try:
        as_of_date = datetime.date.fromisoformat(as_of) if as_of else datetime.date.today()
    except ValueError:
        raise HTTPException(400, f"as_of '{as_of}' tidak valid, gunakan format YYYY-MM-DD.")

    source, total_bytes = [], 0
    for i, upload in enumerate(file, start=1):
        is_csv_name = (upload.filename or "").lower().endswith(".csv")
        if not is_csv_name and upload.content_type not in CSV_CONTENT_TYPES:
            raise HTTPException(415, "File harus berupa CSV.")
        content = await upload.read(settings.MAX_UPLOAD_BYTES + 1)
        total_bytes += len(content)   # the limit is for the whole request
        if total_bytes > settings.MAX_UPLOAD_BYTES:
            raise HTTPException(413, f"File melebihi batas {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        source.append((upload.filename or f"file {i}", io.BytesIO(content)))

    files = MultiFileInput(PIPELINE["input_port"])
    pipeline = {**PIPELINE, "input_port": ProfileOverridingInput(files, years_operated, location)}
    result = assess_merchant(source, as_of=as_of_date, **pipeline)

    scoring = PIPELINE["scoring_cfg"]
    best_possible = result.pop("best_possible")
    return {
        **result,
        "as_of": as_of_date,
        "sources": [asdict(s) for s in files.sources],
        "scoring": {
            "scale_max": scoring["scale_max"],
            "eligible_threshold": scoring["eligible_threshold"],
            "review_threshold": scoring["review_threshold"],
            "best_possible": best_possible,
        },
    }

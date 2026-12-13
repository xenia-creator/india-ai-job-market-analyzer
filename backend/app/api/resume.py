"""Resume check endpoint. The upload is read in memory only; nothing is stored or logged."""

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.app.db.engine import get_engine
from backend.app.schemas.resume import ResumeAnalysis
from backend.app.services import resume

router = APIRouter(prefix="/resume", tags=["resume"])


@router.post("/analyze", response_model=ResumeAnalysis)
async def analyze(
    file: Annotated[UploadFile, File(description="Resume as PDF, max 5 MB")],
) -> dict:
    """Top 3 matching roles, missing skills and the association rules behind them."""
    data = await file.read(resume.MAX_PDF_BYTES + 1)
    await file.close()
    try:
        with get_engine().connect() as conn:
            return resume.analyse_pdf(conn, data)
    except resume.ResumeError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    finally:
        del data

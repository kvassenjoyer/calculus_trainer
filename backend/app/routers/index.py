from fastapi import APIRouter, HTTPException

from ..services.pdf_indexer import index_files, rebuild_file_index, rebuild_index, status


router = APIRouter(prefix="/api/index", tags=["index"])


@router.get("/status")
def index_status() -> dict:
    return status()


@router.get("/files")
def files() -> list[dict]:
    return index_files()


@router.post("/rebuild")
def rebuild() -> dict:
    try:
        return rebuild_index()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/rebuild-file")
def rebuild_file(file_name: str) -> dict:
    try:
        return rebuild_file_index(file_name)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


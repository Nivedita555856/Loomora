from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.services.art_service import HEX_RE, PATTERNS, SHAPES, garment_svg

router = APIRouter()


@router.get("/art/{garment}/{pattern}/{color}/{view}.svg")
def art(garment: str, pattern: str, color: str, view: int) -> Response:
    if garment not in SHAPES or pattern not in PATTERNS or not HEX_RE.match(color) or view not in (0, 1, 2, 3):
        raise HTTPException(status_code=404)
    return Response(garment_svg(garment, pattern, color, view), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=604800"})

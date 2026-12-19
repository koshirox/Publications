from fastapi import APIRouter

router = APIRouter(tags=["alive"])

@router.get("/alive")
def alive():
    return "OK"

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, case

from ..database import get_db
from ..models import Task, User
from .auth import get_current_user

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/tasks/completion-rate")
def task_completion_rate(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in ["ADMIN", "MANAGER"]:
        raise HTTPException(403, "Not allowed")

    total_tasks = db.query(func.count(Task.id)).scalar() or 0

    completed_tasks = db.query(
        func.sum(
            case(
                (Task.status == "DONE", 1),
                else_=0
            )
        )
    ).scalar() or 0

    completion_rate = (
        (completed_tasks / total_tasks) * 100
        if total_tasks > 0 else 0
    )

    return {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate": round(completion_rate, 2)
    }

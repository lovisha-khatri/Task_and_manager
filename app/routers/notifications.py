from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List

from ..database import SessionLocal
from ..models import User, ProjectMember, Task
from .auth import get_current_user

router = APIRouter(prefix="/notifications", tags=["Notifications"])


# ---------------- DB ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- SCHEMAS ----------------
class ProjectNotificationSchema(BaseModel):
    project_id: int
    message: str


class TaskAssignNotificationSchema(BaseModel):
    task_id: int
    message: str


# ---------------- HELPERS ----------------
def is_admin_or_manager(user: User):
    return user.role in ["ADMIN", "MANAGER"]


def send_notification(email: str, message: str):
    # REAL PROJECT → email / websocket / celery
    print(f"[NOTIFICATION] To: {email} | Message: {message}")


# ---------------- PROJECT UPDATE NOTIFICATION ----------------
@router.post("/project-update")
def notify_project_members(
    data: ProjectNotificationSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    members = (
        db.query(User)
        .join(ProjectMember, ProjectMember.user_id == User.id)
        .filter(ProjectMember.project_id == data.project_id)
        .all()
    )

    if not members:
        raise HTTPException(404, "No members found")

    for member in members:
        send_notification(member.email, data.message)

    return {"message": "Project update notification sent"}


# ---------------- TASK ASSIGNED NOTIFICATION ----------------
@router.post("/task-assigned")
def notify_task_assigned(
    data: TaskAssignNotificationSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    task = db.query(Task).filter(Task.id == data.task_id).first()
    if not task or not task.assigned_to:
        raise HTTPException(404, "Task or assigned user not found")

    user = db.query(User).filter(User.id == task.assigned_to).first()
    if not user:
        raise HTTPException(404, "User not found")

    send_notification(user.email, data.message)

    return {"message": "Task assignment notification sent"}

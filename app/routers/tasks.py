from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from ..database import SessionLocal
from ..models import Task, Project, ProjectMember, User
from .auth import get_current_user

router = APIRouter(prefix="/tasks", tags=["Tasks"])


# ---------------- DB ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- SCHEMAS ----------------
class TaskCreate(BaseModel):
    title: str
    project_id: int


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None


class AssignSchema(BaseModel):
    user_id: int


class StatusSchema(BaseModel):
    status: str  # TODO | IN_PROGRESS | DONE


# ---------------- HELPERS ----------------
def is_admin_or_manager(user: User):
    return user.role in ["ADMIN", "MANAGER"]


def is_project_member(db, project_id: int, user_id: int):
    return db.query(ProjectMember).filter_by(
        project_id=project_id,
        user_id=user_id
    ).first()


# ---------------- CREATE TASK ----------------
@router.post("")
def create_task(
    data: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    project = db.query(Project).filter(Project.id == data.project_id).first()
    if not project:
        raise HTTPException(404, "Project not found")

    task = Task(
        title=data.title,
        project_id=data.project_id
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task


# ---------------- LIST TASKS ----------------
@router.get("")
def list_tasks(
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Task)

    if project_id:
        query = query.filter(Task.project_id == project_id)

    if status:
        query = query.filter(Task.status == status)

    if current_user.role in ["ADMIN", "MANAGER"]:
        return query.all()

    # MEMBER / VIEWER → only project tasks
    project_ids = (
        db.query(ProjectMember.project_id)
        .filter(ProjectMember.user_id == current_user.id)
        .subquery()
    )

    return query.filter(Task.project_id.in_(project_ids)).all()


# ---------------- TASK DETAILS ----------------
@router.get("/{task_id}")
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(404, "Task not found")

    if current_user.role in ["ADMIN", "MANAGER"]:
        return task

    if is_project_member(db, task.project_id, current_user.id):
        return task

    raise HTTPException(403, "Access denied")


# ---------------- UPDATE TASK ----------------
@router.put("/{task_id}")
def update_task(
    task_id: int,
    data: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(404, "Task not found")

    if not (
        is_admin_or_manager(current_user)
        or task.assigned_to == current_user.id
    ):
        raise HTTPException(403, "Not allowed")

    if data.title:
        task.title = data.title

    if data.status:
        task.status = data.status

    db.commit()
    return task


# ---------------- DELETE TASK ----------------
@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(404, "Task not found")

    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    db.delete(task)
    db.commit()

    return {"message": "Task deleted"}


# ---------------- ASSIGN TASK ----------------
@router.post("/{task_id}/assign")
def assign_task(
    task_id: int,
    data: AssignSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(404, "Task not found")

    if not is_project_member(db, task.project_id, data.user_id):
        raise HTTPException(400, "User not in project")

    task.assigned_to = data.user_id
    db.commit()

    return {"message": "Task assigned"}


# ---------------- CHANGE STATUS ----------------
@router.post("/{task_id}/change-status")
def change_status(
    task_id: int,
    data: StatusSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(404, "Task not found")

    if not (
        current_user.role == "MANAGER"
        or task.assigned_to == current_user.id
    ):
        raise HTTPException(403, "Not allowed")

    if data.status not in ["TODO", "IN_PROGRESS", "DONE"]:
        raise HTTPException(400, "Invalid status")

    task.status = data.status
    db.commit()

    return {"message": "Status updated", "status": task.status}

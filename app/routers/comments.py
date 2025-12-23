from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from ..database import SessionLocal
from ..models import Comment, Task, ProjectMember, User
from .auth import get_current_user

router = APIRouter(tags=["Comments"])


# ---------------- DB ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- SCHEMA ----------------
class CommentCreate(BaseModel):
    content: str


# ---------------- HELPERS ----------------
def is_project_member(db, project_id: int, user_id: int):
    return db.query(ProjectMember).filter_by(
        project_id=project_id,
        user_id=user_id
    ).first()


def is_admin_or_manager(user: User):
    return user.role in ["ADMIN", "MANAGER"]


# ---------------- ADD COMMENT ----------------
@router.post("/tasks/{task_id}/comments")
def add_comment(
    task_id: int,
    data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(404, "Task not found")

    if not (
        current_user.role in ["MANAGER"]
        or is_project_member(db, task.project_id, current_user.id)
    ):
        raise HTTPException(403, "Not allowed")

    comment = Comment(
        content=data.content,
        task_id=task_id,
        user_id=current_user.id
    )

    db.add(comment)
    db.commit()
    db.refresh(comment)

    return comment


# ---------------- GET COMMENTS ----------------
@router.get("/tasks/{task_id}/comments")
def get_comments(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(404, "Task not found")

    if not is_project_member(db, task.project_id, current_user.id):
        raise HTTPException(403, "Not allowed")

    return db.query(Comment).filter(Comment.task_id == task_id).all()


# ---------------- DELETE COMMENT ----------------
@router.delete("/comments/{comment_id}")
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(404, "Comment not found")

    task = db.query(Task).filter(Task.id == comment.task_id).first()

    if not (
        is_admin_or_manager(current_user)
        or task.assigned_to == current_user.id
    ):
        raise HTTPException(403, "Not allowed")

    db.delete(comment)
    db.commit()

    return {"message": "Comment deleted"}

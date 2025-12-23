from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import asyncio

from ..database import SessionLocal
from ..models import Task, User
from .auth import get_current_user

router = APIRouter(tags=["Bulk Operations"])


# ---------------- DB ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- SCHEMAS ----------------
class BulkTaskUpdate(BaseModel):
    task_ids: List[int]
    status: Optional[str] = None
    assigned_to: Optional[int] = None


class NotificationSchema(BaseModel):
    user_ids: List[int]
    message: str


# ---------------- HELPERS ----------------
def is_manager(user: User):
    return user.role == "MANAGER"


def is_admin_or_manager(user: User):
    return user.role in ["ADMIN", "MANAGER"]


# ---------------- BULK TASK UPDATE ----------------
@router.put("/tasks/bulk-update")
def bulk_update_tasks(
    data: BulkTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_manager(current_user):
        raise HTTPException(403, "Only manager allowed")

    tasks = db.query(Task).filter(Task.id.in_(data.task_ids)).all()

    if not tasks:
        raise HTTPException(404, "No tasks found")

    for task in tasks:
        if data.status:
            task.status = data.status
        if data.assigned_to:
            task.assigned_to = data.assigned_to

    db.commit()

    return {
        "message": "Tasks updated successfully",
        "updated_tasks": [t.id for t in tasks]
    }


# ---------------- ASYNC NOTIFICATION ----------------
async def send_notification(user_id: int, message: str):
    # Dummy async simulation
    await asyncio.sleep(0.1)
    print(f"Notification sent to User {user_id}: {message}")


@router.post("/notifications/send")
async def send_bulk_notifications(
    data: NotificationSchema,
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    tasks = [
        send_notification(user_id, data.message)
        for user_id in data.user_ids
    ]

    await asyncio.gather(*tasks)

    return {
        "message": "Notifications sent successfully",
        "users": data.user_ids
    }

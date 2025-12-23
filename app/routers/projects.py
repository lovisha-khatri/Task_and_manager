from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List

from ..database import SessionLocal
from ..models import User, Project, ProjectMember, ActivityLog
from .auth import get_current_user

router = APIRouter(prefix="/projects", tags=["Projects"])


# ---------------- DB ----------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- SCHEMAS ----------------
class ProjectCreate(BaseModel):
    name: str


class ProjectUpdate(BaseModel):
    name: Optional[str] = None


class ProjectOut(BaseModel):
    id: int
    name: str
    owner_id: int

    class Config:
        from_attributes = True   # 🔥 MOST IMPORTANT


class MemberSchema(BaseModel):
    user_id: int


# ---------------- HELPERS ----------------
def is_admin_or_manager(user: User):
    return user.role in ["ADMIN", "MANAGER"]


def is_project_owner(project: Project, user: User):
    return project.owner_id == user.id


def log_activity(db: Session, user_id: int, action: str):
    activity = ActivityLog(
        user_id=user_id,
        action=action,
        entity="PROJECT"
    )
    db.add(activity)
    db.commit()


# ---------------- CREATE PROJECT ----------------
@router.post("", response_model=ProjectOut, status_code=201)
def create_project(
    data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(status_code=403, detail="Not allowed")

    project = Project(
        name=data.name,
        owner_id=current_user.id
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    # creator becomes member
    member = ProjectMember(
        project_id=project.id,
        user_id=current_user.id
    )
    db.add(member)
    db.commit()

    log_activity(db, current_user.id, f"Project created: {project.name}")

    return project


# ---------------- LIST PROJECTS ----------------
@router.get("", response_model=List[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role in ["ADMIN", "MANAGER"]:
        return db.query(Project).all()

    return (
        db.query(Project)
        .join(ProjectMember)
        .filter(ProjectMember.user_id == current_user.id)
        .all()
    )


# ---------------- PROJECT DETAILS ----------------
@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(404, "Project not found")

    member = db.query(ProjectMember).filter_by(
        project_id=project_id,
        user_id=current_user.id
    ).first()

    if current_user.role in ["ADMIN", "MANAGER"] or member:
        return project

    raise HTTPException(403, "Access denied")


# ---------------- UPDATE PROJECT ----------------
@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    data: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(404, "Project not found")

    if not (is_admin_or_manager(current_user) and is_project_owner(project, current_user)):
        raise HTTPException(403, "Not allowed")

    if data.name:
        project.name = data.name

    db.commit()
    db.refresh(project)

    log_activity(db, current_user.id, f"Project updated: {project.name}")

    return project


# ---------------- DELETE PROJECT ----------------
@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(404, "Project not found")

    if not (is_admin_or_manager(current_user) and is_project_owner(project, current_user)):
        raise HTTPException(403, "Not allowed")

    db.delete(project)
    db.commit()

    log_activity(db, current_user.id, f"Project deleted: {project.name}")

    return {"message": "Project deleted"}


# ---------------- ADD MEMBER ----------------
@router.post("/{project_id}/add-member")
def add_member(
    project_id: int,
    data: MemberSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    if db.query(ProjectMember).filter_by(
        project_id=project_id,
        user_id=data.user_id
    ).first():
        raise HTTPException(400, "User already added")

    db.add(ProjectMember(project_id=project_id, user_id=data.user_id))
    db.commit()

    log_activity(db, current_user.id, f"User {data.user_id} added to project")

    return {"message": "User added to project"}


# ---------------- REMOVE MEMBER ----------------
@router.post("/{project_id}/remove-member")
def remove_member(
    project_id: int,
    data: MemberSchema,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not is_admin_or_manager(current_user):
        raise HTTPException(403, "Not allowed")

    member = db.query(ProjectMember).filter_by(
        project_id=project_id,
        user_id=data.user_id
    ).first()

    if not member:
        raise HTTPException(404, "User not in project")

    db.delete(member)
    db.commit()

    log_activity(db, current_user.id, f"User {data.user_id} removed from project")

    return {"message": "User removed from project"}


# ---------------- ACTIVITY LOG ----------------
@router.get("/{project_id}/activity-log")
def activity_log(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in ["ADMIN", "MANAGER"]:
        raise HTTPException(403, "Not allowed")

    return (
        db.query(ActivityLog)
        .filter(ActivityLog.entity == "PROJECT")
        .order_by(ActivityLog.id.desc())
        .all()
    )


from fastapi import FastAPI
from .database import Base, engine
from . import models  
from .routers import auth, projects, tasks, bulk_operations, analytics,users,comments,notifications

app=FastAPI()

Base.metadata.create_all(bind=engine)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(bulk_operations.router)
app.include_router(analytics.router)
app.include_router(users.router)
app.include_router(comments.router)
app.include_router(notifications.router)
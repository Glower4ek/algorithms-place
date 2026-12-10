import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.pages import mount_pages
from backend.routers import dashboard, problems, submissions, teacher, users


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(problems.router)
app.include_router(submissions.router)
app.include_router(dashboard.router)
app.include_router(teacher.router)
mount_pages(app)


if __name__ == "__main__":
    uvicorn.run("backend.main:app", reload=True)

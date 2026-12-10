from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles


FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"
PAGES = ("index", "login", "reg", "task", "teacher")


def serve_page(request: Request) -> FileResponse:
    page = request.url.path.rsplit("/", 1)[-1]
    return FileResponse(FRONTEND_DIR / "html" / f"{page}.html")


def redirect_page(request: Request) -> RedirectResponse:
    page = request.url.path.rsplit("/", 1)[-1].removesuffix(".html")
    if page not in PAGES:
        page = "index"
    target = f"/{page}"
    if request.url.query:
        target += f"?{request.url.query}"
    return RedirectResponse(target, status_code=308)


def mount_pages(app: FastAPI) -> None:
    for directory in ("js", "css", "static"):
        app.mount(f"/{directory}", StaticFiles(directory=FRONTEND_DIR / directory), name=directory)

    for page in PAGES:
        app.add_api_route(f"/{page}", serve_page, methods=["GET", "HEAD"], include_in_schema=False)
        for alias in (f"/{page}.html", f"/html/{page}.html"):
            app.add_api_route(alias, redirect_page, methods=["GET", "HEAD"], include_in_schema=False)

    for alias in ("/", "/html", "/html/"):
        app.add_api_route(alias, redirect_page, methods=["GET", "HEAD"], include_in_schema=False)

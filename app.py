from pathlib import Path

from fastapi.responses import FileResponse

from backend.app.main import app

FRONTEND = Path(__file__).parent / "frontend" / "dist"


def frontend_page() -> FileResponse:
    return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-cache"})


# Keep the app shell on known frontend routes so API and asset misses stay 404s.
for path in ("/dashboard", "/history", "/settings", "/about", "/report/{scan_id}",
             "/scan/url", "/scan/message", "/scan/call", "/scan/email", "/scan/qr"):
    app.add_api_route(path, frontend_page, methods=["GET", "HEAD"], include_in_schema=False)

app.frontend("/", directory=FRONTEND, fallback=None, check_dir=False)

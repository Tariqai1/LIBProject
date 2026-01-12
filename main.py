# file: main.py
from fastapi import (
    FastAPI, APIRouter, Request, status, Depends, File, Form, UploadFile
)
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from pathlib import Path

# --- Import Controllers ---
from controllers import (
    auth_controller, book_controller, category_controller, subcategory_controller,
    language_controller, user_controller, book_copy_controller, issue_controller, 
    digital_access_controller, location_controller, request_controller, 
    log_controller, permission_controller, book_permission_controller,
    upload_controller
)

# --- Initialize FastAPI App ---
app = FastAPI(
    title="BookNest Library API",
    version="6.0.0",
    description="Full-featured Library API with PDF uploads, RBAC, and React support.",
    docs_url="/docs",
    redoc_url="/redoc"
)

# --- CORS Middleware ---
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",   # <--- ADD THIS (Aapka current frontend port)
    "http://127.0.0.1:5174",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins, 
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"], 
)

# --- Static Files Mounting ---
static_dir = Path("static")
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# --- Custom Exception Handler for Validation Errors ---
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    error_details = []
    try:
        for error in exc.errors():
            input_repr = error.get("input")
            if isinstance(input_repr, bytes):
                input_repr = f"<bytes data, length {len(input_repr)}>"
            elif input_repr is not None and not isinstance(input_repr, (str, int, float, bool, list, dict)):
                 input_repr = repr(input_repr)

            error_details.append({
                "loc": error.get("loc"),
                "msg": error.get("msg"),
                "type": error.get("type"),
                "input_preview": str(input_repr)[:200] + '...' if input_repr and len(str(input_repr)) > 200 else input_repr 
            })
        
        print(f"--- Validation Error --- \n{error_details}\n--- End Validation Error ---") 
        content_to_encode = {"detail": error_details}
        
    except Exception as e:
        print(f"--- CRITICAL: Error while processing validation exception: {e} ---")
        content_to_encode = {"detail": "Internal server error during validation processing."}
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=jsonable_encoder(content_to_encode)
        )
        
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=jsonable_encoder(content_to_encode),
    )

# --- ROUTER SETUP ---

# 1. Create the API Router with prefix /api
api_router = APIRouter(prefix="/api") 

# 2. Authentication (MOVED HERE)
# Ab URL banega: /api/token (Correct for frontend)
api_router.include_router(auth_controller.router, tags=["Authentication"])

# 3. Management Controllers
api_router.include_router(user_controller.router, prefix="/users", tags=["Users & Roles Management"])
api_router.include_router(permission_controller.router, prefix="/permissions", tags=["Role & System Permissions"])
api_router.include_router(log_controller.router, prefix="/logs", tags=["Audit Logs"])

# 4. Core Functionality
api_router.include_router(upload_controller.router, prefix="/upload", tags=["File Uploads"])
api_router.include_router(location_controller.router, prefix="/locations", tags=["Physical Locations"])
api_router.include_router(book_copy_controller.router, prefix="/copies", tags=["Book Copies Management"])
api_router.include_router(issue_controller.router, prefix="/issues", tags=["Book Issuing & Returns"])
api_router.include_router(digital_access_controller.router, prefix="/digital-access", tags=["Digital Book Access"])
api_router.include_router(request_controller.router, prefix="/requests", tags=["Book Upload/Access Requests"])
api_router.include_router(book_controller.router, prefix="/books", tags=["Books Management"]) 

# 5. Metadata Controllers
api_router.include_router(category_controller.router, prefix="/categories", tags=["Categories Management"])
api_router.include_router(subcategory_controller.router, prefix="/subcategories", tags=["Subcategories Management"])
api_router.include_router(language_controller.router, prefix="/languages", tags=["Languages Management"])
api_router.include_router(book_permission_controller.router, prefix="/book-permissions", tags=["Restricted Book Permissions"])

# 6. Add the combined API router to the main app
app.include_router(api_router)

# --- Root Endpoint ---
@app.get("/", tags=["Root"], include_in_schema=False)
def read_root():
    return {
        "message": "Welcome to the BookNest API!",
        "docs": "Visit /docs for API documentation."
    }

# --- Run Server ---
if __name__ == "__main__":
     import uvicorn
     uvicorn.run("main:app", host="127.0.0.1", port=5000, reload=True)
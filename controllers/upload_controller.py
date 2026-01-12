# file: controllers/upload_controller.py
from fastapi import APIRouter, File, UploadFile, HTTPException, Depends
import shutil
import uuid
from pathlib import Path
import os

# --- CORRECTED IMPORT ---
# 'auth_controller.py' mein ye function nahi hai. 
# Ye aapke root folder ke 'auth.py' mein hona chahiye.
from auth import require_permission 

router = APIRouter()

# Dono uploads ke liye base directory
BASE_UPLOAD_DIR = Path("static")
IMAGE_UPLOAD_DIR = BASE_UPLOAD_DIR / "images"
PDF_UPLOAD_DIR = BASE_UPLOAD_DIR / "pdfs"

# Helper function file save karne ke liye
async def save_upload_file(file: UploadFile, destination: Path) -> str:
    """
    File ko unique naam ke saath save karta hai aur relative URL return karta hai.
    """
    try:
        # Directories banayein agar nahi hain
        destination.mkdir(parents=True, exist_ok=True)
        
        unique_id = uuid.uuid4()
        # File extension nikalna (e.g., .png, .pdf)
        file_extension = Path(file.filename).suffix
        
        # Unique filename banana
        filename = f"{unique_id}{file_extension}"
        file_path = destination / filename

        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Humein relative URL return karna hai (e.g., /static/images/filename.png)
        relative_path = f"/{destination.name}/{filename}"
        
        # BASE_UPLOAD_DIR 'static' hai, toh path /static/images/filename.png banega
        final_url = f"/{BASE_UPLOAD_DIR.name}{relative_path}"
        
        return final_url

    except Exception as e:
        # Error aane par
        print(f"Error saving file: {e}") 
        raise HTTPException(status_code=500, detail=f"Could not save file: {str(e)}")

@router.post("/image", dependencies=[Depends(require_permission("FILE_UPLOAD"))])
async def upload_image(file: UploadFile = File(...)):
    """
    Book cover image upload karta hai aur URL return karta.
    """
    # Check karein ki file image hai
    if file.content_type not in ["image/jpeg", "image/png", "image/webp"]:
        raise HTTPException(status_code=400, detail="Invalid file type. Only JPEG, PNG, WEBP are allowed.")
        
    url = await save_upload_file(file, IMAGE_UPLOAD_DIR)
    return {"url": url}

@router.post("/pdf", dependencies=[Depends(require_permission("FILE_UPLOAD"))])
async def upload_pdf(file: UploadFile = File(...)):
    """
    Book PDF upload karta hai aur URL return karta.
    """
    # Check karein ki file PDF hai
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Invalid file type. Only PDF is allowed.")
        
    url = await save_upload_file(file, PDF_UPLOAD_DIR)
    return {"url": url}
# file: utils.py
from typing import Optional, List # <-- FIX: Import Optional and List
import aiofiles # File handling
import shutil   # File operations (optional)
import uuid     # Unique filename generation
from pathlib import Path # Path manipulation
from fastapi import UploadFile, HTTPException, status # FastAPI specific types
from sqlalchemy.orm import Session
from models import log_model, user_model # Ensure user_model is correctly imported if needed

# --- Logging Utility ---

def create_log(
    db: Session,
    user: Optional[user_model.User], # User can be None (Optional is now defined)
    action_type: str,
    description: str,
    target_type: Optional[str] = None, # Make optional fields explicit (Optional is now defined)
    target_id: Optional[int] = None
):
    """Database mein ek naya log entry create karta hai."""

    # Ensure description length is reasonable (optional, depends on your DB schema)
    max_desc_length = 500
    if len(description) > max_desc_length:
        description = description[:max_desc_length - 3] + "..."

    log_entry = log_model.Log(
        action_by_id=user.id if user else None, # Assign user ID if user exists
        action_type=action_type,
        description=description,
        target_type=target_type,
        target_id=target_id
    )
    db.add(log_entry)
    # Important: The calling function MUST db.commit() or db.flush() afterwards.
    # We add it here, but don't commit to allow transactions.
    # Flushing ensures the log entry gets an ID if needed immediately,
    # but still relies on the outer transaction to commit.
    try:
         db.flush([log_entry])
    except Exception as e:
         print(f"Error flushing log entry (will be rolled back if transaction fails): {e}")
         # Don't raise here, let the main transaction handle commit/rollback

# --- File Handling Utilities ---

STATIC_DIR = Path("static") # Base directory for static files (relative to where main.py runs)

async def save_upload_file(
    upload_file: UploadFile,
    destination: str, # Subdirectory within static (e.g., "covers", "pdfs")
    allowed_content_types: Optional[List[str]] = None # Optional list (Optional/List now defined)
) -> str:
    """
    Saves an UploadFile to a specified sub-directory within the static folder,
    using a unique filename, and returns the relative URL path.
    """
    # Check if a file was actually uploaded
    if not upload_file or not upload_file.filename:
        # It might be valid to have no file, so return None instead of raising error,
        # unless the calling function requires a file.
        # Let the Pydantic validation in the controller handle required files.
        print("save_upload_file called with no file or filename.")
        return None # Return None if no file provided
        # raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No file uploaded or filename missing.")

    # --- Content-Type Validation ---
    if allowed_content_types and upload_file.content_type not in allowed_content_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid file type: '{upload_file.content_type}'. "
                f"Filename: '{upload_file.filename}'. "
                f"Allowed types are: {', '.join(allowed_content_types)}"
            )
        )

    file_location: Optional[Path] = None # Define variable outside try block
    try:
        # Create destination directory (e.g., ./static/covers/)
        dest_path = STATIC_DIR / destination
        dest_path.mkdir(parents=True, exist_ok=True) # Ensure it exists

        # Generate a unique filename using UUID and original extension
        file_extension = Path(upload_file.filename).suffix.lower() # Get .jpg, .pdf etc.
        # Basic check for potentially harmful extensions
        # Refine this list based on your security needs
        disallowed_extensions = ['.php', '.sh', '.exe', '.bat', '.html', '.js', '.vbs', '.py', '.rb']
        if file_extension in disallowed_extensions:
             raise HTTPException(status_code=400, detail=f"Disallowed file extension: '{file_extension}'")

        unique_filename = f"{uuid.uuid4()}{file_extension}"
        file_location = dest_path / unique_filename

        # --- Asynchronously write the file ---
        bytes_written = 0
        # Consider making max_file_size configurable (e.g., from settings)
        max_file_size = 50 * 1024 * 1024 # Example: 50 MB limit

        async with aiofiles.open(file_location, 'wb') as out_file:
            while content := await upload_file.read(1024 * 1024):  # Read in 1MB chunks
                if bytes_written + len(content) > max_file_size:
                    # No need to close explicitly here, 'async with' handles it
                    file_location.unlink(missing_ok=True) # Delete partially written file
                    raise HTTPException(
                         status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                         detail=f"File '{upload_file.filename}' size exceeds the limit of {max_file_size // (1024*1024)} MB."
                    )
                await out_file.write(content)
                bytes_written += len(content)

        # Return the relative URL path (starts with '/')
        relative_path = f"/static/{destination}/{unique_filename}"
        print(f"Successfully saved file: {relative_path}") # Log success
        return relative_path

    except HTTPException as http_exc:
        raise http_exc # Re-raise known HTTP errors
    except Exception as e:
        print(f"Critical error saving file '{upload_file.filename}' to '{destination}': {e}")
        # Clean up potentially created file if saving failed midway
        if file_location and file_location.exists():
             try:
                 file_location.unlink()
                 print(f"Cleaned up partially saved file: {file_location}")
             except Exception as del_e:
                 print(f"Error during cleanup, could not delete partial file {file_location}: {del_e}")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not save file '{upload_file.filename}'. Server error.",
        )
    finally:
        # Always ensure the upload_file stream is closed
        await upload_file.close()

# --- Function to delete a static file ---
def delete_static_file(relative_url: Optional[str]): # Optional is now defined
    """
    Deletes a file from the static directory given its relative URL path.
    Handles errors silently (logs them).
    """
    absolute_file_path: Optional[Path] = None # Define outside try
    if not relative_url or not relative_url.startswith('/static/'):
        print(f"Skipping deletion: Invalid or empty relative URL '{relative_url}'")
        return

    try:
        # Construct the absolute file path relative to the script's location
        # This assumes STATIC_DIR is correctly defined relative to your project root
        file_path_relative_to_static = relative_url.lstrip('/static/')
        absolute_file_path = (STATIC_DIR / file_path_relative_to_static).resolve()

        # Security Check: Ensure the resolved path is actually within STATIC_DIR
        # Use resolve() for both paths to compare absolute paths reliably
        if not absolute_file_path.is_relative_to(STATIC_DIR.resolve()):
             print(f"Security Warning: Attempted deletion outside static directory: '{absolute_file_path}'")
             return

        if absolute_file_path.is_file():
            absolute_file_path.unlink()
            print(f"Successfully deleted file: {absolute_file_path}")
        else:
             print(f"Skipping deletion: File not found at {absolute_file_path}")

    except Exception as e:
        print(f"Error deleting static file '{relative_url}' (path: {absolute_file_path}): {e}")

# --- Other utilities ---
# (Keep password hashing functions or other utils if you have them)
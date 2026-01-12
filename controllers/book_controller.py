# file: controllers/book_controller.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from datetime import datetime

# Import models, schemas, auth, utils
from models import book_model, language_model, user_model, book_permission_model
from schemas import book_schema
from auth import require_permission, get_current_user
from database import get_db
from utils import create_log, delete_static_file 

router = APIRouter()

# --- Helper function ---
def get_book_by_id_internal(db: Session, book_id: int):
    """ Fetches a single non-deleted book by ID with relationships preloaded. """
    return db.query(book_model.Book).options(
        joinedload(book_model.Book.subcategories).joinedload(book_model.Subcategory.category),
        joinedload(book_model.Book.language)
    ).filter(
        book_model.Book.id == book_id,
        book_model.Book.deleted_at.is_(None)
    ).first()

# --- READ (List) ---
@router.get("/", response_model=List[book_schema.Book])
def read_books(
    skip: int = 0, limit: int = 100,
    approved_only: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(book_model.Book).options(
        joinedload(book_model.Book.subcategories).joinedload(book_model.Subcategory.category),
        joinedload(book_model.Book.language)
    ).filter(book_model.Book.deleted_at.is_(None))
    
    if approved_only:
        query = query.filter(book_model.Book.is_approved == True)
        
    books = query.order_by(book_model.Book.id.desc()).offset(skip).limit(limit).all()
    return books

# --- READ (Single) ---
@router.get("/{book_id}", response_model=book_schema.Book)
def read_book(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[user_model.User] = Depends(get_current_user)
):
    db_book = get_book_by_id_internal(db, book_id)
    if not db_book:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")

    # Permission Checks
    if not db_book.is_approved:
        if not current_user or current_user.role.name.lower() != 'admin':
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found or awaiting approval.")
            
    if db_book.is_restricted:
        if not current_user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
        if current_user.role.name.lower() != 'admin':
            # Check specific permission
            permission_exists = db.query(book_permission_model.BookPermission).filter(
                book_permission_model.BookPermission.book_id == book_id,
                (book_permission_model.BookPermission.user_id == current_user.id) |
                (book_permission_model.BookPermission.role_id == current_user.role_id)
            ).first()
            if not permission_exists:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No permission to view this restricted book.")

    return db_book

# --- CREATE ---
# FIX: Now accepts JSON body (book_in) matching the Pydantic Schema
@router.post("/", response_model=book_schema.Book, status_code=status.HTTP_201_CREATED)
async def create_book(
    book_in: book_schema.BookCreate, 
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("BOOK_MANAGE"))
):
    # 1. Validate Language
    if not db.query(language_model.Language).filter(language_model.Language.id == book_in.language_id).first():
        raise HTTPException(status_code=400, detail=f"Language ID {book_in.language_id} not found.")

    # 2. Validate ISBN
    if book_in.isbn:
        existing = db.query(book_model.Book).filter(book_model.Book.isbn == book_in.isbn, book_model.Book.deleted_at.is_(None)).first()
        if existing:
            raise HTTPException(status_code=409, detail=f"ISBN {book_in.isbn} already exists.")

    # 3. Handle Subcategories
    db_subcategories = []
    if book_in.subcategory_ids:
        db_subcategories = db.query(book_model.Subcategory).filter(book_model.Subcategory.id.in_(book_in.subcategory_ids)).all()
        # Verify all IDs were found
        if len(db_subcategories) != len(set(book_in.subcategory_ids)):
             raise HTTPException(status_code=400, detail="One or more subcategories invalid.")

    # 4. Create Book Object
    # Convert Pydantic model to dict, excluding the many-to-many ID list
    book_data = book_in.model_dump(exclude={"subcategory_ids"})
    
    new_book = book_model.Book(**book_data)
    new_book.is_approved = False # Default to false
    new_book.subcategories = db_subcategories # Assign relationship

    db.add(new_book)
    db.flush() # Flush to get ID before committing (needed for logs/requests)

    # 5. Logs
    create_log(
        db=db, user=current_user, action_type="BOOK_CREATED",
        description=f"Book '{new_book.title}' created (ID: {new_book.id}).",
        target_type="Book", target_id=new_book.id
    )

    # 6. Trigger Approval Request
    try:
         # Local import to avoid circular dependency
         from controllers import request_controller
         await request_controller.create_new_request_internal(
             db=db, book_id=new_book.id, user_id=current_user.id, request_type="UPLOAD"
         )
    except ImportError:
        print("Warning: request_controller not found or import error.")
    except Exception as e:
        print(f"Warning: Failed to create approval request: {e}")

    db.commit()
    db.refresh(new_book)
    
    return get_book_by_id_internal(db, new_book.id)

# --- UPDATE ---
# FIX: Now accepts JSON body (book_update) matching the Pydantic Schema
@router.put("/{book_id}", response_model=book_schema.Book)
async def update_book(
    book_id: int,
    book_update: book_schema.BookUpdate,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("BOOK_MANAGE"))
):
    db_book = get_book_by_id_internal(db, book_id)
    if not db_book:
        raise HTTPException(status_code=404, detail="Book not found")

    # Filter out None values from the update payload
    update_data = book_update.model_dump(exclude_unset=True)

    # Track old URLs to delete them if changed
    old_cover_url = db_book.cover_image_url
    old_pdf_url = db_book.pdf_url

    # 1. Handle Subcategories Update
    if "subcategory_ids" in update_data:
        sub_ids = update_data.pop("subcategory_ids")
        if sub_ids is not None:
            subcats = db.query(book_model.Subcategory).filter(book_model.Subcategory.id.in_(sub_ids)).all()
            if len(subcats) != len(set(sub_ids)):
                 raise HTTPException(status_code=400, detail="Invalid subcategory IDs.")
            db_book.subcategories = subcats

    # 2. Update scalar fields
    for key, value in update_data.items():
        # Specific validations
        if key == "language_id" and value is not None:
             if not db.query(language_model.Language).filter(language_model.Language.id == value).first():
                 raise HTTPException(status_code=400, detail="Invalid Language ID")
        
        if key == "isbn" and value is not None and value != db_book.isbn:
             if db.query(book_model.Book).filter(book_model.Book.isbn == value, book_model.Book.id != book_id).first():
                 raise HTTPException(status_code=409, detail="ISBN already exists.")

        setattr(db_book, key, value)

    create_log(
        db=db, user=current_user, action_type="BOOK_UPDATED",
        description=f"Book '{db_book.title}' updated.",
        target_type="Book", target_id=book_id
    )
    
    db.commit()
    db.refresh(db_book)

    # Cleanup old files if URLs changed
    # (Checking if new URL is present in update_data and different from old)
    if "cover_image_url" in update_data and update_data["cover_image_url"] != old_cover_url:
        if old_cover_url: delete_static_file(old_cover_url)
        
    if "pdf_url" in update_data and update_data["pdf_url"] != old_pdf_url:
        if old_pdf_url: delete_static_file(old_pdf_url)

    return get_book_by_id_internal(db, book_id)

# --- DELETE ---
@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: int,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("BOOK_MANAGE"))
):
    db_book = db.query(book_model.Book).filter(
        book_model.Book.id == book_id,
        book_model.Book.deleted_at.is_(None)
    ).first()
    
    if not db_book:
        raise HTTPException(status_code=404, detail="Book not found")

    db_book.deleted_at = datetime.utcnow()
    
    create_log(
        db=db, user=current_user, action_type="BOOK_DELETED",
        description=f"Book '{db_book.title}' soft-deleted.",
        target_type="Book", target_id=book_id
    )
    db.commit()
    return None
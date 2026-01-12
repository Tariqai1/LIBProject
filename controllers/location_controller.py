# file: controllers/location_controller.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func # Needed for count
from typing import List
from models import library_management_models as models, user_model
from schemas import library_management_schemas as schemas
from auth import require_permission, get_db
from utils import create_log

router = APIRouter()

# --- CREATE Location ---
@router.post("/", response_model=schemas.Location, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_permission("LOCATION_MANAGE"))])
def create_location(
    location: schemas.LocationCreate,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("LOCATION_MANAGE"))
):
    """Creates a new physical location for storing books."""
    # Check for duplicate name
    if db.query(models.Location).filter(models.Location.name == location.name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Location with name '{location.name}' already exists.")

    # Create new location object from schema data
    new_location = models.Location(**location.dict())
    db.add(new_location)

    # Log the action (commit is handled after log)
    create_log(db, current_user, "LOCATION_CREATED", f"Location '{location.name}' created.")

    db.commit()
    db.refresh(new_location)
    return new_location

# --- READ ALL Locations (Public) ---
@router.get("/", response_model=List[schemas.Location])
def get_all_locations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Fetches a list of all defined locations."""
    return db.query(models.Location).offset(skip).limit(limit).all()

# --- READ ONE Location (Optional, add if needed) ---
@router.get("/{location_id}", response_model=schemas.Location, dependencies=[Depends(require_permission("LOCATION_MANAGE"))]) # Or make public if needed
def get_location(location_id: int, db: Session = Depends(get_db)):
    """Fetches details of a specific location by ID."""
    db_location = db.query(models.Location).filter(models.Location.id == location_id).first()
    if db_location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")
    return db_location

# --- UPDATE Location ---
@router.put("/{location_id}", response_model=schemas.Location, dependencies=[Depends(require_permission("LOCATION_MANAGE"))])
def update_location(
    location_id: int,
    location_update: schemas.LocationCreate, # Re-use create schema for update data
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("LOCATION_MANAGE"))
):
    """Updates an existing location."""
    db_location = db.query(models.Location).filter(models.Location.id == location_id).first()
    if db_location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")

    # Check if the new name conflicts with another existing location
    if location_update.name != db_location.name and \
       db.query(models.Location).filter(models.Location.name == location_update.name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Another location with name '{location_update.name}' already exists.")

    # Update fields from the request data
    db_location.name = location_update.name
    db_location.room_name = location_update.room_name
    db_location.shelf_number = location_update.shelf_number
    db_location.section_name = location_update.section_name
    db_location.description = location_update.description

    # Log the update action
    create_log(db, current_user, "LOCATION_UPDATED", f"Location ID {location_id} updated to '{location_update.name}'.")

    db.commit()
    db.refresh(db_location)
    return db_location

# --- DELETE Location ---
@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_permission("LOCATION_MANAGE"))])
def delete_location(
    location_id: int,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("LOCATION_MANAGE"))
):
    """Deletes a location."""
    db_location = db.query(models.Location).filter(models.Location.id == location_id).first()
    if db_location is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found")

    # --- Check for dependencies: Book Copies ---
    copy_count = db.query(func.count(models.BookCopy.id)).filter(models.BookCopy.location_id == location_id).scalar()
    if copy_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete location: It is associated with {copy_count} book copy/copies."
        )
    # --- End check ---

    location_name = db_location.name # Get name for logging before delete
    db.delete(db_location)

    # Log the delete action
    create_log(db, current_user, "LOCATION_DELETED", f"Location '{location_name}' (ID: {location_id}) deleted.")

    db.commit()
    # Return None for 204 No Content response
    return None
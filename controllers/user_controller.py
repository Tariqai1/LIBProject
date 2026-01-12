# file: controllers/user_controller.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional
from datetime import datetime, date

# Import models
from models import user_model, permission_model, book_model, library_management_models

# Import schemas
from schemas import user_schema, issue_schema, permission_schema
from utils import create_log
from auth import get_password_hash, require_permission, get_db, get_current_user, verify_password

router = APIRouter()

# ==================================
# "My Profile" Section
# ==================================

@router.get("/me/", response_model=user_schema.User)
def get_current_user_profile(current_user: user_model.User = Depends(get_current_user)):
    """ Fetches the profile details for the currently authenticated user. """
    return current_user

@router.put("/me/", response_model=user_schema.User)
def update_current_user_profile(
    user_update: user_schema.UserMeUpdate,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(get_current_user)
):
    """ Updates the profile (e.g., full_name) for the currently authenticated user. """
    update_data = user_update.model_dump(exclude_unset=True)
    has_changes = False
    log_details = []

    if "full_name" in update_data and update_data["full_name"] != current_user.full_name:
        log_details.append(f"full_name changed to '{update_data['full_name']}'")
        current_user.full_name = update_data["full_name"]
        has_changes = True
    
    if has_changes:
        create_log(
            db=db, user=current_user,
            action_type="USER_PROFILE_UPDATED",
            description=f"User '{current_user.username}' updated their profile: {', '.join(log_details)}.",
            target_type="User", target_id=current_user.id
        )
        db.commit()
        db.refresh(current_user)
    
    return current_user

@router.post("/me/change-password/", status_code=status.HTTP_204_NO_CONTENT)
def change_current_user_password(
    password_data: user_schema.ChangePasswordSchema,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(get_current_user)
):
    """ Changes the password for the currently authenticated user. """
    if not verify_password(password_data.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect current password."
        )
    
    current_user.password_hash = get_password_hash(password_data.new_password)
    create_log(
        db=db, user=current_user,
        action_type="USER_PASSWORD_CHANGED",
        description=f"User '{current_user.username}' changed their password.",
        target_type="User", target_id=current_user.id
    )
    db.commit()
    return None

@router.get(
    "/me/issued-books/",
    response_model=List[issue_schema.Issue] # Schema is 'Issue'
)
def get_my_issued_books(
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(get_current_user)
):
    """
    Fetches the book issue history (both 'Issued' and 'Returned') 
    for the currently authenticated user.
    """
    
    # --- 100% FIX: Removed 'librarian_issuer' ---
    issues = db.query(library_management_models.IssuedBook).options( 
        joinedload(library_management_models.IssuedBook.book_copy)
            .joinedload(library_management_models.BookCopy.book), # Load book via copy
        # --- FIX: YEH LINE HATA DI GAYI HAI ---
        # joinedload(library_management_models.IssuedBook.librarian_issuer) 
        # --- END FIX ---
    ).filter(
        library_management_models.IssuedBook.client_id == current_user.id
    ).order_by(
        library_management_models.IssuedBook.issue_date.desc()
    ).all()
    
    return issues


# ==================================
# Roles Section (Admin)
# ==================================

@router.post(
    "/roles/",
    response_model=user_schema.Role,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("ROLE_MANAGE"))]
)
def create_role(
    role: user_schema.RoleCreate,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("ROLE_MANAGE"))
):
    """Creates a new user role (e.g., 'Member', 'Staff')."""
    existing_role = db.query(user_model.Role).filter(
        user_model.Role.name == role.name,
        user_model.Role.deleted_at.is_(None)
    ).first()
    if existing_role:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Role with this name already exists")

    new_role = user_model.Role(name=role.name)
    db.add(new_role)
    db.flush()
    create_log(
        db=db, user=current_user,
        action_type="ROLE_CREATED",
        description=f"Role '{role.name}' (ID: {new_role.id}) created.",
        target_type="Role",
        target_id=new_role.id
    )
    db.commit()
    db.refresh(new_role)
    return new_role

@router.get(
    "/roles/",
    response_model=List[user_schema.Role],
    dependencies=[Depends(require_permission("ROLE_VIEW"))]
)
def get_roles(db: Session = Depends(get_db)):
    """Fetches a list of all active user roles."""
    return db.query(user_model.Role).filter(user_model.Role.deleted_at.is_(None)).order_by(user_model.Role.name).all()

@router.get(
    "/roles/{role_id}/",
    response_model=user_schema.Role,
    dependencies=[Depends(require_permission("ROLE_VIEW"))]
)
def get_role(role_id: int, db: Session = Depends(get_db)):
    """Fetches details for a single active role by ID."""
    db_role = db.query(user_model.Role).filter(
        user_model.Role.id == role_id,
        user_model.Role.deleted_at.is_(None)
    ).first()
    if db_role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Role with ID {role_id} not found")
    return db_role

@router.put(
    "/roles/{role_id}/",
    response_model=user_schema.Role,
    dependencies=[Depends(require_permission("ROLE_MANAGE"))]
)
def update_role(
    role_id: int,
    role_update: user_schema.RoleUpdate, 
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("ROLE_MANAGE"))
):
    """Updates the name of an existing active role."""
    db_role = db.query(user_model.Role).filter(
        user_model.Role.id == role_id,
        user_model.Role.deleted_at.is_(None)
    ).first()
    if db_role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Role with ID {role_id} not found")

    update_data = role_update.model_dump(exclude_unset=True)
    has_changes = False

    if "name" in update_data and update_data["name"] != db_role.name:
        existing_role = db.query(user_model.Role).filter(
            user_model.Role.name == update_data["name"],
            user_model.Role.id != role_id,
            user_model.Role.deleted_at.is_(None)
        ).first()
        if existing_role:
             raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Role name '{update_data['name']}' already exists")
        
        old_name = db_role.name
        db_role.name = update_data["name"]
        has_changes = True
        log_desc = f"Role ID {role_id} name changed from '{old_name}' to '{db_role.name}'."
        create_log(
            db=db, user=current_user, 
            action_type="ROLE_UPDATED", 
            description=log_desc, 
            target_type="Role", target_id=role_id
        )

    if has_changes:
        db.commit()
        db.refresh(db_role)
    
    return db_role

@router.delete(
    "/roles/{role_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("ROLE_MANAGE"))]
)
def delete_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("ROLE_MANAGE"))
):
    """Soft deletes a role."""
    db_role = db.query(user_model.Role).filter(
        user_model.Role.id == role_id,
        user_model.Role.deleted_at.is_(None)
    ).first()
    if db_role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Role with ID {role_id} not found")

    db_role.deleted_at = datetime.utcnow()
    log_desc = f"Role '{db_role.name}' (ID: {role_id}) soft-deleted."
    create_log(
        db=db, user=current_user, 
        action_type="ROLE_DELETED", 
        description=log_desc, 
        target_type="Role", target_id=role_id
    )
    db.commit()
    return None


# ==================================
# Users Section (Admin)
# ==================================

@router.post(
    "/", # Corresponds to /api/users/
    response_model=user_schema.User,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("USER_MANAGE"))]
)
def create_user(
    user: user_schema.UserCreate,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("USER_MANAGE"))
):
    """Creates a new user account (Admin only)."""
    if db.query(user_model.User).filter(user_model.User.email == user.email, user_model.User.deleted_at.is_(None)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    if db.query(user_model.User).filter(user_model.User.username == user.username, user_model.User.deleted_at.is_(None)).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
    if not db.query(user_model.Role).filter(user_model.Role.id == user.role_id, user_model.Role.deleted_at.is_(None)).first():
         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Role with ID {user.role_id} not found or is inactive.")

    hashed_password = get_password_hash(user.password)
    new_user_data = user.model_dump(exclude={"password"})
    new_user = user_model.User(
        **new_user_data,
        password_hash=hashed_password,
        status="Active"
    )
    db.add(new_user)
    db.flush()
    create_log(
        db=db, user=current_user, 
        action_type="USER_CREATED", 
        description=f"User '{user.username}' created.", 
        target_type="User", target_id=new_user.id
    )
    db.commit()
    
    created_user_with_role = db.query(user_model.User).options(joinedload(user_model.User.role)).filter(user_model.User.id == new_user.id).first()
    return created_user_with_role


@router.get(
    "/", # Corresponds to /api/users/
    response_model=List[user_schema.User],
    dependencies=[Depends(require_permission("USER_VIEW"))]
)
def get_users(db: Session = Depends(get_db)):
    """Fetches a list of all active (non-deleted) users, including their roles."""
    return db.query(user_model.User).options(joinedload(user_model.User.role)).filter(user_model.User.deleted_at.is_(None)).order_by(user_model.User.username).all()

@router.put(
    "/{user_id}/",
    response_model=user_schema.User,
    dependencies=[Depends(require_permission("USER_MANAGE"))]
)
def update_user(
    user_id: int,
    user_update: user_schema.UserUpdate,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("USER_MANAGE"))
):
    """Updates a user's Full Name, Role, or Status (Admin only)."""
    db_user = db.query(user_model.User).filter(user_model.User.id == user_id, user_model.User.deleted_at.is_(None)).first()
    if db_user is None: raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    
    is_self_update = (db_user.id == current_user.id)
    is_primary_admin = (db_user.username == "admin")

    update_data = user_update.model_dump(exclude_unset=True)
    updated_fields = []

    # Update Role ID
    if "role_id" in update_data and update_data["role_id"] != db_user.role_id:
        if is_self_update: raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change your own role.")
        if is_primary_admin: raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change the primary admin's role.")
        
        role = db.query(user_model.Role).filter(user_model.Role.id == update_data["role_id"], user_model.Role.deleted_at.is_(None)).first()
        if not role:
             raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Role with ID {update_data['role_id']} not found.")
        db_user.role_id = update_data["role_id"]
        updated_fields.append(f"role to '{role.name}'")

    # Update Full Name
    if "full_name" in update_data and update_data["full_name"] != db_user.full_name:
        db_user.full_name = update_data["full_name"]
        updated_fields.append("full name")

    # Update Status
    if "status" in update_data and update_data["status"] != db_user.status:
        if is_self_update: raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change your own status.")
        if is_primary_admin and update_data["status"] != "Active": 
             raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The primary admin's status cannot be changed from 'Active'.")

        allowed_statuses = ["Active", "Inactive", "Suspended"]
        if update_data["status"] not in allowed_statuses:
             raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid status. Allowed: {', '.join(allowed_statuses)}")
        db_user.status = update_data["status"]
        updated_fields.append(f"status to '{db_user.status}'")

    if updated_fields:
        log_message = f"User '{db_user.username}' (ID: {user_id}) updated: {', '.join(updated_fields)}."
        create_log(
            db=db, user=current_user, 
            action_type="USER_UPDATED", 
            description=log_message, 
            target_type="User", target_id=user_id
        )
        db.commit()
        db.refresh(db_user)
    
    updated_user_with_role = db.query(user_model.User).options(joinedload(user_model.User.role)).filter(user_model.User.id == db_user.id).first()
    return updated_user_with_role


@router.delete(
    "/{user_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("USER_MANAGE"))]
)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("USER_MANAGE"))
):
    """Soft deletes a user (Admin only)."""
    db_user = db.query(user_model.User).filter(user_model.User.id == user_id, user_model.User.deleted_at.is_(None)).first()
    if db_user is None: raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    
    if db_user.id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot delete your own account.")
    if db_user.username == "admin":
         raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The primary admin user cannot be deleted.")

    db_user.deleted_at = datetime.utcnow()
    db_user.status = "Deleted"
    create_log(
        db=db, user=current_user, 
        action_type="USER_DELETED", 
        description=f"User '{db_user.username}' (ID: {user_id}) soft-deleted.", 
        target_type="User", target_id=user_id
    )
    db.commit()
    return None
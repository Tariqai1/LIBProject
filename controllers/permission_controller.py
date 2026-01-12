# file: controllers/permission_controller.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from models import user_model, permission_model # Ensure these models are correctly defined
from schemas import permission_schema # Ensure this schema includes RoleWithPermissions, PermissionCreate, Permission, AssignPermissionsToRole
from auth import require_permission, get_db # Import authentication and DB dependencies
from utils import create_log # Logging utility

router = APIRouter()

# --- Permissions Management ---

@router.post(
    "/permissions", # Endpoint path relative to the prefix in main.py
    response_model=permission_schema.Permission,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("PERMISSION_MANAGE"))]
)
def create_permission(
    permission: permission_schema.PermissionCreate,
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("PERMISSION_MANAGE")) # Get user for logging
):
    """
    Define a new permission in the system (e.g., USER_MANAGE, BOOK_VIEW).
    Requires PERMISSION_MANAGE permission.
    """
    existing_permission = db.query(permission_model.Permission).filter(
        permission_model.Permission.name == permission.name
    ).first()
    if existing_permission:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Permission with name '{permission.name}' already exists"
        )

    # Use model_dump() for Pydantic v2+
    new_permission = permission_model.Permission(**permission.model_dump())
    db.add(new_permission)
    db.flush() # Flush to get ID if needed, before commit

    create_log(
        db, current_user,
        action_type="PERMISSION_CREATED",
        description=f"Permission '{permission.name}' created.",
        target_type="Permission", # Optional: log target type
        target_id=new_permission.id # Optional: log target ID
    )
    db.commit()
    db.refresh(new_permission) # Refresh to get latest state from DB
    return new_permission

@router.get(
    "/permissions", # Endpoint path relative to the prefix in main.py
    response_model=List[permission_schema.Permission],
    dependencies=[Depends(require_permission("PERMISSION_VIEW"))]
)
def get_all_permissions(db: Session = Depends(get_db)):
    """
    Retrieve a list of all available permissions defined in the system.
    Requires PERMISSION_VIEW permission.
    """
    permissions = db.query(permission_model.Permission).order_by(permission_model.Permission.name).all()
    return permissions

# --- Role and Permission Linking ---

@router.post(
    "/roles/{role_id}/permissions", # Endpoint path relative to the prefix in main.py
    response_model=permission_schema.RoleWithPermissions, # Return the role with updated permissions
    dependencies=[Depends(require_permission("ROLE_PERMISSION_ASSIGN"))]
)
def assign_permissions_to_role(
    role_id: int,
    assignment_data: permission_schema.AssignPermissionsToRole, # Expects {"permission_ids": [1, 2, ...]}
    db: Session = Depends(get_db),
    current_user: user_model.User = Depends(require_permission("ROLE_PERMISSION_ASSIGN"))
):
    """
    Assigns a list of permissions to a specific role, replacing existing ones.
    Requires ROLE_PERMISSION_ASSIGN permission.
    """
    # Fetch the role, ensuring it exists and is not soft-deleted
    db_role = db.query(user_model.Role).filter(
        user_model.Role.id == role_id,
        user_model.Role.deleted_at.is_(None) # Optional: ensure role isn't deleted
    ).first()
    if not db_role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Role with ID {role_id} not found")

    # Fetch and validate all provided permission IDs
    if not assignment_data.permission_ids:
        # If an empty list is sent, clear the role's permissions
        db_role.permissions = []
        permissions_assigned_count = 0
    else:
        permissions = db.query(permission_model.Permission).filter(
            permission_model.Permission.id.in_(assignment_data.permission_ids)
        ).all()
        # Ensure all requested permission IDs were found
        found_ids = {p.id for p in permissions}
        requested_ids = set(assignment_data.permission_ids)
        if found_ids != requested_ids:
            missing_ids = requested_ids - found_ids
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, # Use 400 for bad input data
                detail=f"One or more permission IDs are invalid or not found: {list(missing_ids)}"
            )
        # Assign the list of fetched Permission objects to the relationship
        db_role.permissions = permissions
        permissions_assigned_count = len(permissions)

    # Log the action
    log_desc = f"Updated permissions for role '{db_role.name}' (ID: {role_id}). {permissions_assigned_count} permissions assigned: {assignment_data.permission_ids}."
    create_log(
        db, current_user,
        action_type="ROLE_PERMISSIONS_UPDATED",
        description=log_desc,
        target_type="Role",
        target_id=role_id
    )

    db.commit() # Commit the changes to the role's permissions and the log
    db.refresh(db_role) # Refresh to load the updated relationship

    # Return the role object, which should now include the updated list of permissions
    # Ensure RoleWithPermissions schema handles loading the permissions relationship
    return db_role

@router.get(
    "/roles/{role_id}/permissions", # Endpoint path relative to the prefix in main.py
    response_model=permission_schema.RoleWithPermissions,
    dependencies=[Depends(require_permission("ROLE_VIEW"))]
)
def get_role_permissions(role_id: int, db: Session = Depends(get_db)):
    """
    Retrieve a specific role along with its assigned permissions.
    Requires ROLE_VIEW permission.
    """
    # Fetch the role, including its permissions relationship
    db_role = db.query(user_model.Role).options(
        joinedload(user_model.Role.permissions) # Preload permissions
    ).filter(
        user_model.Role.id == role_id,
        user_model.Role.deleted_at.is_(None) # Optional: ensure role isn't deleted
    ).first()

    if not db_role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Role with ID {role_id} not found")

    # The RoleWithPermissions schema should automatically handle the loaded permissions
    return db_role
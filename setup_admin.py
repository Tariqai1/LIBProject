# file: setup_admin.py
import os
import sys
from sqlalchemy.orm import Session

# Load environment variables FIRST
from dotenv import load_dotenv
load_dotenv()

# Add project root to path AFTER loading dotenv
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), '.')))

# Import necessary modules AFTER path is set
from database import SessionLocal, engine
from auth import get_password_hash

# Import models
from models.user_model import User, Role
from models.permission_model import Permission

def setup_initial_data():
    """
    Creates the initial Admin role, admin user, Librarian role,
    and all necessary permissions in the database if they don't exist.
    """
    db: Session = SessionLocal()
    print("Connecting to the database...")

    try:
        # --- 1. Create 'Admin' Role ---
        admin_role = db.query(Role).filter(Role.name == "Admin").first()
        if not admin_role:
            print("Admin role not found. Creating one...")
            admin_role = Role(name="Admin")
            db.add(admin_role)
            # Commit immediately to get the ID for the user
            db.commit()
            db.refresh(admin_role)
            print("Admin role created.")
        else:
            print("Admin role already exists.")

        # --- 2. Create 'Librarian' Role ---
        librarian_role = db.query(Role).filter(Role.name == "Librarian").first()
        if not librarian_role:
            print("Librarian role not found. Creating one...")
            librarian_role = Role(name="Librarian")
            db.add(librarian_role)
            db.commit()
            print("Librarian role created.")
        else:
            print("Librarian role already exists.")
            
        # --- 3. Create 'Admin' User ---
        admin_user = db.query(User).filter(User.username == "admin").first()
        if not admin_user:
            print("Admin user not found. Creating one...")
            admin_password = "admin"  # Default password, CHANGE THIS IN PRODUCTION
            hashed_password = get_password_hash(admin_password)
            
            # Ensure admin_role exists before creating user
            if not admin_role:
                 print("Error: Admin role could not be found or created. Cannot create admin user.")
                 return # Exit if role doesn't exist

            admin_user = User(
                username="admin",
                email="admin@library.com", # Use a valid email if needed
                full_name="Library Administrator",
                password_hash=hashed_password,
                role_id=admin_role.id, # Assign the ID of the created/existing admin role
                status="Active"
            )
            db.add(admin_user)
            db.commit()
            print(f"Admin user created with username 'admin' and password '{admin_password}'.")
        else:
            print("Admin user 'admin' already exists.")

        # --- 4. Create All Permissions ---
        print("Checking and creating permissions...")
        all_permissions_list = [
            'ROLE_MANAGE', 'ROLE_VIEW', 'USER_MANAGE', 'USER_VIEW',
            'PERMISSION_MANAGE', 'PERMISSION_VIEW', 'ROLE_PERMISSION_ASSIGN',
            'BOOK_MANAGE', 'CATEGORY_MANAGE', 'LANGUAGE_MANAGE',
            'COPY_MANAGE', 'COPY_VIEW', 'LOCATION_MANAGE',
            'BOOK_ISSUE', 'ISSUE_VIEW', 'REQUEST_CREATE', 'REQUEST_VIEW',
            'REQUEST_APPROVE', 'LOG_VIEW', 'FILE_UPLOAD', 'DIGITAL_ACCESS_VIEW',
            'BOOK_PERMISSION_MANAGE', 'BOOK_PERMISSION_VIEW'
        ]

        existing_permissions_query = db.query(Permission.name).all()
        existing_permission_names = {p[0] for p in existing_permissions_query}
        
        permissions_to_add = []
        for perm_name in all_permissions_list:
            if perm_name not in existing_permission_names:
                permissions_to_add.append(Permission(name=perm_name))

        if permissions_to_add:
            db.add_all(permissions_to_add)
            db.commit()
            print(f"{len(permissions_to_add)} new permissions created.")
            # Refresh names after adding
            existing_permission_names.update(p.name for p in permissions_to_add)
        else:
            print("All defined permissions already exist.")

        # --- 5. Assign All Permissions to Admin Role ---
        print("Assigning all permissions to Admin role...")
        # Fetch all permission objects from the database
        all_permission_objects = db.query(Permission).all()
        
        # Ensure admin_role is loaded correctly
        if admin_role:
             # Get the current permissions assigned to the role
            current_admin_perms = {p.id for p in admin_role.permissions}
            needed_perms = {p.id for p in all_permission_objects}
            
            # Add only if not already assigned (optional, makes it idempotent)
            if current_admin_perms != needed_perms:
                 admin_role.permissions = all_permission_objects
                 db.commit()
                 print("Permissions assigned/updated for Admin role successfully.")
            else:
                 print("Admin role already has all permissions.")
        else:
            print("Error: Could not assign permissions because Admin role was not found.")


    except Exception as e:
        print(f"An error occurred during initial setup: {e}")
        db.rollback() # Rollback changes if any error occurs
    finally:
        print("Closing database connection.")
        db.close()

if __name__ == "__main__":
    print("--- Starting Initial Data Setup ---")
    setup_initial_data()
    print("--- Setup Complete ---")

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionLocal
from app.models.user import User


def main():
    print("\n=== AI JOB HUNTER: ADMIN PROMOTION ===\n")

    email = input("Enter registered user email: ").strip()

    if not email or "@" not in email:
        print("Invalid email address.")
        return

    db = SessionLocal()

    try:
        user = (
            db.query(User)
            .filter(func.lower(User.email) == email.lower())
            .first()
        )

        if user is None:
            print("User not found. Register this account first.")
            return

        if not user.is_active:
            print("This account is inactive. Promotion cancelled.")
            return

        if user.is_admin:
            print(f"{user.email} is already an administrator.")
            return

        print("\nAccount found:")
        print(f"Email: {user.email}")
        print(f"Active: {user.is_active}")
        print(f"Current admin status: {user.is_admin}")

        confirmation = input(
            f"\nType PROMOTE {user.email} to confirm: "
        ).strip()

        if confirmation != f"PROMOTE {user.email}":
            print("Confirmation did not match. No changes made.")
            return

        user.is_admin = True
        db.commit()

        db.refresh(user)

        print("\nAdmin promotion successful.")
        print(f"Account: {user.email}")
        print(f"Admin status: {user.is_admin}")

    except SQLAlchemyError:
        db.rollback()
        print("\nDatabase error. Promotion was rolled back.")
        raise

    except Exception:
        db.rollback()
        print("\nUnexpected error. Promotion was rolled back.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()

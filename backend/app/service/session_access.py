from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session


def require_session_owner(db: Session, session_id: str, user_id: str) -> None:
    """Reject access unless the persisted session belongs to the current user."""
    owner = db.execute(
        text(
            """
            SELECT user_id
            FROM sessions
            WHERE session_id = :session_id
            """
        ),
        {"session_id": session_id},
    ).scalar()

    # Missing and foreign sessions intentionally share one response so callers
    # cannot discover a valid session id that belongs to somebody else.
    if owner is None or str(owner) != str(user_id):
        raise HTTPException(status_code=404, detail="Session not found")

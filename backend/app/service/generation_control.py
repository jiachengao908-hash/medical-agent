from threading import Event, Lock


_lock = Lock()
_active: dict[tuple[str, str], Event] = {}


def register_generation(session_id: str, request_id: str) -> Event:
    event = Event()
    with _lock:
        previous = _active.get((session_id, request_id))
        if previous is not None:
            previous.set()
        _active[(session_id, request_id)] = event
    return event


def cancel_generation(session_id: str, request_id: str) -> bool:
    with _lock:
        event = _active.get((session_id, request_id))
    if event is None:
        return False
    event.set()
    return True


def unregister_generation(session_id: str, request_id: str, event: Event) -> None:
    with _lock:
        if _active.get((session_id, request_id)) is event:
            _active.pop((session_id, request_id), None)

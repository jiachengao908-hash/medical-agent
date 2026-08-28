from pathlib import Path

from dotenv import load_dotenv


def load_project_env() -> bool:
    """Load backend/.env.docker when running outside Docker."""
    search_dirs = [Path.cwd(), *Path(__file__).resolve().parents]
    for directory in search_dirs:
        env_file = directory / ".env.docker"
        if env_file.is_file():
            return load_dotenv(env_file)
    return False

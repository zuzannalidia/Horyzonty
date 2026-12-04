"""One configuration source; importing it never connects to external services."""

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    mode: str = os.getenv("APP_MODE", "demo")
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user: str = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PW", "")
    ollama_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    chat_model: str = os.getenv("OLLAMA_CHAT_MODEL", "llama3.2:3b")
    embedding_model: str = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    chroma_path: Path = BASE_DIR / os.getenv("CHROMA_PATH", "data/chroma")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))
    allowed_origins: tuple[str, ...] = tuple(
        item.strip().rstrip("/")
        for item in os.getenv(
            "ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000"
        ).split(",")
        if item.strip()
    )
    allow_generated_data: bool = os.getenv("ALLOW_GENERATED_DATA", "false").lower() == "true"

    def __post_init__(self):
        if self.mode not in {"demo", "ai"}:
            raise ValueError("APP_MODE must be demo or ai")
        if not 1 <= self.port <= 65535:
            raise ValueError("PORT must be between 1 and 65535")

    def require_database(self):
        if not self.neo4j_password:
            raise ValueError("Set NEO4J_PW in .env before using Neo4j; see .env.example")


settings = Settings()


def create_driver():
    from neo4j import GraphDatabase

    settings.require_database()
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
        connection_timeout=10,
        connection_acquisition_timeout=15,
    )

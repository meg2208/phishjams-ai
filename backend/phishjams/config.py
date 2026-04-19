"""Application configuration via environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "postgresql+asyncpg://phishjams:phishjams_dev@localhost:5433/phishjams"

    # Source APIs
    phishnet_api_key: str = ""

    # AI/ML APIs
    openai_api_key: str = ""
    cohere_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""

    # Model configuration
    # answer_model is provider-agnostic: "gpt-*" → OpenAI, "claude-*" → Anthropic.
    answer_model: str = "gpt-5.4-mini"
    cohere_model: str = "rerank-v3.5"
    embedding_model: str = "text-embedding-3-small"

    # Search tuning
    dense_weight: float = 0.6
    sparse_weight: float = 0.4
    rerank_top_n: int = 10
    hnsw_ef_search: int = 100

    # Ingestion rate limits (requests per second)
    phishnet_rate_limit: float = 3.0
    phishin_rate_limit: float = 5.0

    # CORS
    allowed_origins: str = "http://localhost:3000"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()

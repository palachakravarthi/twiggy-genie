from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    SUPABASE_URL: str
    SUPABASE_PUBLISHABLE_KEY: str
    SUPABASE_SECRET_KEY: str
    DATABASE_URL: str
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"  # check AI Studio for the current model name
    APP_ENV: str = "dev"
    CORS_ORIGINS: str = "http://localhost:5173"
    SIM_SPEED: float = 10.0   # 10 = a 30-minute ETA plays out in about 3 real minutes
    MCP_URL: str = "http://127.0.0.1:8000/mcp"   # the agent calls its own MCP server
settings = Settings()
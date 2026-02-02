from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """
    Manages application-wide settings and configuration.
    It automatically loads variables from a .env file.
    """
    # Define your configuration variables here with type hints.
    # The variable name MUST match the name in the .env file (case-insensitive).
    REDIS_URL: str = "redis://localhost:6379/0"

    #settings for celery
    CELERY_REDIS_BROKER:str = "redis://localhost:6379/1"
    CELERY_REDIS_BACKEND:str = "redis://localhost:6379/2"

    MONGODB_URI:str = "mongodb://localhost:27017"
    MONGO_DATABASE:str = "tradeApp"

    # Pydantic V2 configuration to load from a .env file
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

# Create a single, importable instance of the settings.
# Other parts of your application will import this `settings` object.
settings = Settings()
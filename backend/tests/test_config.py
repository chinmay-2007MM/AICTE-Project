from app.core.config import Settings


def test_default_settings():
    """Verify default settings instantiation."""
    settings = Settings()
    assert settings.PROJECT_NAME == "AICTE Security Deposit & FDR Management Portal Backend"
    assert settings.VERSION == "0.1.0"
    assert settings.POSTGRES_PORT == 5432
    assert "postgresql+psycopg://" in settings.sync_database_url


def test_custom_settings_url(custom_settings):
    """Verify constructed database URL reflects custom parameters."""
    expected_url = "postgresql+psycopg://test_user:test_password@test-db-host:5432/test_db"
    assert custom_settings.sync_database_url == expected_url


def test_explicit_database_url_override():
    """Verify explicit DATABASE_URL overrides component settings."""
    explicit_url = "postgresql+psycopg://custom_admin:secret@remote-cluster:5433/prod_fdr"
    settings = Settings(DATABASE_URL=explicit_url)
    assert settings.sync_database_url == explicit_url


def test_cors_origin_parsing_comma_separated():
    """Verify comma-separated string parsing for CORS origins."""
    settings = Settings(CORS_ORIGINS="http://localhost:3000, http://localhost:8000")
    assert settings.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:8000"]


def test_cors_origin_parsing_json():
    """Verify JSON array string parsing for CORS origins."""
    settings = Settings(CORS_ORIGINS='["http://localhost:3000", "http://example.com"]')
    assert settings.CORS_ORIGINS == ["http://localhost:3000", "http://example.com"]

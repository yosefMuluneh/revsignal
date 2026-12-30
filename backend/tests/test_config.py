import pytest

from app.core.config import Settings


def test_cors_origins_are_parsed() -> None:
    settings = Settings(cors_origins="https://app.example.com, http://localhost:5173")
    assert settings.cors_origin_list == [
        "https://app.example.com",
        "http://localhost:5173",
    ]


def test_wildcard_cors_origin_is_rejected() -> None:
    settings = Settings(cors_origins="*")
    with pytest.raises(ValueError, match="Wildcard CORS"):
        _ = settings.cors_origin_list

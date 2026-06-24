import os
import sys
from unittest.mock import MagicMock

# 1. Mock google auth and logging before any GCP libraries are imported
import google.auth
google.auth.default = MagicMock(return_value=(MagicMock(), "dummy-project"))

import google.cloud.logging
google.cloud.logging.Client = MagicMock()

import pytest
from google.adk.models import Gemini
from google.adk.models.llm_response import LlmResponse
from google.genai import types

@pytest.fixture(autouse=True)
def mock_gemini_llm(monkeypatch):
    """Globally mock the Gemini LLM async generator to prevent network calls and quota depletion."""
    async def mock_generate(*args, **kwargs):
        yield LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text="This is a mock response from the LLM.")]
            )
        )
    monkeypatch.setattr(Gemini, "generate_content_async", mock_generate)

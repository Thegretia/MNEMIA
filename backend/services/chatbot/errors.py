class ChatConfigurationError(Exception):
    """The selected chat provider is missing required configuration."""


class ChatProviderError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: str | None = None,
        rate_limit_limit: str | None = None,
        rate_limit_remaining: str | None = None,
        rate_limit_reset: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after
        self.rate_limit_limit = rate_limit_limit
        self.rate_limit_remaining = rate_limit_remaining
        self.rate_limit_reset = rate_limit_reset


class PdfTextExtractionError(Exception):
    """The PDF is invalid, encrypted, or cannot be read."""


class PdfLibraryUnavailable(Exception):
    """The PDF reader dependency has not been installed in this environment."""


class NoUsablePageText(Exception):
    """No page has readable text; Axis 1 OCR is required."""

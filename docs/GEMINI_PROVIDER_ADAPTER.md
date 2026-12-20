# Native Gemini provider adapter

GeminiGenerateContentClient implements URI's structured completion callable using Google's GenerateContent endpoint and JSON response schema. It uses an API key from an explicitly configured environment variable, fixed HTTPS host, bounded timeout/request/response sizes, and maps HTTP 429/5xx and transport failures into retryable ModelProviderError values. Provider safety/recitation blocks and malformed structured responses are non-retryable, so ModelRouter does not route around them.

The adapter can be registered as a ModelRoute alongside OpenAIResponsesClient. Provider-specific credentials, data-class allowlists, model identifiers and route priorities must be explicitly configured by the operator. No API key is stored in source or logged. This is adapter-level compatibility testing with mocked HTTP responses; live provider contract tests require operator-supplied credentials and quota.

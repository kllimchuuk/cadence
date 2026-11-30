from llm.factory import LLMClientFactory


def test_sdk_retries_are_disabled_so_only_ours_apply() -> None:
    factory = LLMClientFactory(api_key="test-key", timeout_seconds=1)

    retry_options = factory._client._api_client._http_options.retry_options

    assert retry_options is not None
    assert retry_options.attempts == 1

import asyncio

import server


class _Response:
    status_code = 200

    @staticmethod
    def json():
        return {
            "data": [
                {"id": "meta/llama-instruct"},
                {"id": "mistral/model"},
                {"id": "meta/llama-instruct"},
            ]
        }


class _Client:
    def __init__(self, timeout):
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def get(self, url, headers):
        assert url == "https://integrate.api.nvidia.com/v1/models"
        assert headers == {"Authorization": "Bearer test-nvidia-key"}
        return _Response()


def test_discovers_and_prefixes_nvidia_nim_models(monkeypatch):
    server.NVIDIA_NIM_MODEL_CACHE.clear()
    monkeypatch.setattr(server.httpx, "AsyncClient", _Client)

    models, error = asyncio.run(server._discover_nvidia_models("test-nvidia-key"))

    assert error is None
    assert models == [
        "nvidia_nim/meta/llama-instruct",
        "nvidia_nim/mistral/model",
    ]

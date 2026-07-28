from unittest.mock import MagicMock, patch

from core.storage import StorageClient


def test_storage_client_handles_unavailable_minio():
    with patch("core.storage.Minio") as mock_minio:
        mock_client = MagicMock()
        mock_client.bucket_exists.side_effect = Exception("unavailable")
        mock_minio.return_value = mock_client

        client = StorageClient()

        assert client.client is mock_client

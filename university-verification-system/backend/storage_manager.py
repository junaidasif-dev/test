import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


class BaseStorageBackend:
    def upload_binary_sync(self, data: bytes, blob_path: str) -> str:
        raise NotImplementedError


class LocalStorageBackend(BaseStorageBackend):
    def __init__(self, root_dir: Optional[str] = None, base_url: Optional[str] = None):
        # Default to backend/media
        def _env_or_default(name: str, default: str) -> str:
            val = os.getenv(name)
            if val is None or str(val).strip() == "":
                return default
            return str(val)

        default_media_root = os.path.join(os.path.dirname(__file__), "media")
        self.root_dir = (root_dir or _env_or_default("MEDIA_ROOT", default_media_root))
        self.base_url = (base_url or _env_or_default("MEDIA_BASE_URL", "/media")).rstrip("/")

        os.makedirs(self.root_dir, exist_ok=True)

    def upload_binary_sync(self, data: bytes, blob_path: str) -> str:
        # Normalize and ensure directories
        blob_path = blob_path.lstrip("/\\")
        abs_path = os.path.join(self.root_dir, *blob_path.split("/"))
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)

        # Write bytes
        with open(abs_path, "wb") as f:
            f.write(data)

        # Return URL under mounted base
        return f"{self.base_url}/{blob_path}".replace("\\", "/")


class FirebaseStorageBackend(BaseStorageBackend):
    def upload_binary_sync(self, data: bytes, blob_path: str) -> str:
        raise NotImplementedError("Firebase storage disabled in local-only mode")


def get_storage_backend() -> BaseStorageBackend:
    # Local-only for on-prem deployment; extend here for s3/azure if needed
    return LocalStorageBackend()


# Global instance
storage_manager = get_storage_backend()

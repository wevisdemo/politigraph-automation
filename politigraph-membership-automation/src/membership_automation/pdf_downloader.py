from pathlib import Path
from urllib.parse import urlparse

import requests


def download_pdf(url: str, dest_dir: str | Path, filename: str | None = None, timeout: int = 30) -> Path:
    """
    Download a PDF file from a URL to a target directory.

    Args:
        url: The direct URL to the PDF file.
        dest_dir: The directory where the file should be saved.
        filename: Optional custom filename. If omitted, derived from the URL.
        timeout: Request timeout in seconds.

    Returns:
        Path to the downloaded PDF file.
    """
    dest_path = Path(dest_dir)
    dest_path.mkdir(parents=True, exist_ok=True)

    if not filename:
        url_path = Path(urlparse(url).path)
        filename = url_path.name or "downloaded.pdf"

    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"

    # Prevent path traversal by keeping only the base filename
    file_path = dest_path / Path(filename).name

    with requests.get(url, stream=True, timeout=timeout) as response:
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()
        if "pdf" not in content_type and "octet-stream" not in content_type:
            raise ValueError(f"Expected a PDF response, got Content-Type: '{content_type}'")

        with open(file_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

    return file_path
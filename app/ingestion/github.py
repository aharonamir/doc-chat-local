"""GitHub repository ingestion module.

Handles cloning and ingestion of GitHub repositories per specs/04_ingestion.md.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from app.config import config
from app.ingestion.docs import Document


# Map file extensions to language names
EXTENSION_TO_LANGUAGE = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".md": "markdown",
}


class GitHubIngester:
    """Ingests code and docs from GitHub repositories."""

    def __init__(self, repo_url: str, clone_dir: Path | str | None = None):
        """Initialize the GitHub ingester.

        Args:
            repo_url: HTTPS URL of the GitHub repository.
            clone_dir: Directory to clone into. If None, uses a temp directory.
        """
        self.repo_url = repo_url
        self.repo_name = self._extract_repo_name(repo_url)
        self._temp_dir = None

        if clone_dir:
            self.clone_dir = Path(clone_dir)
        else:
            self._temp_dir = tempfile.mkdtemp(prefix="doc-chat-repo-")
            self.clone_dir = Path(self._temp_dir)

    def _extract_repo_name(self, repo_url: str) -> str:
        """Extract repository name from URL.

        Args:
            repo_url: GitHub repository URL.

        Returns:
            Repository name in format 'owner/repo'.
        """
        parsed = urlparse(repo_url)
        path = parsed.path.strip("/")

        # Remove .git suffix if present
        if path.endswith(".git"):
            path = path[:-4]

        return path

    def ingest(self) -> list[Document]:
        """Clone repository and ingest allowed files.

        Returns:
            List of Document objects with content and metadata.
        """
        # Clone the repository
        self._clone_repo()

        # Ingest files
        documents = []
        repo_path = self.clone_dir / self.repo_name.split("/")[-1]

        if not repo_path.exists():
            # Repo might be cloned directly into clone_dir
            repo_path = self.clone_dir

        for ext in config.CODE_EXTENSIONS:
            for file_path in repo_path.rglob(f"*{ext}"):
                # Skip ignored directories
                if self._should_ignore(file_path):
                    continue

                doc = self._load_file(file_path, repo_path)
                if doc:
                    documents.append(doc)

        return documents

    def _clone_repo(self) -> None:
        """Clone the repository using git."""
        repo_dir = self.clone_dir / self.repo_name.split("/")[-1]

        if repo_dir.exists():
            print(f"Repository already exists at {repo_dir}, skipping clone")
            return

        print(f"Cloning {self.repo_url} into {self.clone_dir}...")

        try:
            subprocess.run(
                ["git", "clone", "--depth", "1", self.repo_url],
                cwd=self.clone_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            print(f"Successfully cloned {self.repo_name}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"Failed to clone repository: {e.stderr}")

    def _should_ignore(self, file_path: Path) -> bool:
        """Check if file should be ignored based on config.IGNORE_DIRS."""
        for part in file_path.parts:
            if part in config.IGNORE_DIRS:
                return True
        return False

    def _load_file(self, file_path: Path, repo_path: Path) -> Document | None:
        """Load a single file and create a Document.

        Args:
            file_path: Absolute path to the file.
            repo_path: Root path of the repository.

        Returns:
            Document object or None if file couldn't be loaded.
        """
        try:
            content = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(f"Warning: Could not read {file_path}: {e}")
            return None

        # Get relative path from repo root
        try:
            relative_path = file_path.relative_to(repo_path)
        except ValueError:
            relative_path = file_path

        # Determine language from extension
        language = EXTENSION_TO_LANGUAGE.get(file_path.suffix, "unknown")

        metadata = {
            "source_type": "repo",
            "repo_name": self.repo_name,
            "file_path": str(relative_path),
            "file_name": file_path.name,
            "file_extension": file_path.suffix,
            "language": language,
        }

        return Document(content=content, metadata=metadata)

    def cleanup(self) -> None:
        """Clean up temporary clone directory if used."""
        if self._temp_dir and Path(self._temp_dir).exists():
            shutil.rmtree(self._temp_dir)
            print(f"Cleaned up temporary directory: {self._temp_dir}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False


def ingest_github(repo_url: str, clone_dir: Path | str | None = None) -> list[Document]:
    """Convenience function to ingest a GitHub repository.

    Args:
        repo_url: HTTPS URL of the GitHub repository.
        clone_dir: Optional directory to clone into.

    Returns:
        List of Document objects.
    """
    with GitHubIngester(repo_url, clone_dir) as ingester:
        return ingester.ingest()

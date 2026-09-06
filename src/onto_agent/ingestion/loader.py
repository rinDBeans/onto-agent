"""Document loading for Markdown, Text, and PDF files."""

from pathlib import Path
from typing import List, Union
from langchain_core.documents import Document


class DocumentLoader:
    """Unified loader for Markdown, Plain Text, and PDF documents."""

    SUPPORTED_EXTENSIONS = {".md", ".markdown", ".txt", ".pdf"}

    @classmethod
    def load_file(cls, file_path: Union[str, Path]) -> List[Document]:
        """Load a single document file into LangChain Document objects."""
        path = Path(file_path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        ext = path.suffix.lower()
        if ext not in cls.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file format '{ext}'. Supported: {cls.SUPPORTED_EXTENSIONS}")

        if ext in {".md", ".markdown", ".txt"}:
            return cls._load_text_file(path)
        elif ext == ".pdf":
            return cls._load_pdf_file(path)
        return []

    @classmethod
    def load_directory(cls, dir_path: Union[str, Path], recursive: bool = True) -> List[Document]:
        """Scan a directory and load all supported documents."""
        folder = Path(dir_path).resolve()
        if not folder.is_dir():
            raise NotADirectoryError(f"Directory not found: {folder}")

        pattern = "**/*" if recursive else "*"
        all_docs: List[Document] = []

        for p in folder.glob(pattern):
            if p.is_file() and p.suffix.lower() in cls.SUPPORTED_EXTENSIONS:
                try:
                    docs = cls.load_file(p)
                    all_docs.extend(docs)
                except Exception as e:
                    print(f"[Warning] Failed to load {p}: {e}")

        return all_docs

    @classmethod
    def _load_text_file(cls, path: Path) -> List[Document]:
        """Read Markdown or Plain Text file with robust encoding fallback."""
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = path.read_text(encoding="gbk", errors="replace")

        metadata = {
            "source": str(path),
            "file_name": path.name,
            "extension": path.suffix.lower(),
        }
        return [Document(page_content=content, metadata=metadata)]

    @classmethod
    def _load_pdf_file(cls, path: Path) -> List[Document]:
        """Read PDF file page by page using PyMuPDF (fitz) or pypdf."""
        docs: List[Document] = []
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(str(path))
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                if text.strip():
                    docs.append(Document(
                        page_content=text,
                        metadata={
                            "source": str(path),
                            "file_name": path.name,
                            "page": page_num + 1,
                            "extension": ".pdf",
                        }
                    ))
            return docs
        except ImportError:
            # Fallback to pypdf
            import pypdf
            reader = pypdf.PdfReader(str(path))
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                if text.strip():
                    docs.append(Document(
                        page_content=text,
                        metadata={
                            "source": str(path),
                            "file_name": path.name,
                            "page": page_num + 1,
                            "extension": ".pdf",
                        }
                    ))
            return docs

"""Turn uploaded homework files into content Gemini can read.

Supported: PDF (sent as-is), code/text files, Jupyter notebooks, Word .docx
(text extracted), and .zip projects containing any of those.
"""

import io
import json
import os
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from xml.etree import ElementTree

EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9-])"
)

TEXT_EXTENSIONS = {
    ".py", ".java", ".c", ".h", ".cpp", ".cc", ".hpp", ".cs", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".htm", ".css", ".sql", ".txt", ".md", ".json", ".xml", ".yaml", ".yml",
    ".csv", ".r", ".m", ".go", ".rs", ".kt", ".swift", ".sh", ".bat", ".ps1", ".rb",
    ".php", ".scala", ".hs", ".pl", ".asm", ".s", ".v", ".vhd", ".tex", ".ini", ".cfg",
    ".toml", ".gradle", ".properties", ".mk", ".cmake",
}
TEXT_FILENAMES = {"makefile", "dockerfile", "readme", "license", "requirements.txt"}
SKIP_PARTS = {
    "__MACOSX", ".git", ".idea", ".vscode", "node_modules", "__pycache__", "venv", ".venv",
    "env", "build", "dist", "target", "bin", "obj", ".ipynb_checkpoints",
}

MAX_TEXT_CHARS = 150_000          # per submission, ~40k tokens
MAX_ZIP_MEMBER_BYTES = 5 * 1024 * 1024
MAX_ZIP_TOTAL_BYTES = 40 * 1024 * 1024
MAX_ZIP_MEMBERS = 500
DOCX_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


@dataclass
class ExtractedHomework:
    texts: list = field(default_factory=list)    # [(path, text)]
    pdfs: list = field(default_factory=list)     # [(path, bytes)]
    skipped: list = field(default_factory=list)  # [description]

    @property
    def is_empty(self):
        return not self.texts and not self.pdfs


def email_from_filename(filename, known_emails=()):
    """Find the student email in an uploaded file's name, e.g. 'dana@x.com_hw1.zip'.

    The email-looking part of the name is used when it is a known email (from the
    grades CSV); otherwise a known email contained in the name is used, so odd
    separators like 'dana@x.com.hw1.pdf' still map correctly.
    """
    stem = os.path.splitext(os.path.basename(filename))[0].lower()
    match = EMAIL_PATTERN.search(stem)
    found = match.group(0) if match else None
    if found in known_emails:
        return found
    for email in sorted(known_emails, key=len, reverse=True):
        if re.search(rf"(?<![A-Za-z0-9._%+-]){re.escape(email)}(?![A-Za-z0-9-])", stem):
            return email
    return found


def redact_emails(text):
    return EMAIL_PATTERN.sub("[email]", text)


def extract_homework(filename, data):
    """Extract readable content from one uploaded homework file."""
    result = ExtractedHomework()
    _extract_into(result, filename, data, inside_zip=False)

    # Keep the prompt bounded: truncate text beyond the limit.
    remaining = MAX_TEXT_CHARS
    trimmed = []
    for path, text in result.texts:
        if remaining <= 0:
            result.skipped.append(f"{path} (omitted: submission text too long)")
            continue
        if len(text) > remaining:
            text = text[:remaining] + "\n[... truncated ...]"
        remaining -= len(text)
        trimmed.append((path, text))
    result.texts = trimmed
    return result


def _extract_into(result, path, data, inside_zip):
    name = PurePosixPath(path).name
    extension = os.path.splitext(name)[1].lower()

    if extension == ".pdf" or data[:5] == b"%PDF-":
        result.pdfs.append((path, data))
    elif extension == ".zip":
        if inside_zip:
            result.skipped.append(f"{path} (nested zip)")
        else:
            _extract_zip(result, data)
    elif extension == ".docx":
        text = _docx_text(data)
        if text is None:
            result.skipped.append(f"{path} (unreadable Word file)")
        elif text.strip():
            result.texts.append((path, text))
    elif extension == ".ipynb":
        result.texts.append((path, _notebook_text(data)))
    elif extension in TEXT_EXTENSIONS or name.lower() in TEXT_FILENAMES or _looks_like_text(data):
        result.texts.append((path, _decode(data)))
    else:
        result.skipped.append(f"{path} (unsupported file type)")


def _extract_zip(result, data):
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        result.skipped.append("zip file is corrupted")
        return

    total = 0
    members = [info for info in archive.infolist() if not info.is_dir()]
    for count, info in enumerate(members):
        parts = PurePosixPath(info.filename.replace("\\", "/")).parts
        if any(part in SKIP_PARTS or part.startswith("._") for part in parts):
            continue
        if count >= MAX_ZIP_MEMBERS:
            result.skipped.append(f"{len(members) - count} more files (too many files in zip)")
            break
        if info.file_size > MAX_ZIP_MEMBER_BYTES:
            result.skipped.append(f"{info.filename} (too large)")
            continue
        if total + info.file_size > MAX_ZIP_TOTAL_BYTES:
            result.skipped.append(f"{info.filename} (zip content too large)")
            continue
        total += info.file_size
        _extract_into(result, info.filename, archive.read(info), inside_zip=True)


def _docx_text(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > 20 * 1024 * 1024:
                return None
            root = ElementTree.fromstring(archive.read(info))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
        return None

    paragraphs = []
    for paragraph in root.iter(f"{DOCX_NS}p"):
        pieces = []
        for node in paragraph.iter():
            if node.tag == f"{DOCX_NS}t" and node.text:
                pieces.append(node.text)
            elif node.tag == f"{DOCX_NS}tab":
                pieces.append("\t")
            elif node.tag in (f"{DOCX_NS}br", f"{DOCX_NS}cr"):
                pieces.append("\n")
        paragraphs.append("".join(pieces))
    return "\n".join(paragraphs)


def _notebook_text(data):
    try:
        notebook = json.loads(_decode(data))
        cells = notebook.get("cells", [])
    except (ValueError, AttributeError):
        return _decode(data)

    chunks = []
    for index, cell in enumerate(cells, start=1):
        source = cell.get("source", "")
        source = "".join(source) if isinstance(source, list) else str(source)
        chunks.append(f"# --- cell {index} ({cell.get('cell_type', '?')}) ---\n{source}")
        for output in cell.get("outputs", []) or []:
            text = output.get("text") or (output.get("data") or {}).get("text/plain")
            if text:
                text = "".join(text) if isinstance(text, list) else str(text)
                chunks.append(f"# output:\n{text[:2000]}")
    return "\n\n".join(chunks)


def _looks_like_text(data):
    sample = data[:8192]
    if b"\x00" in sample:
        return False
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def _decode(data):
    for encoding in ("utf-8-sig", "cp1255"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")

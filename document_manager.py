from pathlib import Path
import os
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = Path(os.getenv("RAG_DOCUMENT_DIR", "documents"))

ALLOWED_EXTENSIONS = {"pdf"}


def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


def save_uploaded_file(file):

    if file is None:
        raise ValueError("No file provided")

    if not file.filename:
        raise ValueError("No file selected")

    if not allowed_file(file.filename):
        raise ValueError("Only PDF files are allowed")

    filename = secure_filename(file.filename)

    if not filename:
        raise ValueError("Invalid filename")

    UPLOAD_FOLDER.mkdir(exist_ok=True)

    file_path = UPLOAD_FOLDER / filename

    try:
        destination = file_path.open("xb")
    except FileExistsError:
        raise ValueError("A file with this name already exists") from None
    try:
        with destination:
            file.save(destination)
    except Exception:
        file_path.unlink(missing_ok=True)
        raise

    return file_path


if __name__ == "__main__":

    print("PDF validation test:")

    print("sample.pdf:", allowed_file("sample.pdf"))
    print("report.PDF:", allowed_file("report.PDF"))
    print("image.png:", allowed_file("image.png"))
    print("program.exe:", allowed_file("program.exe"))

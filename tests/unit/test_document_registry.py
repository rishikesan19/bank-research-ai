from pathlib import Path
from tempfile import TemporaryDirectory

import fitz

from bank_research_ai.document_registry import (
    detect_company,
    detect_year,
    discover_documents,
    load_companies,
    sha256_file,
)


def make_pdf(path: Path, text: str) -> None:
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), text)
    pdf.save(path)
    pdf.close()


def test_company_and_year_detection():
    companies = load_companies()
    slug, confidence, _ = detect_company(
        "barclays_2024.pdf", "Barclays PLC Annual Report 2024", companies
    )
    assert slug == "barclays"
    assert confidence > 0.9
    assert detect_year("barclays_2024.pdf", "Annual Report 2024")[0] == 2024
    assert detect_year("natwest_2024.pdf", "NatWest Group plc 2025 Annual Report")[0] == 2025


def test_hdfc_filename_requires_hsbc_content():
    companies = load_companies()
    verified = detect_company(
        "hdfc_2025.pdf", "HSBC Holdings plc Annual Report and Accounts 2025", companies
    )
    rejected = detect_company("hdfc_2025.pdf", "Unrelated bank annual report", companies)
    assert verified[0] == "hsbc"
    assert verified[1] >= 0.8
    assert rejected[0] is None


def test_sha_and_document_discovery():
    with TemporaryDirectory(dir=Path.cwd()) as temporary:
        root = Path(temporary)
        raw = root / "raw"
        raw.mkdir()
        source = raw / "odd_name_2025.pdf"
        make_pdf(source, "HSBC Holdings plc Annual Report 2025. Reported currency USD.")
        digest = sha256_file(source)
        records = discover_documents(raw, root / "normalised", root / "metadata")
        assert len(digest) == 64
        assert records[0].validation_status == "validated"
        assert Path(records[0].normalised_file_path).exists()
        assert (root / "metadata/documents.csv").exists()


def test_invalid_pdf_is_recorded():
    with TemporaryDirectory(dir=Path.cwd()) as temporary:
        root = Path(temporary)
        raw = root / "raw"
        raw.mkdir()
        (raw / "barclays_2024.pdf").write_text("not a pdf")
        records = discover_documents(raw, root / "normalised", root / "metadata")
        assert records[0].validation_status == "invalid"

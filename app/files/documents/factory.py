from files.documents.extraction import DocumentExtractor
from files.documents.docx_reader import DocxDocumentExtractor
from files.documents.pdf import (
    PdfDocumentExtractor,
    PdfExtractionPolicy,
)
from files.documents.text import TextDocumentExtractor


def build_default_document_extractor(
    pdf_policy: PdfExtractionPolicy | None = None,
) -> DocumentExtractor:
    return DocumentExtractor(
        extractors=(
            TextDocumentExtractor(),
            PdfDocumentExtractor(policy=pdf_policy),
            DocxDocumentExtractor(),
        )
    )
import asyncio
import io
import re
from dataclasses import dataclass

import trafilatura
from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.errors import AppError
from app.extraction.safe_fetch import Download

MAX_EXTRACTED_CHARS = 120_000
MAX_PDF_PAGES = 40


@dataclass
class ExtractedPage:
    url: str
    title: str
    text: str
    published_at: str | None = None


def _clean(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_EXTRACTED_CHARS]


def extract_html(download: Download) -> ExtractedPage:
    encoding = "utf-8"
    html = download.content.decode(encoding, errors="replace")
    metadata = trafilatura.extract_metadata(html)
    extracted = trafilatura.extract(
        html,
        url=download.url,
        include_comments=False,
        include_tables=True,
        favor_precision=True,
        output_format="txt",
    )
    soup = BeautifulSoup(html, "html.parser")
    if not extracted:
        for element in soup(
            ["script", "style", "nav", "header", "footer", "aside", "noscript", "svg", "form"]
        ):
            element.decompose()
        main = soup.find("main") or soup.find("article") or soup.body or soup
        extracted = main.get_text("\n", strip=True)
    title = (metadata.title if metadata else None) or (
        soup.title.get_text(strip=True) if soup.title else download.url
    )
    published = metadata.date if metadata else None
    text = _clean(extracted or "")
    if len(text) < 120:
        raise AppError(
            "No readable article text could be extracted. The page may require JavaScript.",
            code="no_readable_text",
        )
    return ExtractedPage(download.url, str(title)[:500], text, published)


def extract_pdf(download: Download) -> ExtractedPage:
    try:
        reader = PdfReader(io.BytesIO(download.content))
        pages = [page.extract_text() or "" for page in reader.pages[:MAX_PDF_PAGES]]
        title = (
            str(reader.metadata.title)
            if reader.metadata and reader.metadata.title
            else download.url
        )
        text = _clean("\n\n".join(pages))
        if len(text) < 40:
            raise AppError(
                "The PDF did not contain extractable text. OCR is not enabled.", code="no_pdf_text"
            )
        return ExtractedPage(download.url, title[:500], text)
    except AppError:
        raise
    except Exception as exc:
        raise AppError("The PDF could not be parsed.", code="pdf_parse_failed") from exc


async def extract_page(download: Download) -> ExtractedPage:
    if download.content_type == "application/pdf" or download.content.startswith(b"%PDF-"):
        return await asyncio.to_thread(extract_pdf, download)
    return await asyncio.to_thread(extract_html, download)

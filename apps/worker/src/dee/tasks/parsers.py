"""Document parsers for multiple file formats."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
import pdfplumber


@dataclass
class ParsedDocument:
    """Parsed document result."""
    text: str
    pages: list[str]
    metadata: dict
    page_count: int = 0
    language: str = "en"


class BaseParser(ABC):
    """Base parser class."""
    
    @abstractmethod
    def parse(self, file_path: str) -> ParsedDocument:
        """Parse file and return structured data."""
        pass


class PDFParser(BaseParser):
    """PDF document parser using PyMuPDF."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        doc = fitz.open(file_path)
        pages = []
        full_text = ""
        
        for page_num, page in enumerate(doc):
            page_text = page.get_text("text")
            pages.append(page_text)
            full_text += f"\n[Page {page_num + 1}]\n{page_text}"
        
        metadata = {
            "title": doc.metadata.get("title", ""),
            "author": doc.metadata.get("author", ""),
            "subject": doc.metadata.get("subject", ""),
            "creator": doc.metadata.get("creator", ""),
            "page_count": len(doc),
        }
        
        return ParsedDocument(
            text=full_text,
            pages=pages,
            metadata=metadata,
            page_count=len(doc),
        )


class PDFPlumberParser(BaseParser):
    """PDF parser using pdfplumber for better table extraction."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        pages = []
        tables = []
        
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                # Extract text
                text = page.extract_text()
                if text:
                    pages.append(text)
                
                # Extract tables
                page_tables = page.extract_tables()
                for table in page_tables:
                    if table:
                        tables.append(table)
        
        full_text = "\n\n".join(pages)
        
        return ParsedDocument(
            text=full_text,
            pages=pages,
            metadata={
                "page_count": len(pages),
                "tables_count": len(tables),
            },
            page_count=len(pages),
        )


class TextParser(BaseParser):
    """Plain text parser."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
        
        pages = text.split("\n\n")
        
        return ParsedDocument(
            text=text,
            pages=pages,
            metadata={"page_count": 1},
            page_count=1,
        )


class MarkdownParser(BaseParser):
    """Markdown parser."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
        
        # Extract title from first heading
        title_match = re.match(r"^#\s+(.+)$", text.split("\n")[0])
        title = title_match.group(1) if title_match else Path(file_path).stem
        
        pages = text.split("\n\n")
        
        return ParsedDocument(
            text=text,
            pages=pages,
            metadata={"title": title, "page_count": 1},
            page_count=1,
        )


class HTMLParser(BaseParser):
    """HTML parser."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        from bs4 import BeautifulSoup
        
        with open(file_path, "r", encoding="utf-8") as f:
            html = f.read()
        
        soup = BeautifulSoup(html, "html.parser")
        
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
        
        text = soup.get_text(separator="\n\n")
        
        # Clean up whitespace
        lines = (line.strip() for line in text.split("\n"))
        text = "\n\n".join(line for line in lines if line)
        
        pages = text.split("\n\n")
        
        return ParsedDocument(
            text=text,
            pages=pages,
            metadata={
                "title": soup.title.string if soup.title else "",
                "page_count": 1,
            },
            page_count=1,
        )


class EmailParser(BaseParser):
    """Email message parser (.eml, .msg)."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        import email
        from email import policy
        
        with open(file_path, "rb") as f:
            msg = email.message_from_binary_file(f, policy=policy.default)
        
        # Extract subject
        subject = msg.get("Subject", "")
        
        # Extract body
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    body = part.get_content()
                    break
        else:
            body = msg.get_content()
        
        # Extract headers
        headers = {}
        for key, value in msg.items():
            headers[key.lower()] = value
        
        text = f"Subject: {subject}\n\n{body}"
        
        return ParsedDocument(
            text=text,
            pages=[text],
            metadata={
                "subject": subject,
                "from": headers.get("from", ""),
                "to": headers.get("to", ""),
                "date": headers.get("date", ""),
            },
            page_count=1,
        )


class ExcelParser(BaseParser):
    """Excel parser using pandas/polars."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        import pandas as pd
        
        # Read all sheets
        excel_file = pd.ExcelFile(file_path)
        pages = []
        
        for sheet_name in excel_file.sheet_names:
            df = pd.read_excel(excel_file, sheet_name=sheet_name)
            # Convert to markdown-like text
            text = f"## Sheet: {sheet_name}\n\n"
            text += df.to_markdown(index=False)
            pages.append(text)
        
        full_text = "\n\n---\n\n".join(pages)
        
        return ParsedDocument(
            text=full_text,
            pages=pages,
            metadata={"sheet_count": len(excel_file.sheet_names)},
            page_count=len(excel_file.sheet_names),
        )


class DocxParser(BaseParser):
    """Word document parser."""
    
    def parse(self, file_path: str) -> ParsedDocument:
        from docx import Document as DocxDocument
        
        doc = DocxDocument(file_path)
        
        paragraphs = []
        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text)
        
        text = "\n\n".join(paragraphs)
        
        # Extract metadata
        core_props = doc.core_properties
        
        return ParsedDocument(
            text=text,
            pages=paragraphs,
            metadata={
                "title": core_props.title or "",
                "author": core_props.author or "",
                "subject": core_props.subject or "",
            },
            page_count=1,
        )


def get_parser(file_ext: str) -> BaseParser:
    """Get appropriate parser for file extension."""
    parsers = {
        "pdf": PDFParser,
        "txt": TextParser,
        "md": MarkdownParser,
        "markdown": MarkdownParser,
        "html": HTMLParser,
        "htm": HTMLParser,
        "eml": EmailParser,
        "msg": EmailParser,
        "xlsx": ExcelParser,
        "xls": ExcelParser,
        "docx": DocxParser,
    }
    
    parser_class = parsers.get(file_ext.lower())
    
    if not parser_class:
        raise ValueError(f"Unsupported file type: {file_ext}")
    
    return parser_class()

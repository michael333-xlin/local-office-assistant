# -*- coding: utf-8 -*-
"""
从上传文件中提取文字。只用 Python 标准库：
  .txt .md .csv   直接读取（自动识别 UTF-8 / GBK）
  .docx           解析 Word 内部 XML（含表格）
  .xlsx           解析 Excel 内部 XML（每行一行，单元格用制表符分隔）
  .pdf            使用随仓库附带的 pypdf（vendor/ 目录），无需安装；扫描版 PDF 无法提取文字
旧格式 .doc / .xls 请先另存为 .docx / .xlsx。
"""

import csv
import io
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

# 优先使用随仓库附带的第三方库（vendor/），部署时无需 pip 安装
VENDOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
if os.path.isdir(VENDOR_DIR) and VENDOR_DIR not in sys.path:
    sys.path.insert(0, VENDOR_DIR)

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"

SUPPORTED = (".txt", ".md", ".csv", ".docx", ".xlsx", ".pdf")


class ExtractError(Exception):
    pass


def decode_text(data):
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


# ---------------------------------------------------------------- Word
def _docx_paragraph_text(p):
    parts = []
    for node in p.iter():
        if node.tag == W_NS + "t" and node.text:
            parts.append(node.text)
        elif node.tag == W_NS + "tab":
            parts.append("\t")
        elif node.tag in (W_NS + "br", W_NS + "cr"):
            parts.append("\n")
    return "".join(parts)


def extract_docx(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            root = ET.fromstring(z.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise ExtractError("无法读取该 Word 文件，请确认是 .docx 格式")
    body = root.find(W_NS + "body")
    lines = []
    for el in list(body) if body is not None else []:
        if el.tag == W_NS + "p":
            lines.append(_docx_paragraph_text(el))
        elif el.tag == W_NS + "tbl":
            for tr in el.iter(W_NS + "tr"):
                cells = []
                for tc in tr.findall(W_NS + "tc"):
                    cells.append(" ".join(_docx_paragraph_text(p) for p in tc.iter(W_NS + "p")).strip())
                lines.append("\t".join(cells))
            lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- Excel
def _col_index(ref):
    letters = re.match(r"[A-Z]+", ref or "")
    if not letters:
        return None
    n = 0
    for ch in letters.group(0):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def xlsx_rows(data):
    """返回 [(工作表名, [[单元格, ...], ...]), ...]"""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ExtractError("无法读取该 Excel 文件，请确认是 .xlsx 格式")
    with z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(S_NS + "si"):
                shared.append("".join(t.text or "" for t in si.iter(S_NS + "t")))
        # 工作表名称与文件对应关系
        sheets = []
        try:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
            target = {r.get("Id"): r.get("Target") for r in rels.findall(PKG_REL_NS + "Relationship")}
            for s in wb.iter(S_NS + "sheet"):
                t = target.get(s.get(R_NS + "id"), "")
                t = t.lstrip("/")
                path = t if t.startswith("xl/") else "xl/" + t
                sheets.append((s.get("name"), path))
        except (KeyError, ET.ParseError):
            sheets = [(n, n) for n in sorted(z.namelist()) if n.startswith("xl/worksheets/sheet")]
        result = []
        for name, path in sheets:
            if path not in z.namelist():
                continue
            rows = []
            for row in ET.fromstring(z.read(path)).iter(S_NS + "row"):
                cells = {}
                for c in row.findall(S_NS + "c"):
                    idx = _col_index(c.get("r"))
                    if idx is None:
                        idx = len(cells)
                    t = c.get("t")
                    if t == "inlineStr":
                        val = "".join(x.text or "" for x in c.iter(S_NS + "t"))
                    else:
                        v = c.find(S_NS + "v")
                        val = v.text if v is not None and v.text is not None else ""
                        if t == "s" and val.isdigit() and int(val) < len(shared):
                            val = shared[int(val)]
                    cells[idx] = val.strip()
                if cells:
                    width = max(cells) + 1
                    rows.append([cells.get(i, "") for i in range(width)])
            result.append((name, rows))
        return result


def extract_xlsx(data):
    out = []
    for name, rows in xlsx_rows(data):
        out.append("【工作表：%s】" % name)
        for r in rows:
            line = "\t".join(r).strip()
            if line:
                out.append(line)
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- PDF
def pdf_pages(data):
    """逐页提取 PDF 文字，返回 [页面文字, ...]。"""
    try:
        from pypdf import PdfReader  # 随仓库附带于 vendor/pypdf
    except ImportError:
        raise ExtractError("无法加载 PDF 读取组件，请确认仓库中的 vendor/ 目录完整")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:  # noqa: BLE001
                raise ExtractError("PDF 已加密，请先解除密码保护后再上传")
        return [(page.extract_text() or "") for page in reader.pages]
    except ExtractError:
        raise
    except Exception:  # noqa: BLE001
        raise ExtractError("无法读取该 PDF 文件")


SCANNED_MSG = "PDF 中没有可提取的文字，可能是扫描件或图片。请使用文字版 PDF 或 Word，或先用 OCR 软件转换"


def extract_pdf(data):
    text = "\n".join(pdf_pages(data))
    if len(text.strip()) < 20:
        raise ExtractError(SCANNED_MSG)
    return text


# ---------------------------------------------------------------- 入口
def extract_text(filename, data):
    name = filename.lower()
    if name.endswith((".txt", ".md")):
        text = decode_text(data)
    elif name.endswith(".csv"):
        rows = csv.reader(io.StringIO(decode_text(data)))
        text = "\n".join("\t".join(r) for r in rows)
    elif name.endswith(".docx"):
        text = extract_docx(data)
    elif name.endswith(".xlsx"):
        text = extract_xlsx(data)
    elif name.endswith(".pdf"):
        text = extract_pdf(data)
    elif name.endswith((".doc", ".xls")):
        raise ExtractError("不支持旧版 .doc/.xls 格式，请在 Office 中另存为 .docx/.xlsx 后再上传")
    else:
        raise ExtractError("不支持的文件类型，支持：" + " ".join(SUPPORTED))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise ExtractError("文件中没有读取到文字")
    return text


def _clean(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def extract_pages(filename, data):
    """规格书要点提取用：PDF 按页返回 [(页码, 文字)]，其他格式返回 [(None, 全文)]。
    同时返回没有文字的页数（多为扫描页或图片页）。"""
    if filename.lower().endswith(".pdf"):
        pages = [_clean(t) for t in pdf_pages(data)]
        if sum(len(t) for t in pages) < 20:
            raise ExtractError(SCANNED_MSG)
        empty = [i + 1 for i, t in enumerate(pages) if len(t) < 5]
        return [(i + 1, t) for i, t in enumerate(pages) if len(t) >= 5], empty
    return [(None, extract_text(filename, data))], []


def table_rows(filename, data):
    """读取表格文件（术语表用），返回二维列表。"""
    name = filename.lower()
    if name.endswith(".csv") or name.endswith(".txt"):
        text = decode_text(data)
        delim = "\t" if text.count("\t") > text.count(",") else ","
        return [r for r in csv.reader(io.StringIO(text), delimiter=delim)]
    if name.endswith(".xlsx"):
        rows = []
        for _, r in xlsx_rows(data):
            rows.extend(r)
        return rows
    raise ExtractError("术语表请使用 .xlsx 或 .csv 文件")

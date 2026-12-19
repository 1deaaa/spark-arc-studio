"""资料摄取和原稿导入共用的编码识别与章节标题，不依赖模型。"""
import re

from charset_normalizer import from_bytes

NOVEL_HEADING = r"(?:第\s*[0-9零〇一二三四五六七八九十百千万两]+\s*[章节卷部篇回集]|chapter\s+\d+|prologue|epilogue|序言|序章|终章|番外|楔子|后记)"
NOVEL_HEADING_RE = re.compile("^" + NOVEL_HEADING, re.IGNORECASE)


def detect_text_encoding(raw_bytes: bytes):
    return from_bytes(
        raw_bytes,
        cp_isolation=["utf_8", "utf_8_sig", "gb18030", "big5", "utf_16", "utf_16_le", "utf_16_be"],
        cp_exclusion=["ascii"],
        enable_fallback=True,
    ).best()

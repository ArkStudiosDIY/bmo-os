"""Presentation for model replies and the text read out by BMO."""
import re
from unicodedata import category

from PyQt5.QtGui import QTextDocument


def reply_document(text):
    # Some search responses include inline citation markers meant for a web client.
    text = re.sub(r'\ue200[^\ue201\n]*\ue201', '', text)
    text = re.sub(r'【[^】\n]*?(?:†|turn\d+(?:search|view|forecast|news))[^】\n]*】', '', text)
    text = ''.join(char for char in text if category(char) != 'Co' and
                   (category(char) != 'Cc' or char in '\n\r\t'))
    text = re.sub(r'!\[[^\]\n]*\](?:\([^\n]*?\)|\[[^\]\n]*\])?', '', text)
    text = re.sub(r'\(\s*\[[^\]\n]+\]\(https?://[^)\n]+\)\s*\)', '', text)
    text = re.sub(r'\[([^\]\n]+)\]\(https?://[^)\n]+\)', r'\1', text)
    text = re.sub(r'<?https?://[^\s<>]+>?', '', text)
    text = re.sub(r'[ \t]+(?=[.,;:!?])', '', text)
    document = QTextDocument()
    features = QTextDocument.MarkdownFeatures(
        QTextDocument.MarkdownDialectGitHub | QTextDocument.MarkdownNoHTML
    )
    document.setMarkdown(text.strip(), features)
    return document


def spoken_reply(text):
    text = re.sub(r'(-?\d+(?:\.\d+)?)\s*°\s*([FC])\b',
                  lambda match: f'{match[1]} degrees ' +
                  ('Fahrenheit' if match[2] == 'F' else 'Celsius'), text)
    text = re.sub(r'(\d)\s*%', r'\1 percent', text)
    text = ' '.join(text.split())
    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', text)
    words = ' '.join(sentences[:3]).split()
    if len(words) > 65:
        words = words[:65]
        return ' '.join(words).rstrip(',:;–—.') + '. The rest is on screen.'
    return ' '.join(words) + (' The rest is on screen.' if len(sentences) > 3 else '')

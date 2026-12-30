"""English and Chinese small talk filter."""
import re

SMALL=re.compile(r'(?i)^\s*(?:你好|您好|哈喽|嗨|早上好|晚上好|谢谢(?:你)?|多谢|谢谢啦|不客气|收到|好的|好吧|再见|晚安|hello|hi|thanks|thank you|goodbye|ok|okay)[。!！.，,~～\s]*$')

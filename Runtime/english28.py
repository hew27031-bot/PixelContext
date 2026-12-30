"""English-only inference pilot. Keep archives and offline codecs language-neutral."""
import re,unicodedata
HAN=re.compile(r'[\u2e80-\u2fdf\u3005-\u3007\u3100-\u312f\u31a0-\u31bf\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]')
NOTICE='当前记忆问答仅支持英文。该条输入未提交给模型，也没有翻译或写入记忆。'
def supported(s):
    return isinstance(s,str) and not HAN.search(s) and not HAN.search(unicodedata.normalize('NFKC',s))

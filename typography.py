"""Use the same offline typeface in the desktop workbench and portable report."""
from base64 import b64encode
from functools import lru_cache
from pathlib import Path


FAMILY = 'Liberation Mono'
FONT_DIR = Path(__file__).resolve().parent / 'fonts'
FACES = ((400, 'LiberationMono-Regular.ttf'), (700, 'LiberationMono-Bold.ttf'))


@lru_cache(maxsize=1)
def html_font_css():
    """Embed original fonts and license so a copied HTML file works on its own."""
    rules = ['/*\n' + (FONT_DIR / 'OFL.txt').read_text(encoding='utf-8') + '\n*/']
    for weight, name in FACES:
        data = b64encode((FONT_DIR / name).read_bytes()).decode('ascii')
        rules.append(
            f"@font-face {{font-family:'{FAMILY}'; font-weight:{weight}; font-style:normal; "
            f"src:url(data:font/ttf;base64,{data}) format('truetype');}}"
        )
    return '\n'.join(rules)


@lru_cache(maxsize=1)
def install_font():
    """Register both bundled faces after the desktop application starts."""
    from PySide6.QtGui import QFontDatabase

    for _, name in FACES:
        font_id = QFontDatabase.addApplicationFont(str(FONT_DIR / name))
        if font_id < 0:
            raise RuntimeError(f'Could not load the bundled font {name}.')
    return FAMILY

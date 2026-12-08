"""Shared helpers for the taptech-gitops diagrams (default diagram-design skin)."""
PAPER = "#f5f5f5"; INK = "#2d3142"; MUTED = "#4f5d75"; SOFT = "#5a6580"
ACCENT = "#bf4520"; ACCENT_TINT = "rgba(191,69,32,0.08)"; LINK = "#2e5aa8"
SANS = "'Geist', system-ui, sans-serif"; MONO = "'Geist Mono', ui-monospace, monospace"
SERIF = "'Instrument Serif', 'Noto Serif', serif"

TREAT = {
    "focal":    (ACCENT_TINT, ACCENT, ACCENT, "rgba(191,69,32,0.50)"),
    "backend":  ("#ffffff", INK, INK, "rgba(45,49,66,0.40)"),
    "store":    ("rgba(45,49,66,0.05)", MUTED, MUTED, "rgba(79,93,117,0.50)"),
    "external": ("rgba(45,49,66,0.03)", "rgba(45,49,66,0.30)", SOFT, "rgba(45,49,66,0.22)"),
    "input":    ("rgba(79,93,117,0.10)", SOFT, SOFT, "rgba(90,101,128,0.40)"),
}


def node(x, y, w, h, kind, tag, name, sub):
    fill, stroke, tagc, tagstroke = TREAT[kind]
    tw = max(28, 8 + len(tag) * 6)
    cx = x + w // 2
    cy = y + h // 2
    return f'''
  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{PAPER}"/>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1"/>
  <rect x="{x+8}" y="{y+8}" width="{tw}" height="12" rx="2" fill="transparent" stroke="{tagstroke}" stroke-width="0.8"/>
  <text x="{x+8+tw/2:g}" y="{y+17}" fill="{tagc}" font-size="7" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{tag}</text>
  <text x="{cx}" y="{cy+6}" fill="{INK}" font-size="12" font-weight="600" font-family="{SANS}" text-anchor="middle">{name}</text>
  <text x="{cx}" y="{cy+21}" fill="{MUTED}" font-size="9" font-family="{MONO}" text-anchor="middle">{sub}</text>'''


def label(x, y, w, text, color=MUTED):
    """Mask rect at (x,y) w x 12; text centered."""
    return f'''
  <rect x="{x}" y="{y}" width="{w}" height="12" rx="2" fill="{PAPER}"/>
  <text x="{x+w/2:g}" y="{y+9}" fill="{color}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.06em">{text}</text>'''


def path(d, kind="default", dashed=False, marker=True):
    stroke, mk, sw = {"default": (MUTED, "arrow", "1.2"), "accent": (ACCENT, "arrow-accent", "1.4"),
                      "link": (LINK, "arrow-link", "1.2")}[kind]
    dash = ' stroke-dasharray="4,3"' if dashed else ""
    if dashed:
        sw = "1"
    m = f' marker-end="url(#{mk})"' if marker else ""
    return f'\n  <path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}"{dash}{m}/>'


def zone(x, y, w, h, text, lx, lw):
    return f'''
  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="rgba(45,49,66,0.02)" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>
  <rect x="{lx}" y="{y+4}" width="{lw}" height="12" rx="2" fill="{PAPER}"/>
  <text x="{lx+lw/2:g}" y="{y+13}" fill="{SOFT}" font-size="7" font-family="{MONO}" text-anchor="middle" letter-spacing="0.14em">{text}</text>'''


DEFS = f'''
  <defs>
    <marker id="arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{MUTED}"/></marker>
    <marker id="arrow-accent" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{ACCENT}"/></marker>
    <marker id="arrow-link" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{LINK}"/></marker>
  </defs>
  <rect width="100%" height="100%" fill="{PAPER}"/>'''


def page(slug, eyebrow, h1, title, desc, w, h, body):
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{h1}</title>
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500;600&family=Noto+Serif:ital@0;1&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: {SANS}; background: {PAPER}; color: {INK}; min-height: 100vh;
           display: flex; align-items: center; justify-content: center; padding: 3rem 2rem; }}
    .frame {{ max-width: {w + 40}px; width: 100%; }}
    .diagram-container {{ width: 100%; overflow-x: auto; }}
    .eyebrow {{ font-family: {MONO}; font-size: 0.66rem; font-weight: 500; letter-spacing: 0.18em;
               text-transform: uppercase; color: {MUTED}; margin-bottom: 0.5rem; }}
    h1 {{ font-family: {SERIF}; font-size: clamp(1.5rem, 2.4vw + 0.75rem, 2rem); font-weight: 400;
         letter-spacing: -0.02em; line-height: 1.15; color: {INK}; margin-bottom: 1.5rem; }}
    svg {{ width: 100%; min-width: {w}px; display: block; }}
    @media print {{ .diagram-container {{ overflow-x: visible; }} svg {{ min-width: 0; }} }}
  </style>
</head>
<body>
  <div class="frame">
    <p class="eyebrow">{eyebrow}</p>
    <h1>{h1}</h1>
    <div class="diagram-container">
<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{slug}-title {slug}-desc">
  <title id="{slug}-title">{title}</title>
  <desc id="{slug}-desc">{desc}</desc>{DEFS}{body}
</svg>
    </div>
  </div>
</body>
</html>
'''


def legend(y, w, items):
    """items: list of (x, kind, text) where kind is a node treatment or 'arrow:<style>'."""
    out = f'''
  <line x1="24" y1="{y-8}" x2="{w-24}" y2="{y-8}" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>
  <text x="24" y="{y+8}" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.18em">LEGEND</text>'''
    for x, kind, text in items:
        if kind.startswith("arrow:"):
            st = kind.split(":")[1]
            col, mk, dash = {"default": (MUTED, "arrow", ""), "accent": (ACCENT, "arrow-accent", ""),
                             "link": (LINK, "arrow-link", ""),
                             "blocked": (MUTED, "", ' stroke-dasharray="4,3"')}[st]
            if st == "blocked":
                out += f'\n  <line x1="{x}" y1="{y+22}" x2="{x+24}" y2="{y+22}" stroke="{col}" stroke-width="1"{dash}/>'
                out += f'\n  <line x1="{x+26}" y1="{y+16}" x2="{x+26}" y2="{y+28}" stroke="{ACCENT}" stroke-width="1.6"/>'
            else:
                out += f'\n  <line x1="{x}" y1="{y+22}" x2="{x+28}" y2="{y+22}" stroke="{col}" stroke-width="1.2" marker-end="url(#{mk})"/>'
            tx = x + 36
        else:
            fill, stroke, _, _ = TREAT[kind]
            out += f'\n  <rect x="{x}" y="{y+17}" width="14" height="10" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
            tx = x + 20
        out += f'\n  <text x="{tx}" y="{y+25}" fill="{MUTED}" font-size="8.5" font-family="{SANS}">{text}</text>'
    return out

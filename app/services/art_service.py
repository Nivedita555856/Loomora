import re

HEX_RE = re.compile(r"^[0-9a-fA-F]{6}$")

SHAPES: dict[str, list[tuple[str, str]]] = {
    "tshirt": [
        ("body", "M210,130 L256,116 Q300,152 344,116 L390,130 L472,188 L440,258 L400,238 L402,612 Q300,628 198,612 L200,238 L160,258 L128,188 Z"),
        ("line", "M256,116 Q300,170 344,116"),
    ],
    "shirt": [
        ("body", "M214,124 L262,110 L300,150 L338,110 L386,124 L452,168 L490,522 L446,530 L410,262 L412,622 Q300,636 188,622 L190,262 L154,530 L110,522 L148,168 Z"),
        ("accent", "M262,110 L300,150 L282,176 L246,124 Z"),
        ("accent", "M338,110 L300,150 L318,176 L354,124 Z"),
        ("line", "M300,152 L300,626"),
        ("dots", "300,200 300,270 300,340 300,410 300,480 300,550"),
    ],
    "kurta": [
        ("body", "M220,120 L266,108 Q300,136 334,108 L380,120 L446,166 L472,384 L428,392 L404,242 L408,520 L432,664 L172,664 L192,520 L196,242 L172,392 L128,384 L154,166 Z"),
        ("line", "M300,128 L300,262"),
        ("dots", "300,160 300,195 300,230"),
        ("band", "M172,640 L432,640 L432,664 L172,664 Z"),
    ],
    "sherwani": [
        ("body", "M218,118 L262,106 L300,118 L338,106 L382,118 L450,166 L488,560 L444,568 L406,250 L410,530 L428,668 L172,668 L190,530 L194,250 L156,568 L112,560 L150,166 Z"),
        ("accent", "M262,106 L300,118 L338,106 L336,92 L264,92 Z"),
        ("line", "M300,118 L300,668"),
        ("dots", "300,160 300,215 300,270 300,325 300,380 300,435"),
        ("band", "M444,540 L488,532 L490,560 L446,568 Z"),
        ("band", "M156,540 L112,532 L110,560 L154,568 Z"),
    ],
    "dress": [
        ("body", "M244,118 L262,118 L274,200 L326,200 L338,118 L356,118 L366,214 Q374,292 350,332 L474,642 Q300,676 126,642 L250,332 Q226,292 234,214 Z"),
        ("band", "M240,318 L360,318 L354,342 L246,342 Z"),
    ],
    "top": [
        ("body", "M224,150 L270,136 Q300,166 330,136 L376,150 Q444,150 458,216 Q444,258 404,252 L402,424 Q300,440 198,424 L196,252 Q156,258 142,216 Q156,150 224,150 Z"),
        ("line", "M270,136 Q300,182 330,136"),
    ],
    "lehenga": [
        ("body", "M236,118 L270,110 Q300,140 330,110 L364,118 L396,160 L380,186 L370,176 L368,252 L232,252 L230,176 L220,186 L204,160 Z"),
        ("body", "M238,266 L362,266 L502,662 Q300,704 98,662 Z"),
        ("band", "M108,632 Q300,676 492,632 L502,662 Q300,704 98,662 Z"),
        ("band", "M232,236 L368,236 L368,252 L232,252 Z"),
    ],
    "saree": [
        ("body", "M240,142 L274,132 Q300,152 326,132 L360,142 L382,182 L364,196 L362,262 L238,262 L236,196 L218,182 Z"),
        ("body", "M214,276 L386,276 L424,666 Q300,692 176,666 Z"),
        ("line", "M262,300 L244,664 M300,300 L300,668 M338,300 L356,664"),
        ("accent", "M326,132 L382,144 L392,176 L252,424 L214,476 L212,382 Z"),
        ("band", "M176,640 Q300,664 424,640 L424,666 Q300,692 176,666 Z"),
    ],
    "jeans": [
        ("body", "M214,112 L386,112 L396,182 L420,662 L330,662 L302,252 L298,252 L270,662 L180,662 L204,182 Z"),
        ("line", "M210,142 L390,142 M300,142 L300,240 M220,150 Q238,198 276,200 M380,150 Q362,198 324,200"),
    ],
    "skirt": [
        ("body", "M226,150 L374,150 L470,600 Q300,630 130,600 Z"),
        ("band", "M226,150 L374,150 L378,180 L222,180 Z"),
        ("line", "M262,184 L222,608 M300,184 L300,616 M338,184 L378,608"),
    ],
    "jacket": [
        ("body", "M212,122 L262,108 L300,128 L338,108 L388,122 L456,170 L492,540 L446,548 L410,262 L414,628 Q300,642 186,628 L190,262 L154,548 L108,540 L144,170 Z"),
        ("inner", "M266,112 L300,330 L334,112 L300,128 Z"),
        ("accent", "M262,108 L300,330 L282,214 L240,136 Z"),
        ("accent", "M338,108 L300,330 L318,214 L360,136 Z"),
        ("dots", "312,380 312,450 312,520"),
    ],
    "hoodie": [
        ("body", "M246,146 Q238,62 300,56 Q362,62 354,146 Q300,176 246,146 Z"),
        ("body", "M206,136 L250,124 Q300,170 350,124 L394,136 L458,176 L492,540 L448,548 L410,264 L412,622 Q300,636 188,622 L190,264 L152,548 L108,540 L142,176 Z"),
        ("inner", "M262,138 Q300,160 338,138 Q336,92 300,88 Q264,92 262,138 Z"),
        ("accent", "M228,470 L372,470 L392,580 L208,580 Z"),
        ("line", "M286,160 L282,250 M314,160 L318,250"),
    ],
    "frock": [
        ("body", "M238,172 L274,160 Q300,182 326,160 L362,172 Q414,166 424,218 Q408,244 380,238 L376,302 L462,560 Q300,594 138,560 L224,302 L220,238 Q192,244 176,218 Q186,166 238,172 Z"),
        ("band", "M222,292 L378,292 L376,316 L224,316 Z"),
        ("line", "M260,330 L220,570 M300,330 L300,578 M340,330 L380,570"),
    ],
    "kidsset": [
        ("body", "M222,150 L262,140 Q300,168 338,140 L378,150 L440,196 L414,248 L384,232 L386,384 Q300,396 214,384 L216,232 L186,248 L160,196 Z"),
        ("inner", "M222,410 L378,410 L392,560 L310,560 L300,470 L290,560 L208,560 Z"),
        ("line", "M262,140 Q300,184 338,140"),
    ],
    "sneakers": [
        ("inner", "M104,524 L496,524 Q510,524 510,540 L510,556 Q510,574 494,574 L120,574 Q98,574 98,552 L98,536 Q98,524 104,524 Z"),
        ("body", "M118,524 Q112,432 174,396 L250,360 Q290,344 322,380 L362,420 Q432,438 482,468 Q506,486 498,524 Z"),
        ("accent", "M118,524 Q112,470 140,440 L176,456 Q160,490 166,524 Z"),
        ("line", "M262,392 L300,420 M282,376 L320,404 M302,364 L338,392 M150,500 Q300,470 470,500"),
    ],
    "heels": [
        ("body", "M150,430 Q172,408 204,420 L262,470 Q304,500 382,505 L470,510 Q502,512 502,530 Q500,550 470,550 L252,550 Q216,548 206,522 L202,642 L184,642 L176,470 Q150,462 150,430 Z"),
        ("inner", "M162,434 Q188,424 210,440 L252,478 Q228,472 198,462 Z"),
        ("accent", "M180,628 L204,628 L204,646 L180,646 Z"),
    ],
    "juttis": [
        ("body", "M118,540 Q128,470 220,460 L380,470 Q470,470 502,428 Q508,470 474,520 Q442,562 380,566 L148,566 Q116,562 118,540 Z"),
        ("inner", "M220,466 Q250,500 320,488 L380,472 Z"),
        ("dots", "250,520 290,526 330,524 370,516 410,504 440,488"),
        ("band", "M118,548 L470,548 Q450,566 380,566 L148,566 Q118,562 118,548 Z"),
    ],
    "handbag": [
        ("stroke", "M216,330 Q216,196 300,196 Q384,196 384,330"),
        ("body", "M150,330 L450,330 L482,620 Q300,642 118,620 Z"),
        ("band", "M146,330 L454,330 L458,372 L142,372 Z"),
        ("inner", "M282,360 L318,360 L318,396 L282,396 Z"),
    ],
    "watch": [
        ("body", "M262,96 L338,96 L338,654 L262,654 Z"),
        ("accent", "M300,252 A124,124 0 1,0 300.1,252 Z"),
        ("inner", "M300,270 A106,106 0 1,0 300.1,270 Z"),
        ("line", "M300,376 L300,306 M300,376 L352,404 M300,286 L300,298 M390,376 L378,376 M300,466 L300,454 M210,376 L222,376"),
    ],
    "sunglasses": [
        ("stroke", "M156,344 L96,330 M444,344 L504,330 M268,362 Q300,340 332,362"),
        ("body", "M150,340 Q150,322 172,322 L254,322 Q278,322 276,348 L270,408 Q266,440 236,440 L196,440 Q160,440 154,404 Z"),
        ("body", "M450,340 Q450,322 428,322 L346,322 Q322,322 324,348 L330,408 Q334,440 364,440 L404,440 Q440,440 446,404 Z"),
    ],
    "earrings": [
        ("stroke", "M220,170 Q196,170 196,200 L210,236 M380,170 Q356,170 356,200 L370,236"),
        ("body", "M210,236 A26,26 0 1,0 210.1,236 Z"),
        ("body", "M370,236 A26,26 0 1,0 370.1,236 Z"),
        ("body", "M150,404 Q150,300 210,296 Q270,300 270,404 Z"),
        ("body", "M310,404 Q310,300 370,296 Q430,300 430,404 Z"),
        ("dots", "160,426 185,436 210,440 235,436 260,426 320,426 345,436 370,440 395,436 420,426"),
        ("band", "M150,392 L270,392 L270,406 L150,406 Z"),
        ("band", "M310,392 L430,392 L430,406 L310,406 Z"),
    ],
    "dupatta": [
        ("body", "M150,140 Q300,112 450,140 L428,600 Q300,630 172,600 Z"),
        ("accent", "M150,140 Q300,112 450,140 L444,176 Q300,150 156,176 Z"),
        ("band", "M176,566 Q300,596 424,566 L428,600 Q300,630 172,600 Z"),
        ("line", "M184,604 L180,640 M214,610 L212,646 M244,614 L244,650 M274,616 L274,652 M304,616 L304,652 M334,616 L336,652 M364,612 L368,648 M394,608 L400,644 M420,602 L428,638"),
    ],
    "cap": [
        ("body", "M160,430 Q160,250 300,246 Q440,250 440,430 Z"),
        ("accent", "M140,430 L470,430 Q540,440 520,474 Q500,494 440,484 L150,470 Q122,466 140,430 Z"),
        ("line", "M300,250 L300,430 M230,270 Q210,350 214,430 M370,270 Q390,350 386,430"),
        ("dots", "300,250"),
    ],
}

PATTERNS = {"plain", "stripes", "checks", "floral", "paisley", "polka", "embroidered", "denim"}


def clamp_hex(hex_color: str) -> str:
    return hex_color.lower() if HEX_RE.match(hex_color) else "1f2937"


def mix(hex_color: str, other: str, amount: float) -> str:
    a = [int(hex_color[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(other[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def pattern_defs(pattern: str, color: str) -> str:
    ink = "ffffff" if luminance(color) < 0.55 else mix(color, "000000", 0.45)
    gold = "d4a537"
    if pattern == "stripes":
        return f'<pattern id="pt" width="28" height="28" patternUnits="userSpaceOnUse"><rect width="10" height="28" fill="#{ink}" opacity=".28"/></pattern>'
    if pattern == "checks":
        return (f'<pattern id="pt" width="44" height="44" patternUnits="userSpaceOnUse"><rect width="44" height="12" fill="#{ink}" opacity=".22"/>'
                f'<rect width="12" height="44" fill="#{ink}" opacity=".22"/></pattern>')
    if pattern == "floral":
        petals = "".join(f'<circle cx="{30 + dx}" cy="{30 + dy}" r="6" fill="#{ink}" opacity=".45"/>' for dx, dy in ((0, -8), (8, 0), (0, 8), (-8, 0)))
        return f'<pattern id="pt" width="60" height="60" patternUnits="userSpaceOnUse">{petals}<circle cx="30" cy="30" r="4" fill="#{gold}" opacity=".8"/></pattern>'
    if pattern == "paisley":
        return (f'<pattern id="pt" width="64" height="64" patternUnits="userSpaceOnUse"><path d="M20,44 Q8,30 20,18 Q34,8 40,22 Q44,34 30,40 Q36,30 28,26 Q20,30 26,44 Z" fill="#{gold}" opacity=".55"/>'
                f'<circle cx="50" cy="52" r="3" fill="#{ink}" opacity=".5"/></pattern>')
    if pattern == "polka":
        return f'<pattern id="pt" width="36" height="36" patternUnits="userSpaceOnUse"><circle cx="18" cy="18" r="6" fill="#{ink}" opacity=".4"/></pattern>'
    if pattern == "embroidered":
        return (f'<pattern id="pt" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M24,10 L30,24 L24,38 L18,24 Z" fill="#{gold}" opacity=".5"/>'
                f'<circle cx="4" cy="4" r="2.5" fill="#{gold}" opacity=".6"/></pattern>')
    if pattern == "denim":
        return f'<pattern id="pt" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect width="2" height="8" fill="#{ink}" opacity=".12"/></pattern>'
    return ""


def garment_svg(garment: str, pattern: str, hex_color: str, view: int = 1) -> str:
    color = clamp_hex(hex_color)
    shape = SHAPES.get(garment, SHAPES["tshirt"])
    pattern = pattern if pattern in PATTERNS else "plain"
    dark = mix(color, "000000", 0.35)
    light = mix(color, "ffffff", 0.25)
    accent = mix(color, "000000", 0.18) if luminance(color) > 0.2 else mix(color, "ffffff", 0.22)
    band = "d4a537" if pattern in ("embroidered", "paisley", "floral") else mix(color, "000000", 0.28)
    inner = "f8f6f2" if luminance(color) < 0.85 else "e5e1da"
    backgrounds = {1: "f4f1ec", 2: mix(color, "ffffff", 0.9), 3: "eceef1"}
    bodies = [d for kind, d in shape if kind == "body"]
    clip = "".join(f'<path d="{d}"/>' for d in bodies)
    base = [f'<path d="{d}" fill="#{color}" stroke="#{dark}" stroke-width="3" stroke-linejoin="round"/>' for d in bodies]
    parts = []
    for kind, d in shape:
        if kind == "body":
            continue
        if kind == "accent":
            parts.append(f'<path d="{d}" fill="#{accent}" stroke="#{dark}" stroke-width="2.5" stroke-linejoin="round"/>')
        elif kind == "inner":
            parts.append(f'<path d="{d}" fill="#{inner}" stroke="#{dark}" stroke-width="2.5" stroke-linejoin="round"/>')
        elif kind == "band":
            parts.append(f'<path d="{d}" fill="#{band}" opacity=".9"/>')
        elif kind == "line":
            parts.append(f'<path d="{d}" fill="none" stroke="#{dark}" stroke-width="2.5" stroke-linecap="round" opacity=".7"/>')
        elif kind == "stroke":
            parts.append(f'<path d="{d}" fill="none" stroke="#{dark}" stroke-width="14" stroke-linecap="round"/>')
        elif kind == "dots":
            for pt in d.split():
                x, y = pt.split(",")
                parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#{band}" stroke="#{dark}" stroke-width="1.5"/>')
    defs = pattern_defs(pattern, color)
    overlay = '<rect width="600" height="750" fill="url(#pt)" clip-path="url(#cl)"/>' if defs else ""
    shade = '<rect width="600" height="750" fill="url(#sh)" clip-path="url(#cl)"/>'
    viewbox = {2: "130 150 340 425"}.get(view, "0 0 600 750")
    bg = "" if view == 0 else f'<rect x="-50" y="-50" width="700" height="850" fill="#{backgrounds.get(view, "f4f1ec")}"/><ellipse cx="300" cy="690" rx="210" ry="22" fill="#000" opacity=".07"/>'
    transform = ' transform="translate(600,0) scale(-1,1)"' if view == 3 else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" preserveAspectRatio="xMidYMid slice">'
        f'<defs><clipPath id="cl">{clip}</clipPath>{defs}'
        f'<linearGradient id="sh" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#{light}" stop-opacity=".35"/>'
        f'<stop offset=".55" stop-color="#{color}" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".18"/></linearGradient></defs>'
        f'{bg}<g{transform}>{"".join(base)}{overlay}{shade}{"".join(parts)}</g></svg>'
    )


def art_url(garment: str, pattern: str, hex_color: str, view: int = 1) -> str:
    return f"/art/{garment}/{pattern}/{clamp_hex(hex_color.lstrip('#'))}/{view}.svg"

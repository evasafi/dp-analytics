import random

FG = ["#167C80", "#344B4A", "#1E9A9E", "#0F5D60", "#7FB5B2"]
BG = ["#D5E9E5", "#E8DCCB", "#E4EFEC", "#F5F8F5"]


def svg_for(seed: int, size: int = 96) -> str:
    """A small mirrored 5x5 pattern in the site palette. The same seed always gives the same picture."""
    rnd = random.Random(int(seed))
    fg = rnd.choice(FG)
    fg2 = rnd.choice([c for c in FG if c != fg])
    bg = rnd.choice(BG)
    cells = []
    for y in range(5):
        half = [rnd.random() < 0.55 for _ in range(3)]
        if y == 2:
            half[2] = True
        row = half + half[1::-1]
        for x, on in enumerate(row):
            if on:
                colour = fg2 if x == 2 else fg
                cells.append('<rect x="%d" y="%d" width="14" height="14" rx="3" fill="%s"/>' % (13 + x * 14, 13 + y * 14, colour))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="%d" height="%d" role="img" aria-label="Profile picture">'
            '<defs><clipPath id="c"><circle cx="48" cy="48" r="48"/></clipPath></defs>'
            '<g clip-path="url(#c)"><rect width="96" height="96" fill="%s"/>%s</g></svg>') % (size, size, bg, "".join(cells))

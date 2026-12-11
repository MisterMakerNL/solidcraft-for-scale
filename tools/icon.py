"""Writes package/for-scale/icons/for_scale.svg: a banana, in SolidCraft's icon palette
(crates/color/inputs/palette.toml source colours) on the 64 grid, ink outline 2.55.

The banana is two circular arcs between its tips: a tight one for its back and a flat one for
its hollow side; a third arc marks where the shaded underside starts."""
INK, Y1, Y2, O3 = '#34465b', '#e5d99b', '#a28200', '#a45000'
STROKE = 'stroke-linejoin="round" stroke-linecap="round"'
A, B = (6, 43), (47, 9)   # blossom end, stem end

def p(x, y): return f'{x:.2f} {y:.2f}'

back = f'A 30 30 0 0 0 {p(*B)}'
hollow = f'A 90 90 0 0 1 {p(*A)}'
ridge = f'A 36 36 0 0 1 {p(*A)}'
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <title>For scale</title>
  <path d="M {p(*A)} {back} {hollow} Z" fill="{Y1}"/>
  <path d="M {p(*A)} {back} {ridge} Z" fill="{Y2}"/>
  <path d="M {p(*A)} {back} {hollow} Z" fill="none" stroke="{INK}" stroke-width="2.55" {STROKE}/>
  <path d="M {p(*B)} L {p(B[0] + 3.5, B[1] - 5)}" fill="none" stroke="{O3}" stroke-width="4.25" {STROKE}/>
  <circle cx="{A[0]}" cy="{A[1]}" r="2.2" fill="{INK}"/>
</svg>
'''
open('package/for-scale/icons/for_scale.svg', 'w').write(svg)

A small INTERLIS 2.4 model of ili2py for extended enumerations, compiled with ili2c 5.6.9. The IMD lists only the
nodes an extension refines, the values of the base have to be taken over:

- `Colour = (red, green, blue)`
- `Shade EXTENDS Colour = (red (dark, light), blue (navy))`: `red.dark`, `red.light`, `green`, `blue.navy`
- `Tone EXTENDS Shade = (red (dark (deep, dim)))`: `red.dark.deep`, `red.dark.dim`, `red.light`, `green`,
  `blue.navy`
- `AnyTone = ALL OF Tone`: every node is a value, `red`, `red.dark`, ... `blue`, `blue.navy`
- `Tint EXTENDS Shade = (red (light (pale, bright)))`: refines the second child, `red.dark` stays before
  `red.light.pale`, `red.light.bright`
- `Mix EXTENDS Shade = (red (medium), yellow)`: adds to a sub enumeration and to the top, after the values of the
  base, `red.dark`, `red.light`, `red.medium`, `green`, `blue.navy`, `yellow`

The XTF passes ilivalidator 1.15.0.

A small INTERLIS 2.4 model of ili2py for the package of a line type declared inline, compiled with ili2c 5.6.9. The
IMD gives such a type no `ElementInPackage`, only an `LTParent`, the attribute it belongs to; the package is that of
the attribute's class:

- `Line.Geometry` is inline in a structure of the model, over the domain `Coord2` of the model: the same package, the
  coord type is named `Coord2`
- `Data.Object.Geometry` is inline in a class of the topic: another package, the coord type keeps its tid
  `StructureLine24_V1.Coord2`, which the topic module resolves through its import of the model

The XTF holds one `Object` with both lines and passes ilivalidator 1.15.0.

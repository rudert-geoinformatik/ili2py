Small models of ili2py for the BLACKBOX types and a python keyword as attribute name, compiled with ili2c 5.6.9.

- `Blackbox23_V1`: INTERLIS 2.3 wraps the values, `<Xml><XMLBLBOX>...</XMLBLBOX></Xml>` and
  `<Bin><BINBLBOX>base64</BINBLBOX></Bin>`
- `Blackbox24_V1`: INTERLIS 2.4 writes the XML and the base64 text directly into the attribute element
- the attribute `from` is a python keyword, the field is named `from_`, the XML name stays `from`

The XTFs pass ilivalidator 1.15.0.

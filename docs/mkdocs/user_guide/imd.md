An IMD (`*.imd`, ili2c `-oIMD16`) describes INTERLIS models as data of the metamodel IlisMeta16. **_ili2py_** reads
it into the core, one python dataclass per class, structure and association of IlisMeta16, and writes the core back
into an IMD.

## Reading

```python
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.reader import ImdReader
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.classes import (
    Class,
    ClassAttr,
)

imd = ImdReader().read("SZ_Waldreservate_V3.imd")
imd.version  # MetamodelVersion.V2024_01_10_CEIS, ili2c writes its own variant of IlisMeta16
imd.header.sender  # Sender(tool='ili2c', version=(5, 6, 9), ...)
# MODEL.INTERLIS ModelData, MODEL.SZ_Waldreservate_V3 ModelData
for basket in imd.baskets:
    print(basket.bid, basket.topic)

# the objects are the core objects, an object of a class is identified by its OID
entry = next(
    element
    for element in imd.objects()
    if isinstance(element, Class)
    and element.oid == "SZ_Waldreservate_V3.Stammdaten.Katalogeintrag"
)

# an association is a class of its own, its objects link the elements by their OID
attributes = [
    link.ClassAttribute.oid
    for link in imd.objects()
    if isinstance(link, ClassAttr) and link.AttrParent.oid == entry.oid
]
# ['SZ_Waldreservate_V3.Stammdaten.Katalogeintrag.Code', '...Name', '...SortierNr', '...Bemerkung']
```

The core holds what IlisMeta16 defines and nothing of the XML: a reference is an `ElementRef` with the OID of the
element, an association the IMD writes inside the object of one of its roles is a link object of its own, and the link
objects of an ORDERED role come in their order. References are not followed, that is up to the user of the core.

The reader is strict: an element, attribute or value the metamodel version does not know fails with
`UnsupportedImdError`. `ImdReader(strict=False)` skips them instead.

## Metamodel versions

The IMD names the model only (`IlisMeta16`), not its version. The reader decides it:

- an IMD written by ili2c is read as ili2c's variant, `2024-01-10ceis`
- an IMD of another tool is read as the published IlisMeta16, `2022-10-10`, if it holds nothing of ili2c's additions,
  otherwise as `2024-01-10ceis`

IMDs written by ili2c before 5.6.9 are wrong in places and are refused, the model has to be compiled again with a
newer ili2c. Who knows what they do can read them anyway:

```python
ImdReader(check_sender=False).read("old.imd")
```

What the two versions differ in is told in [Metamodel core](../dev_guide/metamodel_core.md#metamodel-versions).

## Writing

```python
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.writer import ImdWriter

with open("SZ_Waldreservate_V3.copy.imd", "w", encoding="utf-8") as out:
    ImdWriter().write(imd, out)
```

The IMD is written in the metamodel version of `imd.version`, as ili2c writes it: the tid of each object, the
associations inside the object of a role where the transfer rules of INTERLIS 2.4 want them, the order of the elements
and the positions of ORDERED roles. Read again, it gives the same core objects. Content the metamodel version does not
know (e.g. ili2c's additions written as `2022-10-10`) is refused with `ImdContentError`.

Written again, an IMD of ili2c is not identical to the file ili2c wrote:

- ili2c leaves out some MANDATORY values (e.g. `Generic`, `Abstract`, `Final` of some types), the writer writes them
- the XML is indented and empty elements are written short (`<a/>`)

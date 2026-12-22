Reading an XTF does not need a generated library. **_ili2py_** builds the very same classes at runtime, straight from
the IMD, and reads and writes the XTF with them. Nothing is written to disk, nothing has to be installed.

## When to use which

The [generated library](python_classes.md) is code. It can be read, imported, checked by a type checker and shipped
without **_ili2py_**. That makes it the way to go for software built around a known model.

The runtime classes are for the cases where the model is only known when the program runs: a tool which reads whatever
XTF it gets, a quick look into some data, a test. They need **_ili2py_** at runtime and the IMD of the models.

Both read and write the same XTF. The generated library is rendered from the very same description the runtime
classes are built of, so they have the same fields, the same XML names, docstrings, properties (`metadata`,
constraints, `geom_*`), enumerations, domain types and geometry classes. A tool working on the read data does not see a difference, besides the way to get a class.

|                    | Generated library                                     | Runtime classes                                       |
|--------------------|-------------------------------------------------------|-------------------------------------------------------|
| Create             | `ili2py python-classes -i Model.imd -o out -l model`  | `RuntimeLibrary.from_imd("Model.imd", "model")`       |
| Read               | `XsdataBackend().read("data.xtf", Transfer)`          | `library.read("data.xtf")`                            |
| Read one by one    | `XsdataBackend().objects("data.xtf", Transfer)`       | `library.objects("data.xtf")`                         |
| Get a class        | `from model.Model.Topic import Class`                 | `library.classes["model.Model.Topic.Class"]`          |
| Static typing      | full                                                  | none, the classes exist only when the program runs    |
| Depends on ili2py  | no                                                    | yes                                                   |
| Lives              | as long as the package is installed                   | as long as the `with` block runs                      |

## Reading and writing

```python
from ili2py.readers.xtf.runtime import RuntimeLibrary

with RuntimeLibrary.from_imd("SZ_Waldreservate_V3.imd", "wald") as library:
    transfer = library.read("waldreservate.xtf")

    with open("written.xtf", "w", encoding="UTF-8") as out:
        library.write(transfer, out)
```

The second argument of `from_imd` is the name of the library, as `-l` of `ili2py python-classes`. If it is left out,
the name of the root model is taken.

The classes are built when the `with` block starts and live in a module registered in `sys.modules` while the block
runs. Python needs it to resolve the annotations of the classes. At the end of the block the module is removed again,
the objects read stay usable. Without `with`, `read`, `write`, `transfer` and `class_of_oid` build the classes on first
use, the module stays registered until `unload()` is called.

`read` and `write` use `XsdataBackend` with its defaults. Another backend can be handed over, e.g. to read the
geometry compact (see [Compact geometry](python_classes.md#compact-geometry)):

```python
from ili2py.readers.xtf.xsdata_backend import XsdataBackend

with RuntimeLibrary.from_imd("SZ_Waldreservate_V3.imd", "wald") as library:
    transfer = library.read("waldreservate.xtf", XsdataBackend(compact_geometry=True))
```

The [geometry access](python_classes.md#geometry-access) works the same as with the generated library, read compact or
not.

### A large transfer

The tree of a whole XTF takes several times its size in memory. `objects` gives its objects one by one instead, each
with its basket, which is without its objects. The geometry is read compact. An object is freed once the caller drops
it, so the memory is that of one object, not of the transfer, at the cost of about twice the time of `read` for an XTF
of many geometries:

```python
with RuntimeLibrary.from_imd("SZ_Waldreservate_V3.imd", "wald") as library:
    for basket, obj in library.objects("waldreservate.xtf"):
        print(basket.bid, obj.tid)
```

The streams of one library must not overlap: the first to end unregisters the special types the other needs.

A broken XTF fails where the stream reaches the error, with the `XtfSyntaxError` of `read`, after the objects before it.
A caller who keeps them as they come, e.g. in a database, has to undo them then.

`write` takes a generator as the objects of a basket, and writes each object as it comes. So a transfer is written
without being held whole, e.g. with its objects from a database. xsdata takes no other iterator, e.g. of `iter` or
`map`.

## Finding a class

The classes have no place in a package tree, they are all kept in one registry. The key of a class is the python path it
has in the generated library of the same name. What the generated library offers as

```python
from wald.SZ_Waldreservate_V3.Stammdaten import Prioritaet
```

is found at runtime as

```python
prioritaet = library.classes["wald.SZ_Waldreservate_V3.Stammdaten.Prioritaet"]
```

A class nested in another one (e.g. the `Segment` of a line type) has the outer classes in its key, as
`wald.SZ_Waldreservate_V3.Polygon.PolygonBoundary.PolygonPolyline.Segment`. The python name of a class is derived from its key
(`wald_SZ_Waldreservate_V3_Stammdaten_Prioritaet`), it is what the debugger shows.

The class of an INTERLIS element is also found by its identifier in the IMD:

```python
prioritaet = library.class_of_oid("SZ_Waldreservate_V3.Stammdaten.Prioritaet")
```

Usually there is no need to know the classes at all: the elements of the read transfer can be found by their INTERLIS
names, see [Access by INTERLIS name](python_classes.md#access-by-interlis-name).

## The source of a class

A runtime class has no source file, but it knows the description it is built of. `render` gives its source as the
generated library has it, the names of other classes as its module would import them:

```python
with RuntimeLibrary.from_imd("SZ_Waldreservate_V3.imd", "wald") as library:
    prioritaet = library.classes["wald.SZ_Waldreservate_V3.Stammdaten.Prioritaet"]
    print(library.render(prioritaet))
```

```python
@dataclass
class Prioritaet(Katalogeintrag):
    class Meta:
        namespace = "http://www.interlis.ch/xtf/2.4/SZ_Waldreservate_V3"

    tid: "str | None" = field(
        default=None,
        metadata={
            "type": "Attribute",
            "name": "tid",
            ...
        },
    )

    @property
    def metadata(self) -> dict:
        return {
            "interlis": {
                "oid": "SZ_Waldreservate_V3.Stammdaten.Prioritaet",
                ...
            },
        }
    ...
```

It is the source before autoflake, isort and black, as `ili2py python-classes` writes it into the module first.

## Limitations

- The INTERLIS versions 2.3 and 2.4 are supported, as for the generated library.
- The runtime classes take the behaviour of the generated library as it is, gaps included, a fix applies to both.
- A library can only be built once at a time under the same name. A second one with the same name raises an
  `ImportError` until the first one is unloaded (end of its `with` block or `unload()`).

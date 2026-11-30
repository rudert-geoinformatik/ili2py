This page describes the layers of **_ili2py_** from the IMD to the read XTF as they are now: how the python classes
come to be, rendered as a library or built at runtime, and how the reader works with either of them, with the
geometry read compact or not.

## The layers

```mermaid
flowchart TD
    imd[/"IMD (IlisMeta16)"/] --> meta["metamodel dataclasses<br/>readers.interlis_24.ilismeta16.xsdata.Imd16Reader<br/>interfaces.interlis.interlis_24.ilismeta16"]
    meta --> index["Index<br/>mappers.helpers"]
    index --> library["Library<br/>writers.py.python_structure"]
    library --> prepare["prepare_library<br/>writers.py.render"]

    prepare --> templates["jinja2 templates per version<br/>writers.py.interlis23 / interlis24"]
    templates --> rendered[/"rendered library<br/>package on disk"/]

    prepare --> builder["Ili23SpecBuilder / Ili24SpecBuilder<br/>readers.xtf.spec_builder"]
    builder --> specs["ClassSpec<br/>readers.xtf.specs"]
    specs --> factory["RuntimeClassFactory<br/>readers.xtf.runtime_classes"]
    factory --> runtime[/"runtime classes<br/>RuntimeLibrary, one flat module"/]

    rendered --> backend["XtfBackend: XsdataBackend<br/>readers.xtf.xsdata_backend"]
    runtime --> backend
    xtf[/"XTF"/] --> backend
    backend --> tree["transfer object tree"]
    tree --> access["TransferAccess, geometry access protocols<br/>readers.xtf.access"]
```

| Layer             | Where                                                    | What it does                                                                                                                                       |
|-------------------|----------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|
| Metamodel         | `readers.interlis_24.ilismeta16`, `interfaces.interlis`  | Reads the IMD with xsdata into the dataclasses of IlisMeta16, one class per metamodel class.                                                       |
| Index             | `mappers.helpers.Index`                                  | Resolves the associations of the metamodel once (attributes of a class, imports, line forms, ...), so nobody has to walk the metamodel again.     |
| Library structure | `writers.py.python_structure.Library`                    | The python view of the models: packages, modules, classes, attributes, enumerations, domain types. It is the common input of both class flavours. |
| Version handling  | `writers.py.render.prepare_library`                      | Chooses the INTERLIS version (2.3 or 2.4). For 2.3 it puts the translated XML names into a copy of the library, as 2.3 writes them translated.      |
| Rendered classes  | `writers.py.render`, templates                           | Writes the library as python package, one module per topic. The package does not depend on **_ili2py_**.                                          |
| Runtime classes   | `readers.xtf.spec_builder`, `specs`, `runtime_classes`, `runtime` | Builds the very same classes in memory, without writing code.                                                                              |
| Backend           | `readers.xtf.backend`, `xsdata_backend`, `geometry_parser` | Binds the classes to an XTF, reads and writes it. It does not care where the classes come from.                                                  |
| Access            | `readers.xtf.access`, `geometry`, `dataclass_access`     | Finds elements by their INTERLIS names and reads the geometry the same way, whatever class flavour and reading mode.                              |

The metamodel, the index and the library structure are shared by everything built on top, the diagrams included.

## Two ways to the same classes

Both flavours start from the prepared `Library` and end in the same classes: same fields with the same XML names and
metadata, same docstrings, properties, enumerations, domain types and geometry classes. They get there on two paths.

```mermaid
flowchart LR
    library["prepared Library"]
    library -->|"templates render source"| source["modules of a package<br/>nested helper classes"]
    library -->|"spec builder"| spec["ClassSpec per class<br/>references by key"]
    spec -->|"RuntimeClassFactory"| flat["one flat module<br/>registry by key"]
    source -. "same XTF, same metadata" .- flat
```

**Rendered.** `ili2py python-classes` hands the library to the jinja2 templates of the INTERLIS version. They write
the classes as source, spread over packages and modules, helper classes (e.g. the `Segment` of a line type) nested in
the class body. The geometry access methods are written into the source as well (`macros/geometry.jinja2`), the
package must stand on its own.

**Runtime.** `RuntimeLibrary.from_imd` runs the same chain up to the prepared library, then the spec builder of the
version describes each class the templates would write as a `ClassSpec`: fields (`FieldSpec`), choices, properties
as data, enumeration members, bases. A spec names other classes by key only, the python path the class has in the
rendered library, e.g. `{oereb.GeometryCHLV95_V1.Line.Segment}`. What is written instead of the key is up to the
layout, at runtime it is the flat class name.

The module has to be in `sys.modules` while the classes are used by xsdata, the annotations are resolved there. A
class whose spec is about geometry (`ClassSpec.access`) gets the access methods as base class from
`readers.xtf.dataclass_access` instead of having them written into its body.

Today the two paths are kept equal by tests, the end-to-end tests read and write the XTF of the same models with both
flavours and compare the result. The rendered library does not use the specs yet. Rendering the source from the specs
as well would leave one description for both, with the templates per spec kind.

## Reading and writing

The backend gets the class of the root element of the XTF (`Transfer`) and works with whatever it is handed:

```python
XsdataBackend().read("data.xtf", Transfer)            # rendered
XsdataBackend().read("data.xtf", library.transfer)    # runtime, what library.read does
```

```mermaid
flowchart TD
    read["XsdataBackend.read(source, Transfer)"] --> converters["registered_converters(library name)"]
    converters -->|"module offers registered_converters"| own["runtime: the special types of the specs"]
    converters -->|"otherwise"| modules["rendered: convertable_types and references modules"]
    own --> mode{"compact_geometry"}
    modules --> mode
    mode -->|"False"| plain["XmlParser + XtfLxmlEventHandler<br/>xsdata binds every element,<br/>geometry as dataclasses"]
    mode -->|"True"| pass1["GeometryXmlParser, pass 1<br/>xsdata binds the objects,<br/>subtrees of geometric fields are skipped and stored"]
    pass1 --> pass2["bind_geometries(CompactGeometryBuilder), pass 2<br/>Coord, Polyline, Surface, Multi* from the stored subtrees"]
    plain --> tree["transfer object tree"]
    pass2 --> tree
```

What the backend needs to know it reads from the classes, never from the IMD:

- The special types (domains of str, int, float and BLACKBOX BINARY) have to be registered as xsdata converters for the
  time of the call. A rendered library has them in its modules `convertable_types` and `references`, the module of a
  runtime library offers its own `registered_converters`.
- The XML names of the geometry (2.3 or 2.4) are chosen by the namespace in the `Meta` of the transfer class
  (`GeometryTags.reads`).
- Which fields hold geometry is told by `metadata["geometric"]["is_geometric"]` of the field. The precision and the
  python types of the axes come from the coord dataclass below the field and its type restrictions.

Writing goes the other way round: `GeometrySerializer` hands a compact geometry as a whole to `GeometryEventWriter`,
which writes its elements as text the same way xsdata would. Geometry held as dataclasses is written by xsdata itself.

## What a geometric field holds

| Classes  | Read normal                                                                 | Read compact                                     |
|----------|-----------------------------------------------------------------------------|--------------------------------------------------|
| Rendered | geometry dataclasses, access methods written into the source by the templates | `geometry.Coord`, `Polyline`, `Surface`, `MultiPolyline`, `MultiSurface` |
| Runtime  | geometry dataclasses, access methods by base classes of `dataclass_access`   | the same compact geometries                      |

All four fulfil the protocols of `readers.xtf.access` (`CoordAccess`, `PolylineAccess`, `SurfaceAccess`,
`MultiPolylineAccess`, `MultiSurfaceAccess`). A tool reading a surface does not need to know which of the four it got.
In the same way `TransferAccess` finds baskets and elements by their INTERLIS names: both flavours carry the name in
their `metadata` and mirror EXTENDS in their python bases. See [Geometry access](../user_guide/python_classes.md#geometry-access)
and [Access by INTERLIS name](../user_guide/python_classes.md#access-by-interlis-name).

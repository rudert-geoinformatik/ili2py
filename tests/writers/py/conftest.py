import pytest

from ili2py.readers.xtf.specs import ClassSpec, FieldSpec, MemberSpec, ModuleSpec


@pytest.fixture
def lib_modules() -> dict[str, ModuleSpec]:
    # the module tree of a small rendered library `lib`: the library itself, the INTERLIS and
    # the Model package, a topic module and a module of the library itself
    return {
        module.key: module
        for module in [
            ModuleSpec("lib", package=True),
            ModuleSpec("lib.INTERLIS", package=True),
            ModuleSpec(
                "lib.Model", package=True, doc="The model.", variables={"VERSION": "1"}
            ),
            ModuleSpec("lib.Model.Topic"),
            ModuleSpec("lib.references"),
        ]
    }


@pytest.fixture
def lib_specs() -> list[ClassSpec]:
    # the classes of the library `lib`, a line type with its nested segment, an enumeration
    # in the model, a class in the topic and the BLACKBOX type of the library itself
    return [
        ClassSpec(
            key="lib.INTERLIS.XmlDateTime", name="XmlDateTime", kind="class", bases=["str"]
        ),
        ClassSpec(key="lib.Model.Line", name="Line"),
        ClassSpec(key="lib.Model.Line.Segment", name="Segment", parent="lib.Model.Line"),
        ClassSpec(
            key="lib.Model.Colour",
            name="Colour",
            kind="enum",
            bases=["str", "Enum"],
            members=[MemberSpec("red", "red", {"fr": "rouge"}, doc="The colour of roses.")],
        ),
        ClassSpec(
            key="lib.Model.Topic.Parcel",
            name="Parcel",
            doc="A parcel of land.",
            meta={"name": "Model.Topic.Parcel", "namespace": "ns"},
            fields=[
                FieldSpec.attribute("tid", "TID"),
                FieldSpec.element(
                    "Created", "Created", "{lib.INTERLIS.XmlDateTime} | None", "ns"
                ),
                FieldSpec.element(
                    "Border", "Border", "list[{lib.Model.Line}]", "ns", multiple=True
                ),
            ],
        ),
        ClassSpec(
            key="lib.references.BinBlBoxType",
            name="BinBlBoxType",
            kind="class",
            bases=["bytes"],
        ),
    ]

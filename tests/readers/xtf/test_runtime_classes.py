import sys
from enum import Enum
from types import ModuleType

import pytest

from ili2py.readers.xtf.dataclass_access import AxesAccess
from ili2py.readers.xtf.runtime_classes import RuntimeClassFactory
from ili2py.readers.xtf.specs import ClassSpec, FieldSpec, MemberSpec, PropertySpec


@pytest.fixture
def factory(monkeypatch) -> RuntimeClassFactory:
    # an empty flat module, registered for the time of the test as the runtime library does
    # it (dataclasses look up their module), the names of the keys used by the tests are given
    module = ModuleType("flat")
    module.__dict__.update(RuntimeClassFactory.MODULE_NAMES)
    monkeypatch.setitem(sys.modules, "flat", module)
    names = {
        "m.Coord": "m_Coord",
        "m.Base": "m_Base",
        "m.Child": "m_Child",
        "m.Bool": "m_Bool",
    }
    return RuntimeClassFactory(module, names)


class TestNames:
    @pytest.mark.parametrize(
        "key, name",
        [
            ("oereb.GeometryCHLV95_V1.Line.Segment", "oereb_GeometryCHLV95_V1_Line_Segment"),
            # a python name must not start with a digit
            ("2d.Model.Class", "_2d_Model_Class"),
        ],
    )
    def test_slug(self, key, name):
        assert RuntimeClassFactory.slug(key) == name

    def test_flat_names_are_unique(self):
        # both keys have the same slug, the second one gets a number
        specs = {"a_b.c": ClassSpec("a_b.c", "c"), "a.b_c": ClassSpec("a.b_c", "b_c")}
        assert RuntimeClassFactory.flat_names(specs) == {"a_b.c": "a_b_c", "a.b_c": "a_b_c_2"}

    def test_expressions_get_the_flat_names(self, factory):
        assert factory.annotate("list[{m.Base}] | None") == "list[m_Base] | None"


class TestCreate:
    def test_dataclass_with_meta_and_doc(self, factory):
        spec = ClassSpec(
            "m.Base",
            "Base",
            meta={"name": "Model.Topic.Base"},
            doc="A base.",
            fields=[FieldSpec.element("Name", "Name", "str | None", "ns")],
        )
        base = factory.create(spec)
        # the class lives in the flat module under its flat name
        assert base.__name__ == "m_Base"
        assert base.__module__ == "flat"
        assert base.__doc__ == "A base."
        assert base.Meta.name == "Model.Topic.Base"
        assert base(Name="a").Name == "a"
        assert base().Name is None

    def test_bases_are_evaluated_in_the_module(self, factory):
        # the base has to be in the module before, as the runtime library ensures it
        base = factory.create(ClassSpec("m.Base", "Base"))
        factory.module.m_Base = base
        child = factory.create(ClassSpec("m.Child", "Child", bases=["{m.Base}"]))
        assert issubclass(child, base)

    def test_access_goes_first(self, factory):
        coord = factory.create(
            ClassSpec(
                "m.Coord",
                "Coord",
                access="axes",
                class_variables={"axes": ("c1", "c2"), "coord_type": "M.Coord"},
                fields=[
                    FieldSpec.element("c1", None, "float | None", "ns"),
                    FieldSpec.element("c2", None, "float | None", "ns"),
                ],
            )
        )
        assert coord.__mro__[1] is AxesAccess
        assert coord(c1=1.0, c2=2.0).coordinates == (1.0, 2.0)

    def test_enumeration(self, factory):
        boolean = factory.create(
            ClassSpec(
                "m.Bool",
                "Bool",
                kind="enum",
                bases=["str", "Enum"],
                members=[
                    MemberSpec("FALSE", "false", {"fr": "faux"}),
                    MemberSpec("TRUE", "true", {"fr": "vrai"}),
                ],
            )
        )
        assert issubclass(boolean, Enum)
        # the member is the plain XTF value, the translations hang on it
        assert boolean("true") is boolean.TRUE
        assert boolean.TRUE == "true"
        assert boolean.TRUE.translations == {"fr": "vrai"}

    def test_plain_class(self, factory):
        # a domain type, e.g. TEXT*10, is a str with metadata
        text = factory.create(
            ClassSpec(
                "m.Base",
                "Base",
                kind="class",
                bases=["str"],
                properties=[PropertySpec("metadata", {"interlis": {"oid": "M.Text"}})],
            )
        )
        assert text("abc") == "abc"
        assert text("abc").metadata == {"interlis": {"oid": "M.Text"}}

    def test_a_field_defined_twice_keeps_its_position(self, factory):
        # as in a class body, e.g. an attribute named like the TID field
        fields = factory.dataclass_fields(
            [
                FieldSpec.attribute("tid", "TID"),
                FieldSpec.element("Name", "Name", "str | None", "ns"),
                FieldSpec.element("tid", "Tid", "str | None", "ns"),
            ]
        )
        assert [name for name, _, _ in fields] == ["tid", "Name"]
        assert fields[0][2].metadata["name"] == "Tid"


class TestBuildProperty:
    def test_value_is_a_fresh_copy_on_every_call(self):
        metadata = RuntimeClassFactory.build_property(
            PropertySpec("metadata", {"interlis": {"oid": "M.T.C"}})
        )
        first = metadata.fget(None)
        first["interlis"]["oid"] = "changed"
        assert metadata.fget(None) == {"interlis": {"oid": "M.T.C"}}

    def test_attributes_give_the_values_of_the_object(self, factory):
        holder = factory.create(
            ClassSpec(
                "m.Base",
                "Base",
                fields=[FieldSpec.element("Geometrie", "Geometrie", "str | None", "ns")],
                properties=[
                    PropertySpec("geom_attribute_values", attributes=["Geometrie"], doc="d")
                ],
            )
        )
        assert holder(Geometrie="g").geom_attribute_values == [("Geometrie", "g")]
        assert holder.geom_attribute_values.__doc__ == "d"

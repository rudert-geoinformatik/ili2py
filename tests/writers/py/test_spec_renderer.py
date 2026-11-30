from pathlib import Path
from textwrap import dedent

import pytest

from ili2py.writers.py.spec_renderer import Code, PythonLiteral, SpecRenderer


@pytest.fixture
def lib_renderer(lib_specs, lib_modules) -> SpecRenderer:
    return SpecRenderer("lib", lib_specs, lib_modules)


class TestPythonLiteral:
    @pytest.mark.parametrize(
        "value, source",
        [
            # strings in double quotes as the templates write them, unless they hold one
            ("Model.Topic", '"Model.Topic"'),
            ('say "hello"', """'say "hello"'"""),
            # code is written as it is
            (Code("Model.Line"), "Model.Line"),
            # flat collections on one line, a single item tuple keeps its comma
            ([1, 2], "[1, 2]"),
            (("a",), '("a",)'),
            ({}, "{}"),
            (None, "None"),
            # dicts and nested collections one item per line with a trailing comma, as black
            # keeps them
            (
                {"name": "TID"},
                dedent("""\
                    {
                        "name": "TID",
                    }"""),
            ),
            (
                [("a", 1)],
                dedent("""\
                    [
                        ("a", 1),
                    ]"""),
            ),
            # the nested lines are indented relative to the first one
            (
                {"interlis": {"oid": "M.T"}},
                dedent("""\
                    {
                        "interlis": {
                            "oid": "M.T",
                        },
                    }"""),
            ),
        ],
    )
    def test_render(self, value, source):
        assert PythonLiteral.render(value) == source


class TestSpecRenderer:
    def test_a_dataclass_with_meta_and_fields(self, lib_renderer):
        parcel = lib_renderer.layout.specs["lib.Model.Topic.Parcel"]
        names = lib_renderer.layout.names_in("lib.Model.Topic")
        # every annotation quoted, the metadata in the order of the spec, the classes named as
        # the topic module sees them
        assert lib_renderer.render_class(parcel, names) == dedent('''\
            @dataclass
            class Parcel:
                """A parcel of land."""

                class Meta:
                    name = "Model.Topic.Parcel"
                    namespace = "ns"

                tid: "str | None" = field(
                    default=None,
                    metadata={
                        "type": "Attribute",
                        "name": "TID",
                    },
                )
                Created: "INTERLIS.XmlDateTime | None" = field(
                    default=None,
                    metadata={
                        "type": "Element",
                        "name": "Created",
                        "namespace": "ns",
                    },
                )
                Border: "list[Model.Line]" = field(
                    default_factory=list,
                    metadata={
                        "type": "Element",
                        "name": "Border",
                        "namespace": "ns",
                    },
                )
            ''')
        # naming them through their packages needs the packages imported
        assert names.import_lines() == ["from lib import INTERLIS", "from lib import Model"]

    def test_a_nested_class_is_rendered_in_the_body_of_its_outer_class(self, lib_renderer):
        line = lib_renderer.layout.specs["lib.Model.Line"]
        names = lib_renderer.layout.names_in("lib.Model")
        # Line has nothing but its Segment, raw as the template writes it before black
        assert lib_renderer.render_class(line, names) == dedent("""\
            @dataclass
            class Line:

                @dataclass
                class Segment:
                    pass

            """)

    def test_an_enumeration_keeps_the_xtf_value_and_the_translations(self, lib_renderer):
        colour = lib_renderer.layout.specs["lib.Model.Colour"]
        names = lib_renderer.layout.names_in("lib.Model")
        # the enum template: no dataclass, each member a value with its translations
        assert lib_renderer.render_class(colour, names) == dedent('''\
            class Colour(str, Enum):
                red = "red", {
                    "fr": "rouge",
                }
                """The colour of roses."""

                def __new__(cls, value: str, translations: dict[str, str]):
                    # the value stays the plain XTF value, translations are attached to each member
                    member = str.__new__(cls, value)
                    member._value_ = value
                    member.translations = translations
                    return member
            ''')

    def test_a_plain_class_without_body_passes(self, lib_renderer):
        xml_date_time = lib_renderer.layout.specs["lib.INTERLIS.XmlDateTime"]
        names = lib_renderer.layout.names_in("lib.INTERLIS")
        assert lib_renderer.render_class(xml_date_time, names) == dedent("""\
            class XmlDateTime(str):
                pass
            """)

    @pytest.mark.parametrize(
        "source, imports",
        [
            (
                dedent("""\
                    class Name:
                        pass
                    """),
                [],
            ),
            (
                dedent("""\
                    @dataclass
                    class Name:
                        value: Any = field(default=None)
                    """),
                ["from dataclasses import dataclass, field", "from typing import Any"],
            ),
            # a name is found as a whole word only, `Enumeration` is no `Enum`
            (
                dedent("""\
                    class Enumeration:
                        pass
                    """),
                [],
            ),
        ],
    )
    def test_python_imports_of_what_the_source_uses(self, source, imports):
        assert SpecRenderer.python_imports(source) == imports

    def test_a_module_gets_its_docstring_imports_and_variables(
        self, lib_renderer, lib_modules
    ):
        source = lib_renderer.render_module(lib_modules["lib.Model"])
        assert source.startswith(
            dedent('''\
            """The model."""

            from dataclasses import dataclass
            from enum import Enum


            VERSION = "1"
            ''')
        )
        # the classes follow in the order of the specs
        assert source.index("class Line:") < source.index("class Colour(str, Enum):")

    def test_write_gives_a_library_which_compiles(self, lib_renderer, tmp_path):
        written = lib_renderer.write(tmp_path)
        assert sorted(path.relative_to(tmp_path) for path in written) == [
            Path("lib", "INTERLIS", "__init__.py"),
            Path("lib", "Model", "Topic.py"),
            Path("lib", "Model", "__init__.py"),
            Path("lib", "__init__.py"),
            # the converter list and the constraints come with every library
            Path("lib", "constraints.py"),
            Path("lib", "convertable_types.py"),
            Path("lib", "references.py"),
        ]
        # the files are written raw, without autoflake, isort and black, still they compile
        for path in written:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")

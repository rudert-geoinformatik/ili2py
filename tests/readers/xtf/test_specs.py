from dataclasses import MISSING

import pytest

from ili2py.readers.xtf.specs import ChoiceSpec, ClassSpec, FieldSpec, KeyExpression


class TestKeyExpression:
    def test_fill_writes_the_names_of_the_layout(self):
        # the runtime writes flat names, the rendered module local ones, the spec only keys
        expression = "list[{oereb.Geometry.Line} | {oereb.Geometry.Line.Segment}] | None"
        filled = KeyExpression.fill(expression, lambda key: key.replace(".", "_"))
        assert filled == "list[oereb_Geometry_Line | oereb_Geometry_Line_Segment] | None"

    def test_keys_finds_every_key(self):
        assert KeyExpression.keys("{a.B} | {a.C} | None") == ["a.B", "a.C"]
        # builtin names are no keys
        assert KeyExpression.keys("str | None") == []


class TestChoiceSpec:
    @pytest.mark.parametrize(
        "choices, union",
        [
            # without choices nothing is known about the value
            ([], "Any"),
            (
                [
                    ChoiceSpec("Line", "{m.Line}", "ns"),
                    ChoiceSpec("Surface", "{m.Surface}", "ns"),
                ],
                "{m.Line} | {m.Surface}",
            ),
        ],
    )
    def test_union(self, choices, union):
        assert ChoiceSpec.union(choices) == union


class TestFieldSpec:
    @staticmethod
    def nothing_to_evaluate(expression: str):
        # only the choices are evaluated, a field without choices must not ask
        pytest.fail(f"{expression} was evaluated")

    def test_metadata_of_an_attribute(self):
        # what xsdata needs and nothing more, interlis and geometric only if given
        bid = FieldSpec.attribute("bid", "BID")
        assert bid.metadata(evaluate=self.nothing_to_evaluate) == {
            "type": "Attribute",
            "name": "BID",
        }

    def test_metadata_of_an_element_carries_interlis_and_geometric(self):
        geometrie = FieldSpec.element(
            "Geometrie", "Geometrie", "{m.Polygon} | None", "ns", interlis={"oid": "M.T.C.G"}
        )
        geometrie.geometric = {"is_geometric": True, "polygon_like": True}
        assert geometrie.metadata(evaluate=self.nothing_to_evaluate) == {
            "type": "Element",
            "name": "Geometrie",
            "namespace": "ns",
            "interlis": {"oid": "M.T.C.G"},
            "geometric": {"is_geometric": True, "polygon_like": True},
        }

    def test_metadata_of_elements_evaluates_the_choices(self):
        elements = FieldSpec.elements(
            "elements",
            "list[Union[{m.A}, {m.B}]]",
            [ChoiceSpec("A", "{m.A}", "ns"), ChoiceSpec("B", "{m.B}", "ns")],
        )
        # the layout tells the class of a key, here the classes are int and str
        classes = {"{m.A}": int, "{m.B}": str}
        assert elements.metadata(evaluate=classes.get) == {
            "type": "Elements",
            "choices": (
                {"name": "A", "type": int, "namespace": "ns"},
                {"name": "B", "type": str, "namespace": "ns"},
            ),
        }

    @pytest.mark.parametrize(
        "multiple, required, default, default_factory",
        [
            # a single optional value
            (False, False, None, MISSING),
            # a list starts empty, each object its own
            (True, False, MISSING, list),
            # a required value has to be given
            (False, True, MISSING, MISSING),
        ],
    )
    def test_build_gives_the_default(self, multiple, required, default, default_factory):
        name_field = FieldSpec.element(
            "Name", "Name", "{m.Text} | None", "ns", multiple=multiple, required=required
        )
        name, annotation, dataclass_field = name_field.build(
            annotate=lambda expression: KeyExpression.fill(expression, lambda key: "m_Text"),
            evaluate=self.nothing_to_evaluate,
        )
        assert name == "Name"
        assert annotation == "m_Text | None"
        assert dataclass_field.default is default
        assert dataclass_field.default_factory is default_factory
        assert dataclass_field.metadata["name"] == "Name"


class TestClassSpec:
    def test_dependencies_are_bases_and_choices(self):
        basket = ClassSpec(
            key="m.T.TTOPIC",
            name="TTOPIC",
            bases=["{m.Base}", "ABC"],
            fields=[
                FieldSpec.elements(
                    "elements", "list[{m.T.A}]", [ChoiceSpec("A", "{m.T.A}", "ns")]
                ),
                FieldSpec.element("Name", "Name", "{m.Text} | None", "ns"),
            ],
        )
        # bases and choices are evaluated when the class is created, annotations later, so
        # m.Text is no dependency
        assert basket.dependencies() == ["m.Base", "m.T.A"]

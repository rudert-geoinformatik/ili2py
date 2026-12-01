from pathlib import Path

import pytest

from ili2py.writers.py.tree_layout import TreeLayout


@pytest.fixture
def lib_layout(lib_specs, lib_modules) -> TreeLayout:
    return TreeLayout("lib", {spec.key: spec for spec in lib_specs}, lib_modules)


class TestTreeLayout:
    def test_a_nested_class_lives_in_the_module_of_its_outer_class(self, lib_layout):
        assert lib_layout.module_of("lib.Model.Line.Segment") == "lib.Model"
        assert lib_layout.module_of("lib.Model.Topic.Parcel") == "lib.Model.Topic"

    def test_a_module_defines_its_top_level_classes_only(self, lib_layout):
        # Segment is rendered inside the body of Line, not on module level
        classes = lib_layout.classes_of("lib.Model")
        assert [spec.name for spec in classes] == ["Line", "Colour"]

    @pytest.mark.parametrize(
        "module_key, path",
        [
            # the library and the models are packages
            ("lib", Path("lib", "__init__.py")),
            ("lib.Model", Path("lib", "Model", "__init__.py")),
            # a topic is a module in the package of its model
            ("lib.Model.Topic", Path("lib", "Model", "Topic.py")),
            ("lib.references", Path("lib", "references.py")),
        ],
    )
    def test_path_of_a_module(self, lib_layout, module_key, path):
        assert lib_layout.path_of(module_key) == path


class TestModuleNames:
    @pytest.mark.parametrize(
        "module_key, key, body, name, imports",
        [
            # a class nested in the class body the expression is evaluated in, by its name
            ("lib.Model", "lib.Model.Line.Segment", "lib.Model.Line", "Segment", []),
            # a class of the same module by its path in the module
            ("lib.Model", "lib.Model.Line.Segment", None, "Line.Segment", []),
            # a class of a model (package) by the package
            (
                "lib.Model.Topic",
                "lib.Model.Line",
                None,
                "Model.Line",
                ["from lib import Model"],
            ),
            # a class of a topic (module) by an alias of its module path
            (
                "lib.Model",
                "lib.Model.Topic.Parcel",
                None,
                "Model_Topic_Parcel",
                ["from lib.Model.Topic import Parcel as Model_Topic_Parcel"],
            ),
            # a class of the modules of the library itself by its name
            (
                "lib.Model.Topic",
                "lib.references.BinBlBoxType",
                None,
                "BinBlBoxType",
                ["from lib.references import BinBlBoxType"],
            ),
        ],
    )
    def test_name_of(self, lib_layout, module_key, key, body, name, imports):
        names = lib_layout.names_in(module_key)
        assert names.name_of(key, body) == name
        # the module gets the imports the name needs
        assert names.import_lines() == imports

    def test_fill_writes_the_names_into_an_expression(self, lib_layout):
        names = lib_layout.names_in("lib.Model.Topic")
        filled = names.fill("list[{lib.Model.Line}] | {lib.INTERLIS.XmlDateTime}", None)
        assert filled == "list[Model.Line] | INTERLIS.XmlDateTime"
        # two packages, each imported once
        assert names.import_lines() == ["from lib import Model", "from lib import INTERLIS"]

    def test_an_import_is_collected_once(self, lib_layout):
        names = lib_layout.names_in("lib.Model.Topic")
        names.name_of("lib.Model.Line", None)
        names.name_of("lib.Model.Colour", None)
        # both live in the package Model, one import serves them
        assert names.import_lines() == ["from lib import Model"]

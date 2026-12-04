"""
How a line type declared inline names the coord type of its vertices. The IMD gives such a
type no package, it is the one of the class of its attribute. The model is a small one of
ili2py, see handwritten/StructureLine_V1/Readme.md.
"""

import os

import pytest

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.writers.py.python_structure import Class, Library


@pytest.fixture(scope="module")
def structure_line_library(resource_path_root) -> Library:
    # a POLYLINE inline in a structure of the model and one in a class of the topic, both over
    # the domain Coord2 of the model
    imd_path = os.path.join(
        resource_path_root, "handwritten/StructureLine_V1/StructureLine24_V1.imd"
    )
    metamodel = Imd16Reader().read(imd_path)
    index = Index(metamodel.datasection)
    return Library.from_imd(metamodel.datasection.ModelData, index, "line")


@pytest.fixture(scope="module")
def structure_line_classes(structure_line_library) -> dict[str, Class]:
    # the classes of the model and of its topic by name
    package = structure_line_library.packages[-1]
    classes = package.classes + [item for module in package.modules for item in module.classes]
    return {item.name: item for item in classes}


class TestLineTypePackage:
    @pytest.mark.parametrize(
        "class_name, coord_type",
        [
            # the structure is in the model, as the domain is: it goes by its name
            ("Line", "Coord2"),
            # the class is in the topic, the domain in the model: the tid stays, the topic
            # module resolves it through its import of the model
            ("Object", "StructureLine24_V1.Coord2"),
        ],
    )
    def test_the_coord_type_is_named_as_the_package_of_the_attribute_sees_it(
        self, structure_line_classes, class_name, coord_type
    ):
        geometry = next(
            item
            for item in structure_line_classes[class_name].attributes
            if item.name == "Geometry"
        )
        assert geometry.line_type.attribute.types == [coord_type]

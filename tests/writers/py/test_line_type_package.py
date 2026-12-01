import os

import pytest

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.writers.py.python_structure import Library


@pytest.fixture(scope="module")
def structure_line(resource_path_root) -> Library:
    # a POLYLINE inline in a structure of the model and one in a class of the topic, both over
    # the domain Coord2 of the model, see handwritten/StructureLine_V1/Readme.md
    metamodel = Imd16Reader().read(
        os.path.join(resource_path_root, "handwritten/StructureLine_V1/StructureLine24_V1.imd")
    )
    return Library.from_imd(
        metamodel.datasection.ModelData, Index(metamodel.datasection), "line"
    )


@pytest.mark.parametrize(
    "class_name, coord_type",
    [
        # the IMD gives the inline type no package, it is the structure's: that of the domain,
        # which goes by its name there
        ("Line", "Coord2"),
        # the class is in the topic, the domain in the model: the tid stays, the topic module
        # resolves it through its import of the model
        ("Object", "StructureLine24_V1.Coord2"),
    ],
)
def test_the_coord_type_of_an_inline_line_type_is_named_as_its_package_sees_it(
    structure_line, class_name, coord_type
):
    package = next(
        item for item in structure_line.packages if item.name == "StructureLine24_V1"
    )
    classes = package.classes + [item for module in package.modules for item in module.classes]
    definition = next(item for item in classes if item.name == class_name)
    geometry = next(item for item in definition.attributes if item.name == "Geometry")
    assert geometry.line_type.attribute.types == [coord_type]

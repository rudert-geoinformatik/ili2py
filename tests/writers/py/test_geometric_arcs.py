import os

import pytest

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.writers.py.python_structure import Library, Module
from ili2py.writers.py.render import create_python_classes


@pytest.fixture(scope="module")
def dmav_alles(resource_path_root) -> tuple[Library, Index]:
    metamodel = Imd16Reader().read(
        os.path.join(resource_path_root, "models/DMAVTYM_Alles_V1_1/DMAVTYM_Alles_V1_1.imd")
    )
    index = Index(metamodel.datasection)
    return Library.from_imd(metamodel.datasection.ModelData, index, "alles"), index


@pytest.fixture(scope="module")
def einzelobjekte(dmav_alles) -> Module:
    # the topic holds a line, a surface and a point, each in an attribute Geometrie
    library, _ = dmav_alles
    package = next(item for item in library.packages if item.name == "DMAV_Einzelobjekte_V1_1")
    return next(item for item in package.modules if item.name == "Einzelobjekte")


@pytest.fixture(scope="module")
def rendered_einzelobjekte(dmav_alles, tmp_path_factory) -> str:
    library, index = dmav_alles
    output_path = tmp_path_factory.mktemp("ili2py")
    create_python_classes(library, index, str(output_path), beautify=False)
    return (output_path / "alles" / "DMAV_Einzelobjekte_V1_1" / "Einzelobjekte.py").read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize(
    "class_name, arcs",
    [
        # the line type of Geometrie extends the domain GeometryCHLV95_V2.Line,
        # POLYLINE WITH (STRAIGHTS, ARCS), the arcs come from there and not from its own
        ("Linienelement", True),
        # its own SURFACE WITH (STRAIGHTS, ARCS)
        ("Flaechenelement", True),
        # a point has no line form at all
        ("Punktelement", False),
    ],
)
class TestGeometricArcs:
    def test_the_attribute_tells_its_arcs(self, einzelobjekte, class_name, arcs):
        einzelobjekt = next(item for item in einzelobjekte.classes if item.name == class_name)
        geometrie = next(item for item in einzelobjekt.attributes if item.name == "Geometrie")
        assert geometrie.geometric_arcs is arcs

    def test_the_rendered_field_tells_its_arcs(self, rendered_einzelobjekte, class_name, arcs):
        # the metadata of the field starts with its oid, the geometric dict is flat and the
        # last one in there
        field_metadata = rendered_einzelobjekte.split(
            f'"oid": "DMAV_Einzelobjekte_V1_1.Einzelobjekte.{class_name}.Geometrie"'
        )[1]
        geometric = field_metadata.split('"geometric": {')[1].split("}")[0]
        assert f'"arcs": {arcs},' in geometric

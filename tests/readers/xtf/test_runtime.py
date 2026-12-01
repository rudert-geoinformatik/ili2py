import io
import sys
from collections.abc import Iterator
from dataclasses import fields
from enum import Enum
from pathlib import Path

import pytest

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_23.xtf.spec_builder import Ili23SpecBuilder
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.readers.interlis_24.xtf.spec_builder import Ili24SpecBuilder
from ili2py.readers.xtf.access import CoordAccess
from ili2py.readers.xtf.runtime import RuntimeLibrary
from ili2py.readers.xtf.runtime_classes import RuntimeClassFactory
from ili2py.writers.py.python_structure import Library
from ili2py.writers.py.render import create_python_classes


@pytest.fixture
def unbuilt_library(waldreservate_imd) -> Iterator[RuntimeLibrary]:
    # a library of its own, the tests build, unload and break it
    library = RuntimeLibrary.from_imd(waldreservate_imd, "wald_unbuilt")
    yield library
    library.unload()


@pytest.fixture(scope="module")
def dmav_alles_library(resource_path_root) -> Iterator[RuntimeLibrary]:
    # DMAV_Einzelobjekte_V1_1 has a line, a surface and a point, each in an attribute Geometrie
    imd = Path(resource_path_root) / "models/DMAVTYM_Alles_V1_1/DMAVTYM_Alles_V1_1.imd"
    with RuntimeLibrary.from_imd(imd, "dmav") as library:
        yield library


class TestSpecBuilderChoice:
    @pytest.mark.parametrize(
        "ili_version, builder", [("2.3", Ili23SpecBuilder), ("2.4", Ili24SpecBuilder)]
    )
    def test_builder_of_the_version(self, ili_version, builder):
        assert RuntimeLibrary.spec_builder(ili_version) is builder

    def test_unknown_version(self):
        with pytest.raises(ValueError, match="'1.0' not supported"):
            RuntimeLibrary.spec_builder("1.0")


class TestRuntimeLibrary:
    def test_version_of_the_models(self, waldreservate_library, lebensraum_fisch_library):
        assert waldreservate_library.ili_version == "2.4"
        assert lebensraum_fisch_library.ili_version == "2.3"

    def test_every_spec_is_built_into_the_module(self, waldreservate_library):
        assert waldreservate_library.is_built
        assert sys.modules["ili2py_runtime_wald"] is waldreservate_library.module
        for key, built in waldreservate_library.classes.items():
            # the key is the python path in the rendered library, the class name its slug
            assert built.__name__ == RuntimeClassFactory.slug(key)
            assert built.__module__ == "ili2py_runtime_wald"
            assert getattr(waldreservate_library.module, built.__name__) is built

    def test_class_of_oid(self, waldreservate_library):
        prioritaet = waldreservate_library.class_of_oid(
            "SZ_Waldreservate_V3.Stammdaten.Prioritaet"
        )
        assert (
            prioritaet
            is waldreservate_library.classes["wald.SZ_Waldreservate_V3.Stammdaten.Prioritaet"]
        )

    def test_bases_mirror_extends(self, waldreservate_library):
        classes = waldreservate_library.classes
        prioritaet = classes["wald.SZ_Waldreservate_V3.Stammdaten.Prioritaet"]
        katalogeintrag = classes["wald.SZ_Waldreservate_V3.Stammdaten.Katalogeintrag"]
        # CLASS Prioritaet EXTENDS Katalogeintrag, the attributes come with the base
        assert issubclass(prioritaet, katalogeintrag)
        assert prioritaet(tid="p.1", Code="ja").Code == "ja"

    def test_fields_carry_the_xml_names(self, waldreservate_library):
        mcpfe_klasse = waldreservate_library.classes[
            "wald.SZ_Waldreservate_V3.Stammdaten.MCPFE_Klasse"
        ]
        symbol = mcpfe_klasse.__dataclass_fields__["Symbol"]
        assert symbol.metadata["type"] == "Element"
        assert symbol.metadata["name"] == "Symbol"
        assert (
            symbol.metadata["namespace"]
            == "http://www.interlis.ch/xtf/2.4/SZ_Waldreservate_V3"
        )
        assert (
            symbol.metadata["interlis"]["oid"]
            == "SZ_Waldreservate_V3.Stammdaten.MCPFE_Klasse.Symbol"
        )
        # BLACKBOX BINARY is the bytes class the converter is registered for
        assert symbol.type == "wald_references_BinBlBoxType | None"
        assert issubclass(waldreservate_library.bin_bl_box, bytes)

    def test_enumeration_values_are_the_xtf_values(self, waldreservate_library):
        boolean = waldreservate_library.classes["wald.INTERLIS.BOOLEAN"]
        assert issubclass(boolean, Enum)
        # the member is the plain XTF value, as a str it compares to what was read
        assert boolean("true") is boolean.TRUE
        assert boolean.TRUE == "true"
        assert boolean.TRUE.translations == {}

    def test_metadata_is_a_fresh_copy_on_every_call(self, waldreservate_library):
        waldreservat = waldreservate_library.classes[
            "wald.SZ_Waldreservate_V3.Fachdaten.Waldreservat"
        ]()
        assert (
            waldreservat.metadata["interlis"]["oid"]
            == "SZ_Waldreservate_V3.Fachdaten.Waldreservat"
        )
        # the rendered class writes a literal, changing what one call gave must not leak
        waldreservat.metadata["interlis"]["oid"] = "changed"
        assert (
            waldreservat.metadata["interlis"]["oid"]
            == "SZ_Waldreservate_V3.Fachdaten.Waldreservat"
        )

    def test_attribute_values_property_gives_the_values_of_the_object(
        self, waldreservate_library
    ):
        gebiet_class = waldreservate_library.classes[
            "wald.SZ_Waldreservate_V3.Fachdaten.Gebiet"
        ]
        polygon_class = waldreservate_library.classes["wald.SZ_Waldreservate_V3.Polygon"]
        # without geometry the attribute is still listed, with its value None
        assert gebiet_class().geom_polygon_like_attribute_values == [("Geometrie", None)]
        polygon = polygon_class()
        assert gebiet_class(Geometrie=polygon).geom_polygon_like_attribute_values == [
            ("Geometrie", polygon)
        ]

    def test_geometry_classes_offer_the_access(self, waldreservate_library):
        classes = waldreservate_library.classes
        punkt = classes["wald.SZ_Waldreservate_V3.Punkt"](
            coord=classes["wald.SZ_Waldreservate_V3.PunktType"](c1=2690000.0, c2=1210000.0)
        )
        assert isinstance(punkt, CoordAccess)
        assert punkt.coordinates == (2690000.0, 1210000.0)


class TestGeometricMetadata:
    @pytest.mark.parametrize(
        "class_name, arcs",
        [
            # the line type extends the domain GeometryCHLV95_V2.Line, which allows arcs
            ("Linienelement", True),
            # its own SURFACE WITH (STRAIGHTS, ARCS)
            ("Flaechenelement", True),
            # a point has no line form at all
            ("Punktelement", False),
        ],
    )
    def test_the_field_tells_its_arcs(self, dmav_alles_library, class_name, arcs):
        # the same flag the rendered classes write, so both tell the same
        einzelobjekt = dmav_alles_library.class_of_oid(
            f"DMAV_Einzelobjekte_V1_1.Einzelobjekte.{class_name}"
        )
        geometrie = einzelobjekt.__dataclass_fields__["Geometrie"]
        assert geometrie.metadata["geometric"]["arcs"] is arcs


class TestReadAndWrite:
    def test_a_line_type_inline_in_a_structure_of_the_model_builds(self, resource_path_root):
        # the vertices of its segment are of a coord type of the model too, which the module
        # of the model knows by its name only
        imd = Path(resource_path_root) / "handwritten/StructureLine_V1/StructureLine24_V1.imd"
        with RuntimeLibrary.from_imd(imd, "structure_line") as library:
            segment = library.classes[
                "structure_line.StructureLine24_V1.Line.LineGeometryLineType.Segment"
            ]
            (vertices,) = fields(segment)
            assert (
                vertices.metadata["choices"][0]["type"]
                is library.classes["structure_line.StructureLine24_V1.Coord2Type"]
            )

    def test_read(self, waldreservate_library, waldreservate_transfer):
        assert isinstance(waldreservate_transfer, waldreservate_library.transfer)
        stammdaten, transfermetadaten = waldreservate_transfer.datasection.baskets
        assert stammdaten.bid == "stammdaten"
        prioritaet, mcpfe_klasse = stammdaten.elements
        assert prioritaet.tid == "prioritaet.1"
        assert prioritaet.Name == "ja, hauptsächlich"
        # the INTEGER is read as int, not as the text of the XTF
        assert prioritaet.SortierNr == 1
        # the BLACKBOX BINARY is decoded from base64
        assert mcpfe_klasse.Symbol == b"ili2py"
        datenbestand = transfermetadaten.elements[0]
        assert datenbestand.rDatenbestandSingleton.ref == "datenbestand.1"

    def test_written_transfer_reads_the_same(
        self, waldreservate_library, waldreservate_transfer
    ):
        out = io.StringIO()
        waldreservate_library.write(waldreservate_transfer, out)
        # we read what was written and expect the very same objects
        reread = waldreservate_library.read(io.BytesIO(out.getvalue().encode()))
        assert reread == waldreservate_transfer
        # the BLACKBOX BINARY went out as base64 again
        assert ":Symbol>aWxpMnB5</" in out.getvalue()


class TestRender:
    def test_a_runtime_class_renders_as_the_rendered_library_has_it(
        self, waldreservate_imd, waldreservate_library, tmp_path
    ):
        # we render the library of the same IMD and name as `ili2py python-classes` does it,
        # raw without autoflake, isort and black
        metamodel = Imd16Reader().read(str(waldreservate_imd))
        index = Index(metamodel.datasection)
        library = Library.from_imd(metamodel.datasection.ModelData, index, "wald")
        create_python_classes(library, index, str(tmp_path), beautify=False)

        # the runtime class carries the spec it is built of
        key = "wald.SZ_Waldreservate_V3.Fachdaten.Gebiet"
        gebiet = waldreservate_library.classes[key]
        assert gebiet.__ili2py_spec__ is waldreservate_library.specs[key]
        # rendered from it, it is the very class the topic module of the library holds
        topic_module = tmp_path / "wald" / "SZ_Waldreservate_V3" / "Fachdaten.py"
        assert waldreservate_library.render(gebiet) in topic_module.read_text(encoding="utf-8")


class TestBuildLifecycle:
    def test_nothing_is_built_before_asked(self, unbuilt_library):
        assert not unbuilt_library.is_built
        assert "ili2py_runtime_wald_unbuilt" not in sys.modules

    def test_transfer_builds_on_demand(self, unbuilt_library):
        transfer = unbuilt_library.transfer
        assert unbuilt_library.is_built
        assert transfer is unbuilt_library.classes["wald_unbuilt.xtf_opening.Transfer"]

    def test_context_manager_registers_and_unloads(self, unbuilt_library):
        with unbuilt_library as library:
            assert sys.modules["ili2py_runtime_wald_unbuilt"] is library.module
            transfer = library.transfer
        assert "ili2py_runtime_wald_unbuilt" not in sys.modules

        # building again registers the same classes, nothing is created twice
        unbuilt_library.build()
        assert sys.modules["ili2py_runtime_wald_unbuilt"] is unbuilt_library.module
        assert unbuilt_library.transfer is transfer

    def test_a_second_library_of_the_same_name_is_refused(
        self, waldreservate_imd, unbuilt_library
    ):
        unbuilt_library.build()
        with pytest.raises(ImportError, match="'ili2py_runtime_wald_unbuilt' is imported"):
            RuntimeLibrary.from_imd(waldreservate_imd, "wald_unbuilt").build()
        # the first one stays registered
        assert sys.modules["ili2py_runtime_wald_unbuilt"] is unbuilt_library.module

    def test_a_failed_build_leaves_nothing_behind(self, unbuilt_library):
        # we let Katalogeintrag extend itself, building it can never end
        key = "wald_unbuilt.SZ_Waldreservate_V3.Stammdaten.Katalogeintrag"
        unbuilt_library.specs[key].bases = [f"{{{key}}}"]
        failed_module = unbuilt_library.module
        with pytest.raises(RecursionError, match=f"{key} depends on itself"):
            unbuilt_library.build()
        # neither the module nor the classes built so far stay
        assert "ili2py_runtime_wald_unbuilt" not in sys.modules
        assert unbuilt_library.classes == {}
        assert unbuilt_library.module is not failed_module

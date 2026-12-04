"""
The runtime classes (readers/xtf/runtime.py) have a structure of their own, but they have to
read and write the same XTF as the rendered classes (writers/py/render.py): the XTF of a model
is read with both and written again, the results have to be equal.
"""

import io
from pathlib import Path

import pytest

from ili2py.readers.xtf.runtime import RuntimeLibrary
from ili2py.readers.xtf.runtime_classes import RuntimeClassFactory
from ili2py.readers.xtf.xsdata_backend import XsdataBackend

from .helpers import find_xtf, generate_library, imported_library, xtf_header

# generating the library of a model takes seconds, `make test` leaves these out
pytestmark = pytest.mark.slow


@pytest.fixture
def backend(parser_config, serializer_config) -> XsdataBackend:
    return XsdataBackend(parser_config=parser_config, serializer_config=serializer_config)


@pytest.fixture
def lebensraum_fisch_imd(resource_path_root) -> Path:
    # a small INTERLIS 2.3 model
    return (
        Path(resource_path_root) / "models/SZ_Lebensraum_Fisch_V2/SZ_Lebensraum_Fisch_V2.imd"
    )


class TestRuntimeXtf:
    @pytest.mark.parametrize(
        "imd_path",
        [
            # 2.3
            "models/SZ_Lebensraum_Fisch_V2/SZ_Lebensraum_Fisch_V2.imd",
            "models/OeREBKRMtrsfr_V2_0/OeREBKRMtrsfr_V2_0.imd",
            "models/Nutzungsplanung_V1_2/Nutzungsplanung_V1_2.imd",
            "models/Richtplan_erneuerbare_Energien_V1_0/PlanDirecteurEnergiesRenouvelables_V1.imd",
            "models/Leitungskataster/SIA405_LKMap_2015_2_d-20180427.imd",
            "handwritten/Blackbox_V1/Blackbox23_V1.imd",
            "handwritten/Ring23_V1/Ring23_V1.imd",
            "handwritten/Associations_V1/Assoc23_V1.imd",
            "handwritten/Views_V1/Views23_V1.imd",
            # 2.4
            "models/SZ_Waldreservate_V3/SZ_Waldreservate_V3.imd",
            "models/DMAVTYM_Alles_V1_1/DMAVTYM_Alles_V1_1.imd",
            "models/IncrementalTransfer/DataTest1.imd",
            "models/Hazard_Mapping_V1_3/Hazard_Mapping_V1_3.imd",
            "handwritten/Blackbox_V1/Blackbox24_V1.imd",
            "handwritten/Associations_V1/Assoc24_V1.imd",
            "handwritten/EnumExtension_V1/Colour24_V1.imd",
            "handwritten/Views_V1/Views24_V1.imd",
            "handwritten/StructureLine_V1/StructureLine24_V1.imd",
        ],
    )
    def test_runtime_writes_what_rendered_writes(
        self, resource_path_root, tmp_path, backend, imd_path
    ):
        # we read the XTF of the model with the rendered classes and write it again
        imd = Path(resource_path_root) / imd_path
        rendered = generate_library(imd, tmp_path / "generated")
        xtf = find_xtf(rendered.name, rendered.models, imd.parent, tmp_path / "data")
        ns_map = xtf_header(xtf).ns_map()
        with imported_library(rendered) as xtf_opening:
            rendered_out = io.StringIO()
            backend.write(backend.read(xtf, xtf_opening.Transfer), rendered_out, ns_map)

        # the runtime classes read the same XTF into their own transfer
        with RuntimeLibrary.from_imd(imd) as runtime:
            transfer = runtime.read(xtf, backend)
            assert isinstance(transfer, runtime.transfer)
            assert transfer.datasection.baskets
            # and write exactly what the rendered classes wrote
            runtime_out = io.StringIO()
            runtime.write(transfer, runtime_out, ns_map=ns_map, backend=backend)
            assert runtime_out.getvalue() == rendered_out.getvalue()

    def test_registry(self, lebensraum_fisch_imd):
        with RuntimeLibrary.from_imd(lebensraum_fisch_imd, "runtime_registry") as runtime:
            for key, built in runtime.classes.items():
                # the key is the python path in the rendered library, the name its slug
                assert built.__name__ == RuntimeClassFactory.slug(key)
                assert getattr(runtime.module, built.__name__) is built
            tid = "SZ_Lebensraum_Fisch_V2.Metadaten.Datenstand"
            datenstand = runtime.classes[f"runtime_registry.{tid}"]
            assert datenstand.Meta.name == tid
            assert runtime.class_of_oid(tid) is datenstand
            # a second library of the same name can not be registered next to it
            with pytest.raises(ImportError):
                RuntimeLibrary.from_imd(lebensraum_fisch_imd, "runtime_registry").build()

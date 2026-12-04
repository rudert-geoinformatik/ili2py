import importlib
import os
import sys
import typing
from pathlib import Path

import autoflake
import black
import pytest

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.writers.py.python_structure import Library
from ili2py.writers.py.render import create_python_classes


class TestWritePython:
    @pytest.mark.parametrize(
        "imd_path",
        [
            # a fast selection for `make test`: 2.3, 2.4, arcs and an abstract 2.4 model
            "models/SZ_Lebensraum_Fisch_V2/SZ_Lebensraum_Fisch_V2.imd",
            "models/SZ_Waldreservate_V3/SZ_Waldreservate_V3.imd",
            "models/modelbaker/hasarcs.imd",
            "models/refhb24/AbstractSymbology.imd",
            # the small models of ili2py: blackboxes, rings, associations, enumerations, views,
            # a line type inline in a structure
            "handwritten/Blackbox_V1/Blackbox23_V1.imd",
            "handwritten/Blackbox_V1/Blackbox24_V1.imd",
            "handwritten/Ring23_V1/Ring23_V1.imd",
            "handwritten/Associations_V1/Assoc23_V1.imd",
            "handwritten/Associations_V1/Assoc24_V1.imd",
            "handwritten/EnumExtension_V1/Colour24_V1.imd",
            "handwritten/Views_V1/Views23_V1.imd",
            "handwritten/Views_V1/Views24_V1.imd",
            "handwritten/StructureLine_V1/StructureLine24_V1.imd",
            # all other models, `make test-slow`
            pytest.param(
                "models/Planerischer_Gewaesserschutz_V1_2/PlanerischerGewaesserschutz_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Kataster_belasteter_Standorte_V1_5/KbS_V1_5.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Nutzungsplanung_V1_2/Nutzungsplanung_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Revitalisierungen_Fliessgewaesser_V1_2/Revitalisierung_Fliessgewaesser_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Waldreservate_V2_0/Waldreservate_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Elektrische_Anlagen_Nennspannung_36kV_V1_0/ElektrischeAnlagenNennspannungUeber36kV_V1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/LWB_Bewirtschaftungseinheiten_V3_0/LWB_Bewirtschaftungseinheiten_V3_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Wildruhezonen_V2_1_1/Wildruhezonen_V2_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/LWB_Biodiversitaetsfoerderflaechen_Qualitaet_II_und_Vernetzung_V2_0/LWB_Biodiversitaetsfoerderflaechen_Qualitaet_II_und_Vernetzung_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Naturereigniskataster_V1_0/Naturereigniskataster_MGDM_V1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Grundwasservorkommen_V2_0/Grundwasservorkommen_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Laermempfindlichkeitsstufen_V1_2/Laermempfindlichkeitsstufen_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/LWB_Perimeter_Terrassenreben_V2_0/LWB_Perimeter_Terrassenreben_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/SIA405_Abwasser_2015_2_d-20180417/SIA405_Abwasser_2015_2_d-20180417.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/SIA405_Abwasser_3D_2015_2_d-20211020/SIA405_Abwasser_3D_2015_2_d-20211020.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Statische_Waldgrenzen_v1_2/Waldgrenzen_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/SZ_Waldfeststellungen_V2/SZ_Waldfeststellungen_V2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Revitalisierung_Seeufer_V1_2/Revitalisierung_Seen_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Gewaesserraum_V1_1/Gewaesserraum_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Gewaesserraum_V1_1/Gewaesserraum_LegendeEintrag_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/SupplySecurity_RuledAreas_V1_2/SupplySecurity_RuledAreas_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Richtplan_erneuerbare_Energien_V1_0/RichtplanungErneuerbareEnergien_V1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/SO_AFU_ABBAUSTELLEN_Publikation_20221103/SO_AFU_ABBAUSTELLEN_Publikation_20221103.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Waldreservate_V1_1/Waldreservate_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Leitungskataster/SIA405_LKMap_2015_2_d-20180427.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Inventar_Wasserentnahmen_V1_1/InventarWasserentnahmen_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Sanierung_Wasserkraft_V1_2/SanierungWasserkraft_V1_2.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Fruchtfolgeflaechen_V1/Fruchtfolgeflaechen_V1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/LWB_Bewirtschaftungseinheiten_V2_0/LWB_Bewirtschaftungseinheiten_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Hazard_Mapping_V1_3/Hazard_Mapping_V1_3.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/SIA405_LKMap_3D_2015_2_d-20180427/SIA405_LKMap_3D_2015_2_d-20180427.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/LWB_Nutzungsflaechen_V3_0/LWB_Nutzungsflaechen_V3_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/LWB_Nutzungsflaechen_V2_0/LWB_Nutzungsflaechen_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/OeREBKRMtrsfr_V2_0/OeREBKRMtrsfr_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Holznutzungsbewilligung_V1/Holznutzungsbewilligung_V1_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/DMAVTYM_Alles_V1_0/DMAVTYM_Alles_V1_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/DMAVTYM_Alles_V1_1/DMAVTYM_Alles_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/DMAVTYM_Tous_V1_0/DMAVTYM_Tous_V1_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/DMAVTYM_Tous_V1_1/DMAVTYM_Tous_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/DMAVTYM_Tutti_V1_1/DMAVTYM_Tutti_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Planungszonen_v1_1/Planungszonen_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/SIA405_Wasser_2015_2_d-20181005/SIA405_Wasser_2015_2_d-20181005.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/LWB_Perimeter_LandwirtschaftlicheNutzflaeche_Soemmerung_V2_0/LWB_Perimeter_LandwirtschaftlicheNutzflaeche_Soemmerung_V2_0.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Kantonale_Ausnahmetransportrouten_V1_0/ExceptionalLoadsRoute_V1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/Rodungen_Rodungsersatz_V1_1/Rodungen_V1_1.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/modelbaker/noarcs.imd",
                marks=pytest.mark.slow,
            ),
            pytest.param(
                "models/modelbaker/Staedtische_Ortsplanung_V1_1.imd",
                marks=pytest.mark.slow,
            ),
        ],
    )
    def test_writing(self, resource_path_root, tmp_path, imd_path):
        reader = Imd16Reader()
        metamodel = reader.read(os.path.join(resource_path_root, imd_path))
        index = Index(metamodel.datasection)
        library_name = index.types_bucket["Model"][-1].name
        library = Library.from_imd(metamodel.datasection.ModelData, index, library_name)
        create_python_classes(library, index, str(tmp_path))
        assert (tmp_path / library_name).is_dir()

        # the library holds the classes and types only, it does not depend on ili2py or a
        # library to parse or serialize XML, reading and writing XTF is part of ili2py
        # (`readers.xtf.xsdata_backend`)
        for module_path in Path(tmp_path, library_name).rglob("*.py"):
            source = module_path.read_text(encoding="utf-8")
            for dependency in ["ili2py", "xsdata", "lxml"]:
                assert f"from {dependency}" not in source, module_path
                assert f"import {dependency}" not in source, module_path

    def test_the_files_are_cleaned_and_formatted(self, resource_path_root, tmp_path):
        # a small 2.3 model with arcs, the files are beautified one by one
        metamodel = Imd16Reader().read(
            os.path.join(resource_path_root, "models/modelbaker/hasarcs.imd")
        )
        index = Index(metamodel.datasection)
        library_name = index.types_bucket["Model"][-1].name
        library = Library.from_imd(metamodel.datasection.ModelData, index, library_name)
        create_python_classes(library, index, str(tmp_path))

        # autoflake and black ran on every file, running them again changes nothing (isort
        # sorts for 88 columns, black wraps the long imports again for 79, so isort would not
        # agree with the result)
        for module_path in Path(tmp_path, library_name).rglob("*.py"):
            source = module_path.read_text(encoding="utf-8")
            assert autoflake.fix_code(source, remove_all_unused_imports=True) == source
            assert black.format_str(source, mode=black.FileMode(line_length=79)) == source

    @pytest.mark.parametrize(
        "imd_path",
        [
            # the small models of ili2py, their type hints resolve: an embedded association
            # as type of its role, an enumeration next to its ALL OF tree, the views of a
            # VIEW TOPIC in its basket, the coord type of a line type inline in a structure
            "handwritten/Associations_V1/Assoc23_V1.imd",
            "handwritten/Associations_V1/Assoc24_V1.imd",
            "handwritten/EnumExtension_V1/Colour24_V1.imd",
            "handwritten/Views_V1/Views23_V1.imd",
            "handwritten/Views_V1/Views24_V1.imd",
            "handwritten/StructureLine_V1/StructureLine24_V1.imd",
            # baskets of VIEW TOPICs list their views, the transferable ones are rendered as
            # classes (NameError when they were not)
            pytest.param(
                "models/SIA405_Abwasser_3D_2015_2_d-20211020/SIA405_Abwasser_3D_2015_2_d-20211020.imd",
                marks=pytest.mark.slow,
            ),
            # a domain and an attribute type both ALL OF the same enumeration
            # (unresolvable type)
            pytest.param(
                "models/SIA405_Wasser_2015_2_d-20181005/SIA405_Wasser_2015_2_d-20181005.imd",
                marks=pytest.mark.slow,
            ),
        ],
    )
    def test_importing(self, resource_path_root, tmp_path, imd_path):
        reader = Imd16Reader()
        metamodel = reader.read(os.path.join(resource_path_root, imd_path))
        index = Index(metamodel.datasection)
        library_name = index.types_bucket["Model"][-1].name
        library = Library.from_imd(metamodel.datasection.ModelData, index, library_name)
        create_python_classes(library, index, str(tmp_path))

        # the rendered library can be imported and the type hints of all its classes resolve
        sys.path.insert(0, str(tmp_path))
        try:
            importlib.import_module(f"{library_name}.xtf_opening")
            for module_name, module in list(sys.modules.items()):
                if module_name != library_name and not module_name.startswith(
                    f"{library_name}."
                ):
                    continue
                for item in vars(module).values():
                    if isinstance(item, type) and item.__module__ == module_name:
                        typing.get_type_hints(item)
        finally:
            # parametrized runs render other libraries, nothing of this one may stay behind
            sys.path.remove(str(tmp_path))
            for module_name in list(sys.modules):
                if module_name == library_name or module_name.startswith(f"{library_name}."):
                    del sys.modules[module_name]
            importlib.invalidate_caches()

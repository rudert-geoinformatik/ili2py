import pytest

from ili2py.readers.interlis_23.xtf.spec_builder import Ili23SpecBuilder
from ili2py.readers.interlis_24.xtf.spec_builder import Ili24SpecBuilder


class TestBuilds:
    @pytest.mark.parametrize(
        "builder, ili_version, builds",
        [
            (Ili23SpecBuilder, "2.3", True),
            (Ili23SpecBuilder, "2.4", False),
            (Ili24SpecBuilder, "2.4", True),
            (Ili24SpecBuilder, "2.3", False),
        ],
    )
    def test_builds_its_version_only(self, builder, ili_version, builds):
        assert builder.builds(ili_version) is builds


class TestKeys:
    def test_keys_of_the_transfer_classes(
        self, waldreservate_library, lebensraum_fisch_library
    ):
        # the root element is the same in both versions, BLACKBOX BINARY is named differently
        assert waldreservate_library.builder.transfer == "wald.xtf_opening.Transfer"
        assert waldreservate_library.builder.bin_bl_box == "wald.references.BinBlBoxType"
        assert lebensraum_fisch_library.builder.transfer == "fisch.xtf_opening.Transfer"
        assert lebensraum_fisch_library.builder.bin_bl_box == "fisch.references.BinBlBox"


class TestClassSpec:
    def test_extends_is_a_base_by_key(self, waldreservate_library):
        prioritaet = waldreservate_library.specs[
            "wald.SZ_Waldreservate_V3.Stammdaten.Prioritaet"
        ]
        assert prioritaet.oid == "SZ_Waldreservate_V3.Stammdaten.Prioritaet"
        assert prioritaet.bases == ["{wald.SZ_Waldreservate_V3.Stammdaten.Katalogeintrag}"]

    def test_abstract_class_is_an_abc(self, waldreservate_library):
        katalogeintrag = waldreservate_library.specs[
            "wald.SZ_Waldreservate_V3.Stammdaten.Katalogeintrag"
        ]
        assert katalogeintrag.bases == ["ABC"]

    def test_coord_type_offers_the_axes(self, waldreservate_library):
        punkt_type = waldreservate_library.specs["wald.SZ_Waldreservate_V3.PunktType"]
        assert punkt_type.access == "axes"
        assert punkt_type.class_variables == {
            "axes": ("c1", "c2"),
            "coord_type": "SZ_Waldreservate_V3.Punkt",
        }
        # the arc vertex is a vertex with intermediate point and radius
        punkt_arc_type = waldreservate_library.specs["wald.SZ_Waldreservate_V3.PunktARCType"]
        assert punkt_arc_type.access == "arc"
        assert punkt_arc_type.bases == ["{wald.SZ_Waldreservate_V3.PunktType}"]


class TestBasketSpec:
    def test_2_4_basket_is_named_by_the_topic_only(self, waldreservate_library):
        fachdaten = waldreservate_library.specs[
            "wald.SZ_Waldreservate_V3.Fachdaten.FachdatenTOPIC"
        ]
        # the XML element is <SZ_Waldreservate_V3:Fachdaten>, the model is the namespace
        assert fachdaten.meta == {"name": "Fachdaten"}

    def test_2_3_basket_is_named_by_the_qualified_topic(self, lebensraum_fisch_library):
        metadaten = lebensraum_fisch_library.specs[
            "fisch.SZ_Lebensraum_Fisch_V2.Metadaten.MetadatenTOPIC"
        ]
        assert metadaten.meta == {"name": "SZ_Lebensraum_Fisch_V2.Metadaten"}

    def test_basket_knows_its_topic_by_the_interlis_name(self, waldreservate_library):
        fachdaten = waldreservate_library.specs[
            "wald.SZ_Waldreservate_V3.Fachdaten.FachdatenTOPIC"
        ]
        (metadata,) = fachdaten.properties
        assert metadata.name == "metadata"
        # a topic is a SubModel in IlisMeta16
        assert metadata.value == {
            "interlis": {
                "oid": "SZ_Waldreservate_V3.Fachdaten",
                "kind": "SubModel",
                "meta_attributes": {},
                "translations": {},
            }
        }

    def test_basket_choices_are_the_classes_of_the_topic(self, waldreservate_library):
        stammdaten = waldreservate_library.specs[
            "wald.SZ_Waldreservate_V3.Stammdaten.StammdatenTOPIC"
        ]
        elements = stammdaten.fields[0]
        assert elements.name == "elements"
        # Katalogeintrag is ABSTRACT, it can not be in the basket
        assert [choice.tag for choice in elements.choices] == [
            "Prioritaet",
            "Reservatstyp",
            "Rechtsstatus",
            "Schutzziel",
            "MCPFE_Klasse",
        ]

import os

import pytest

from ili2py.mappers.helpers import Index, TranslatedModel
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader


def read_index(resource_path_root, imd_path) -> Index:
    reader = Imd16Reader()
    metamodel = reader.read(os.path.join(resource_path_root, imd_path))
    return Index(metamodel.datasection)


def test_translated_models_single(resource_path_root):
    index = read_index(
        resource_path_root,
        "models/Richtplan_erneuerbare_Energien_V1_0/PlanDirecteurEnergiesRenouvelables_V1.imd",
    )
    assert index.translated_models == {
        "RichtplanungErneuerbareEnergien_V1": [
            TranslatedModel(
                name="PlanDirecteurEnergiesRenouvelables_V1",
                language="fr",
                original="RichtplanungErneuerbareEnergien_V1",
                original_language="de",
            )
        ]
    }
    # the translation of the model name is kept like the one of every other element
    assert index.model_translations["RichtplanungErneuerbareEnergien_V1"] == {
        "fr": "PlanDirecteurEnergiesRenouvelables_V1"
    }
    assert index.model_translations["RichtplanungErneuerbareEnergien_V1.Objekte"] == {
        "fr": "Objets"
    }
    assert index.model_translations[
        "RichtplanungErneuerbareEnergien_V1.Objektart.TOP.Ausgangslage"
    ] == {"fr": "Donnees_de_base"}


def test_translated_models_imported(resource_path_root):
    # DMAVTYM_Tous_V1_1 is a translation and imports translated models only, every one of
    # them has its own ModelTranslation basket
    index = read_index(resource_path_root, "models/DMAVTYM_Tous_V1_1/DMAVTYM_Tous_V1_1.imd")
    assert len(index.translated_models) == 20
    assert index.translated_models["DMAVTYM_Geometrie_V1_0"] == [
        TranslatedModel(
            name="DMAVTYM_Geometrie_FR_V1_0",
            language="fr",
            original="DMAVTYM_Geometrie_V1_0",
            original_language="de",
        )
    ]
    # DMAVTYM_Tous_V1_1.ili declares MODEL DMAVTYM_Tous_V1_1 (de) instead of (fr), the
    # index takes the language as it is
    assert index.translated_models["DMAVTYM_Alles_V1_1"] == [
        TranslatedModel(
            name="DMAVTYM_Tous_V1_1",
            language="de",
            original="DMAVTYM_Alles_V1_1",
            original_language="de",
        )
    ]
    # untranslated imports are not in there
    assert "INTERLIS" not in index.translated_models
    assert "GeometryCHLV95_V2" not in index.translated_models


def test_translated_models_none(resource_path_root):
    index = read_index(
        resource_path_root,
        "models/Richtplan_erneuerbare_Energien_V1_0/RichtplanungErneuerbareEnergien_V1.imd",
    )
    assert index.translated_models == {}
    assert index.model_translations == {}


@pytest.mark.parametrize(
    "name, original",
    [
        ("PlanDirecteurEnergiesRenouvelables_V1", "RichtplanungErneuerbareEnergien_V1"),
        ("RichtplanungErneuerbareEnergien_V1", None),
        ("Unknown", None),
    ],
)
def test_translated_model(resource_path_root, name, original):
    index = read_index(
        resource_path_root,
        "models/Richtplan_erneuerbare_Energien_V1_0/PlanDirecteurEnergiesRenouvelables_V1.imd",
    )
    translated = index.translated_model(name)
    assert (translated.original if translated else None) == original


@pytest.fixture(scope="module")
def colour_index(resource_path_root) -> Index:
    # Colour = (red, green, blue), Shade EXTENDS Colour, Tone EXTENDS Shade, AnyTone = ALL OF Tone
    return read_index(resource_path_root, "handwritten/EnumExtension_V1/Colour24_V1.imd")


class TestEnumNodePaths:
    @pytest.mark.parametrize(
        "enum_type_tid, values",
        [
            ("Colour24_V1.Colour", ["red", "green", "blue"]),
            # the IMD lists only the refined nodes, the other values come from the base
            (
                "Colour24_V1.Shade",
                ["red", "red.dark", "red.light", "green", "blue", "blue.navy"],
            ),
            # two levels deep: Tone refines red.dark of Shade, red.light stays
            (
                "Colour24_V1.Tone",
                [
                    "red",
                    "red.dark",
                    "red.dark.deep",
                    "red.dark.dim",
                    "red.light",
                    "green",
                    "blue",
                    "blue.navy",
                ],
            ),
        ],
    )
    def test_values_of_an_extended_enumeration(self, colour_index, enum_type_tid, values):
        # every node of the tree in the order of the enumeration, the leaves are the paths
        # no other one continues
        paths = colour_index.enum_node_paths(enum_type_tid)
        assert [colour_index.enum_value_of(path) for path in paths] == values

    def test_a_path_names_the_nodes(self, colour_index):
        paths = colour_index.enum_node_paths("Colour24_V1.Shade")
        # the refinement is a node of the extension, the value kept is one of the base
        assert paths[1] == ("Colour24_V1.Shade.TOP.red", "Colour24_V1.Shade.TOP.red.dark")
        assert paths[3] == ("Colour24_V1.Colour.TOP.green",)


class TestInheritsOid:
    @pytest.mark.parametrize(
        "class_tid, inherits",
        [
            # Katalogeintrag defines OID AS INTERLIS.UUIDOID itself
            ("SZ_Lebensraum_Fisch_V2.Stammdaten.Katalogeintrag", False),
            # Lebensraumeignung extends it, the IMD has no OID at the extension
            ("SZ_Lebensraum_Fisch_V2.Stammdaten.Lebensraumeignung", True),
        ],
    )
    def test_an_extension_inherits_the_oid(self, resource_path_root, class_tid, inherits):
        index = read_index(
            resource_path_root, "models/SZ_Lebensraum_Fisch_V2/SZ_Lebensraum_Fisch_V2.imd"
        )
        assert index.inherits_oid(class_tid) is inherits


class TestTransferOrder:
    def test_roles_come_before_the_attributes_of_an_association(self, resource_path_root):
        index = read_index(resource_path_root, "handwritten/Associations_V1/Assoc23_V1.imd")
        positions = index.transfer_order("Assoc23_V1.Links.Ownership")
        # ili2c transfers the roles first, then the attribute Share
        assert sorted(positions, key=positions.get) == [
            "Assoc23_V1.Links.Ownership.Owner",
            "Assoc23_V1.Links.Ownership.Building",
            "Assoc23_V1.Links.Ownership.Share",
        ]

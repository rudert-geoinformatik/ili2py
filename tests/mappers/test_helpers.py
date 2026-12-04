import os

import pytest

from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    TransferElement,
    TransferElementTypeTransferClass,
    TransferElementTypeTransferElement,
)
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
            # Tint refines red.light of Shade, red.dark keeps its place before it (#103)
            (
                "Colour24_V1.Tint",
                [
                    "red",
                    "red.dark",
                    "red.light",
                    "red.light.pale",
                    "red.light.bright",
                    "green",
                    "blue",
                    "blue.navy",
                ],
            ),
            # Mix adds to the sub enumeration of red and to the top, after the base values
            (
                "Colour24_V1.Mix",
                [
                    "red",
                    "red.dark",
                    "red.light",
                    "red.medium",
                    "green",
                    "blue",
                    "blue.navy",
                    "yellow",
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

    def test_the_positions_are_numbers(self, resource_path_root):
        index = read_index(
            resource_path_root,
            "models/Laermempfindlichkeitsstufen_V1_2/Laermempfindlichkeitsstufen_V1_2.imd",
        )
        positions = index.transfer_order("CoordSys.CoordsysTopic.BidirectGeoCartesian3D")
        # NewScale is the tenth element, it comes after To2, the second one
        order = sorted(positions, key=positions.get)
        assert order[1] == "CoordSys.CoordsysTopic.BidirectGeoCartesian3D.To2"
        assert order[-1] == "CoordSys.CoordsysTopic.BidirectGeoCartesian3D.NewScale"

    def test_an_element_is_kept_once(self, resource_path_root):
        # the index has read the IMD already, Ownership knows its three elements
        index = read_index(resource_path_root, "handwritten/Associations_V1/Assoc23_V1.imd")
        # now the Owner role comes along a second time, claiming another position,
        # the index has to recognize it by its tid and not get confused by the new number
        index.handle_transfer_element(
            TransferElement(
                transfer_class=TransferElementTypeTransferClass(
                    ref="Assoc23_V1.Links.Ownership"
                ),
                transfer_element=TransferElementTypeTransferElement(
                    ref="Assoc23_V1.Links.Ownership.Owner", order_pos="4"
                ),
            )
        )
        # the first one wins, Owner stays in front and is not listed twice. Without this
        # the later position would win in transfer_order and Owner would wander behind
        # Share. On top the positions are numbers and not the text the IMD binding hands over
        assert index.transfer_class["Assoc23_V1.Links.Ownership"] == [
            (1, "Assoc23_V1.Links.Ownership.Owner"),
            (2, "Assoc23_V1.Links.Ownership.Building"),
            (3, "Assoc23_V1.Links.Ownership.Share"),
        ]


class TestEmbeddedRoles:
    def test_the_roles_keep_the_transfer_order(self, resource_path_root):
        # Gebiet is a plain class, but three associations reach into it with a role which
        # ili2c decided to embed, so the objects of Gebiet carry these references themselves
        index = read_index(
            resource_path_root, "models/SZ_Waldreservate_V3/SZ_Waldreservate_V3.imd"
        )
        gebiet = "SZ_Waldreservate_V3.Fachdaten.Gebiet"
        roles = index.association_to_class_ref_attributes[gebiet]
        # the roles sit behind the attributes at the positions 9, 10 and 11. Sorted as text
        # 10 and 11 would sneak in before 9 and the XTF would get its elements in an order
        # the model does not prescribe
        assert [role_tid for role_tid, _ in roles] == [
            "SZ_Waldreservate_V3.Fachdaten.MCPFE_Klasse__Gebiet.rMCPFE_Klasse",
            "SZ_Waldreservate_V3.Fachdaten.Prioritaet__Gebiet.rPrioritaet",
            "SZ_Waldreservate_V3.Fachdaten.Waldreservat__Gebiet.rWaldreservat",
        ]


@pytest.fixture(scope="module", params=["Views23_V1", "Views24_V1"])
def views_index(resource_path_root, request) -> Index:
    # the same views in INTERLIS 2.3 and 2.4, see handwritten/Views_V1/Readme.md
    return read_index(resource_path_root, f"handwritten/Views_V1/{request.param}.imd")


class TestViews:
    @pytest.mark.parametrize(
        "view_name, transferable",
        [
            # a view in a normal topic is never transferred
            ("TopicA.ViewInTopic", False),
            # the views of a VIEW TOPIC are
            ("TopicViewA.ViewAllOf", True),
            ("TopicViewA.ViewSelection", True),
            # TRANSIENT, but ili2c does not tell it in the IMD (ili2c#172), so it counts as
            # transferable until it does
            ("TopicViewA.ViewTransient", True),
            # a class is no view at all
            ("TopicA.ClassA", False),
        ],
    )
    def test_only_views_of_a_view_topic_are_transferable(
        self, views_index, view_name, transferable
    ):
        model_name = views_index.root_model
        assert views_index.is_transferable_view(f"{model_name}.{view_name}") is transferable

    def test_a_view_has_its_attributes_without_the_base(self, views_index):
        model_name = views_index.root_model
        # the alias `base` is no attribute in the transfer, ALL OF base brings attr1 and attr2
        # of the class, attr3 is the own one of the view
        assert views_index.class_attributes(f"{model_name}.TopicViewA.ViewAllOf") == [
            f"{model_name}.TopicViewA.ViewAllOf.attr1",
            f"{model_name}.TopicViewA.ViewAllOf.attr2",
            f"{model_name}.TopicViewA.ViewAllOf.attr3",
        ]
        # a selection keeps only what is selected
        assert views_index.class_attributes(f"{model_name}.TopicViewA.ViewSelection") == [
            f"{model_name}.TopicViewA.ViewSelection.attr2",
        ]

    def test_a_class_keeps_its_attributes(self, views_index):
        model_name = views_index.root_model
        # class_attributes answers for classes the same as before views came along
        assert views_index.class_attributes(f"{model_name}.TopicA.ClassA") == [
            f"{model_name}.TopicA.ClassA.attr1",
            f"{model_name}.TopicA.ClassA.attr2",
        ]

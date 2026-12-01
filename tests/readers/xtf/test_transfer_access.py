from abc import ABC

import pytest

from ili2py.readers.xtf.access import TransferAccess


@pytest.fixture
def waldreservate_access(waldreservate_transfer) -> TransferAccess:
    return TransferAccess(waldreservate_transfer)


class TestNames:
    def test_name_of_a_class_is_its_own(self, waldreservate_library):
        prioritaet = waldreservate_library.classes[
            "wald.SZ_Waldreservate_V3.Stammdaten.Prioritaet"
        ]
        # Prioritaet inherits the metadata of Katalogeintrag but answers with its own name
        assert (
            TransferAccess.name_of(prioritaet) == "SZ_Waldreservate_V3.Stammdaten.Prioritaet"
        )

    @pytest.mark.parametrize("klass", [ABC, object, str])
    def test_python_classes_have_no_name(self, klass):
        assert TransferAccess.name_of(klass) is None

    def test_names_of_follow_extends(self, waldreservate_library, waldreservate_access):
        prioritaet = waldreservate_library.classes[
            "wald.SZ_Waldreservate_V3.Stammdaten.Prioritaet"
        ]
        # its own name first, ABC and object have none
        assert waldreservate_access.names_of(prioritaet) == (
            "SZ_Waldreservate_V3.Stammdaten.Prioritaet",
            "SZ_Waldreservate_V3.Stammdaten.Katalogeintrag",
        )


class TestIsA:
    @pytest.mark.parametrize(
        "name, exact, is_a",
        [
            ("SZ_Waldreservate_V3.Stammdaten.Prioritaet", False, True),
            ("SZ_Waldreservate_V3.Stammdaten.Prioritaet", True, True),
            # a Prioritaet is a Katalogeintrag, but not exactly one
            ("SZ_Waldreservate_V3.Stammdaten.Katalogeintrag", False, True),
            ("SZ_Waldreservate_V3.Stammdaten.Katalogeintrag", True, False),
            ("SZ_Waldreservate_V3.Stammdaten.MCPFE_Klasse", False, False),
        ],
    )
    def test_prioritaet(self, waldreservate_transfer, waldreservate_access, name, exact, is_a):
        prioritaet = waldreservate_transfer.datasection.baskets[0].elements[0]
        assert waldreservate_access.is_a(prioritaet, name, exact) is is_a


class TestElements:
    @pytest.mark.parametrize(
        "name, exact, tids",
        [
            ("SZ_Waldreservate_V3.Stammdaten.MCPFE_Klasse", False, ["mcpfe.1"]),
            # Katalogeintrag is ABSTRACT, its elements are the ones of the extending classes
            ("SZ_Waldreservate_V3.Stammdaten.Katalogeintrag", False, ["prioritaet.1"]),
            ("SZ_Waldreservate_V3.Stammdaten.Katalogeintrag", True, []),
            # through all baskets
            ("SZ_Waldreservate_V3.TransferMetadaten.Datenbestand", False, ["datenbestand.1"]),
            ("SZ_Waldreservate_V3.Fachdaten.Waldreservat", False, []),
        ],
    )
    def test_elements_of_a_class(self, waldreservate_access, name, exact, tids):
        assert [element.tid for element in waldreservate_access.elements(name, exact)] == tids


class TestBaskets:
    @pytest.mark.parametrize(
        "topic, bids",
        [
            ("SZ_Waldreservate_V3.Stammdaten", ["stammdaten"]),
            ("SZ_Waldreservate_V3.TransferMetadaten", ["transfermetadaten"]),
            # the topic is in the model, but not in the transfer
            ("SZ_Waldreservate_V3.Fachdaten", []),
            # the XML name of a 2.4 basket is the topic alone, it is not enough
            ("Stammdaten", []),
        ],
    )
    def test_baskets_of_a_topic(self, waldreservate_access, topic, bids):
        assert [basket.bid for basket in waldreservate_access.baskets(topic)] == bids

    def test_baskets_of_a_2_3_topic(self, lebensraum_fisch_library):
        classes = lebensraum_fisch_library.classes
        # we put together a transfer by hand, two baskets of different topics, the header
        # stays empty since the access only walks the datasection
        metadaten = classes["fisch.SZ_Lebensraum_Fisch_V2.Metadaten.MetadatenTOPIC"](bid="m")
        stammdaten = classes["fisch.SZ_Lebensraum_Fisch_V2.Stammdaten.StammdatenTOPIC"](
            bid="s"
        )
        transfer = classes["fisch.xtf_opening.Transfer"](
            headersection=None,
            datasection=classes["fisch.xtf_opening.DataSection"](
                baskets=[metadaten, stammdaten]
            ),
        )
        access = TransferAccess(transfer)
        assert list(access.baskets("SZ_Lebensraum_Fisch_V2.Stammdaten")) == [stammdaten]

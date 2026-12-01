"""
How the classes read and write what the generator got wrong for a long time:
blackboxes, keywords, rings, enumerations, associations and the
transfer version. The models and XTFs are small ones of ili2py, see their Readme.md.
"""

import io
import logging
from collections.abc import Iterator
from enum import Enum
from pathlib import Path

import pytest
from xsdata.exceptions import ConverterWarning, ParserError
from xsdata.formats.dataclass.parsers.config import ParserConfig

from ili2py.readers.xtf.access import MultiPolylineAccess, PolylineAccess
from ili2py.readers.xtf.geometry import Ring
from ili2py.readers.xtf.runtime import RuntimeLibrary
from ili2py.readers.xtf.xsdata_backend import XsdataBackend


@pytest.fixture(scope="module", params=["Blackbox23_V1", "Blackbox24_V1"])
def blackbox_model(resource_path_root, request) -> Iterator[tuple[RuntimeLibrary, Path]]:
    # the same model in INTERLIS 2.3 and 2.4, the library and the XTF of each
    folder = Path(resource_path_root) / "handwritten/Blackbox_V1"
    with RuntimeLibrary.from_imd(folder / f"{request.param}.imd", "boxes") as library:
        yield library, folder / f"{request.param}.xtf"


@pytest.fixture(scope="module", params=["Assoc23_V1", "Assoc24_V1"])
def association_model(resource_path_root, request) -> Iterator[tuple[RuntimeLibrary, Path]]:
    folder = Path(resource_path_root) / "handwritten/Associations_V1"
    with RuntimeLibrary.from_imd(folder / f"{request.param}.imd", "links") as library:
        yield library, folder / f"{request.param}.xtf"


@pytest.fixture(scope="module")
def ring_model(resource_path_root) -> Iterator[tuple[RuntimeLibrary, Path]]:
    folder = Path(resource_path_root) / "handwritten/Ring23_V1"
    with RuntimeLibrary.from_imd(folder / "Ring23_V1.imd", "rings") as library:
        yield library, folder / "Ring23_V1.xtf"


@pytest.fixture(scope="module")
def colour_model(resource_path_root) -> Iterator[tuple[RuntimeLibrary, Path]]:
    folder = Path(resource_path_root) / "handwritten/EnumExtension_V1"
    with RuntimeLibrary.from_imd(folder / "Colour24_V1.imd", "colours") as library:
        yield library, folder / "Colour24_V1.xtf"


@pytest.fixture(scope="module", params=["Views23_V1", "Views24_V1"])
def views_model(resource_path_root, request) -> Iterator[tuple[RuntimeLibrary, Path]]:
    folder = Path(resource_path_root) / "handwritten/Views_V1"
    with RuntimeLibrary.from_imd(folder / f"{request.param}.imd", "views") as library:
        yield library, folder / f"{request.param}.xtf"


@pytest.fixture
def xtf_with_object_of_virtual_view(views_model, tmp_path) -> Path:
    # the XTF of the views with an object of ViewInTopic, a view of a normal topic which is
    # never transferred, so the library has no class for it
    library, xtf = views_model
    object_of_virtual_view = {
        "2.3": (
            "</Views23_V1.TopicA>",
            '<Views23_V1.TopicA.ViewInTopic TID="oid7"><attr1>x</attr1>'
            "</Views23_V1.TopicA.ViewInTopic></Views23_V1.TopicA>",
        ),
        "2.4": (
            "</Views24_V1:TopicA>",
            '<Views24_V1:ViewInTopic ili:tid="oid7"><Views24_V1:attr1>x</Views24_V1:attr1>'
            "</Views24_V1:ViewInTopic></Views24_V1:TopicA>",
        ),
    }
    end_of_basket, with_object = object_of_virtual_view[library.ili_version]
    target = tmp_path / xtf.name
    target.write_text(xtf.read_text().replace(end_of_basket, with_object))
    return target


@pytest.fixture
def strict_backend() -> XsdataBackend:
    # nothing of the XTF may be dropped or left unconverted
    return XsdataBackend(
        parser_config=ParserConfig(
            fail_on_unknown_properties=True,
            fail_on_unknown_attributes=True,
            fail_on_converter_warnings=True,
        )
    )


class TestBlackbox:
    def test_xml_content_is_kept(self, blackbox_model, strict_backend):
        library, xtf = blackbox_model
        box = library.read(xtf, strict_backend).datasection.baskets[0].elements[0]
        # 2.3 wraps the XML in XMLBLBOX, 2.4 holds it directly, both keep the elements
        content = box.Xml.XMLBLBOX.content if library.ili_version == "2.3" else box.Xml.content
        note = content[0]
        assert note.qname == "{urn:x}note"
        assert note.children[0].qname == "{urn:x}to"
        assert note.children[0].text == "me"

    def test_written_blackboxes_read_the_same(self, blackbox_model, strict_backend):
        library, xtf = blackbox_model
        transfer = library.read(xtf, strict_backend)
        out = io.StringIO()
        library.write(transfer, out, backend=strict_backend)
        # we read what was written and expect the very same objects, XML and bytes included
        assert library.read(io.BytesIO(out.getvalue().encode()), strict_backend) == transfer


class TestKeywordAttribute:
    def test_python_keyword_gets_an_underscore(self, blackbox_model, strict_backend):
        library, xtf = blackbox_model
        box = library.read(xtf, strict_backend).datasection.baskets[0].elements[0]
        # the attribute `from` of the model is the field `from_`, the XML name stays `from`
        assert box.from_ == "here"
        assert box.__dataclass_fields__["from_"].metadata["name"] == "from"


class TestRing:
    def test_a_boundary_of_two_polylines(self, ring_model):
        library, xtf = ring_model
        parcel = library.read(xtf).datasection.baskets[0].elements[0]
        ring = parcel.Area.boundaries[0]
        # the dataclass keeps both POLYLINEs and answers as one ring
        assert len(ring.parts) == 2
        assert isinstance(ring, PolylineAccess)
        assert not isinstance(ring, MultiPolylineAccess)
        assert list(ring) == [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 0.0)]
        assert ring.arc(2) == (12.0, 5.0)

    def test_compact_reading_keeps_the_polylines(self, ring_model):
        library, xtf = ring_model
        backend = XsdataBackend(compact_geometry=True)
        parcel = library.read(xtf, backend).datasection.baskets[0].elements[0]
        ring = parcel.Area.boundaries[0]
        assert isinstance(ring, Ring)
        assert list(ring) == [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 0.0)]

    @pytest.mark.parametrize("compact_geometry", [False, True], ids=["dataclasses", "compact"])
    def test_both_polylines_are_written_again(self, ring_model, compact_geometry):
        library, xtf = ring_model
        backend = XsdataBackend(compact_geometry=compact_geometry)
        out = io.StringIO()
        library.write(library.read(xtf, backend), out, backend=backend)
        assert out.getvalue().count("POLYLINE>") == 4


class TestEnumerations:
    def test_values_are_members(self, colour_model, strict_backend):
        library, xtf = colour_model
        pot = library.read(xtf, strict_backend).datasection.baskets[0].elements[0]
        # a leaf of the extension of an extension, and a node of the ALL OF tree
        assert isinstance(pot.Leaf, Enum)
        assert pot.Leaf.value == "red.dark.deep"
        assert isinstance(pot.Node, Enum)
        # still a str, it compares to the text of the XTF
        assert pot.Node == "red.dark"

    def test_the_base_values_are_kept(self, colour_model):
        library, _ = colour_model
        tone = library.class_of_oid("Colour24_V1.Tone")
        # green is a value of Colour, the IMD of Tone does not list it
        assert "green" in [member.value for member in tone]

    def test_an_unknown_value_is_reported(self, colour_model, strict_backend):
        library, xtf = colour_model
        unknown = xtf.read_bytes().replace(b">red.light<", b">QUATSCH<")
        # lenient: a warning and the plain text
        with pytest.warns(ConverterWarning):
            pot = library.read(io.BytesIO(unknown)).datasection.baskets[0].elements[1]
        assert pot.Leaf == "QUATSCH"
        # strict: an error
        with pytest.raises(ParserError, match="Failed to convert value"):
            library.read(io.BytesIO(unknown), strict_backend)


class TestAssociations:
    def test_embedded_association_brings_its_attributes(
        self, association_model, strict_backend
    ):
        library, xtf = association_model
        address = library.read(xtf, strict_backend).datasection.baskets[0].elements[1]
        # the role element holds the reference and the attributes of the association
        assert address.Building.ref == "g1"
        assert address.Building.attributes.Since == "2001"
        assert address.Building.attributes.Kind.value == "main"

    def test_association_class_has_attributes_and_tid(self, association_model, strict_backend):
        library, xtf = association_model
        ownership = library.read(xtf, strict_backend).datasection.baskets[0].elements[3]
        # Ownership defines OID AS INTERLIS.UUIDOID, so its objects have a TID
        assert ownership.tid == "c8a1a9c2-3c7e-4b5f-9d6e-1f2a3b4c5d6e"
        assert ownership.Owner.ref == "o1"
        assert ownership.Share == 50
        # the attribute follows the roles, as ili2c transfers them
        names = list(ownership.__dataclass_fields__)
        assert names.index("Building") < names.index("Share")


class TestTransferVersion:
    def test_xtf_of_the_other_version_is_refused(self, resource_path_root):
        folder = Path(resource_path_root) / "handwritten/Blackbox_V1"
        with RuntimeLibrary.from_imd(folder / "Blackbox23_V1.imd", "boxes23") as library:
            # a 2.4 XTF with the classes of 2.3, the error names both root elements
            with pytest.raises(ParserError, match="the root element .*transfer is not"):
                library.read(folder / "Blackbox24_V1.xtf")


class TestInheritedOid:
    def test_an_extension_keeps_the_tid_field_of_its_base(self, lebensraum_fisch_library):
        lebensraumeignung = lebensraum_fisch_library.class_of_oid(
            "SZ_Lebensraum_Fisch_V2.Stammdaten.Lebensraumeignung"
        )
        # one field for the XML attribute TID, typed with the OID of the base
        tid_fields = [
            item
            for item in lebensraumeignung.__dataclass_fields__.values()
            if item.metadata.get("name") == "TID"
        ]
        assert [item.name for item in tid_fields] == ["tid"]
        assert "UUIDOID" in tid_fields[0].type


class TestGeometryDocstrings:
    def test_arc_class_has_a_docstring(self, ring_model):
        library, _ = ring_model
        arc = library.classes["rings.Ring23_V1.CoordARC"]
        # the text is the docstring, not a string after Meta
        assert (
            arc.__doc__
            == "This is an intermediate class which simplifies parsing of XTF later."
        )


class TestViews:
    def test_objects_of_a_view_topic_are_read(self, views_model, strict_backend):
        library, xtf = views_model
        _, view_basket = library.read(xtf, strict_backend).datasection.baskets
        view_all_of, _, view_selection, _ = view_basket.elements
        # the objects are of the view classes, with their TID and the attributes of the view,
        # the XTF is named like the model
        assert isinstance(
            view_all_of, library.class_of_oid(f"{xtf.stem}.TopicViewA.ViewAllOf")
        )
        tid = view_all_of.TID if library.ili_version == "2.3" else view_all_of.tid
        assert tid == "oid3"
        assert (view_all_of.attr1, view_all_of.attr2, view_all_of.attr3) == ("text1", 10, "te")
        assert view_selection.attr2 == 10

    def test_written_views_read_the_same(self, views_model, strict_backend):
        library, xtf = views_model
        transfer = library.read(xtf, strict_backend)
        out = io.StringIO()
        library.write(transfer, out, backend=strict_backend)
        # we read what was written and expect the very same objects
        assert library.read(io.BytesIO(out.getvalue().encode()), strict_backend) == transfer

    def test_an_object_of_a_virtual_view_fails(
        self, views_model, xtf_with_object_of_virtual_view, strict_backend
    ):
        library, _ = views_model
        # the default and the strict config do not drop what no class knows
        with pytest.raises(ParserError, match="Unknown property .*ViewInTopic"):
            library.read(xtf_with_object_of_virtual_view, strict_backend)

    def test_an_object_of_a_virtual_view_is_skipped_with_a_warning(
        self, views_model, xtf_with_object_of_virtual_view, caplog
    ):
        library, _ = views_model
        lenient_backend = XsdataBackend(
            parser_config=ParserConfig(fail_on_unknown_properties=False)
        )
        with caplog.at_level(logging.WARNING):
            transfer = library.read(xtf_with_object_of_virtual_view, lenient_backend)
        # the two objects of ClassA are read, the one of ViewInTopic is gone
        class_basket, _ = transfer.datasection.baskets
        assert len(class_basket.elements) == 2
        # but it is told, once for the object and not for its attribute
        warnings = [record.getMessage() for record in caplog.records]
        assert len(warnings) == 1
        assert "ViewInTopic" in warnings[0]
        assert "is skipped" in warnings[0]

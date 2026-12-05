import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import TypeVar

import pytest

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.encoding import ImdEncoding
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.reader import ImdReader
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.transfer import Imd
from ili2py.formats.interlis.interlis_24.ilismeta16.imd.writer import ImdWriter
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    CoreObject,
    IdentifiedObject,
    MetamodelVersion,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.classes import (
    AttrOrParam,
    AttrOrParamType,
    Class,
    ClassAttr,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.easy_transfer import (
    TransferElement,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.enumerations import (
    EnumNode,
    EnumType,
    SubNode,
    TopNode,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    Inheritance,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Type
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.references_and_associations import (  # noqa: E501
    AssocRole,
    Role,
)

Element = TypeVar("Element", bound=CoreObject)


class MetamodelOracle:
    """
    IlisMeta16 as ili2c describes it in the IMD of the metamodel itself, read with the
    `ImdReader`: the oracle the core and its encoding are compared with. It only follows the
    links the comparison needs, it is no `Cortex`.
    """

    topics = ("ModelData", "ModelTranslation")

    def __init__(self, version: MetamodelVersion, imd: Imd):
        self.version = version
        self.objects: dict[str, IdentifiedObject] = {}
        self.links: dict[type, list[CoreObject]] = defaultdict(list)
        for element in imd.objects():
            if isinstance(element, IdentifiedObject):
                self.objects[element.oid] = element
            else:
                self.links[type(element)].append(element)
        # the classes, structures and associations of the topics: IlisMeta16.<Topic>.<Name>
        self.class_oids = {
            self.name(oid): oid
            for oid, element in self.objects.items()
            if isinstance(element, Class)
            and oid.startswith("IlisMeta16.")
            and oid.count(".") == 2
            and oid.split(".")[1] in self.topics
        }

    @staticmethod
    def name(oid: str) -> str:
        return oid.rsplit(".", 1)[-1]

    def oid(self, class_name: str) -> str:
        return self.class_oids[class_name]

    def element(self, oid: str, element_type: type[Element]) -> Element:
        # the object of an OID, of the class the link leads to
        element = self.objects[oid]
        assert isinstance(element, element_type)
        return element

    def links_of(self, association: type[Element]) -> list[Element]:
        # the link objects of an association in the order of the IMD
        return self.links[association]  # type: ignore[return-value]

    def classes(self) -> dict[str, Class]:
        return {name: self.element(oid, Class) for name, oid in self.class_oids.items()}

    def in_basket(self, class_name: str) -> bool:
        # objects of their own: a concrete class or an association which is not embedded
        element = self.classes()[class_name]
        if element.Abstract or element.Kind.value == "Structure":
            return False
        return element.Kind.value == "Class" or not element.EmbeddedRoleTransfer

    def super_of(self, class_name: str) -> str | None:
        oid = self.oid(class_name)
        supers = [link.Super.oid for link in self.links_of(Inheritance) if link.Sub.oid == oid]
        return self.name(supers[0]) if supers else None

    def attributes(self, class_name: str) -> list[AttrOrParam]:
        # the own attributes in the order of their definition (ClassAttr is ORDERED), an
        # EXTENDED one is an attribute of the class too
        oid = self.oid(class_name)
        return [
            self.element(link.ClassAttribute.oid, AttrOrParam)
            for link in self.links_of(ClassAttr)
            if link.AttrParent.oid == oid
        ]

    def is_extended(self, element: IdentifiedObject) -> bool:
        # if the element extends another one, e.g. an EXTENDED attribute
        return any(link.Sub.oid == element.oid for link in self.links_of(Inheritance))

    def type_of(self, attribute: AttrOrParam) -> Type:
        return next(
            self.element(link.Type.oid, Type)
            for link in self.links_of(AttrOrParamType)
            if link.AttrOrParam.oid == attribute.oid
        )

    def roles(self, class_name: str) -> list[Role]:
        # the roles of an association in the order of their definition (AssocRole is ORDERED)
        oid = self.oid(class_name)
        return [
            self.element(link.Role.oid, Role)
            for link in self.links_of(AssocRole)
            if link.Association.oid == oid
        ]

    @staticmethod
    def cardinality(role: Role) -> tuple[bool, int | None]:
        # if at least one object is required and the maximum, None if unbounded
        if role.Multiplicity is None:
            return False, None
        return role.Multiplicity.Min >= 1, role.Multiplicity.Max

    def transfer_order(self, class_name: str, skipped: tuple[str, ...] = ()) -> list[str]:
        # the elements of the transfer of a class (TransferElement is ORDERED)
        oid = self.oid(class_name)
        return [
            self.name(link.TransferElement.oid)
            for link in self.links_of(TransferElement)
            if link.TransferClass.oid == oid and link.TransferElement.oid not in skipped
        ]

    def enumerations(self, class_name: str) -> dict[str, list[str]]:
        # the values of each own attribute of an enumeration type
        return {
            attribute.Name: self.enumeration_values(enum_type)
            for attribute in self.attributes(class_name)
            if isinstance(enum_type := self.type_of(attribute), EnumType)
        }

    def enumeration_values(self, enum_type: EnumType) -> list[str]:
        # the leaves of the tree of the nodes, a sub value as `Aggregation.All`; ili2c puts
        # the values below a node TOP
        values: list[str] = []

        def walk(node_oids: list[str], prefix: str) -> None:
            for node_oid in node_oids:
                name = self.element(node_oid, EnumNode).Name
                children = [
                    link.Node.oid
                    for link in self.links_of(SubNode)
                    if link.ParentNode.oid == node_oid
                ]
                if name == "TOP":
                    walk(children, prefix)
                elif children:
                    walk(children, f"{prefix}{name}.")
                else:
                    values.append(prefix + name)

        walk(
            [
                link.TopNode.oid
                for link in self.links_of(TopNode)
                if link.EnumType.oid == enum_type.oid
            ],
            "",
        )
        return values


@pytest.fixture(scope="package")
def ilismeta16_dir(resource_path_root) -> Path:
    # the metamodel, its manuals and ili2c's IMDs of it (README.md there)
    return Path(resource_path_root) / "ilismeta16"


@pytest.fixture(
    scope="package",
    params=[
        # the published model compiled by ili2c
        (MetamodelVersion.V2022_10_10, "IlisMeta16.imd"),
        # ili2c's own variant compiled by ili2c
        (MetamodelVersion.V2024_01_10_CEIS, "ili2c/IlisMeta16.imd"),
    ],
    ids=["2022-10-10", "2024-01-10ceis"],
)
def oracle(request, ilismeta16_dir) -> MetamodelOracle:
    version, imd = request.param
    return MetamodelOracle(version, ImdReader().read(ilismeta16_dir / imd))


@pytest.fixture(scope="package")
def encoding(oracle) -> ImdEncoding:
    # the encoding of the core of the version the oracle describes
    return ImdEncoding(oracle.version)


@pytest.fixture(scope="package")
def models_dir(resource_path_root) -> Path:
    return Path(resource_path_root) / "models"


@pytest.fixture(scope="package")
def associations_imd(resource_path_root) -> Path:
    # a small INTERLIS 2.4 model with embedded associations, link objects and attributes on
    # links, nothing of ili2c's additions to IlisMeta16
    return Path(resource_path_root) / "handwritten/Associations_V1/Assoc24_V1.imd"


@pytest.fixture(scope="package")
def constraints_imd(models_dir) -> Path:
    # ili2c's test model of constraints: EXISTENCE CONSTRAINT with REQUIRED IN and SET
    # CONSTRAINT, written with ili2c's additions to IlisMeta16
    return models_dir / "ili2c/Constraints.imd"


@pytest.fixture(scope="package")
def translation_imd(models_dir) -> Path:
    # the french translation of Waldabstandslinien_V1_2, a ModelTranslation basket of its own
    return models_dir / "Waldabstandslinien_V1_2/DistancesParRapportALaForet_V1_2.imd"


@pytest.fixture(scope="package")
def associations_xtf(resource_path_root) -> Path:
    # data of Assoc24_V1, no IMD
    return Path(resource_path_root) / "handwritten/Associations_V1/Assoc24_V1.xtf"


@pytest.fixture(
    params=sorted(
        str(path.relative_to(Path(__file__).parents[5] / "data"))
        for path in (Path(__file__).parents[5] / "data").rglob("*.imd")
        if "imports" not in path.parts
    )
)
def any_imd(request, resource_path_root) -> Path:
    # every IMD of the test data written by ili2c 5.6.9 or newer, the model sweeps run once
    # per IMD (`make test-slow`); the older ones are rejected (test_reader.TestRejection)
    if request.param.endswith(
        ("hasarcs.imd", "noarcs.imd", "DMAVTYM_Tous_V1_0.translation.imd")
    ):
        pytest.skip("written by ili2c before 5.6.9")
    return Path(resource_path_root) / request.param


@pytest.fixture
def edited_copy(tmp_path):
    # a copy of an IMD with a text replaced once, e.g. another sender in the header
    def copy(imd: Path, old: str, new: str) -> Path:
        text = imd.read_text(encoding="utf-8")
        assert old in text
        target = tmp_path / f"edited_{imd.name}"
        target.write_text(text.replace(old, new, 1), encoding="utf-8")
        return target

    return copy


@pytest.fixture
def written(tmp_path):
    # an IMD written by the ImdWriter into a file, the reader reads paths only
    def write(imd: Imd, name: str = "written.imd") -> Path:
        target = tmp_path / name
        with open(target, "w", encoding="utf-8") as out:
            ImdWriter().write(imd, out)
        return target

    return write


class XmlOutline:
    """
    The elements of an XML file in document order with depth, tag, attributes and text,
    whitespace aside. Elements of the given tags with the text `false` are left out: values
    ili2c omits on some paths although MANDATORY (writer module docstring).
    """

    @staticmethod
    def of(path: Path, omitted_false: tuple[str, ...] = ()) -> list[tuple]:
        outline: list[tuple] = []

        def walk(element: ET.Element, depth: int) -> None:
            text = (element.text or "").strip()
            if element.tag.rsplit("}", 1)[-1] in omitted_false and text == "false":
                return
            outline.append((depth, element.tag, sorted(element.attrib.items()), text))
            for child in element:
                walk(child, depth + 1)

        walk(ET.parse(path).getroot(), 0)
        return outline


@pytest.fixture(scope="package")
def outline():
    # the XML of an IMD to compare, see XmlOutline
    return XmlOutline.of

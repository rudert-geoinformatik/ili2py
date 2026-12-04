"""
What the core knows about IlisMeta16 besides its python classes, and how an IMD encodes it.

The core classes follow `IlisMeta16.ili` 1:1: one class per class, structure and association
(link object) with the names of IlisMeta16, `EXTENDS` as python inheritance, the fields in the
order of the transfer (refman 2.4, 4.3.7: per extension level the attributes in their order,
then the embedded roles). What a field is in IlisMeta16 and how the IMD writes it is told by
its metadata (`IlisMeta16Field`), the field factories (`attribute`, `structure`,
`reference`, `embedded_role`, `role`) put it there. The class itself tells its kind with the
class keywords (`CoreObject`).

Both are kept per metamodel version (`MetamodelVersion`): a field (or class) names the versions
it belongs to and its name in a version, where it differs. The reader and writer of the IMD
take the fields of the version they work with, the core itself does not split.

Usage:
    @dataclass(kw_only=True)
    class Import(CoreObject, kind=ClassKind.ASSOCIATION):
        ImportingP: Reference = role(target="Package")
        ImportedP: Reference = role(target="Package", external=True)
"""

from dataclasses import MISSING, Field, dataclass, field, fields
from enum import StrEnum
from typing import Any, ClassVar


class MetamodelVersion(StrEnum):
    """
    The versions of IlisMeta16 the core knows. The IMD names the model only
    (`IlisMeta16`), the version is decided by the reader.
    """

    # the published model, the baseline of the core
    V2022_10_10 = "2022-10-10"
    # ili2c's compile of it, with its additions (reference_projects/ili2c/standard)
    V2024_01_10_CEIS = "2024-01-10ceis"


ALL_VERSIONS = frozenset(MetamodelVersion)


class ClassKind(StrEnum):
    """What a core class is in IlisMeta16."""

    CLASS = "Class"
    STRUCTURE = "Structure"
    # an association written as object of its own (link object), not embedded
    ASSOCIATION = "Association"


class Topic(StrEnum):
    """The topics of IlisMeta16, each one is a basket of its own in the IMD."""

    MODEL_DATA = "ModelData"
    MODEL_TRANSLATION = "ModelTranslation"


class FieldKind(StrEnum):
    """What a field is in IlisMeta16, it tells how the IMD writes it."""

    # a value of a simple type, `<Name>value</Name>`
    ATTRIBUTE = "attribute"
    # one or more structure elements in the element of the attribute
    STRUCTURE = "structure"
    # a REFERENCE TO attribute, `<Name ili:ref="tid"/>`
    REFERENCE = "reference"
    # the role of an association written in the object of the other role
    EMBEDDED_ROLE = "embedded_role"
    # the role of a link object
    ROLE = "role"


class Collection(StrEnum):
    """BAG OF or LIST OF a structure attribute."""

    BAG = "BAG"
    LIST = "LIST"


@dataclass(frozen=True)
class Reference:
    """
    A reference to an element by its tid (`ili:ref`). The core keeps the tid, following the
    reference is the business of the model graph built on top.

    Attributes:
        tid: The tid of the element referenced.
        order_pos: The position of the element in an ORDERED role (`ili:order_pos`), as the
            IMD writes it.
    """

    tid: str
    order_pos: int | None = None


@dataclass(frozen=True)
class IlisMeta16Field:
    """
    What a field of a core class is in IlisMeta16 and how the IMD writes it, kept in the
    metadata of the field (key `ilismeta16`).

    Attributes:
        kind: What the field is.
        mandatory: If IlisMeta16 declares it MANDATORY (or the role with a minimum of one).
            The python type can be less strict, e.g. for values ili2c does not write.
        collection: BAG or LIST of a structure attribute.
        ordered: If the role is ORDERED, its reference carries the position.
        external: If the role or reference is EXTERNAL, its target can be in another basket.
        association: The association of a role.
        targets: The classes a reference or role points to, the names in IlisMeta16.
        versions: The metamodel versions the field belongs to.
        names: The name of the field in a metamodel version, where it differs from the
            python name.
    """

    METADATA_KEY: ClassVar[str] = "ilismeta16"

    kind: FieldKind
    mandatory: bool = False
    collection: Collection | None = None
    ordered: bool = False
    external: bool = False
    association: str | None = None
    targets: tuple[str, ...] = ()
    versions: frozenset[MetamodelVersion] = ALL_VERSIONS
    names: dict[MetamodelVersion, str] = field(default_factory=dict)

    @classmethod
    def of(cls, dataclass_field: Field) -> "IlisMeta16Field | None":
        """The IlisMeta16 metadata of a field, None for a field which is no part of it."""
        return dataclass_field.metadata.get(cls.METADATA_KEY)

    def name_in(self, version: MetamodelVersion, field_name: str) -> str:
        """
        The name of the field in a metamodel version.

        Args:
            version: The metamodel version.
            field_name: The python name of the field.

        Returns:
            The name as the IMD of the version writes it.
        """
        return self.names.get(version, field_name)


@dataclass(frozen=True)
class IlisMeta16Class:
    """
    What a core class is in IlisMeta16.

    Attributes:
        name: The name in IlisMeta16.
        kind: Class, structure or link object.
        topic: The topic the class is defined in, its objects are in the basket of it.
        abstract: If IlisMeta16 declares it ABSTRACT, it has no objects.
        oid: If the objects have a stable OID, False for NO OID (their tid is valid within
            the transfer only, refman 2.4, 3.5.3). Only for classes.
        versions: The metamodel versions the class belongs to.
    """

    name: str
    kind: ClassKind
    topic: Topic
    abstract: bool
    oid: bool
    versions: frozenset[MetamodelVersion]


@dataclass(kw_only=True)
class CoreObject:
    """
    Base of all core classes. A core class tells what it is in IlisMeta16 with the class
    keywords (see `IlisMeta16Class`, the topic is ModelData unless told), a class without
    `kind` is a python base only (e.g. `IdentifiedObject`) and is no part of IlisMeta16.

    Attributes:
        ilismeta16: What the class is in IlisMeta16, None for a python base.
    """

    ilismeta16: ClassVar[IlisMeta16Class | None] = None

    def __init_subclass__(
        cls,
        kind: ClassKind | None = None,
        topic: Topic = Topic.MODEL_DATA,
        abstract: bool = False,
        oid: bool = True,
        versions: frozenset[MetamodelVersion] = ALL_VERSIONS,
        **kwargs: Any,
    ):
        super().__init_subclass__(**kwargs)
        cls.ilismeta16 = (
            IlisMeta16Class(
                cls.__name__, kind, topic, abstract, oid and kind == ClassKind.CLASS, versions
            )
            if kind
            else None
        )

    def __post_init__(self):
        description = type(self).ilismeta16
        if description is None or description.abstract:
            raise TypeError(f"{type(self).__name__} is abstract, it has no objects")

    @classmethod
    def extensions(cls, version: MetamodelVersion) -> list[type["CoreObject"]]:
        """
        The classes of IlisMeta16 extending this one, itself included, in a metamodel version.
        Only the classes imported so far are known.

        Args:
            version: The metamodel version.

        Returns:
            The classes, each base before its extensions.
        """
        description = cls.ilismeta16
        own = [cls] if description and version in description.versions else []
        return own + [
            extension
            for subclass in cls.__subclasses__()
            for extension in subclass.extensions(version)
        ]

    @classmethod
    def ilismeta16_fields(cls, version: MetamodelVersion) -> list[tuple[str, IlisMeta16Field]]:
        """
        The fields of the class in a metamodel version, in the order of the transfer.

        Args:
            version: The metamodel version.

        Returns:
            The python name and the IlisMeta16 metadata of each field.
        """
        return [
            (dataclass_field.name, description)
            for dataclass_field in fields(cls)  # type: ignore[arg-type]
            if (description := IlisMeta16Field.of(dataclass_field)) is not None
            and version in description.versions
        ]


@dataclass(kw_only=True)
class IdentifiedObject(CoreObject):
    """
    An object of a class, it has a tid in the transfer (`ili:tid`, refman 2.4, 4.3.6). It is
    the OID of the object (ModelData: `OID AS IlisMeta16.MetaElemOID`), with NO OID it is
    valid within the transfer only (ModelTranslation `Translation`). Structures have none,
    link objects without OID neither, their roles identify them.

    Attributes:
        tid: The tid of the object.
    """

    tid: str


# field factories, the default follows the field: a list for BAG / LIST, None for an optional
# value, none for a mandatory one (unless given, e.g. for a value ili2c does not write)


def attribute(*, default: Any = MISSING, **kwargs: Any) -> Any:
    """A field of a value of a simple type, see `IlisMeta16Field`."""
    return _field(IlisMeta16Field(FieldKind.ATTRIBUTE, **kwargs), default)


def structure(*, default: Any = MISSING, **kwargs: Any) -> Any:
    """A field of a structure attribute, a list for BAG / LIST, see `IlisMeta16Field`."""
    return _field(IlisMeta16Field(FieldKind.STRUCTURE, **kwargs), default)


def reference(*, target: str, **kwargs: Any) -> Any:
    """A field of a REFERENCE TO attribute, see `IlisMeta16Field`."""
    return _field(IlisMeta16Field(FieldKind.REFERENCE, targets=(target,), **kwargs), MISSING)


def embedded_role(*, association: str, target: str, **kwargs: Any) -> Any:
    """A field of a role embedded in the object of the other role, see `IlisMeta16Field`."""
    description = IlisMeta16Field(
        FieldKind.EMBEDDED_ROLE, association=association, targets=(target,), **kwargs
    )
    return _field(description, MISSING)


def role(*, target: str, **kwargs: Any) -> Any:
    """A field of a role of a link object, it is always set, see `IlisMeta16Field`."""
    description = IlisMeta16Field(FieldKind.ROLE, mandatory=True, targets=(target,), **kwargs)
    return _field(description, MISSING)


def _field(description: IlisMeta16Field, default: Any) -> Any:
    metadata = {IlisMeta16Field.METADATA_KEY: description}
    if description.collection:
        return field(default_factory=list, metadata=metadata)
    if default is not MISSING:
        return field(default=default, metadata=metadata)
    if description.mandatory:
        return field(metadata=metadata)
    return field(default=None, metadata=metadata)

"""
What the core knows about IlisMeta16 besides its python classes.

The core classes follow `IlisMeta16.ili` 1:1: one class per class, structure and association
with the names of IlisMeta16, `EXTENDS` as python inheritance, the fields in the order of their
definition (an association: its roles, then its attributes). What a field is in IlisMeta16 is
told by its metadata (`IlisMeta16Field`), the field factories (`attribute`, `structure`,
`reference`, `role`) put it there. The class itself tells its kind with the class keywords
(`CoreObject`).

The core holds what the metamodel defines, nothing of the transfer: an object is identified by
its OID, a reference or role holds the OID of the element (`ElementRef`), an association is a
class of its own, also when the IMD embeds it in the object of one role. How an IMD encodes it
(tid, embedding, order of the transfer, `order_pos`) is told by
`formats.interlis.interlis_24.ilismeta16.imd.encoding`.

Both are kept per metamodel version (`MetamodelVersion`): a field (or class) names the versions
it belongs to and its name in a version, where it differs. The core itself does not split.

Usage:
    @dataclass(kw_only=True)
    class Import(CoreObject, kind=ClassKind.ASSOCIATION):
        ImportingP: ElementRef = role(target="Package")
        ImportedP: ElementRef = role(target="Package", external=True)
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
# what ili2c adds to the published model
ILI2C_ADDITIONS = frozenset({MetamodelVersion.V2024_01_10_CEIS})
# what ili2c reshapes, it is in the published model only
PUBLISHED_ONLY = frozenset({MetamodelVersion.V2022_10_10})


class ClassKind(StrEnum):
    """What a core class is in IlisMeta16."""

    CLASS = "Class"
    STRUCTURE = "Structure"
    ASSOCIATION = "Association"


class Topic(StrEnum):
    """The topics of IlisMeta16, each one is a basket of its own."""

    MODEL_DATA = "ModelData"
    MODEL_TRANSLATION = "ModelTranslation"


class FieldKind(StrEnum):
    """What a field is in IlisMeta16."""

    # a value of a simple type
    ATTRIBUTE = "attribute"
    # one or more structure elements
    STRUCTURE = "structure"
    # a REFERENCE TO attribute
    REFERENCE = "reference"
    # a role of an association
    ROLE = "role"


class Collection(StrEnum):
    """BAG OF or LIST OF a structure attribute."""

    BAG = "BAG"
    LIST = "LIST"


class Strongness(StrEnum):
    """How a role binds its object (`--`, `-<>`, `-<#>`), the values of IlisMeta16."""

    ASSOCIATION = "Assoc"
    AGGREGATION = "Aggr"
    COMPOSITION = "Comp"


@dataclass(frozen=True)
class ElementRef:
    """
    A reference to an element by its OID, the value of a REFERENCE TO attribute and of a role.
    Following the reference is the business of the `Cortex` built on top.

    Attributes:
        oid: The OID of the element referenced.
    """

    oid: str


@dataclass(frozen=True)
class IlisMeta16Field:
    """
    What a field of a core class is in IlisMeta16, kept in the metadata of the field (key
    `imd`).

    Attributes:
        kind: What the field is.
        mandatory: If IlisMeta16 declares it MANDATORY, a role if its minimum is one or
            more. The python type can be less strict, e.g. for values ili2c does not write.
        collection: BAG or LIST of a structure attribute.
        maximum: The maximum count of a BAG / LIST or of a role, None if unbounded.
        ordered: If the role is ORDERED.
        external: If the role or reference is EXTERNAL, its target can be in another basket.
        strongness: How the role binds its object.
        targets: The classes a reference or role points to, the names in IlisMeta16.
        versions: The metamodel versions the field belongs to.
        names: The name of the field in a metamodel version, where it differs from the
            python name.
        value_versions: The metamodel versions of the values of an enumeration which are
            not in every version, key is the value.
    """

    METADATA_KEY: ClassVar[str] = "imd"

    kind: FieldKind
    mandatory: bool = False
    collection: Collection | None = None
    maximum: int | None = None
    ordered: bool = False
    external: bool = False
    strongness: Strongness | None = None
    targets: tuple[str, ...] = ()
    versions: frozenset[MetamodelVersion] = ALL_VERSIONS
    names: dict[MetamodelVersion, str] = field(default_factory=dict)
    value_versions: dict[str, frozenset[MetamodelVersion]] = field(default_factory=dict)

    @classmethod
    def of(cls, dataclass_field: Field) -> "IlisMeta16Field | None":
        """The IlisMeta16 metadata of a field, None for a field which is no part of it."""
        return dataclass_field.metadata.get(cls.METADATA_KEY)

    @property
    def many(self) -> bool:
        """If more than one value is allowed: the maximum is unbounded or above one."""
        return self.maximum is None or self.maximum > 1

    def name_in(self, version: MetamodelVersion, field_name: str) -> str:
        """
        The name of the field in a metamodel version.

        Args:
            version: The metamodel version.
            field_name: The python name of the field.

        Returns:
            The name in the metamodel version.
        """
        return self.names.get(version, field_name)

    def has_value(self, version: MetamodelVersion, value: str) -> bool:
        """
        If a value of the enumeration of the field is in a metamodel version. A core
        enumeration holds the values of all versions, the field tells which of them a version
        knows, a value it does not mention is in all of them.

        Args:
            version: The metamodel version.
            value: The value of the enumeration as written in the IMD.

        Returns:
            True if the version knows the value.
        """
        return version in self.value_versions.get(value, ALL_VERSIONS)


@dataclass(frozen=True)
class IlisMeta16Class:
    """
    What a core class is in IlisMeta16.

    Attributes:
        name: The name in IlisMeta16.
        kind: Class, structure or association.
        topic: The topic the class is defined in, its objects are in the basket of it.
        abstract: If IlisMeta16 declares it ABSTRACT, it has no objects.
        oid: If the objects have an OID: a class unless NO OID, an association only if it
            defines one (`GenericDef`).
        versions: The metamodel versions the class belongs to.
    """

    name: str
    kind: ClassKind
    topic: Topic
    abstract: bool
    oid: bool
    versions: frozenset[MetamodelVersion]

    @property
    def has_objects(self) -> bool:
        """If the class has objects of its own in a basket: classes and associations."""
        return not self.abstract and self.kind != ClassKind.STRUCTURE


@dataclass(kw_only=True)
class CoreObject:
    """
    Base of all core classes. A core class tells what it is in IlisMeta16 with the class
    keywords (see `IlisMeta16Class`, the name is the python name and the topic is ModelData
    unless told), a class without `kind` is a python base only (e.g. `IdentifiedObject`) and
    is no part of IlisMeta16.

    Attributes:
        ilismeta16: What the class is in IlisMeta16, None for a python base.
    """

    ilismeta16: ClassVar[IlisMeta16Class | None] = None

    def __init_subclass__(
        cls,
        kind: ClassKind | None = None,
        name: str | None = None,
        topic: Topic = Topic.MODEL_DATA,
        abstract: bool = False,
        oid: bool | None = None,
        versions: frozenset[MetamodelVersion] = ALL_VERSIONS,
        **kwargs: Any,
    ):
        super().__init_subclass__(**kwargs)
        if oid is None:
            oid = kind == ClassKind.CLASS
        cls.ilismeta16 = (
            IlisMeta16Class(name or cls.__name__, kind, topic, abstract, oid, versions)
            if kind
            else None
        )

    def __post_init__(self):
        description = type(self).ilismeta16
        if description is None or description.abstract:
            raise TypeError(f"{type(self).__name__} is abstract, it has no objects")

    @classmethod
    def ilismeta16_base(cls) -> type["CoreObject"] | None:
        """The class of IlisMeta16 the class extends, None if it extends none."""
        for base in cls.__mro__[1:]:
            if issubclass(base, CoreObject) and base.ilismeta16 is not None:
                return base
        return None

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
        The fields of the class in a metamodel version, in the order of their definition,
        the ones of the base first.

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
    An object with an OID (ModelData: `OID AS IlisMeta16.MetaElemOID`, the name path of the
    element). Structures have none, associations only if they define one, NO OID classes
    neither.

    Attributes:
        oid: The OID of the object.
    """

    oid: str


# field factories, the default follows the field: a list for BAG / LIST, None for an optional
# value, none for a mandatory one (unless given, e.g. for a value ili2c does not write) and for
# a role


def attribute(*, default: Any = MISSING, **kwargs: Any) -> Any:
    """A field of a value of a simple type, see `IlisMeta16Field`."""
    return _field(IlisMeta16Field(FieldKind.ATTRIBUTE, **kwargs), default)


def structure(*, default: Any = MISSING, **kwargs: Any) -> Any:
    """A field of a structure attribute, a list for BAG / LIST, see `IlisMeta16Field`."""
    return _field(IlisMeta16Field(FieldKind.STRUCTURE, **kwargs), default)


def reference(*, target: str, **kwargs: Any) -> Any:
    """A field of a REFERENCE TO attribute, see `IlisMeta16Field`."""
    return _field(IlisMeta16Field(FieldKind.REFERENCE, targets=(target,), **kwargs), MISSING)


def role(
    *,
    target: str | tuple[str, ...],
    strongness: Strongness = Strongness.ASSOCIATION,
    cardinality: tuple[int, int | None] | None = None,
    **kwargs: Any,
) -> Any:
    """
    A field of a role of an association, it is always set, see `IlisMeta16Field`.

    Args:
        target: The class the role points to, a tuple for `A OR B`.
        strongness: How the role binds its object.
        cardinality: Minimum and maximum (None if unbounded) of the role. Without it
            `{0..*}`, a composition role `{0..1}`, as ili2c compiles them.
        kwargs: Further metadata, see `IlisMeta16Field`.
    """
    if cardinality is None:
        cardinality = (0, 1) if strongness == Strongness.COMPOSITION else (0, None)
    minimum, maximum = cardinality
    description = IlisMeta16Field(
        FieldKind.ROLE,
        mandatory=minimum > 0,
        maximum=maximum,
        strongness=strongness,
        targets=(target,) if isinstance(target, str) else target,
        **kwargs,
    )
    return field(metadata={IlisMeta16Field.METADATA_KEY: description})


def _field(description: IlisMeta16Field, default: Any) -> Any:
    metadata = {IlisMeta16Field.METADATA_KEY: description}
    if description.collection:
        return field(default_factory=list, metadata=metadata)
    if default is not MISSING:
        return field(default=default, metadata=metadata)
    if description.mandatory:
        return field(metadata=metadata)
    return field(default=None, metadata=metadata)

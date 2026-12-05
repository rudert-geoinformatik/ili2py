"""
IlisMeta16, TOPIC ModelData, the section

    /** Base types
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    attribute,
    role,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import DomainType


@dataclass(kw_only=True)
class BooleanType(DomainType, kind=ClassKind.CLASS):
    """BOOLEAN."""


@dataclass(kw_only=True)
class TextType(DomainType, kind=ClassKind.CLASS):
    """
    A text type.

    Attributes:
        Kind: MTEXT, TEXT, NAME or URI.
        MaxLength: The maximum length, None if unbounded.
    """

    class KindEnum(StrEnum):
        MText = "MText"
        Text = "Text"
        Name = "Name"
        Uri = "Uri"

    Kind: KindEnum = attribute(mandatory=True)
    MaxLength: int | None = attribute()


@dataclass(kw_only=True)
class BlackboxType(DomainType, kind=ClassKind.CLASS):
    """
    A BLACKBOX.

    Attributes:
        Kind: BINARY or XML.
    """

    class KindEnum(StrEnum):
        Binary = "Binary"
        Xml = "Xml"

    Kind: KindEnum = attribute(mandatory=True)


@dataclass(kw_only=True)
class NumType(DomainType, kind=ClassKind.CLASS):
    """
    A numeric type. MetaElement.Name := DomainName if defined explicitly as a domain, "Type"
    if defined within an attribute definition, "C1", "C2", "C3" if defined within a
    coordinate type

    Attributes:
        Min: The minimum as written in the model.
        Max: The maximum as written in the model.
        Circular: If it is CIRCULAR.
        Clockwise: If it is CLOCKWISE (False for COUNTERCLOCKWISE), None if not told.
    """

    Min: str | None = attribute()
    Max: str | None = attribute()
    Circular: bool | None = attribute()
    Clockwise: bool | None = attribute()


@dataclass(kw_only=True)
class NumUnit(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The unit of a numeric type.

    Attributes:
        Num: The numeric type.
        Unit: The unit.
    """

    Num: ElementRef = role(target="NumType")
    Unit: ElementRef = role(target="Unit", external=True, cardinality=(0, 1))


@dataclass(kw_only=True)
class CoordType(DomainType, kind=ClassKind.CLASS):
    """
    A COORD type, its axes are given by AxisSpec.

    Attributes:
        NullAxis: The axis of the rotation's zero.
        PiHalfAxis: The axis of the rotation's pi half.
        Multi: If it is MULTICOORD (2.4).
    """

    NullAxis: int | None = attribute()
    PiHalfAxis: int | None = attribute()
    Multi: bool | None = attribute()


@dataclass(kw_only=True)
class AxisSpec(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The axes of a coordinate type, ORDERED.

    Attributes:
        CoordType: The coordinate type.
        Axis: The numeric type of the axis.
    """

    CoordType: ElementRef = role(target="CoordType")
    Axis: ElementRef = role(target="NumType", ordered=True, external=True, cardinality=(1, 3))


@dataclass(kw_only=True)
class NumsRefSys(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The reference system of a numeric type.

    Attributes:
        NumType: The numeric type.
        RefSys: The meta object or coordinate type of the reference system.
        Axis: The axis of the reference system.
    """

    NumType: ElementRef = role(target="NumType")
    RefSys: ElementRef = role(
        target=("MetaObjectDef", "CoordType"), external=True, cardinality=(0, 1)
    )
    Axis: int | None = attribute()


@dataclass(kw_only=True)
class FormattedType(NumType, kind=ClassKind.CLASS):
    """
    A FORMAT type.

    Attributes:
        Format: The format as written in the model.
    """

    Format: str = attribute(mandatory=True)


@dataclass(kw_only=True)
class StructOfFormat(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The structure a formatted type is based on.

    Attributes:
        FormattedType: The formatted type.
        Struct: The structure.
    """

    FormattedType: ElementRef = role(target="FormattedType")
    Struct: ElementRef = role(target="Class", external=True, cardinality=(1, 1))

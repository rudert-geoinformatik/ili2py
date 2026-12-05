"""
IlisMeta16, TOPIC ModelData, the section

    /** Line types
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
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    MetaElement,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import DomainType


@dataclass(kw_only=True)
class LineForm(MetaElement, kind=ClassKind.CLASS):
    """A LINE FORM. MetaElement.Name := LineFormName as defined in the INTERLIS-Model"""


@dataclass(kw_only=True)
class LineFormStructure(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The structure of a line form.

    Attributes:
        LineForm: The line form.
        Structure: The structure.
    """

    LineForm: ElementRef = role(target="LineForm")
    Structure: ElementRef = role(target="Class", external=True, cardinality=(1, 1))


@dataclass(kw_only=True)
class LineType(DomainType, kind=ClassKind.CLASS):
    """
    A line type.

    Attributes:
        Kind: POLYLINE, DIRECTED POLYLINE, SURFACE or AREA.
        MaxOverlap: The maximum overlap as written in the model.
        Multi: If it is MULTI (2.4).
    """

    class KindEnum(StrEnum):
        Polyline = "Polyline"
        DirectedPolyline = "DirectedPolyline"
        Surface = "Surface"
        Area = "Area"

    Kind: KindEnum = attribute(mandatory=True)
    MaxOverlap: str | None = attribute()
    Multi: bool | None = attribute()


@dataclass(kw_only=True)
class LinesForm(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The line forms of a line type.

    Attributes:
        LineType: The line type.
        LineForm: The line form.
    """

    LineType: ElementRef = role(target="LineType")
    LineForm: ElementRef = role(target="LineForm", external=True, cardinality=(1, None))


@dataclass(kw_only=True)
class LineCoord(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The coordinate type of the vertices of a line type.

    Attributes:
        LineType: The line type.
        CoordType: The coordinate type.
    """

    LineType: ElementRef = role(target="LineType")
    CoordType: ElementRef = role(target="CoordType", external=True, cardinality=(0, 1))


@dataclass(kw_only=True)
class LineAttr(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The structure of the line attributes of a line type.

    Attributes:
        LineType: The line type.
        LAStructure: The structure.
    """

    LineType: ElementRef = role(target="LineType")
    LAStructure: ElementRef = role(target="Class", external=True, cardinality=(0, 1))

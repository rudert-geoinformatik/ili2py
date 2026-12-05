"""
IlisMeta16, TOPIC ModelData, the section

    /** Extended enumerations have complete definitions.
     *  Inherited nodes refer to base node
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    role,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import DomainType


@dataclass(kw_only=True)
class EnumTreeValueType(DomainType, kind=ClassKind.CLASS):
    """ALL OF an enumeration (TreeValueTypeOf)."""


@dataclass(kw_only=True)
class TreeValueTypeOf(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The enumeration of an enumeration tree value type.

    Attributes:
        ETVT: The enumeration tree value type.
        ET: The enumeration.
    """

    ETVT: ElementRef = role(target="EnumTreeValueType")
    ET: ElementRef = role(target="EnumType", external=True, cardinality=(1, 1))

"""
IlisMeta16, TOPIC ModelData, the section

    /** Enumerations
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    Strongness,
    attribute,
    role,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    ExtendableME,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import DomainType


@dataclass(kw_only=True)
class EnumType(DomainType, kind=ClassKind.CLASS):
    """
    An enumeration, its values are the tree of EnumNode below the top node.

    Attributes:
        Order: Unordered, ORDERED or CIRCULAR.
    """

    class OrderEnum(StrEnum):
        Unordered = "Unordered"
        Ordered = "Ordered"
        Circular = "Circular"

    Order: OrderEnum = attribute(mandatory=True)


@dataclass(kw_only=True)
class EnumNode(ExtendableME, kind=ClassKind.CLASS):
    """
    A node of an enumeration. MetaElement.Name := "TOP" for topnode, enumeration value
    (without constant prefix #) for all real nodes
    """


@dataclass(kw_only=True)
class TopNode(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The top node of an enumeration.

    Attributes:
        EnumType: The enumeration.
        TopNode: The top node.
    """

    EnumType: ElementRef = role(target="EnumType", strongness=Strongness.COMPOSITION)
    TopNode: ElementRef = role(target="EnumNode", ordered=True, cardinality=(1, 1))


@dataclass(kw_only=True)
class SubNode(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The nodes below a node, ORDERED.

    Attributes:
        ParentNode: The node above.
        Node: The node.
    """

    ParentNode: ElementRef = role(target="EnumNode", strongness=Strongness.COMPOSITION)
    Node: ElementRef = role(target="EnumNode", ordered=True)

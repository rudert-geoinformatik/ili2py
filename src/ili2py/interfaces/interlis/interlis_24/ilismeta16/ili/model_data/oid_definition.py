"""
IlisMeta16, TOPIC ModelData, the section

    /** OID Definition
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
class AnyOIDType(DomainType, kind=ClassKind.CLASS):
    """ANY OID."""


@dataclass(kw_only=True)
class ObjectOID(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The OID domain of the objects of a class, none if the class has no OID.

    Attributes:
        Class: The class.
        Oid: The domain, a text, numeric or ANY OID type.
    """

    Class: ElementRef = role(target="Class")
    Oid: ElementRef = role(target="DomainType", external=True, cardinality=(0, 1))


@dataclass(kw_only=True)
class BasketOID(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The OID domain of the baskets of a topic.

    Attributes:
        ForDataUnit: The basket.
        Oid: The domain, a text, numeric or ANY OID type.
    """

    ForDataUnit: ElementRef = role(target="DataUnit")
    Oid: ElementRef = role(target="DomainType", external=True, cardinality=(0, 1))

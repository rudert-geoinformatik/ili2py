"""
IlisMeta16, TOPIC ModelData, the section

    /** Types related to other types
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
class TypeRelatedType(DomainType, kind=ClassKind.CLASS, abstract=True):
    """A type built on another type (BaseType)."""


@dataclass(kw_only=True)
class BaseType(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The type a type related type is built on.

    Attributes:
        TRT: The type related type.
        BaseType: The type it is built on.
    """

    TRT: ElementRef = role(target="TypeRelatedType")
    BaseType: ElementRef = role(target="Type", external=True, cardinality=(1, 1))


@dataclass(kw_only=True)
class TypeRestriction(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A type the base type of a type related type is restricted to.

    Attributes:
        TRTR: The type related type.
        TypeRestriction: The type allowed.
    """

    TRTR: ElementRef = role(target="TypeRelatedType")
    TypeRestriction: ElementRef = role(target="Type", external=True)

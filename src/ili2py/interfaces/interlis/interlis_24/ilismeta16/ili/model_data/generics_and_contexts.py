"""
IlisMeta16, TOPIC ModelData, the section

    /** Generics and Contexts
     */  !! 2.4

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    IdentifiedObject,
    Strongness,
    role,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    MetaElement,
)


@dataclass(kw_only=True)
class Context(MetaElement, kind=ClassKind.CLASS):
    """A CONTEXT. MetaElement.Name := ContextName as defined in the INTERLIS-Model"""


@dataclass(kw_only=True)
class GenericDef(IdentifiedObject, kind=ClassKind.ASSOCIATION, oid=True):
    """
    A generic domain in a context or in a basket (deferred generics). OID:
    <Context-OID>.<GenericDomain->Name>

    Attributes:
        Context: The context or basket.
        GenericDomain: The generic domain.
    """

    Context: ElementRef = role(
        target=("Context", "DataUnit"), strongness=Strongness.COMPOSITION
    )
    GenericDomain: ElementRef = role(target="DomainType")


@dataclass(kw_only=True)
class ConcreteForGeneric(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A concrete domain of a generic domain.

    Attributes:
        GenericDef: The generic domain in its context.
        ConcreteDomain: The concrete domain.
    """

    GenericDef: ElementRef = role(target="GenericDef", strongness=Strongness.AGGREGATION)
    ConcreteDomain: ElementRef = role(target="DomainType")

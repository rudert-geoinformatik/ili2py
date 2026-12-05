"""
IlisMeta16, TOPIC ModelData, the section

    /** MetaObjects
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
    MetaElement,
)


@dataclass(kw_only=True)
class MetaBasketDef(ExtendableME, kind=ClassKind.CLASS):
    """
    A basket of meta objects (SIGN BASKET, REFSYSTEM BASKET). MetaElement.Name :=
    BasketName as defined in the INTERLIS-Model

    Attributes:
        Kind: Sign or reference system basket.
    """

    class KindEnum(StrEnum):
        SignB = "SignB"
        RefSystemB = "RefSystemB"

    Kind: KindEnum = attribute(mandatory=True)


@dataclass(kw_only=True)
class MetaDataUnit(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The topic of the meta objects of a meta basket.

    Attributes:
        MetaBasketDef: The meta basket.
        MetaDataTopic: The topic.
    """

    MetaBasketDef: ElementRef = role(target="MetaBasketDef")
    MetaDataTopic: ElementRef = role(target="DataUnit", external=True, cardinality=(1, 1))


@dataclass(kw_only=True)
class MetaObjectDef(MetaElement, kind=ClassKind.CLASS):
    """
    A meta object of a meta basket. MetaElement.Name := MetaObjectName as defined in the
    INTERLIS-Model

    Attributes:
        IsRefSystem: If it is a reference system.
    """

    IsRefSystem: bool = attribute(mandatory=True)


@dataclass(kw_only=True)
class MetaBasketMembers(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The meta objects of a meta basket.

    Attributes:
        MetaBasketDef: The meta basket.
        Member: The meta object.
    """

    MetaBasketDef: ElementRef = role(target="MetaBasketDef", strongness=Strongness.COMPOSITION)
    Member: ElementRef = role(target="MetaObjectDef")


@dataclass(kw_only=True)
class MetaObjectClass(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    The class of a meta object.

    Attributes:
        MetaObjectDef: The meta object.
        Class: The class.
    """

    MetaObjectDef: ElementRef = role(target="MetaObjectDef")
    Class: ElementRef = role(target="Class", cardinality=(1, 1))

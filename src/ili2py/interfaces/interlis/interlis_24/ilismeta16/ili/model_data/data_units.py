"""
IlisMeta16, TOPIC ModelData, the section

    /** DataUnits
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    CoreObject,
    ElementRef,
    attribute,
    role,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    ExtendableME,
)


@dataclass(kw_only=True)
class DataUnit(ExtendableME, kind=ClassKind.CLASS):
    """
    The basket of a topic.

    Attributes:
        Name: Always "BASKET" (`Name (EXTENDED): MANDATORY TEXT := "BASKET"`).
        ViewUnit: If the topic is a VIEW TOPIC.
        DataUnitName: The name of the topic.
    """

    Name: str = attribute(mandatory=True, default="BASKET")
    ViewUnit: bool = attribute(mandatory=True)
    DataUnitName: str = attribute(mandatory=True)


@dataclass(kw_only=True)
class Dependency(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A topic depends on another one (DEPENDS ON).

    Attributes:
        Using: The depending basket.
        Dependent: The basket depended on.
    """

    Using: ElementRef = role(target="DataUnit")
    Dependent: ElementRef = role(target="DataUnit", external=True)


@dataclass(kw_only=True)
class AllowedInBasket(CoreObject, kind=ClassKind.ASSOCIATION):
    """
    A class whose objects can be in the basket of a topic.

    Attributes:
        OfDataUnit: The basket.
        ClassInBasket: The class.
    """

    OfDataUnit: ElementRef = role(target="DataUnit")
    ClassInBasket: ElementRef = role(target="Class", external=True)

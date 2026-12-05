"""
IlisMeta16, TOPIC ModelData, the section

    /** Units
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass
from enum import StrEnum

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    attribute,
    structure,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    ExtendableME,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Expression


@dataclass(kw_only=True)
class Unit(ExtendableME, kind=ClassKind.CLASS):
    """
    A unit. MetaElement.Name := ShortName as defined in the INTERLIS-Model

    Attributes:
        Kind: Base, derived or composed unit.
        Definition: The definition, defined unless it is a base unit.
    """

    class KindEnum(StrEnum):
        BaseU = "BaseU"
        DerivedU = "DerivedU"
        ComposedU = "ComposedU"

    Kind: KindEnum = attribute(mandatory=True)
    Definition: Expression | None = structure()

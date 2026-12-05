"""
IlisMeta16, TOPIC ModelData, the section

    /** Bag type
     */

in the order of `IlisMeta16.ili`.
"""

from dataclasses import dataclass

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ClassKind,
    attribute,
    structure,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import (
    Multiplicity,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.related_types import (
    TypeRelatedType,
)


@dataclass(kw_only=True)
class MultiValue(TypeRelatedType, kind=ClassKind.CLASS):
    """
    A BAG OF or LIST OF, ili2c writes every structure attribute as one. MetaElement.Name :=
    "Type" because always defined within an attribute definition

    Attributes:
        Ordered: If it is a LIST.
        Multiplicity: The cardinality.
    """

    Ordered: bool = attribute(mandatory=True)
    Multiplicity: "Multiplicity | None" = structure()

import logging
from abc import ABC
from dataclasses import InitVar, dataclass, field
from typing import Any

from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    AttrOrParam as ImdAttrOrParam,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    BlackboxType as ImdBlackboxType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    BooleanType as ImdBooleanType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    Class as ImdClass,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    ClassRefType as ImdClassRefType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    CoordType as ImdCoordType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    EnumTreeValueType as ImdEnumTreeValueType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    EnumType as ImdEnumType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    FormattedType as ImdFormattedType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    LineType as ImdLineType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    Model as ImdModel,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    MultiValue as ImdMultiValue,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    NumType as ImdNumType,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    Role as ImdRole,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    SubModel as ImdSubmodel,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    TextType as ImdTextType,
)
from ili2py.mappers.helpers import Index, mandatory, mandatory_ref

# domains of the INTERLIS model which stand for a keyword of BaseType (refman 2.4, chapter 3.8)
# and therefore are labelled like their base type instead of their domain name
KEYWORD_DOMAINS = {
    "INTERLIS.BOOLEAN": "Boolean",
    "INTERLIS.NAME": "String",
    "INTERLIS.URI": "String",
}


@dataclass
class Base(ABC):
    oid: str
    name: str
    index: InitVar[Index]
    language: InitVar[str | None]
    # qualified name in the selected language, the oid stays the untranslated reference
    path: str = field(init=False)

    def __post_init__(self, index: Index, language: str | None = None):
        self.path = index.translated_path(self.oid, language)
        if language is not None:
            translated_name = index.translated_name(self.oid, language)
            if translated_name is None:
                logging.info(
                    f"No Translation was found for {self.oid} "
                    f"in language {language} => using original model."
                )
            else:
                self.name = translated_name

    @property
    def save_oid(self) -> str:
        return self.oid.replace(".", "_")


@dataclass
class Attribute(Base):
    type_definition: str
    mandatory: str

    @classmethod
    def from_imd(cls, attribute: ImdAttrOrParam, index: Index, language: str | None):
        type_name, is_mandatory = Attribute.handle_type(attribute, index, language)
        return cls(
            index=index,
            name=mandatory(attribute.name),
            oid=mandatory(attribute.tid),
            type_definition=type_name,
            mandatory="[1]" if is_mandatory else "[0..1]",
            language=language,
        )

    @staticmethod
    def handle_type(
        attribute: ImdAttrOrParam, index: Index, language: str | None
    ) -> tuple[str, bool]:
        type_definition = index.index[mandatory_ref(attribute.type_value)]
        name = Attribute.handle_type_trail(type_definition, index, language)
        return name, type_definition.mandatory

    @staticmethod
    def type_name(element: Any, index: Index, language: str | None) -> str:
        return index.translated_name(element.tid, language) or mandatory(element.name)

    @staticmethod
    def handle_type_trail(
        type_definition: (
            ImdTextType
            | ImdFormattedType
            | ImdBlackboxType
            | ImdNumType
            | ImdBooleanType
            | ImdMultiValue
            | ImdEnumType
            | ImdCoordType
            | ImdLineType
            | ImdEnumTreeValueType
            | ImdClassRefType
        ),
        index: Index,
        language: str | None,
    ) -> str:
        """
        Follows the type of an attribute up to the definition which names it in the diagram
        (refman 2.4, chapter 3.8: Type = ( BaseType | LineType )). An attribute which uses a
        DomainRef is labelled with the name of that domain. Anonymous types (named "TYPE" in
        the IMD) are followed via their super to the referenced domain, or labelled with
        their base type if there is none.
        """
        if isinstance(type_definition, ImdMultiValue):
            return Attribute.type_name(
                index.index[mandatory_ref(type_definition.base_type)], index, language
            )
        elif isinstance(type_definition, ImdClassRefType):
            return Attribute.type_name(
                index.index[index.class_related_type[type_definition.tid]], index, language
            )
        elif type_definition.name == "TYPE":
            if type_definition.super:
                return Attribute.handle_type_trail(
                    index.index[type_definition.super.ref], index, language
                )
            return Attribute.base_type_name(type_definition)
        elif type_definition.tid in KEYWORD_DOMAINS:
            return KEYWORD_DOMAINS[type_definition.tid]
        else:
            return Attribute.type_name(type_definition, index, language)

    @staticmethod
    def base_type_name(
        type_definition: (
            ImdTextType
            | ImdFormattedType
            | ImdBlackboxType
            | ImdNumType
            | ImdBooleanType
            | ImdEnumType
            | ImdCoordType
            | ImdLineType
            | ImdEnumTreeValueType
        ),
    ) -> str:
        if isinstance(type_definition, ImdTextType):
            return "String"
        elif isinstance(type_definition, ImdFormattedType):
            return "Formatted"
        elif isinstance(type_definition, ImdBlackboxType):
            return "BlackBox"
        elif isinstance(type_definition, ImdNumType):
            return "Number"
        elif isinstance(type_definition, ImdBooleanType):
            return "Boolean"
        elif isinstance(type_definition, (ImdEnumType, ImdEnumTreeValueType)):
            return "Enumeration"
        elif isinstance(type_definition, ImdCoordType):
            return "Coord"
        elif isinstance(type_definition, ImdLineType):
            return mandatory(type_definition.kind)
        else:
            logging.debug(
                f"Type was not handled correctly for UML preparation: {type_definition}"
            )
            return "UNKNOWN"


@dataclass
class Class(Base):
    attributes: list[Attribute]
    inherits_from: str | None
    association_attributes: list[Attribute] = field(default_factory=list)

    @classmethod
    def from_imd(cls, class_definition: ImdClass, index: Index, language: str | None):
        attributes = []
        if index.class_class_attribute.get(class_definition.tid):
            for attribute_tid in index.class_class_attribute[class_definition.tid]:
                attribute = index.index[attribute_tid]
                attributes.append(Attribute.from_imd(attribute, index, language))
        association_attributes = []
        for role_oid, *_ in Class.opposite_roles(class_definition.tid, index):
            role_object: ImdRole = index.index[role_oid]
            multiplicity = Index.role_multiplicity(role_object)
            minimum = multiplicity.min or 0
            maximum = "*" if multiplicity.max is None else multiplicity.max
            association_attributes.append(
                Attribute(
                    index=index,
                    oid=role_oid,
                    name=mandatory(role_object.name),
                    type_definition="Ref",
                    mandatory=f"{minimum}...{maximum}" if minimum != maximum else f"{minimum}",
                    language=language,
                )
            )

        return cls(
            index=index,
            name=mandatory(class_definition.name),
            oid=mandatory(class_definition.tid),
            inherits_from=class_definition.super.ref if class_definition.super else None,
            attributes=attributes,
            association_attributes=association_attributes,
            language=language,
        )

    @staticmethod
    def opposite_roles(class_tid: str, index: Index) -> list[tuple]:
        """
        The roles a class reaches over its associations, one entry of `association_bucket` per
        role. A role is opposite as soon as the class plays another role of the same
        association, so the alternatives of an OR role do not see their own role and a class
        on both ends of an association sees both roles.
        """
        roles = []
        for association_tid in dict.fromkeys(index.associated_classes.get(class_tid, [])):
            association_roles = index.association_bucket[association_tid]
            own_role_tids = {role[0] for role in association_roles if role[1] == class_tid}
            seen_role_tids = set()
            for role in association_roles:
                if role[0] in seen_role_tids or not own_role_tids - {role[0]}:
                    continue
                seen_role_tids.add(role[0])
                roles.append(role)
        return roles


@dataclass
class AssociationEnd(Base):
    """
    One role of an association, `classes` holds the tids of the classes it points to, more
    than one when the role is defined with OR (refman 2.3, 2.7.1).
    """

    multiplicity: str
    strongness: str
    classes: list[str]

    @classmethod
    def from_imd(cls, role: ImdRole, classes: list[str], index: Index, language: str | None):
        multiplicity = Index.role_multiplicity(role)
        return cls(
            index=index,
            name=mandatory(role.name),
            oid=mandatory(role.tid),
            multiplicity=Group.render_multiplicity(multiplicity.min, multiplicity.max),
            strongness=Group.render_strongness(role.strongness),
            classes=classes,
            language=language,
        )

    def classes_in(self, model_names: list[str] | None) -> list[str]:
        if model_names is None:
            return self.classes
        return [
            class_tid for class_tid in self.classes if class_tid.split(".")[0] in model_names
        ]


@dataclass
class Association(Base):
    """
    Represents an ili:Association with one end per role. Binary associations are drawn as
    connectors between the classes, n-ary ones as a node with a link to each end.
    """

    ends: list[AssociationEnd]

    @classmethod
    def from_imd(cls, association: ImdClass, index: Index, language: str | None):
        classes_by_role: dict[str, list[str]] = {}
        for role_tid, class_tid, *_ in index.association_bucket[association.tid]:
            classes_by_role.setdefault(role_tid, []).append(class_tid)
        return cls(
            index=index,
            name=mandatory(association.name),
            oid=mandatory(association.tid),
            ends=[
                AssociationEnd.from_imd(index.index[role_tid], classes, index, language)
                for role_tid, classes in classes_by_role.items()
            ],
            language=language,
        )

    @property
    def is_binary(self) -> bool:
        return len(self.ends) == 2

    def links(self, model_names: list[str] | None = None) -> list[tuple[AssociationEnd, str]]:
        """
        One (end, class tid) per end and OR alternative, restricted to the classes of the
        given models. Empty when less than two ends are left, nothing is drawn then.
        """
        links = [
            (end, class_tid) for end in self.ends for class_tid in end.classes_in(model_names)
        ]
        if len({end.oid for end, _ in links}) < 2:
            return []
        return links

    def connectors(
        self, model_names: list[str] | None = None
    ) -> list[tuple[AssociationEnd, str, AssociationEnd, str]]:
        """
        The connectors of a binary association, one per combination of the OR alternatives
        of both ends: (left end, left class tid, right end, right class tid).
        """
        links = self.links(model_names)
        left, right = self.ends
        return [
            (left, left_class, right, right_class)
            for left_end, left_class in links
            if left_end is left
            for right_end, right_class in links
            if right_end is right
        ]


@dataclass
class Group(Base, ABC):
    """
    Common base of ili:Model and ili:Topic
    """

    classes: list[Class]
    associations: list[Association]

    @staticmethod
    def handle_class(classes: list[Class], element: Any, index: Index, language: str | None):
        classes.append(Class.from_imd(element, index, language))

    @staticmethod
    def handle_association(
        associations: list[Association],
        association: ImdClass,
        index: Index,
        language: str | None,
    ):
        if index.association_bucket.get(association.tid):
            associations.append(Association.from_imd(association, index, language))

    @staticmethod
    def render_multiplicity(minimum, maximum) -> str:
        if minimum == 1 and maximum == 1:
            return "1"
        elif minimum == 0 and maximum == 0:
            # Cardinality / Multiplicity '0' is not implemented in mermaid
            return "0"
        elif minimum == 0 and maximum == 1:
            return "0..1"
        elif minimum == 1 and maximum is None:
            return "1..*"
        elif minimum == 0 and maximum is None:
            # Cardinality / Multiplicity '0..*' is not implemented in mermaid directly we
            # deliver empty string
            return "0..*"
        elif minimum is None and maximum is None:
            return "*"
        else:
            return f"{minimum}..{maximum}"

    @staticmethod
    def render_strongness(strongness: str):
        if strongness == "Assoc":
            # TODO: decide if we want to show direction of association with arrows at the end
            # of the connector
            logging.debug("Association is drawn without arrows currently!")
            return ""
        elif strongness == "Aggr":
            return "o"
        elif strongness == "Comp":
            return "*"
        else:
            logging.error(f"Unknown strongness: {strongness}")
            return ""


@dataclass
class TopicGroup(Group):
    """
    Represents an ili:Topic
    """

    @classmethod
    def from_imd(cls, sub_model: ImdSubmodel, index: Index, language: str | None):
        classes: list[Class] = []
        associations: list[Association] = []

        if index.class_in_package.get(sub_model.tid):
            for element_tid in index.class_in_package[sub_model.tid]:
                element = index.index[element_tid]
                cls.handle_class(classes, element, index, language)
        if index.association_in_package.get(sub_model.tid):
            for element_tid in index.association_in_package[sub_model.tid]:
                element = index.index[element_tid]
                cls.handle_association(associations, element, index, language)

        return cls(
            index=index,
            name=mandatory(sub_model.name),
            oid=mandatory(sub_model.tid),
            classes=classes,
            associations=associations,
            language=language,
        )


@dataclass
class ModelGroup(Group):
    """
    Represents an ili:Model
    """

    topic_groups: list[TopicGroup]

    @classmethod
    def from_imd(cls, model: ImdModel, index: Index, language: str | None):
        topics: list[TopicGroup] = []
        classes: list[Class] = []
        associations: list[Association] = []
        if index.submodel_in_package.get(model.tid):
            for element_tid in index.submodel_in_package[model.tid]:
                element = index.index[element_tid]
                cls.handle_topic(topics, element, index, language)
        if index.class_in_package.get(model.tid):
            for element_tid in index.class_in_package[model.tid]:
                element = index.index[element_tid]
                cls.handle_class(classes, element, index, language)
        if index.association_in_package.get(model.tid):
            for element_tid in index.association_in_package[model.tid]:
                element = index.index[element_tid]
                cls.handle_association(associations, element, index, language)
        return cls(
            index=index,
            language=language,
            name=mandatory(model.name),
            oid=mandatory(model.tid),
            topic_groups=topics,
            classes=classes,
            associations=associations,
        )

    @staticmethod
    def handle_topic(
        topics: list[TopicGroup], element: Any, index: Index, language: str | None
    ):
        if isinstance(element, ImdSubmodel):
            topics.append(TopicGroup.from_imd(element, index, language=language))


@dataclass
class Diagram(Base):
    """
    Represents the whole diagram with all nested items
    """

    model_groups: list[ModelGroup]
    # kept to translate elements which are rendered directly from the index
    translation_language: str | None = field(init=False)

    def __post_init__(self, index: Index, language: str | None):
        self.path = self.oid
        self.translation_language = language

    @classmethod
    def from_imd(cls, index: Index, language: str | None = None):
        models = []
        for model in index.types_bucket["Model"]:
            models.append(ModelGroup.from_imd(model, index, language))
        return cls(
            index=index,
            language=language,
            name=", ".join([model.name for model in models]),
            oid="diagram",
            model_groups=models,
        )

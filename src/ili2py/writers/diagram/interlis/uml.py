import logging
from abc import ABC
from dataclasses import InitVar, dataclass, field
from itertools import product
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
class AssociationEnd(Base):
    """
    One role of an association, the place where a line of the diagram touches a class. A
    role defined with OR (refman 2.3, 2.7.1) points to more than one class, the end keeps
    them all together, so the role is still one role and not a third end of the association.

    Attributes:
        multiplicity: The multiplicity of the role as the diagrams print it, e.g. `0..*`.
        strongness: The decoration of the role at the line, `o` for an aggregation, `*` for a
            composition and empty for a plain association.
        classes: The tids of the classes the role points to, one per OR alternative.
    """

    multiplicity: str
    strongness: str
    classes: list[str]

    @classmethod
    def from_imd(cls, role: ImdRole, classes: list[str], index: Index, language: str | None):
        """
        Creates the end out of a role of the IMD. The classes come from outside, the role
        itself knows only one of them, the index knows all.

        Args:
            role: The role of the IMD.
            classes: The tids of the classes the role points to.
            index: The index of the IMD.
            language: The language the name is translated to, None for the original model.

        Returns:
            The end of the association.
        """
        multiplicity = Index.role_multiplicity(role)
        return cls(
            index=index,
            name=mandatory(role.name),
            oid=mandatory(role.tid),
            multiplicity=AssociationEnd.render_multiplicity(
                multiplicity.min, multiplicity.max
            ),
            strongness=AssociationEnd.render_strongness(mandatory(role.strongness)),
            classes=classes,
            language=language,
        )

    def classes_in(self, model_names: list[str] | None) -> list[str]:
        """
        The classes of the end which belong to the drawn models. A class outside them has no
        box in the diagram, a line to it would end in the void.

        Args:
            model_names: The names of the drawn models, None to keep all classes.

        Returns:
            The tids of the classes in the drawn models.
        """
        if model_names is None:
            return self.classes
        return [
            class_tid for class_tid in self.classes if class_tid.split(".")[0] in model_names
        ]

    @staticmethod
    def render_multiplicity(minimum: int | None, maximum: int | None) -> str:
        """
        Prints a multiplicity the short way the diagrams like it, `1` instead of `1..1`.

        Args:
            minimum: The minimum of the multiplicity.
            maximum: The maximum of the multiplicity, None for `*`.

        Returns:
            The multiplicity as text.
        """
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
            # Cardinality / Multiplicity '0..*' is not implemented in mermaid directly, it
            # takes it as a plain label
            return "0..*"
        elif minimum is None and maximum is None:
            return "*"
        else:
            return f"{minimum}..{maximum}"

    @staticmethod
    def render_strongness(strongness: str) -> str:
        """
        Translates the strongness of a role (`Assoc`, `Aggr`, `Comp` in IlisMeta16) into the
        decoration the diagrams put at the end of the line.

        Args:
            strongness: The strongness of the role.

        Returns:
            `o` for an aggregation, `*` for a composition, empty otherwise.
        """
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
class Association(Base):
    """
    Represents an ili:Association with one end per role. A binary association is drawn as a
    connector between its two classes, an n-ary one has no such line, it gets a node of its
    own (a diamond in UML) with a link to each end.

    Attributes:
        ends: The ends of the association, one per role in the order of the IMD.
    """

    ends: list[AssociationEnd]

    @classmethod
    def from_imd(cls, association: ImdClass, index: Index, language: str | None):
        """
        Creates the association out of the IMD, with the ends taken from the index.

        Args:
            association: The association of the IMD.
            index: The index of the IMD.
            language: The language the names are translated to, None for the original model.

        Returns:
            The association.
        """
        return cls(
            index=index,
            name=mandatory(association.name),
            oid=mandatory(association.tid),
            ends=[
                AssociationEnd.from_imd(index.index[role_tid], classes, index, language)
                for role_tid, classes in Association.classes_by_role(
                    mandatory(association.tid), index
                ).items()
            ],
            language=language,
        )

    @staticmethod
    def classes_by_role(association_tid: str, index: Index) -> dict[str, list[str]]:
        """
        Groups the entries of `association_bucket` by their role. The bucket holds one entry
        per role and class, so a role with OR shows up more than once and would be taken
        for an additional end otherwise.

        Args:
            association_tid: The tid of the association.
            index: The index of the IMD.

        Returns:
            The tids of the classes per role tid, in the order of the bucket.
        """
        classes_by_role: dict[str, list[str]] = {}
        for role_tid, class_tid, *_ in index.association_bucket[association_tid]:
            classes_by_role.setdefault(role_tid, []).append(class_tid)
        return classes_by_role

    @property
    def is_binary(self) -> bool:
        """Whether the association has two roles and can be drawn as a single line."""
        return len(self.ends) == 2

    def links(self, model_names: list[str] | None = None) -> list[tuple[AssociationEnd, str]]:
        """
        The links of an n-ary association from its node to the classes. A single end left
        over would be a node with one lonely line, so nothing is drawn then.

        Args:
            model_names: The names of the drawn models, None to keep all classes.

        Returns:
            One (end, class tid) per end and OR alternative, empty when less than two ends
            are in the drawn models.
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
        The connectors of a binary association. An OR role fans out, every alternative gets
        its own line with the same role name and multiplicity, as UML editors draw it.

        Args:
            model_names: The names of the drawn models, None to keep all classes.

        Returns:
            One (left end, left class tid, right end, right class tid) per combination of
            the classes of both ends, empty when one end is not in the drawn models.
        """
        left, right = self.ends
        return [
            (left, left_class, right, right_class)
            for left_class, right_class in product(
                left.classes_in(model_names), right.classes_in(model_names)
            )
        ]


@dataclass
class Class(Base):
    attributes: list[Attribute]
    inherits_from: str | None
    # the roles the class reaches over its associations
    roles: list[AssociationEnd] = field(default_factory=list)

    @classmethod
    def from_imd(cls, class_definition: ImdClass, index: Index, language: str | None):
        attributes = []
        if index.class_class_attribute.get(class_definition.tid):
            for attribute_tid in index.class_class_attribute[class_definition.tid]:
                attribute = index.index[attribute_tid]
                attributes.append(Attribute.from_imd(attribute, index, language))
        roles = [
            AssociationEnd.from_imd(index.index[role_tid], classes, index, language)
            for role_tid, classes in Class.opposite_roles(
                mandatory(class_definition.tid), index
            ).items()
        ]
        return cls(
            index=index,
            name=mandatory(class_definition.name),
            oid=mandatory(class_definition.tid),
            inherits_from=class_definition.super.ref if class_definition.super else None,
            attributes=attributes,
            roles=roles,
            language=language,
        )

    @staticmethod
    def opposite_roles(class_tid: str, index: Index) -> dict[str, list[str]]:
        """
        The roles a class reaches over its associations. A role is opposite as soon as the
        class plays another role of the same association. That way an OR alternative does
        not see its own role, and a class on both ends of an association (e.g. a predecessor
        and successor relation) sees both roles instead of none.

        Args:
            class_tid: The tid of the class.
            index: The index of the IMD.

        Returns:
            The tids of the classes per opposite role tid.
        """
        roles: dict[str, list[str]] = {}
        for association_tid in dict.fromkeys(index.associated_classes.get(class_tid, [])):
            classes_by_role = Association.classes_by_role(association_tid, index)
            own_role_tids = {
                role_tid
                for role_tid, classes in classes_by_role.items()
                if class_tid in classes
            }
            for role_tid, classes in classes_by_role.items():
                if own_role_tids - {role_tid}:
                    roles[role_tid] = classes
        return roles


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
        """
        Adds the association to the group, as long as the index knows its roles.

        Args:
            associations: The associations of the group.
            association: The association of the IMD.
            index: The index of the IMD.
            language: The language the names are translated to, None for the original model.
        """
        if index.association_bucket.get(association.tid):
            associations.append(Association.from_imd(association, index, language))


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

import logging
from dataclasses import dataclass
from functools import cached_property
from typing import Any, Protocol

from ili2py.interfaces.interlis.interlis_24.ilismeta.ilismeta16_2022_10_10 import (
    AllowedInBasket,
    AnyOidtype,
    AttrOrParam,
    AxisSpec,
    BaseClass,
    Class,
    ClassRefType,
    ClassType,
    ConstraintType,
    CoordType,
    CoordTypeType,
    DataUnit,
    DataUnitType,
    Dependency,
    DomainTypeType,
    ExistenceConstraintType,
    ExplicitAssocAccess,
    ExtendableMetype,
    Ili1TransferElement,
    Import,
    LineForm,
    LinesForm,
    LineType,
    LineTypeType,
    MetaAttribute,
    MetaElementType,
    Model,
    ModelTranslation,
    Multiplicity,
    MultiValueType,
    ObjectType,
    Role,
    SetConstraintType,
    SimpleConstraintType,
    SubModel,
    TransferElement,
    UniqueConstraintType,
    View,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16 import DataSection


class HasOptionalRef(Protocol):
    """A reference element of the IMD (xsdata generated), it points by `ref` to a tid."""

    @property
    def ref(self) -> str | None:
        """The tid the reference points to, optional as xsdata generated it."""
        ...


def mandatory[T](value: T | None) -> T:
    """
    Narrows a value which xsdata generated as optional, but which is MANDATORY in
    IlisMeta16 (tests/data/ilismeta16/IlisMeta16.ili).

    Args:
        value: The value read from the IMD.

    Returns:
        The value itself.

    Raises:
        ValueError: If the value is missing, the IMD does not conform to IlisMeta16.
    """
    if value is None:
        raise ValueError("MANDATORY value of IlisMeta16 is missing in the IMD")
    return value


def mandatory_ref(reference: HasOptionalRef | None) -> str:
    """
    Narrows a reference (and its REF) which is MANDATORY in IlisMeta16, see `mandatory`.

    Args:
        reference: The reference element read from the IMD.

    Returns:
        The OID the reference points to.
    """
    return mandatory(mandatory(reference).ref)


@dataclass
class Reference:
    """
    An element of a model together with its type, as a lookup hands it out.

    Attributes:
        model: The name of the model the element belongs to.
        type: The class of the element in the metamodel dataclasses.
        instance: The element itself.
    """

    model: str
    type: type[Any]
    instance: Any


@dataclass
class TranslatedModel:
    """
    A model declared as TRANSLATION OF another model (ili2-refman_2006-04-13_d.pdf, 2.5.1).
    ili2c >= 5.6.7 writes it only as ModelTranslation basket with the Translation of its
    elements (ili24-metamodel_2022-06-17_d.pdf, 2.1.5), the original model is the only
    one in ModelData.

    Attributes:
        name: The name of the translated model, e.g. PlanDirecteurEnergiesRenouvelables_V1.
        language: The language of the translated model (Translation.Language).
        original: The tid of the original model, e.g. RichtplanungErneuerbareEnergien_V1.
        original_language: The language of the original model (Model.Language), None if the
            original model does not declare one.
    """

    name: str
    language: str
    original: str
    original_language: str | None


class Index:
    """
    The knowledge of an IMD in one place. The metamodel (IlisMeta16) links its elements by
    references only, the index walks them once and keeps every direction a reader needs as
    dict or list, so nobody has to walk the metamodel again. Keys and values are tids.

    Attributes:
        index: The index of all elements which have a TID. The TID is the key.
        models: The tids of the models in the order of the IMD, the last one is the root.
        root_model: The model the IMD was compiled for, the last one of `models`.
        imported_p: Which Package is imported by what packages. The key of the dict is the
            package tid which has a list of tid's of packages which are importing it.
            IMPORTANT: Explicit imports only!
        importing_p: The other direction as imported_p. Key is the package tid which has a list
            of package tid's it is exporting. IMPORTANT: Explicit imports only!
        depth_tree: The models by their import depth, each level a list of the models seen so
            far, starting with the root model (`assemble_depth_tree`).
        allowed_in_basket_class_in_basket: Key is the class tid, and it has a list of basket
            tid's which is in.
        allowed_in_basket_of_data_unit: The other direction as
            allowed_in_basket_class_in_basket (AllowedInBasket of IlisMeta16). Key is the tid
            of the DataUnit (the basket of a topic) and value is the list of the tids of the
            classes its objects may be of.
        transfer_class: A representation of the Class construct out of the imd which is
            specifically for parsing transfer data more easily. The key is the class tid and it
            has a list of tuple containing the order number of the attribute and the tid to the
            linked attribute.
        transfer_element: The other direction as transfer_class. The key is the attribute and
            the value is the element it is referenced to AttrOrParam OR ExplicitAssocAccess OR
            Role
        ili1_transfer_class: The INTERLIS 1 counterpart of transfer_class (Ili1TransferElement
            of IlisMeta16): key is the tid of a class, value is the list of the tids of the
            attributes and roles which are written as reference attributes in an ITF.
        ili1_ref_attr: The other direction as ili1_transfer_class: key is the tid of an
            attribute or role, value is the list of the classes in whose ITF table it is a
            reference attribute.
        base_class: The classes a class related type points to, seen from the class (BaseClass
            of IlisMeta16): key is the tid of the class, value is the list of the tids of the
            class related types (roles, REFERENCE TO, OBJECT OF, CLASS types) which have it as
            base class.
        class_related_type: The other direction as base_class: key is the tid of a class
            related type (e.g. a role), value is the tid of its base class, None until the IMD
            told it. For a role it is the class the role points to.
        coord_type: Key is the tid of the CoordType, value is a list of tid's to the linked
            coordinates (NumType).
        axis: The opposite direction of coord_type. The key is the tid of the axis related
            NumType and the value is the CoordType the element belongs to.
        line_type: The key is the tid of the LineType value is a list of tid's to the LineForm
            elements.
        line_form: The opposite direction of line_type. Key is the tid of the LineForm and
            value is the list of tid's of LineTypes which are of this LineForm.
        types_used_by_attributes: Key is the tid of a type (a structure for BAG/LIST OF),
            value is the list of the tids of the attributes using it.
        class_class_attribute: The key is the tid of Class of Kind Class and value is a list of
            tid's to the AttrOrParam which has attr_parent defined.
        class_class_parameter: The key is the tid of Class of Kind Class and value is a list of
            tid's to the AttrOrParam which has param_parent defined.
        class_association_attribute: The key is the tid of Class of Kind Association and value
            is a list of tid's to the AttrOrParam which has attr_parent defined.
        class_association_parameter: The key is the tid of Class of Kind Association and value
            is a list of tid's to the AttrOrParam which has param_parent defined.
        geometric_attributes: The tids of the attributes of a coord or line type.
        geometric_attributes_multi: The ones of them which are MULTI (INTERLIS 2.4), or a BAG
            or LIST of a structure holding a geometry.
        geometric_attributes_line_form: Key is the tid of a line attribute, value is the list
            of the tids of the line forms it allows (straights, arcs).
        geometric_attributes_point_like: The tids of the COORD attributes.
        geometric_attributes_line_like: The tids of the POLYLINE and DIRECTED POLYLINE
            attributes.
        geometric_attributes_polygon_like: The tids of the SURFACE and AREA attributes.
        geometric_classes: Key is the tid of a class, value is the list of the tids of its
            geometric attributes.
        association_role: Key is the tid of the association and value is the list of the tids
            of its roles.
        association_to_class_ref_attributes: Key is the tid of Class of kind Class and value is
            a list of tuple which contain the tid to the Role and the tid to the related Class
            kind Class. This is the the embedded reference, where the actual class gets the
            role as additional attribute in the transfer. It is taken from the IMD (Role with
            EmbeddedTransfer and TransferElement of the class), see `prepare_embedded_roles`.
        association_as_class_ref_attributes: Never filled, a leftover of an earlier way to
            decide the embedding.
        association_bucket: Key is the tid of an association, value is the list of its roles as
            tuple (role tid, tid of the class the role points to, strongness, min and max of
            the multiplicity, max None for *).
        associated_classes: Key is the tid of a class, value is the list of the tids of the
            associations one of whose roles points to it.
        aa_not_touched: The tids of the associations the old embedding rules
            (`associations_embedded`) did not decide, more than two roles. Nobody reads it.
        oid_types: The tid's of the domains which are OID types, see `prepare_oid_types`.
        types_bucket: The elements of the IMD by the name of their metamodel class, e.g.
            `types_bucket["EnumType"]`.
        types_kind_bucket: The same for elements with a kind, the key is `<class>.<kind>`, e.g.
            `Class.Structure`.
        type_super_classes: Key is the tid of an extending element, value is the list of the
            tids of all the elements it extends, the nearest first.
        type_sub_classes: Key is the tid of an extended element, value is the list of the tids
            of the elements extending it, directly or further down.
        metaelement_metaattributes: Key is the tid of a MetaElement, value is the list of the
            tids of its MetaAttributes (`!!@` of the model).
        elements_in_package: Key is the tid of the package (Model, Submodel) and value is a
            list of tid's of elements which are in the package.
        class_in_package: Key is the tid of the package, value is the list of the tids of its
            classes of kind Class.
        submodel_in_package: Key is the tid of a model, value is the list of the tids of its
            topics (SubModel).
        association_in_package: Key is the tid of the package, value is the list of the tids
            of its associations.
        elements_in_package_class_class: The same as class_in_package, taken from the
            MetaElements.
        elements_in_package_class_structure: Key is the tid of the package, value is the list
            of the tids of its structures.
        elements_in_package_class_association: The same as association_in_package, taken from
            the MetaElements.
        topic_basket: Key is the tid of the package (SubModel) and value is the tid of the
            corresponding basket.
        class_subclassed_by: Key is the tid of a class, value is the list of the tids of the
            classes extending it directly.
        dependency_depends_on: Key is the tid of a DataUnit (basket), value is the list of the
            tids of the DataUnits it depends on (DEPENDS ON of a topic).
        dependency_used_by: The other direction: key is the tid of a DataUnit, value is the
            list of the tids of the DataUnits depending on it.
        object_oid_in_submodel: Key is the tid of a topic, value is the tid of the OID domain
            of the objects of a class in it (OID AS).
        object_oid_in_model: The same per model.
        basket_oid_in_submodel: Key is the tid of a topic, value is the tid of its basket which
            defines a BASKET OID.
        basket_oid_in_model: The same per model.
        class_with_simple_constraints: Key is the tid of a class, value is the list of the tids
            of its simple constraints (MANDATORY CONSTRAINT and the like).
        class_with_existence_constraints: The same for EXISTENCE CONSTRAINT.
        class_with_unique_constraints: The same for UNIQUE.
        class_with_set_constraints: The same for SET CONSTRAINT.
        domain_with_simple_constraints: The simple constraints of a domain (INTERLIS 2.4),
            key is the tid of the domain.
        domain_with_existence_constraints: The same for EXISTENCE CONSTRAINT.
        domain_with_unique_constraints: The same for UNIQUE.
        domain_with_set_constraints: The same for SET CONSTRAINT.
        types_in_domain: Key is the tid of a package, value is the list of its domains (no
            local types of attributes and no axes).
        model_translations: Key is the tid of a MetaElement of an original model, value is a
            dict of language code to the translated name, see `handle_translation`.
        translated_models: Key is the tid of an original model which has a ModelTranslation
            basket in the IMD, value is the list of its translations (one per language), see
            `handle_translation`. Models not in here are untranslated, that is the same rule
            for the requested and the imported models.
    """

    def __init__(self, data_section: DataSection):
        """
        Args:
            data_section: The data section of the IMD, its ModelData and ModelTranslation
                baskets.
        """
        self.aa_not_touched: list = []
        self.index: dict = {}
        self.imported_p: dict = {}
        self.importing_p: dict = {}
        self.models: list = []

        self.allowed_in_basket_class_in_basket: dict = {}
        self.allowed_in_basket_of_data_unit: dict = {}

        self.transfer_class: dict = {}
        self.transfer_element: dict = {}

        self.ili1_transfer_class: dict = {}
        self.ili1_ref_attr: dict = {}

        self.base_class: dict = {}
        self.class_related_type: dict = {}

        self.coord_type: dict = {}
        self.axis: dict = {}

        self.line_type: dict = {}
        self.line_form: dict = {}

        self.types_used_by_attributes: dict = {}

        self.class_class_attribute: dict = {}
        self.class_class_parameter: dict = {}
        self.class_association_attribute: dict = {}
        self.class_association_parameter: dict = {}

        self.geometric_attributes: list = []
        self.geometric_attributes_multi: list = []
        self.geometric_attributes_line_form: dict = {}
        self.geometric_attributes_point_like: list = []
        self.geometric_attributes_line_like: list = []
        self.geometric_attributes_polygon_like: list = []

        self.geometric_classes: dict = {}

        self.association_role: dict = {}
        self.association_to_class_ref_attributes: dict = {}
        self.association_as_class_ref_attributes: dict = {}
        self.association_bucket: dict = {}
        self.associated_classes: dict = {}

        self.types_bucket: dict[str, list[Any]] = {}
        self.types_kind_bucket: dict[str, list[Any]] = {}
        self.type_super_classes: dict[str, list[str]] = {}
        self.type_sub_classes: dict[str, list[str]] = {}

        self.metaelement_metaattributes: dict = {}

        self.class_in_package: dict = {}
        self.submodel_in_package: dict = {}
        self.association_in_package: dict = {}
        self.elements_in_package: dict = {}
        self.elements_in_package_class_class: dict = {}
        self.elements_in_package_class_structure: dict = {}
        self.elements_in_package_class_association: dict = {}
        self.topic_basket: dict = {}
        self.class_subclassed_by: dict = {}

        self.dependency_depends_on: dict = {}
        self.dependency_used_by: dict = {}

        self.object_oid_in_submodel: dict = {}
        self.object_oid_in_model: dict = {}

        self.basket_oid_in_submodel: dict = {}
        self.basket_oid_in_model: dict = {}

        self.class_with_simple_constraints: dict = {}
        self.class_with_existence_constraints: dict = {}
        self.class_with_unique_constraints: dict = {}
        self.class_with_set_constraints: dict = {}
        self.domain_with_simple_constraints: dict = {}
        self.domain_with_existence_constraints: dict = {}
        self.domain_with_unique_constraints: dict = {}
        self.domain_with_set_constraints: dict = {}

        self.model_translations: dict[str, dict[str, str]] = {}
        self.translated_models: dict[str, list[TranslatedModel]] = {}

        self.types_in_domain: dict = {}

        self.depth_tree: list = []

        for basket in data_section.ModelData:
            for element in basket.choice:
                self.unwrap_tree(element)
        for basket in data_section.ModelData:
            for element in basket.choice:
                self.prepare_tree(element)

        for translation in data_section.ModelTranslation:
            self.handle_translation(translation)

        self.prepare_embedded_roles()
        self.oid_types: set = set()
        self.prepare_oid_types()

        self.root_model: str = self.models[-1]
        self.depth_tree.append([self.root_model])
        self.assemble_depth_tree(self.root_model, [self.root_model])
        # evaluated for its side effect: fills self.aa_not_touched
        _ = self.associations_embedded

    def assemble_depth_tree(self, model_name: str, visited_models: list):
        """
        Adds a level to `depth_tree` for the models a model imports which were not seen yet,
        then goes down into each of them.

        Args:
            model_name: The tid of the model.
            visited_models: The models seen so far, extended on the way.
        """
        selected_models = []
        for importing in self.importing_p[model_name]:
            if importing not in visited_models:
                visited_models.append(importing)
                selected_models.append(importing)
        if len(selected_models) > 0:
            self.depth_tree.append(self.depth_tree[-1] + selected_models)
        for importing in self.importing_p[model_name]:
            self.assemble_depth_tree(importing, visited_models)

    @staticmethod
    def role_multiplicity(role: Role) -> Multiplicity:
        """
        Returns the multiplicity of a role. It is optional in IlisMeta16, but ili2c always
        writes it. If it is missing, the INTERLIS default is used: {0..1} for the role of a
        composition, {0..*} otherwise (ili2-refman_2006-04-13_d.pdf, 2.7.3).

        Args:
            role: The role whose multiplicity is looked up.

        Returns:
            The multiplicity of the role.
        """
        if role.multiplicity and role.multiplicity.multiplicity:
            return role.multiplicity.multiplicity
        logging.warning(f"{role.tid} has no multiplicity, the INTERLIS default is used")
        return Multiplicity(min=0, max=1 if role.strongness == "Comp" else None)

    def prepare_tree(self, element: Any):
        """
        The second walk over the elements, once all of them are in `index`: the references are
        resolved and the element is sorted into the buckets of its type.

        Args:
            element: An element of a ModelData basket.
        """
        self.resolve_references(element)
        self.handle_types(element)

    def _follow_super_ref(self, element: ExtendableMetype, super_references_list: list):
        """
        Walks the Super chain of an element up, collects the tids it extends and registers the
        element as sub class at each of them (`type_sub_classes`).

        Args:
            element: The extending element.
            super_references_list: The tids collected so far, extended on the way.
        """
        if element.super is not None:
            reference = mandatory(element.super.ref)
            if reference not in self.type_sub_classes:
                self.type_sub_classes[reference] = []
            self.type_sub_classes[reference].append(mandatory(element.tid))
            if reference not in super_references_list:
                super_references_list.append(reference)
            self._follow_super_ref(self.index[reference], super_references_list)

    def handle_types(self, element: Any):
        """
        Sorts an element into `types_bucket` (and `types_kind_bucket`) and, if it extends
        another one, keeps its super types (`type_super_classes`).

        Args:
            element: An element of the IMD.
        """
        if element.__class__.__name__ not in self.types_bucket:
            self.types_bucket[element.__class__.__name__] = []
        self.types_bucket[element.__class__.__name__].append(element)
        if hasattr(element, "kind"):
            key = f"{element.__class__.__name__}.{element.kind}"
            if key not in self.types_kind_bucket:
                self.types_kind_bucket[key] = []
            self.types_kind_bucket[key].append(element)
        if hasattr(element, "super") and element.super is not None:
            super_references_list: list[str] = []
            self._follow_super_ref(element, super_references_list)
            if element.tid not in self.type_super_classes:
                self.type_super_classes[element.tid] = []
            self.type_super_classes[element.tid] += super_references_list

    def resolve_references(self, element: Any):
        """
        Helper method to resolve references between elements.

        IMPORTANT: the order in which the handle_... methods are called is important!!!

        Args:
            element: the element which is looked up and which references will be deconstructed.
        """
        if isinstance(element, MetaElementType):
            # we want to track all basic meta elements
            self.handle_element_in_package(element)
        if isinstance(element, Import):
            self.handle_import(element)
        elif isinstance(element, AllowedInBasket):
            self.handle_allowed_in_basket(element)
        elif isinstance(element, TransferElement):
            self.handle_transfer_element(element)
        elif isinstance(element, Ili1TransferElement):
            self.handle_ili1_transfer_element(element)
        elif isinstance(element, BaseClass):
            self.handle_base_class(element)
        elif isinstance(element, AxisSpec):
            self.handle_axis_spec(element)
        elif isinstance(element, LinesForm):
            self.handle_lines_form(element)
        elif isinstance(element, Role):
            self.handle_role(element)
        elif isinstance(element, AttrOrParam):
            self.handle_attr_or_param(element)
            self.handle_geometric(element)
            self.handle_multivalue_type(element)
        elif isinstance(element, MetaAttribute):
            self.handle_metaattribute(element)
        elif isinstance(element, Dependency):
            self.handle_dependency(element)
        elif isinstance(element, Class):
            self.handle_class(element)
        elif isinstance(element, ConstraintType):
            self.handle_constraint(element)
        if isinstance(element, DomainTypeType):
            self.handle_domain_type(element)

    def handle_import(self, element: Import):
        """
        Resolves the Import references between Models.

        Args:
            element: The import reference which will be handled.
        """
        # Null-safety checks to prevent AttributeError
        if element.imported_p is None or element.importing_p is None:
            return
        if not hasattr(element.imported_p, "ref") or element.imported_p.ref is None:
            return
        if not hasattr(element.importing_p, "ref") or element.importing_p.ref is None:
            return

        imported_p_bucket = self.imported_p[element.imported_p.ref]
        if element.imported_p.ref not in imported_p_bucket:
            imported_p_bucket.append(element.importing_p.ref)
        importing_p_bucket = self.importing_p[element.importing_p.ref]
        if element.importing_p.ref not in importing_p_bucket:
            importing_p_bucket.append(element.imported_p.ref)

    def handle_allowed_in_basket(self, element: AllowedInBasket):
        """
        Links a class and the baskets its objects may be in (AllowedInBasket of IlisMeta16),
        see `allowed_in_basket_class_in_basket` and `allowed_in_basket_of_data_unit`.

        Args:
            element: The allowed-in-basket reference which will be handled.
        """
        class_in_basket = mandatory_ref(element.class_in_basket)
        of_data_unit = mandatory_ref(element.of_data_unit)
        of_data_unit_bucket = self.allowed_in_basket_class_in_basket[class_in_basket]
        if of_data_unit not in of_data_unit_bucket:
            of_data_unit_bucket.append(of_data_unit)
        class_in_basket_bucket = self.allowed_in_basket_of_data_unit[of_data_unit]
        if class_in_basket not in class_in_basket_bucket:
            class_in_basket_bucket.append(class_in_basket)

    def handle_transfer_element(self, element: TransferElement):
        """
        Keeps the order ili2c transfers the attributes and roles of a class in
        (TransferElement of IlisMeta16), see `transfer_class` and `transfer_order`.

        Args:
            element: The transfer element reference.
        """
        transfer_class = mandatory_ref(element.transfer_class)
        transfer_element = mandatory(element.transfer_element)
        transfer_element_ref = mandatory(transfer_element.ref)
        transfer_class_bucket = self.transfer_class[transfer_class]
        self.transfer_element[transfer_element_ref] = transfer_class
        if transfer_element_ref not in transfer_class_bucket:
            transfer_class_bucket.append((transfer_element.order_pos, transfer_element_ref))

    def handle_ili1_transfer_element(self, element: Ili1TransferElement):
        """
        Keeps the reference attributes of a class in an INTERLIS 1 transfer
        (Ili1TransferElement of IlisMeta16), see `ili1_transfer_class`.

        Args:
            element: The ITF transfer element reference.
        """
        ili1_transfer_class = mandatory_ref(element.ili1_transfer_class)
        ili1_ref_attr = mandatory_ref(element.ili1_ref_attr)
        ili1_transfer_class_bucket = self.ili1_transfer_class[ili1_transfer_class]
        ili1_ref_bucket = self.ili1_ref_attr[ili1_ref_attr]
        if ili1_transfer_class not in ili1_ref_bucket:
            ili1_ref_bucket.append(ili1_transfer_class)
        if ili1_ref_attr not in ili1_transfer_class_bucket:
            ili1_transfer_class_bucket.append(ili1_ref_attr)

    def handle_base_class(self, element: BaseClass):
        """
        Links a class related type to its base class (BaseClass of IlisMeta16). A role is one
        of them, its base class is the class it points to, so the roles of an association are
        collected here as well (`association_bucket`, `associated_classes`).

        Args:
            element: The base class reference.
        """
        base_class_ref = mandatory_ref(element.base_class)
        crt_ref = mandatory_ref(element.crt)
        base_class_bucket = self.base_class[base_class_ref]
        self.class_related_type[crt_ref] = base_class_ref
        if crt_ref not in base_class_bucket:
            base_class_bucket.append(crt_ref)

        # handle association unwrapping
        base_class = self.index[base_class_ref]
        class_related_type = self.index[crt_ref]
        if isinstance(base_class, Class) and isinstance(class_related_type, Role):
            # this is an association part
            association = self.index[mandatory_ref(class_related_type.association)]
            multiplicity = Index.role_multiplicity(class_related_type)
            if association.tid not in self.association_bucket:
                self.association_bucket[association.tid] = []
            self.association_bucket[association.tid].append(
                (
                    class_related_type.tid,
                    base_class.tid,
                    class_related_type.strongness,
                    multiplicity.min,
                    multiplicity.max,
                )
            )
            if base_class.tid not in self.associated_classes:
                self.associated_classes[base_class.tid] = []
            self.associated_classes[base_class.tid].append(association.tid)

    def handle_axis_spec(self, element: AxisSpec):
        """
        Links a coord type and its axes, see `coord_type` and `axis`.

        Args:
            element: The axis reference.
        """
        coord_type = mandatory_ref(element.coord_type)
        axis = mandatory_ref(element.axis)
        coord_type_bucket = self.coord_type[coord_type]
        self.axis[axis] = coord_type
        if axis not in coord_type_bucket:
            coord_type_bucket.append(axis)

    def handle_lines_form(self, element: LinesForm):
        """
        Links a line type and its line forms (straights, arcs, own ones), see `line_type` and
        `line_form`.

        Args:
            element: The line form reference.
        """
        line_form = mandatory_ref(element.line_form)
        line_type = mandatory_ref(element.line_type)
        line_form_bucket = self.line_form[line_form]
        line_type_bucket = self.line_type[line_type]
        if line_form not in line_type_bucket:
            line_type_bucket.append(line_form)
        if line_type not in line_form_bucket:
            line_form_bucket.append(line_type)

    def handle_role(self, element: Role):
        """
        Adds a role to its association, see `association_role`.

        Args:
            element: The role.
        """
        # a Role is always part of an association (AssocRole)
        association = mandatory_ref(element.association)
        if association not in self.association_role:
            self.association_role[association] = []
        self.association_role[association].append(element.tid)

    def handle_metaattribute(self, element: MetaAttribute):
        """
        Adds a meta attribute to the element it describes, see `metaelement_metaattributes`.

        Args:
            element: The meta attribute.
        """
        meta_element = mandatory_ref(element.meta_element)
        if meta_element not in self.metaelement_metaattributes:
            self.metaelement_metaattributes[meta_element] = []
        self.metaelement_metaattributes[meta_element].append(element.tid)

    def handle_element_in_package(self, element: MetaElementType):
        """
        Sorts a MetaElement into the package it belongs to (`elements_in_package` and the
        buckets by kind of class), a basket into `topic_basket` and its BASKET OID into
        `basket_oid_in_submodel` / `basket_oid_in_model`.

        Args:
            element: The MetaElement.
        """
        if (
            element.element_in_package
            and hasattr(element.element_in_package, "ref")
            and element.element_in_package.ref
        ):
            if element.element_in_package.ref not in self.elements_in_package:
                self.elements_in_package[element.element_in_package.ref] = []
            self.elements_in_package[element.element_in_package.ref].append(element.tid)
        if isinstance(element, DataUnitType) and (
            element.element_in_package
            and hasattr(element.element_in_package, "ref")
            and element.element_in_package.ref
        ):
            self.topic_basket[element.element_in_package.ref] = element.tid
            if element.oid:
                package = self.index[element.element_in_package.ref]
                if isinstance(package, SubModel):
                    self.basket_oid_in_submodel[package.tid] = element.tid
                    package = self.index[mandatory_ref(package.element_in_package)]
                self.basket_oid_in_model[package.tid] = element.tid
        if isinstance(element, ClassType):
            if element.kind == "Class":
                if (
                    element.element_in_package
                    and hasattr(element.element_in_package, "ref")
                    and element.element_in_package.ref
                    not in self.elements_in_package_class_class
                ):
                    self.elements_in_package_class_class[element.element_in_package.ref] = []
                if element.element_in_package and hasattr(element.element_in_package, "ref"):
                    self.elements_in_package_class_class[
                        element.element_in_package.ref
                    ].append(element.tid)
            elif element.kind == "Structure":
                if (
                    element.element_in_package
                    and hasattr(element.element_in_package, "ref")
                    and element.element_in_package.ref
                    not in self.elements_in_package_class_structure
                ):
                    self.elements_in_package_class_structure[
                        element.element_in_package.ref
                    ] = []
                if element.element_in_package and hasattr(element.element_in_package, "ref"):
                    self.elements_in_package_class_structure[
                        element.element_in_package.ref
                    ].append(element.tid)
            elif element.kind == "Association":
                if (
                    element.element_in_package
                    and hasattr(element.element_in_package, "ref")
                    and element.element_in_package.ref
                    not in self.elements_in_package_class_association
                ):
                    self.elements_in_package_class_association[
                        element.element_in_package.ref
                    ] = []
                if element.element_in_package and hasattr(element.element_in_package, "ref"):
                    self.elements_in_package_class_association[
                        element.element_in_package.ref
                    ].append(element.tid)
            else:
                logging.debug(
                    f"Element kind of Class type was not handled correctly: {element}"
                )

    def handle_dependency(self, element: Dependency):
        """
        Keeps the DEPENDS ON of a topic in both directions, see `dependency_depends_on` and
        `dependency_used_by`.

        Args:
            element: The dependency.
        """
        if element.using and hasattr(element.using, "ref") and element.using.ref:
            if element.using.ref not in self.dependency_used_by:
                self.dependency_used_by[element.using.ref] = []
            if (
                element.dependent
                and hasattr(element.dependent, "ref")
                and element.dependent.ref
            ):
                self.dependency_used_by[element.using.ref].append(element.dependent.ref)
        if element.dependent and hasattr(element.dependent, "ref") and element.dependent.ref:
            if element.dependent.ref not in self.dependency_depends_on:
                self.dependency_depends_on[element.dependent.ref] = []
            if element.using and hasattr(element.using, "ref") and element.using.ref:
                self.dependency_depends_on[element.dependent.ref].append(element.using.ref)

    def unwrap_tree(self, element: Any):
        """
        Helper method to assemble a one dimensional index with the elements unique
        identifiers *tid* as the key.

        Args:
            element: The object to inspect for flattening.
        """
        if hasattr(element, "tid"):
            if element.tid is None:
                # element had no tid
                logging.debug(f"Element {element} had no tid and is not added to the index.")
            else:
                # tid is not None
                # the element has already a unique identifier. we can use this in the index
                if element.tid in self.index:
                    raise LookupError(
                        f"Element {element.tid} was already in tree. "
                        f"Thats not allowed! {element} {self.index[element.tid]}"
                    )
                else:
                    self.index[element.tid] = element
                if isinstance(element, Model):
                    if element.tid not in self.imported_p:
                        self.imported_p[element.tid] = []
                    if element.tid not in self.importing_p:
                        self.importing_p[element.tid] = []
                    self.models.append(element.tid)
                elif isinstance(element, SubModel):
                    if (
                        element.element_in_package
                        and element.element_in_package.ref not in self.submodel_in_package
                    ):
                        self.submodel_in_package[element.element_in_package.ref] = []
                    if element.element_in_package:
                        self.submodel_in_package[element.element_in_package.ref].append(
                            element.tid
                        )

                elif isinstance(element, DataUnit):
                    if element.tid not in self.allowed_in_basket_of_data_unit:
                        self.allowed_in_basket_of_data_unit[element.tid] = []

                elif isinstance(element, Class):
                    if element.tid not in self.allowed_in_basket_class_in_basket:
                        self.allowed_in_basket_class_in_basket[element.tid] = []
                    if element.tid not in self.transfer_class:
                        self.transfer_class[element.tid] = []
                    if element.tid not in self.ili1_transfer_class:
                        self.ili1_transfer_class[element.tid] = []
                    if element.tid not in self.base_class:
                        self.base_class[element.tid] = []
                    if element.kind == "Class":
                        if (
                            element.element_in_package
                            and element.element_in_package.ref not in self.class_in_package
                        ):
                            self.class_in_package[element.element_in_package.ref] = []
                        if element.element_in_package:
                            self.class_in_package[element.element_in_package.ref].append(
                                element.tid
                            )
                    if element.kind == "Association":
                        if (
                            element.element_in_package
                            and element.element_in_package.ref
                            not in self.association_in_package
                        ):
                            self.association_in_package[element.element_in_package.ref] = []
                        if element.element_in_package:
                            self.association_in_package[element.element_in_package.ref].append(
                                element.tid
                            )

                elif isinstance(element, View):
                    if element.tid not in self.allowed_in_basket_class_in_basket:
                        self.allowed_in_basket_class_in_basket[element.tid] = []
                    if element.tid not in self.transfer_class:
                        self.transfer_class[element.tid] = []

                elif isinstance(element, AttrOrParam):
                    if (
                        element.type_value
                        and hasattr(element.type_value, "ref")
                        and element.type_value.ref
                    ):
                        type_definition = self.index[element.type_value.ref]
                        type_ref = type_definition.tid
                        if (
                            isinstance(type_definition, MultiValueType)
                            and type_definition.name == "TYPE"
                        ):
                            type_ref = mandatory_ref(type_definition.base_type)
                        if type_ref not in self.types_used_by_attributes:
                            self.types_used_by_attributes[type_ref] = []
                        self.types_used_by_attributes[type_ref].append(element.tid)
                    if element.tid not in self.transfer_element:
                        self.transfer_element[element.tid] = None
                    if element.tid not in self.ili1_ref_attr:
                        self.ili1_ref_attr[element.tid] = []

                elif isinstance(element, ExplicitAssocAccess):
                    if element.tid not in self.transfer_element:
                        self.transfer_element[element.tid] = None

                elif isinstance(element, Role):
                    if element.tid not in self.transfer_element:
                        self.transfer_element[element.tid] = None
                    if element.tid not in self.ili1_ref_attr:
                        self.ili1_ref_attr[element.tid] = []
                    if element.tid not in self.class_related_type:
                        self.class_related_type[element.tid] = None

                elif isinstance(element, (ClassRefType, ObjectType)):
                    if element.tid not in self.class_related_type:
                        self.class_related_type[element.tid] = None

                elif isinstance(element, CoordType):
                    if element.tid not in self.coord_type:
                        self.coord_type[element.tid] = []

                elif isinstance(element, LineType):
                    if element.tid not in self.line_type:
                        self.line_type[element.tid] = []

                elif isinstance(element, LineForm):
                    if element.tid not in self.line_form:
                        self.line_form[element.tid] = []

    def prepare_embedded_roles(self):
        """
        Collects the roles which are embedded as reference in the objects of a class in the
        transfer. ili2c decides this and writes it into the IMD: the Role has EmbeddedTransfer
        and is a TransferElement of the class. So it is taken from there and not derived from
        the multiplicities (which failed e.g. for 1:1 associations).

        TransferElement lists inherited roles again for each sub class, those are skipped,
        the dataclass inherits the attribute from the super class.
        """
        for class_tid, transfer_elements in self.transfer_class.items():
            if self.index[class_tid].kind != "Class":
                # objects of an association class carry their roles themselves
                continue
            inherited_elements = {
                element_tid
                for super_class_tid in self._super_classes(class_tid)
                for _, element_tid in self.transfer_class.get(super_class_tid, [])
            }
            attributes = []
            for _, element_tid in sorted(transfer_elements, key=lambda item: item[0] or 0):
                role = self.index[element_tid]
                if (
                    not isinstance(role, Role)
                    or not role.embedded_transfer
                    or element_tid in inherited_elements
                ):
                    continue
                linked = self.class_related_type[element_tid]
                if not isinstance(linked, list):
                    linked = [linked]
                # multiple classes can be linked with additional logical operator
                # (currently OR is what is implemented according to ref manual)
                for linked_class in linked:
                    attributes.append((element_tid, linked_class))
            if attributes:
                self.association_to_class_ref_attributes[class_tid] = attributes

    def prepare_oid_types(self):
        """
        Collects the domains which are OID types. The IMD does not tell it for OID TEXT and
        OID NUM, ili2c writes them as plain TextType and NumType, only OID ANY gets
        AnyOIDType (https://github.com/claeis/ili2c/issues/168). It matters for the transfer,
        in INTERLIS 2.3 an attribute of an OID type is encoded as <attr OID="..."/>.

        Temporary fix until the IMD tells it: a domain is an OID type if it is an AnyOIDType,
        if it is used as OID of a class or a basket (OID AS, BASKET OID AS) or if it is one of
        the predefined OID domains of INTERLIS. An OID domain which is never used as OID and
        an anonymous OID type of an attribute (e.g. TextID : OID TEXT*34) are not found.
        """
        self.oid_types.update(["INTERLIS.I32OID", "INTERLIS.STANDARDOID", "INTERLIS.UUIDOID"])
        for element in self.index.values():
            if isinstance(element, AnyOidtype):
                self.oid_types.add(element.tid)
            elif isinstance(element, (Class, DataUnit)) and element.oid is not None:
                self.oid_types.add(mandatory(element.oid.ref))

    def is_oid_type(self, type_tid: str) -> bool:
        """
        Checks if a type is an OID type, the super types are followed (e.g. the local type of
        an attribute which extends an OID domain), see `prepare_oid_types`.

        Args:
            type_tid: The tid of the type.

        Returns:
            True if the type or one of its super types is an OID type.
        """
        while True:
            if type_tid in self.oid_types:
                return True
            type_object = self.index.get(type_tid)
            if type_object is None or getattr(type_object, "super", None) is None:
                return False
            type_tid = mandatory(type_object.super.ref)

    def _super_classes(self, class_tid: str) -> list[str]:
        """
        The classes a class extends, the nearest first.

        Args:
            class_tid: The tid of the class.

        Returns:
            The tids of the super classes.
        """
        super_classes = []
        class_object = self.index[class_tid]
        while class_object.super is not None:
            super_class_tid = mandatory(class_object.super.ref)
            super_classes.append(super_class_tid)
            class_object = self.index[super_class_tid]
        return super_classes

    def inherits_oid(self, class_tid: str) -> bool:
        """
        If a class extends one with an OID definition. The IMD writes the OID only at the
        class defining it, the extending ones inherit it.

        Args:
            class_tid: The tid of the class or association.

        Returns:
            True if a super class defines an OID.
        """
        return any(self.index[super_tid].oid for super_tid in self._super_classes(class_tid))

    def transfer_order(self, class_tid: str) -> dict[str, int]:
        """
        The position of the attributes and roles of a class in the transfer, as ili2c writes
        it into the IMD (TransferElement).

        Args:
            class_tid: The tid of the class or association.

        Returns:
            The position, key is the tid of the attribute or role.
        """
        return {
            element_tid: position or 0
            for position, element_tid in self.transfer_class.get(class_tid, [])
        }

    def handle_attr_or_param(self, element: AttrOrParam):
        """
        Adds an attribute (or a parameter) to the class or association it belongs to, see
        `class_class_attribute` and `class_association_attribute`. A parameter is added to the
        attributes as well, `class_class_parameter` and `class_association_parameter` stay
        empty.

        Args:
            element: The attribute or parameter.
        """
        if element.attr_parent:
            referenced_class = self.index[element.attr_parent.ref]
            if referenced_class.kind in ["Class", "Structure"]:
                if element.attr_parent.ref not in self.class_class_attribute:
                    self.class_class_attribute[element.attr_parent.ref] = []
                self.class_class_attribute[element.attr_parent.ref].append(element.tid)
            elif referenced_class.kind == "Association":
                if element.attr_parent.ref not in self.class_association_attribute:
                    self.class_association_attribute[element.attr_parent.ref] = []
                self.class_association_attribute[element.attr_parent.ref].append(element.tid)
        elif element.param_parent:
            referenced_class = self.index[element.param_parent.ref]
            if referenced_class.kind in ["Class", "Structure"]:
                if element.param_parent.ref not in self.class_class_attribute:
                    self.class_class_attribute[element.param_parent.ref] = []
                self.class_class_attribute[element.param_parent.ref].append(element.tid)
            elif referenced_class.kind == "Association":
                if element.param_parent.ref not in self.class_association_attribute:
                    self.class_association_attribute[element.param_parent.ref] = []
                self.class_association_attribute[element.param_parent.ref].append(element.tid)

    def handle_class(self, element: Class):
        """
        Keeps the OID domain of the objects per topic and model (`object_oid_in_submodel`,
        `object_oid_in_model`) and which class extends which (`class_subclassed_by`).

        Args:
            element: The class, structure, association or view.
        """
        if element.oid and element.element_in_package:
            package = self.index[element.element_in_package.ref]
            if isinstance(package, SubModel):
                self.object_oid_in_submodel[package.tid] = element.oid.ref
                package = self.index[mandatory_ref(package.element_in_package)]
            self.object_oid_in_model[package.tid] = element.oid.ref
        if element.super:
            if element.super.ref not in self.class_subclassed_by:
                self.class_subclassed_by[element.super.ref] = []
            self.class_subclassed_by[element.super.ref].append(element.tid)

    def handle_constraint(self, element: ConstraintType):
        """
        Adds a constraint to the class or domain it applies to, by its kind, see the
        `class_with_*_constraints` and `domain_with_*_constraints`.

        Args:
            element: The constraint.
        """
        if isinstance(element, SimpleConstraintType):
            if element.to_class:
                if element.to_class.ref not in self.class_with_simple_constraints:
                    self.class_with_simple_constraints[element.to_class.ref] = []
                self.class_with_simple_constraints[element.to_class.ref].append(element.tid)
            if element.to_domain:
                if element.to_domain.ref not in self.domain_with_simple_constraints:
                    self.domain_with_simple_constraints[element.to_domain.ref] = []
                self.domain_with_simple_constraints[element.to_domain.ref].append(element.tid)
        elif isinstance(element, ExistenceConstraintType):
            if element.to_class:
                if element.to_class.ref not in self.class_with_existence_constraints:
                    self.class_with_existence_constraints[element.to_class.ref] = []
                self.class_with_existence_constraints[element.to_class.ref].append(element.tid)
            if element.to_domain:
                if element.to_domain.ref not in self.domain_with_existence_constraints:
                    self.domain_with_existence_constraints[element.to_domain.ref] = []
                self.domain_with_existence_constraints[element.to_domain.ref].append(
                    element.tid
                )
        elif isinstance(element, UniqueConstraintType):
            if element.to_class:
                if element.to_class.ref not in self.class_with_unique_constraints:
                    self.class_with_unique_constraints[element.to_class.ref] = []
                self.class_with_unique_constraints[element.to_class.ref].append(element.tid)
            if element.to_domain:
                if element.to_domain.ref not in self.domain_with_unique_constraints:
                    self.domain_with_unique_constraints[element.to_domain.ref] = []
                self.domain_with_unique_constraints[element.to_domain.ref].append(element.tid)
        elif isinstance(element, SetConstraintType):
            if element.to_class:
                if element.to_class.ref not in self.class_with_set_constraints:
                    self.class_with_set_constraints[element.to_class.ref] = []
                self.class_with_set_constraints[element.to_class.ref].append(element.tid)
            if element.to_domain:
                if element.to_domain.ref not in self.domain_with_set_constraints:
                    self.domain_with_set_constraints[element.to_domain.ref] = []
                self.domain_with_set_constraints[element.to_domain.ref].append(element.tid)
        else:
            logging.warning(f"Constraint was not handled as expected: {element}")

    def handle_domain_type(self, element: DomainTypeType):
        """
        Adds a domain to its package (`types_in_domain`), the local types of attributes
        (`TYPE`) and the axes of coord types are no domains.

        Args:
            element: The type.
        """
        if element.name not in ["TYPE", "C1", "C2", "C3"] and element.element_in_package:
            if element.element_in_package.ref not in self.types_in_domain:
                self.types_in_domain[element.element_in_package.ref] = []
            self.types_in_domain[element.element_in_package.ref].append(element)

    def handle_geometric(
        self,
        element: AttrOrParam,
        origin_type: CoordType | LineType | None = None,
        multi: bool = False,
    ):
        """
        Sorts an attribute of a coord or line type into the geometric buckets (point, line,
        polygon like, multi, line forms, `geometric_classes`). A structure holding a geometry
        passes it on to the attributes using the structure, so an attribute of a BAG OF such
        a structure counts as multi geometry.

        Args:
            element: The attribute.
            origin_type: The geometric type when passed on from a structure, None to take
                the type of the attribute.
            multi: If the geometry passed on is multi.
        """
        type_definition = origin_type or self.index[mandatory_ref(element.type_value)]
        if isinstance(type_definition, (CoordType, LineType)):
            inner_multi = multi if origin_type else bool(type_definition.multi)
            if element.tid not in self.geometric_attributes:
                self.geometric_attributes.append(element.tid)
            if inner_multi and element.tid not in self.geometric_attributes_multi:
                self.geometric_attributes_multi.append(element.tid)
            if isinstance(type_definition, CoordTypeType):
                if element.tid not in self.geometric_attributes_point_like:
                    self.geometric_attributes_point_like.append(element.tid)
            elif isinstance(type_definition, LineTypeType) and type_definition.kind in [
                "Polyline",
                "DirectedPolyline",
            ]:
                if element.tid not in self.geometric_attributes_line_like:
                    self.geometric_attributes_line_like.append(element.tid)
            elif isinstance(type_definition, LineTypeType) and type_definition.kind in [
                "Surface",
                "Area",
            ]:
                if element.tid not in self.geometric_attributes_polygon_like:
                    self.geometric_attributes_polygon_like.append(element.tid)
            else:
                logging.debug(f"Unexpected geometric type {type_definition}")
            if (
                element.attr_parent
                and hasattr(element.attr_parent, "ref")
                and element.attr_parent.ref
            ):
                class_definition: Class = self.index[element.attr_parent.ref]
                if class_definition.tid not in self.geometric_classes:
                    self.geometric_classes[class_definition.tid] = []
                self.geometric_classes[class_definition.tid].append(element.tid)
                # adding attribute info level to index
                if (
                    isinstance(type_definition, LineType)
                    and element.tid not in self.geometric_attributes_line_form
                ):
                    self.geometric_attributes_line_form[element.tid] = self.line_type[
                        type_definition.tid
                    ]
                for attribute_oid in self.types_used_by_attributes.get(
                    class_definition.tid, []
                ):
                    # the geometric class was used as a type for another class attribute
                    structure_attribute = self.index[attribute_oid]
                    if structure_attribute.type_value and hasattr(
                        structure_attribute.type_value, "ref"
                    ):
                        structure_attribute_type = self.index[
                            structure_attribute.type_value.ref
                        ]
                        multi = inner_multi
                        if structure_attribute_type.multiplicity and (
                            structure_attribute_type.multiplicity.multiplicity.max is None
                            or structure_attribute_type.multiplicity.multiplicity.max > 1
                        ):
                            multi = True
                        self.handle_geometric(structure_attribute, type_definition, multi)
            else:
                logging.debug(
                    f"Element {element.tid} has no attr_parent or attr_parent.ref is None"
                )

    def handle_multivalue_type(self, element: AttrOrParam):
        """
        Does nothing yet, BAG and LIST OF are taken from the attribute types where they are
        needed.

        Args:
            element: The attribute.
        """
        pass

    def enum_node_paths(self, enum_type_tid: str) -> list[tuple[str, ...]]:
        """
        The values of an enumeration as paths of the tids of their EnumNodes, depth first,
        every node of the tree included (a leaf is a path no other one continues).

        An extended enumeration (`Super`) keeps the values of its base, the IMD lists only
        the nodes the extension refines or adds: `red` of the base refined to `red (dark,
        light)` gives `red`, `red.dark`, `red.light` in the place of `red`, the other values
        of the base stay where they are (refman 2.3, 2.8.2).

        Args:
            enum_type_tid: The tid of the EnumType.

        Returns:
            The paths in the order of the enumeration.
        """
        own = self._enum_child_paths(f"{enum_type_tid}.TOP", ())
        enum_type = self.index[enum_type_tid]
        if enum_type.super is None:
            return own
        own_by_value = {self.enum_value_of(path): path for path in own}
        merged: dict[str, tuple[str, ...]] = {}
        for base_path in self.enum_node_paths(mandatory_ref(enum_type.super)):
            base_value = self.enum_value_of(base_path)
            if base_value in merged:
                # its refinement came with the node above already
                continue
            refined = {
                value: path
                for value, path in own_by_value.items()
                if (value == base_value or value.startswith(f"{base_value}."))
                and value not in merged
            }
            merged |= refined or {base_value: base_path}
        merged |= {value: path for value, path in own_by_value.items() if value not in merged}
        return list(merged.values())

    def enum_value_of(self, path: tuple[str, ...]) -> str:
        """
        The value of a path of EnumNodes as the XTF writes it, the names joined by dots.

        Args:
            path: The tids of the EnumNodes, from the top down (`enum_node_paths`).

        Returns:
            The value, e.g. `red.dark`.
        """
        return ".".join(mandatory(self.index[node_tid].name) for node_tid in path)

    @cached_property
    def enum_node_children(self) -> dict[str, list[str]]:
        """The child nodes of an EnumNode in the order of the IMD, key is the parent tid."""
        children: dict[str, list[str]] = {}
        for node in self.types_bucket.get("EnumNode", []):
            if node.parent_node is not None:
                children.setdefault(node.parent_node.ref, []).append(node.tid)
        return children

    def _enum_child_paths(self, node_tid: str, path: tuple[str, ...]) -> list[tuple[str, ...]]:
        """
        The paths below a node, depth first, each node comes right before its children.

        Args:
            node_tid: The tid of the node to start from (the TOP node of an EnumType).
            path: The path leading to the node, empty for TOP.

        Returns:
            The paths.
        """
        paths: list[tuple[str, ...]] = []
        for child_tid in self.enum_node_children.get(node_tid, []):
            child_path = (*path, child_tid)
            paths.append(child_path)
            paths += self._enum_child_paths(child_tid, child_path)
        return paths

    def is_association_class(self, association_tid: str) -> bool:
        """
        Decides if an association is transferred as own class, otherwise its roles are
        embedded in the objects of the associated classes, see
        https://github.com/rudert-geoinformatik/ili2py/blob/master/tests/data/ilismeta16/ili2-refman_2006-04-13_d.pdf
        chapter 3.3.9 (page 87).

        An association is an own class if it has more than 2 roles, if all roles have a
        multiplicity > 1, if none of the associated classes is in the topic of the association
        or if it is extended by another association.

        Args:
            association_tid: The tid of the association.

        Returns:
            True if the association is an own class in the transfer.
        """
        roles = self.association_bucket.get(association_tid)
        if not roles:
            return False
        association = self.index[association_tid]
        if self.class_subclassed_by.get(association_tid):
            logging.debug(f"    Association has sub classes => own class {association_tid}")
            return True
        if len(roles) > 2:
            logging.debug(f"    Association has > 2 roles => own class {association_tid}")
            return True
        if all(role_max is None or role_max > 1 for *_, role_max in roles):
            logging.debug(f"    Role multiplicities are > 1 => own class {association_tid}")
            return True
        if len(roles) == 2:
            package = mandatory_ref(association.element_in_package)
            embedding_classes = [
                class_tid
                for _, class_tid, *_ in roles
                if mandatory_ref(self.index[class_tid].element_in_package) == package
            ]
            if not embedding_classes:
                logging.debug(
                    "    Both associated classes are in another topic => own class "
                    f"{association_tid}"
                )
                return True
        return False

    @property
    def association_classes(self) -> dict:
        """
        Delivers all associations which represent own classes as defined in the reference
        manual of INTERLIS.

        Returns:
            A dictionary where the key is the association oid and the value is a list of tuples
            defining the attributes of the association and its roles.
        """
        association_classes: dict = {}
        for association_oid in self.association_bucket:
            association_object = self.index[association_oid]
            role_definitions = self.association_bucket[association_oid]
            maxes = []
            logging.debug(f"Deciding if association is own class {association_object}")
            for _role_oid, referenced_class_oid, _strongness, _min, max in role_definitions:
                if max is None or max > 1:
                    maxes.append(referenced_class_oid)
            if len(role_definitions) > 2:
                association_classes[association_oid] = role_definitions
                logging.debug("    Association has > 2 roles => own class")
            elif len(maxes) == len(role_definitions):
                association_classes[association_oid] = role_definitions
                logging.debug("    Multiplicities are > 1 for all roles => own class")
            elif len(maxes) == 1:
                class_object = self.index[maxes[0]]
                if (
                    class_object.element_in_package.ref
                    != association_object.element_in_package.ref
                ):
                    association_classes[association_oid] = role_definitions
                    logging.debug(
                        "    One roles multiplicity is > 1 but cant be embedded because "
                        f"target class {class_object} is in an other topic than the base "
                        f"association {association_object} => own class"
                    )
            elif len(maxes) == 0:
                logging.debug("    Multiplicities are <= 1 for all roles")
                class_object2 = self.index[role_definitions[1][1]]
                class_object1 = self.index[role_definitions[0][1]]
                if (
                    class_object2.element_in_package.ref
                    != association_object.element_in_package.ref
                    != class_object1.element_in_package.ref
                ):
                    logging.debug(
                        f"        Both target classes {class_object2} {class_object1} are in "
                        f"different topic than base association {association_object} => own "
                        "class"
                    )
            elif hasattr(association_object, "oid") and association_object.oid is not None:
                association_classes[association_oid] = role_definitions
                logging.debug("    Association has OID => own class")
            elif len(self.class_subclassed_by.get(association_object.tid, [])) > 0:
                association_classes[association_oid] = role_definitions
                logging.debug(
                    "    Associaction has Subclasses, we construct a class for validity "
                    "reason "
                    f"(Dataclasses) {association_object} => own class"
                )
        return association_classes

    @property
    def associations_embedded(self):
        """
        The embedding of associations as it was decided before ili2c told it in the IMD, by
        the multiplicities (ili2-refman_2006-04-13_d.pdf, 3.3.9). Key is the tid of the class
        the role is embedded in, value the list of the role tuples (see
        `association_bucket`). Replaced by `association_to_class_ref_attributes`
        (`prepare_embedded_roles`), it is only evaluated for `aa_not_touched` any more.

        Returns:
            The embedded roles per class.
        """
        associations_embedded: dict = {}
        association_classes = self.association_classes
        for association_oid in self.association_bucket:
            association_object = self.index[association_oid]
            logging.debug(f"Deciding if association gets embedded {association_object}")
            role_definitions = self.association_bucket[association_oid]
            if association_oid not in association_classes:
                if len(role_definitions) == 2:
                    # we check only the associations which are not already clearly own classes
                    # and regarding reference manual only associations with 2 members are
                    # candidates to be embedded.
                    logging.debug(
                        "   Association has 2 Role definitions, checking how to embedd..."
                    )
                    maxes = []
                    roles = {}
                    for role_definition in role_definitions:
                        multiplicity_max = role_definition[-1]
                        if multiplicity_max is None or multiplicity_max > 1:
                            maxes.append(role_definition)
                        roles[role_definition[0]] = role_definition
                    if len(maxes) == 1:
                        if maxes[0][1] not in associations_embedded:
                            associations_embedded[maxes[0][1]] = []
                        associations_embedded[maxes[0][1]].append(
                            self.switch(roles, maxes[0][0])
                        )
                        logging.debug(
                            "   Embedding at target class vice versa the multiplicity > 1"
                        )
                    elif len(maxes) == 0:
                        class_object2 = self.index[role_definitions[1][1]]
                        class_object1 = self.index[role_definitions[0][1]]
                        if (
                            class_object2.element_in_package.ref
                            == association_object.element_in_package.ref
                        ):
                            if class_object2.tid not in associations_embedded:
                                associations_embedded[class_object2.tid] = []
                            associations_embedded[class_object2.tid].append(
                                role_definitions[0]
                            )
                            logging.debug(
                                "   Embedding at target class 2 vice versa the multiplicity "
                                "<= 1"
                            )
                        elif (
                            class_object1.element_in_package.ref
                            == association_object.element_in_package.ref
                        ):
                            if class_object1.tid not in associations_embedded:
                                associations_embedded[class_object1.tid] = []
                            associations_embedded[class_object1.tid].append(
                                role_definitions[1]
                            )
                            logging.debug(
                                "   Embedding at target class 1 vice versa the multiplicity "
                                "<= 1"
                            )
                else:
                    self.aa_not_touched.append(association_oid)

        return associations_embedded

    def switch(self, d, key):
        """
        The other one of two items, e.g. the opposite role of an association.

        Args:
            d: A dict of exactly two items.
            key: The key of the one item.

        Returns:
            The value of the other item.
        """
        k1, k2 = d.keys()
        return d[k2] if key == k1 else d[k1]

    def handle_translation(self, mt: ModelTranslation):
        """
        Collects the translated names of a ModelTranslation basket into `model_translations`
        and the translated model itself into `translated_models`. The translated model is
        the METranslation whose Of points to a Model of ModelData, the basket id
        (MODEL.<translated model name>) is not relied on.

        Args:
            mt: The ModelTranslation basket of the IMD.
        """
        for translation in mt.translation:
            language = mandatory(translation.language)
            for item in translation.translations:
                for metatrans_item in item.metranslation:
                    of = mandatory_ref(metatrans_item.of)
                    translated_name = metatrans_item.translated_name
                    if translated_name is None:
                        # TranslatedName is optional in IlisMeta16, a METranslation with only
                        # a TranslatedDoc does not change the name
                        continue
                    if of not in self.model_translations:
                        self.model_translations[of] = {}
                    if self.model_translations[of].get(language):
                        logging.info(
                            f"Translation for {of} in language {language} was handled already"
                        )
                    self.model_translations[of][language] = translated_name
                    if of in self.models:
                        self.translated_models.setdefault(of, []).append(
                            TranslatedModel(
                                name=translated_name,
                                language=language,
                                original=of,
                                original_language=self.index[of].language,
                            )
                        )

    def translated_model(self, name: str) -> TranslatedModel | None:
        """
        Looks up a translated model by its name, e.g. the model a library is requested for.

        Args:
            name: The name of the translated model (not the original one).

        Returns:
            The translated model or None if no model of this name is a translation.
        """
        for translations in self.translated_models.values():
            for translated in translations:
                if translated.name == name:
                    return translated
        return None

    def translated_name(self, tid: str, language: str | None) -> str | None:
        """
        Looks up the translated name of an element.

        Args:
            tid: The tid of the element (its qualified name in the untranslated model).
            language: The language code (de, fr, it, etc.).

        Returns:
            The translated name or None if no translation exists for the language.
        """
        if language is None:
            return None
        return self.model_translations.get(tid, {}).get(language)

    def translated_path(self, tid: str, language: str | None) -> str:
        """
        Translates every segment of a qualified name. Segments without translation keep
        their original name.

        Args:
            tid: The tid of the element (its qualified name in the untranslated model).
            language: The language code (de, fr, it, etc.).

        Returns:
            The translated qualified name, e.g. DMAV_CouvertureDuSol_V1_1.CouvertureSol
            for DMAV_Bodenbedeckung_V1_1.Bodenbedeckung in language fr.
        """
        segments = tid.split(".")
        translated_segments = []
        for position, segment in enumerate(segments):
            prefix = ".".join(segments[: position + 1])
            translated_segments.append(self.translated_name(prefix, language) or segment)
        return ".".join(translated_segments)

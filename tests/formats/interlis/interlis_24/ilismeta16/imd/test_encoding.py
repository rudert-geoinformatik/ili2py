from ili2py.formats.interlis.interlis_24.ilismeta16.imd.runtime import ImdRuntime


class TestConformityWithIlisMeta16:
    """
    The core and its encoding against IlisMeta16 as ili2c compiles it, once per metamodel
    version (fixture `oracle`). The comparisons are per class as dictionaries, so a difference
    shows up with the name of its class.
    """

    # ili2c's IMD of IlisMeta16 declares the association GenericDef embedded in Context, but
    # GenericDef has an OID and ili2c writes it as link object; the core follows the refman
    # (2.4, 4.3.9): an association with an OID is not embedded
    written_as_link_object_by_ili2c = "GenericDef"
    embedded_by_ili2c = "IlisMeta16.ModelData.GenericDef.Context"

    def test_the_core_has_the_classes_of_the_metamodel(self, oracle, encoding):
        # every class, structure and association of ModelData and ModelTranslation, no more
        assert sorted(encoding.core_classes) == sorted(oracle.classes())

    def test_kind_abstract_and_extension(self, oracle, encoding):
        core = {
            name: (
                core_class.ilismeta16.kind.value,
                core_class.ilismeta16.abstract,
                base.ilismeta16.name if (base := core_class.ilismeta16_base()) else None,
            )
            for name, core_class in encoding.core_classes.items()
        }
        metamodel = {
            name: (element.Kind.value, element.Abstract, oracle.super_of(name))
            for name, element in oracle.classes().items()
        }
        assert core == metamodel

    def test_attributes_in_their_order_with_mandatory(self, oracle, encoding):
        # the own attributes of each class, structure and association, MANDATORY is on the
        # type of the attribute in the IMD; an EXTENDED attribute stays with its base in the
        # core, it is transferred there
        core = {
            name: [
                (description.name_in(encoding.version, field_name), description.mandatory)
                for field_name, description in encoding.attributes(core_class)
            ]
            for name, core_class in encoding.core_classes.items()
        }
        metamodel = {
            name: [
                (attribute.Name, oracle.type_of(attribute).Mandatory)
                for attribute in oracle.attributes(name)
                if not oracle.is_extended(attribute)
            ]
            for name in oracle.classes()
        }
        assert core == metamodel

    def test_roles_in_their_order_with_ordered_and_cardinality(self, oracle, encoding):
        core = {
            name: [
                (field_name, description.ordered, (description.mandatory, description.maximum))
                for field_name, description in encoding.roles(core_class)
            ]
            for name, core_class in encoding.core_classes.items()
        }
        metamodel = {
            name: [
                (role.Name, role.Ordered, oracle.cardinality(role))
                for role in oracle.roles(name)
            ]
            for name in oracle.classes()
        }
        assert core == metamodel

    def test_embedded_associations_and_their_written_role(self, oracle, encoding):
        # an embedded association has the role written in the object of the other one
        core = {
            name: encoding.written_role(core_class)
            for name, core_class in encoding.core_classes.items()
        }
        metamodel = {
            name: next(
                (role.Name for role in oracle.roles(name) if role.EmbeddedTransfer), None
            )
            for name in oracle.classes()
        }
        # the one known difference, see above
        assert core.pop(self.written_as_link_object_by_ili2c) is None
        assert metamodel.pop(self.written_as_link_object_by_ili2c) == "Context"
        assert core == metamodel

    def test_classes_with_objects_in_the_basket(self, oracle, encoding):
        # classes and link objects, not the structures and not the embedded associations
        core = {
            name: encoding.in_basket(core_class)
            for name, core_class in encoding.core_classes.items()
        }
        metamodel = {name: oracle.in_basket(name) for name in oracle.classes()}
        # the one known difference, see above
        assert core.pop(self.written_as_link_object_by_ili2c) is True
        assert metamodel.pop(self.written_as_link_object_by_ili2c) is False
        assert core == metamodel

    def test_transfer_order_is_the_one_of_ili2c(self, oracle, encoding):
        # ili2c tells the order of the elements of each class in the transfer
        # (TransferElement), the encoding computes it from the core (refman 2.4, 4.3.7)
        core = {
            name: [field.description.name_in(encoding.version, field.name) for field in fields]
            for name, core_class in encoding.core_classes.items()
            if (fields := encoding.transfer_fields(core_class))
        }
        metamodel = {
            name: order
            for name in oracle.classes()
            if (order := oracle.transfer_order(name, skipped=(self.embedded_by_ili2c,)))
        }
        # the one known difference, see above: ili2c tells no order of GenericDef
        assert core.pop(self.written_as_link_object_by_ili2c) == ["Context", "GenericDomain"]
        assert core == metamodel

    def test_enumerations_with_the_values_of_the_version(self, oracle, encoding):
        # a core enumeration holds the values of all versions, each field knows which ones
        # belong to which version; sub values are dotted (`Aggregation.All`)
        core = {
            name: {
                description.name_in(encoding.version, field_name): [
                    member.value
                    for member in enumeration
                    if description.has_value(encoding.version, member.value)
                ]
                for field_name, description, enumeration in ImdRuntime.enumerated(
                    core_class, encoding.attributes(core_class)
                )
                if enumeration is not None
            }
            for name, core_class in encoding.core_classes.items()
        }
        metamodel = {name: oracle.enumerations(name) for name in oracle.classes()}
        assert core == metamodel

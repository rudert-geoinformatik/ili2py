import pytest

from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    CoreObject,
    MetamodelVersion,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.classes import Class
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.constraints import (
    ExistenceDef,
    ExistenceDefAssociation,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.generics_and_contexts import (  # noqa: E501
    GenericDef,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.meta_elements import (
    MetaElement,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Type


class TestCoreObject:
    @pytest.mark.parametrize("abstract_class", [MetaElement, Type])
    def test_an_abstract_class_has_no_objects(self, abstract_class):
        with pytest.raises(TypeError, match="is abstract"):
            abstract_class(oid="M.A", Name="A")

    @pytest.mark.parametrize(
        "core_class, base",
        [
            # Class EXTENDS Type, the python bases in between are no part of IlisMeta16
            (Class, Type),
            (MetaElement, None),
            # an association extends nothing
            (GenericDef, None),
        ],
    )
    def test_ilismeta16_base(self, core_class, base):
        assert core_class.ilismeta16_base() is base

    @pytest.mark.parametrize(
        "version, included, excluded",
        [
            # the published IlisMeta16 has EXISTENCE CONSTRAINT as association ExistenceDef
            (MetamodelVersion.V2022_10_10, ExistenceDefAssociation, ExistenceDef),
            # ili2c's compile has it as structure RequiredIn of the constraint
            (MetamodelVersion.V2024_01_10_CEIS, ExistenceDef, ExistenceDefAssociation),
        ],
    )
    def test_extensions_per_version(self, version, included, excluded):
        extensions = CoreObject.extensions(version)
        assert included in extensions
        assert excluded not in extensions

    def test_extensions_have_the_base_first(self):
        extensions = CoreObject.extensions(MetamodelVersion.V2024_01_10_CEIS)
        assert extensions.index(MetaElement) < extensions.index(Type) < extensions.index(Class)


class TestRoleCardinality:
    def test_a_role_without_cardinality_is_as_ili2c_compiles_it(self):
        roles = dict(GenericDef.ilismeta16_fields(MetamodelVersion.V2024_01_10_CEIS))
        # a composition role {0..1}
        assert (roles["Context"].mandatory, roles["Context"].maximum) == (False, 1)
        # any other role {0..*}
        assert (roles["GenericDomain"].mandatory, roles["GenericDomain"].maximum) == (
            False,
            None,
        )

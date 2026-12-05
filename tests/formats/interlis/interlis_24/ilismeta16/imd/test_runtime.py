from ili2py.formats.interlis.interlis_24.ilismeta16.imd.runtime import ImdRuntime
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.metamodel import (
    ElementRef,
    MetamodelVersion,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.classes import (
    AttrOrParamType,
    ClassAttr,
)
from ili2py.interfaces.interlis.interlis_24.ilismeta16.ili.model_data.models import Model


class TestImdRuntime:
    def test_built_once_per_version(self):
        # building the runtime classes takes a while, reader and writer share them
        runtime = ImdRuntime.of(MetamodelVersion.V2022_10_10)
        assert ImdRuntime.of(MetamodelVersion.V2022_10_10) is runtime
        assert ImdRuntime.of(MetamodelVersion.V2024_01_10_CEIS) is not runtime
        assert runtime.version == MetamodelVersion.V2022_10_10

    def test_runtime_class_of_a_core_class_and_back(self):
        runtime = ImdRuntime.of(MetamodelVersion.V2024_01_10_CEIS)
        assert runtime.core_classes[runtime.runtime_class_of(Model)] is Model

    def test_link_objects_of_an_ordered_role_are_ordered_per_object(self):
        runtime = ImdRuntime.of(MetamodelVersion.V2024_01_10_CEIS)
        # ClassAttribute is ORDERED: the attributes are ordered within their class
        assert runtime.has_ordered_role(ClassAttr)
        link = ClassAttr(AttrParent=ElementRef("M.T.A"), ClassAttribute=ElementRef("M.T.A.x"))
        assert runtime.ordered_by(link) == (ClassAttr, ElementRef("M.T.A"))
        # no ORDERED role, nothing to order
        assert not runtime.has_ordered_role(AttrOrParamType)

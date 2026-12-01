"""
How the views of a VIEW TOPIC become classes of the library. Only the views whose objects are
transferred get a class, the others are virtual. The models are small ones of ili2py, see
handwritten/Views_V1/Readme.md.
"""

import os

import pytest

from ili2py.mappers.helpers import Index
from ili2py.readers.interlis_24.ilismeta16.xsdata import Imd16Reader
from ili2py.writers.py.python_structure import Library, Module


@pytest.fixture(scope="module", params=["Views23_V1", "Views24_V1"])
def views_library(resource_path_root, request) -> Library:
    # the same views in INTERLIS 2.3 and 2.4
    imd_path = os.path.join(resource_path_root, f"handwritten/Views_V1/{request.param}.imd")
    metamodel = Imd16Reader().read(imd_path)
    index = Index(metamodel.datasection)
    return Library.from_imd(metamodel.datasection.ModelData, index, "views")


@pytest.fixture(scope="module")
def views_modules(views_library) -> dict[str, Module]:
    # the topics of the model by name
    package = views_library.packages[-1]
    return {module.name: module for module in package.modules}


class TestViewClasses:
    def test_a_view_in_a_normal_topic_gets_no_class(self, views_modules):
        # ViewInTopic is virtual, only the class itself is in its topic
        assert [item.name for item in views_modules["TopicA"].classes] == ["ClassA"]

    def test_the_views_of_a_view_topic_get_a_class(self, views_modules):
        # ViewTransient is TRANSIENT, but ili2c does not tell it in the IMD (ili2c#172)
        classes = views_modules["TopicViewA"].classes
        assert [item.name for item in classes] == [
            "ViewAllOf",
            "ViewSelection",
            "ViewTransient",
        ]
        assert {item.kind for item in classes} == {"View"}

    def test_a_view_class_has_the_attributes_of_its_transfer(self, views_modules):
        view_all_of, view_selection, _ = views_modules["TopicViewA"].classes
        # ALL OF base brings the attributes of the class, attr3 is the own one, the alias
        # `base` is not there
        assert [attribute.name for attribute in view_all_of.attributes] == [
            "attr1",
            "attr2",
            "attr3",
        ]
        # the selected attribute has the type of the attribute of the base
        (attr2,) = view_selection.attributes
        assert attr2.name == "attr2"
        assert attr2.types == ["int"]

    def test_the_basket_of_a_view_topic_holds_the_views(self, views_modules):
        # before, the basket of a VIEW TOPIC had no choices at all
        choices = views_modules["TopicViewA"].basket.choices
        assert [choice.name for choice in choices] == [
            "ViewAllOf",
            "ViewSelection",
            "ViewTransient",
        ]
        # the basket of the normal topic does not know the view of the topic
        assert [choice.name for choice in views_modules["TopicA"].basket.choices] == ["ClassA"]

    def test_the_view_topic_is_a_topic_of_the_transfer(self, views_library):
        # without choices a basket is left out of the transfer, now both topics of the model
        # are in (next to TIMESYSTEMS of INTERLIS)
        model_name = views_library.packages[-1].name
        assert [
            choice.name
            for choice in views_library.topic_choices
            if choice.model_name == model_name
        ] == ["TopicA", "TopicViewA"]

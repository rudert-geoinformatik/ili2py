"""
Reading of an XTF in two passes, the geometry apart from xsdata.

xsdata binds every XML element on its own (~11 µs per element, see `xsdata_backend`). Even
an element it is told to ignore still costs ~4.5 µs (`SkipNode`), and an XTF with surfaces
consists to ~97 % of COORD, C1 and C2 elements. So ignoring is not enough, the geometry is
kept from xsdata completely:

1. Bind: xsdata binds the objects as usual. The subtree of a geometric field is skipped in the
   lxml walk (`skip_subtree`), xsdata never sees it and the field keeps its default. The
   subtree is stored on the parser together with the bound object it belongs to.
2. Geometry: `bind_geometries` builds the geometry from the stored subtrees and sets it on the
   objects, free of xsdata.

The geometric fields are known from the classes: `metadata["geometric"]["is_geometric"]` of
the field, as rendered for every attribute.

The tree of a whole XTF takes several times its size in memory. `ObjectStreamLxmlEventHandler`
gives the objects one by one instead, each bound and freed once its element is parsed.
"""

import logging
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, fields
from typing import Any, Protocol, cast

from lxml import etree  # type: ignore[import-untyped]
from xsdata.exceptions import ParserError
from xsdata.formats.dataclass.models.elements import XmlMeta
from xsdata.formats.dataclass.parsers import XmlParser
from xsdata.formats.dataclass.parsers.bases import Parsed
from xsdata.formats.dataclass.parsers.config import ParserConfig
from xsdata.formats.dataclass.parsers.handlers import LxmlEventHandler
from xsdata.formats.dataclass.parsers.handlers.lxml import EVENTS
from xsdata.formats.dataclass.parsers.mixins import XmlNode
from xsdata.formats.dataclass.parsers.nodes import ElementNode, SkipNode
from xsdata.models.enums import EventType


class GeometryBuilder(Protocol):
    """
    Builds the geometry of a geometric field in two steps.
    """

    def collapse(self, element: etree._Element) -> Any:
        """
        The geometry of the element of a field, without knowing the object it belongs to.

        Args:
            element: The element of the field, the geometry is its child.

        Returns:
            The geometry, None if the element is empty.
        """
        ...

    def finish(self, owner: type, name: str, geometry: Any) -> Any:
        """
        The value set on the field, from the geometry of `collapse`.

        Args:
            owner: The class of the object the field belongs to.
            name: The field name.
            geometry: The geometry of `collapse`.

        Returns:
            The value of the field.
        """
        ...


class XtfSyntaxError(ParserError):
    """
    The XTF is no well-formed XML: e.g. cut off, with an undeclared entity or with bytes not
    of its encoding. The message is that of libxml2 at the position of the error, without
    the path of the file.

    Attributes:
        line: The line of the error, None if libxml2 names none, e.g. of an empty file.
        column: The column of the error, None as the line.
    """

    def __init__(self, message: str, line: int | None = None, column: int | None = None):
        position = f", line {line}, column {column}" if line else ""
        super().__init__(f"{message}{position}")
        self.message = message
        self.line = line
        self.column = column

    @classmethod
    def of(cls, exc: Exception, error: Any) -> "XtfSyntaxError":
        """
        The error of the last entry of the error log of lxml. The exception of lxml names,
        e.g. for an undeclared entity, a later consequence without its position.

        Args:
            exc: The exception of lxml.
            error: The last entry of its error log, None if there is none, e.g. of an
                empty file.

        Returns:
            The error.
        """
        if error is None:
            return cls(str(getattr(exc, "msg", exc)))
        return cls(error.message, error.line, error.column)


class XtfLxmlEventHandler(LxmlEventHandler):
    """
    Lxml event handler as `LxmlEventHandler`, without the limits of libxml2 on the depth and
    the size of text nodes (`huge_tree`), which a large XTF can reach. Unlike xsdata, it does
    not recover from broken XML: libxml2 would drop or change data without a word, e.g. all
    objects after the error, or the text around an undeclared entity.
    """

    @staticmethod
    def parser_options(config: ParserConfig) -> dict[str, Any]:
        """
        The options of libxml2, the same for parsing incrementally and into a tree. They live
        here once, so the two handlers can not drift apart on how strict they are.

        Args:
            config: The xsdata parser configuration.

        Returns:
            The keyword arguments of `etree.iterparse` and `etree.XMLParser`.
        """
        return {
            "recover": False,
            "remove_comments": True,
            "load_dtd": config.load_dtd,
            "resolve_entities": config.resolve_entities,
            "huge_tree": True,
        }

    def parse(self, source: Any, ns_map: dict[str | None, str]) -> Any:
        """
        Parses the source incrementally (`iterparse`), a tree or element is walked.

        Args:
            source: The path or file object of the XTF, or an lxml tree or element.
            ns_map: A namespace prefix-URI recorder map.

        Returns:
            An instance of the class type representing the parsed content.
        """
        config = self.parser.config
        if isinstance(source, (etree._ElementTree, etree._Element)):
            return super().parse(source, ns_map)
        if config.process_xinclude:
            return super().parse(self.tree(source), ns_map)
        context = etree.iterparse(source, EVENTS, **self.parser_options(config))
        return self.process_context(context, ns_map)

    def tree(self, source: Any) -> Any:
        """
        Parses the source into a tree, with the options of `parser_options`, the XIncludes
        resolved if configured.

        Args:
            source: The path or file object of the XTF.

        Returns:
            The lxml tree.

        Raises:
            XtfSyntaxError: If the XTF is no well-formed XML.
        """
        config = self.parser.config
        xml_parser = etree.XMLParser(**self.parser_options(config))
        try:
            tree = etree.parse(source, xml_parser, base_url=config.base_url)
        except (etree.XMLSyntaxError, OSError) as exc:
            # bytes not of the encoding raise an OSError too, but at a line; a missing file
            # at none
            error = xml_parser.error_log.last_error
            if error is None or not error.line:
                raise
            raise XtfSyntaxError.of(exc, error) from exc
        if config.process_xinclude:
            tree.xinclude()
        return tree

    def process_context(self, context: Iterable, ns_map: dict[str | None, str]) -> Any:
        """
        Binds the events as `LxmlEventHandler`, after the root element is checked.

        Args:
            context: The lxml events.
            ns_map: A namespace prefix-URI recorder map.

        Returns:
            An instance of the class type representing the parsed content.
        """
        return super().process_context(self.checked_root(context), ns_map)

    def checked_root(self, context: Iterable) -> Iterator:
        """
        Hands the events on, the first element has to be the root element of the transfer
        class. An XTF of the other INTERLIS version would otherwise fail somewhere inside with
        an unknown property, which tells nothing about the reason.

        Args:
            context: The lxml events.

        Yields:
            The events.

        Raises:
            ParserError: If the root element is not the one of the transfer class.
            XtfSyntaxError: If the XTF is no well-formed XML.
        """
        events = iter(context)
        try:
            for event, item in events:
                if event == EventType.START:
                    parser = cast(XmlParser, self.parser)
                    expected = self.clazz and parser.context.build(self.clazz).qname
                    if expected is not None and item.tag != expected:
                        raise ParserError(
                            f"the root element {item.tag} is not {expected} of the classes, "
                            "the XTF is of another INTERLIS version or model than the classes"
                        )
                    yield event, item
                    break
                yield event, item
            yield from events
        except etree.XMLSyntaxError as exc:
            # the log of the iterparse: the one of the exception holds earlier errors too
            raise XtfSyntaxError.of(exc, cast(Any, context).error_log.last_error) from exc


class GeometryLxmlEventHandler(XtfLxmlEventHandler):
    """
    Lxml event handler which does not bind the geometric fields.

    The subtree of a geometric field is skipped, the field keeps its default and the subtree
    is handed to the parser together with the object it belongs to. Only `iterwalk` can skip
    a subtree, so the source is parsed into a tree first, which also keeps the stored
    subtrees for the second pass.
    """

    def parse(self, source: Any, ns_map: dict[str | None, str]) -> Any:
        """
        Parses the source into a tree and walks it (`iterwalk`).

        Args:
            source: The path or file object of the XTF, or an lxml tree or element.
            ns_map: A namespace prefix-URI recorder map.

        Returns:
            An instance of the class type representing the parsed content.

        Raises:
            XtfSyntaxError: If the XTF is no well-formed XML.
        """
        if not isinstance(source, (etree._ElementTree, etree._Element)):
            source = self.tree(source)
        return self.process_context(etree.iterwalk(source, EVENTS), ns_map)

    def process_context(
        self,
        context: Iterable[tuple[str, Any]],
        ns_map: dict[str | None, str],
    ) -> Any:
        """
        Iterates the context and pushes the events to the parser, except the ones of
        geometric fields.

        Args:
            context: The lxml `iterwalk` context.
            ns_map: A namespace prefix-URI recorder map.

        Returns:
            An instance of the class type representing the parsed content.
        """
        parser = self.parser
        if not isinstance(parser, GeometryXmlParser):
            raise TypeError(f"{type(self).__name__} needs a GeometryXmlParser")
        if not isinstance(context, etree.iterwalk):
            raise TypeError(f"{type(self).__name__} needs an lxml iterwalk context")
        # id of the owner node -> [(field name, geometry element), ...]
        pending: dict[int, list[tuple[str, etree._Element]]] = {}
        skipped = None
        for event, element in context:
            if event == EventType.START:
                owner = self.queue[-1] if self.queue else None
                if isinstance(owner, ElementNode):
                    name = parser.geometric_fields(owner.meta).get(element.tag)
                    if name is not None and parser.holds_geometry(element):
                        pending.setdefault(id(owner), []).append((name, element))
                        context.skip_subtree()
                        skipped = element
                        continue
                parser.start(
                    self.clazz,
                    self.queue,
                    self.objects,
                    element.tag,
                    element.attrib,
                    element.nsmap,
                )
            elif event == EventType.END:
                if element is skipped:
                    # iterwalk delivers the end of a skipped element, no node was queued for it
                    skipped = None
                    continue
                owner = self.queue[-1]
                parser.end(self.queue, self.objects, element.tag, element.text, element.tail)
                geometries = pending.pop(id(owner), None)
                if geometries:
                    # the owner is bound now, it is the last intermediate object
                    obj = self.objects[-1][1]
                    parser.geometries.extend(
                        (obj, name, geometry) for name, geometry in geometries
                    )
                # no `element.clear()` as xsdata does: clearing an element with a referenced
                # geometry subtree below makes lxml move the subtree into an own document,
                # node by node (Hazard_Mapping: 107 s instead of 0.1 s). The tree is freed
                # with the end of the read.
            elif event == EventType.START_NS:
                prefix, uri = element
                parser.register_namespace(ns_map, prefix or None, uri)
            else:
                raise ValueError(f"Unhandled event: `{event}`.")

        return self.objects[-1][1] if self.objects else None


@dataclass
class XtfXmlParser(XmlParser):
    """
    XmlParser of an XTF. With `fail_on_unknown_properties` off, xsdata skips an element the
    classes do not know (`SkipNode`) without a word, e.g. the object of a class or view the
    library has no class for. Here it is logged, so data is not lost silently.
    """

    handler: type[LxmlEventHandler] = field(default=XtfLxmlEventHandler)

    def start(
        self,
        clazz: type | None,
        queue: list[XmlNode],
        objects: list[Parsed],
        qname: str,
        attrs: dict,
        ns_map: dict,
    ) -> None:
        """
        Queues the node of the element as xsdata does and warns if the element is skipped.
        The elements below a skipped one are skipped as well, they are not reported again.

        Args:
            clazz: The class of the root element, located if None.
            queue: The nodes of the open elements.
            objects: The bound objects so far.
            qname: The qualified name of the element.
            attrs: The attributes of the element.
            ns_map: The namespace prefixes of the element.
        """
        super().start(clazz, queue, objects, qname, attrs, ns_map)
        if len(queue) > 1 and isinstance(queue[-1], SkipNode):
            parent = queue[-2]
            if isinstance(parent, ElementNode):
                logging.warning(f"Unknown element {qname} in {parent.meta.qname} is skipped")


@dataclass
class GeometryXmlParser(XtfXmlParser):
    """
    XmlParser which does things in 2 rounds.
    1. leaves the geometric fields and only parses the items not related to geometries
    2. `bind_geometries` which were collected in the first pass

    After `parse`, `geometries` holds `(object, field name, XML subtree)` for every geometric
    field found. The rendered dataclasses are not hashable (`eq=True`), so a list and not a
    dict. As `XtfXmlParser` it tells about the elements it has to skip.

    Attributes:
        geometry_tags: The qualified element names of the geometries (COORD, POLYLINE,
            SURFACE, MULTI*). A geometric field holding another element (e.g. a structure
            with a geometry inside) is bound by xsdata.
    """

    geometry_tags: frozenset[str] = frozenset()
    # we overwrite the original handler with our own geometry specific one
    handler: type[LxmlEventHandler] = field(default=GeometryLxmlEventHandler)
    geometries: list[tuple[Any, str, etree._Element]] = field(init=False, default_factory=list)
    _geometric_fields: dict[type, dict[str, str]] = field(
        init=False, default_factory=dict, repr=False
    )

    def holds_geometry(self, element: etree._Element) -> bool:
        """
        If the element of a geometric field holds a geometry, even if its an empty one.

        Args:
            element: The element of the field.

        Returns:
            True if the first child is a geometry or the element has no child.
        """
        return len(element) == 0 or element[0].tag in self.geometry_tags

    def geometric_fields(self, meta: XmlMeta) -> dict[str, str]:
        """
        Delivers the geometric fields of a bound class by element name, evaluated once per
        class. This is derived by the metainformation bound to classes and their attributes
        when the library was built.

        Args:
            meta: The xsdata meta of the bound class.

        Returns:
            Mapping of the qualified element name to the field name. Empty when the class has
            no geometric fields.
        """
        lookup = self._geometric_fields.get(meta.clazz)
        if lookup is None:
            names = {
                class_field.name
                for class_field in fields(meta.clazz)
                if class_field.metadata.get("geometric", {}).get("is_geometric")
            }
            lookup = {
                qname: var.name
                for qname, variables in meta.elements.items()
                for var in variables
                if var.name in names
            }
            self._geometric_fields[meta.clazz] = lookup
        return lookup

    def bind_geometries(self, builder: GeometryBuilder) -> None:
        """
        Second pass: builds the geometric objects from the stored subtrees and sets them on the
        objects they belong to. So here the "magic" happens, we put together what belongs
        together.

        Args:
            builder: Builds the geometry of a field.
        """
        for obj, name, element in self.geometries:
            setattr(obj, name, builder.finish(type(obj), name, builder.collapse(element)))
        self.geometries.clear()


# The levels of the elements of a transfer: transfer, datasection, basket, object.
_DATASECTION, _BASKET, _OBJECT = 2, 3, 4


class ObjectStreamLxmlEventHandler(GeometryLxmlEventHandler):
    """
    Lxml event handler which gives the objects of the baskets one by one, without the tree of
    the whole XTF, which takes several times its size in memory. An object is bound once its
    element is parsed, then the element is freed. The geometric fields are compact, as of
    `GeometryLxmlEventHandler`.

    The transfer, the datasection and the baskets are queued as `parse` does, so a basket is
    bound by its attributes, without its objects. What the classes do not know is skipped,
    as of `XtfXmlParser`.
    """

    def stream(self, source: Any, builder: GeometryBuilder) -> Iterator[tuple[Any, Any]]:
        """
        Parses the source incrementally (`iterparse`) and binds each object of a basket.

        Args:
            source: The path or file object of the XTF.
            builder: Builds the geometry of a geometric field.

        Yields:
            The basket, without its objects, and the object.

        Raises:
            ParserError: If the XTF has no datasection.
        """
        parser = self.parser
        if not isinstance(parser, GeometryXmlParser):
            raise TypeError(f"{type(self).__name__} needs a GeometryXmlParser")
        events = etree.iterparse(
            source, ("start", "end"), **self.parser_options(parser.config)
        )
        ns_map: dict[str | None, str] = {}
        level = 0
        in_data = False
        basket = None
        for event, element in self.checked_root(events):
            if event == EventType.START:
                level += 1
                if level == _DATASECTION:
                    # DATASECTION in INTERLIS 2.3
                    in_data = etree.QName(element).localname.lower() == "datasection"
                if level < _OBJECT:
                    parser.start(
                        self.clazz,
                        self.queue,
                        self.objects,
                        element.tag,
                        element.attrib,
                        element.nsmap,
                    )
                if level == _BASKET and in_data:
                    basket = self._basket()
                continue

            if level == _OBJECT and basket is not None:
                obj = self.process_context(etree.iterwalk(element, EVENTS), ns_map)
                parser.bind_geometries(builder)
                self.objects.clear()
                if obj is not None:
                    yield basket, obj
            if level < _OBJECT:
                self.queue.pop()
            if level == _BASKET:
                basket = None
            # not the root, whose siblings, e.g. a stylesheet, have no parent
            if 1 < level <= _OBJECT:
                # the element, and it from its parent, once the next one is parsed
                element.clear()
                while element.getprevious() is not None:
                    del element.getparent()[0]
            level -= 1

        if not in_data:
            raise ParserError("the XTF has no datasection")

    def _basket(self) -> Any | None:
        """The basket whose element starts, by its attributes, None of an unknown one."""
        node = self.queue[-1]
        if not isinstance(node, ElementNode):
            return None
        attributes: dict[str, Any] = {}
        node.bind_attrs(attributes)
        return node.meta.clazz(**attributes)

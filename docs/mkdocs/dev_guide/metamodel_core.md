This page describes the new approach to the metamodel: the core of IlisMeta16 written by hand with its own reader and
writer of the IMD. It runs in parallel to the chain described in [Architecture](architecture.md), where the IMD is
read through the binding generated with xsdata into the index. The index and everything above move onto the core
later, until then both persist side by side.

## The core

The core describes IlisMeta16 as python dataclasses, one per class, structure and association, with the names of
IlisMeta16 and the fields in the order of their definition (`ili2py.interfaces.interlis.interlis_24.ilismeta16.ili`,
one package per topic, one module per section of `IlisMeta16.ili`). It holds what the metamodel defines and nothing of
the XML:

- an object of a class is identified by its OID (`oid`)
- a reference and a role hold the OID of the element (`ElementRef`), following it is up to the user of the core
- every association is a class of its own, also when the IMD writes it inside the object of one of its roles
- ORDERED is the order of the link objects
- what a field is (MANDATORY, BAG / LIST, reference, role, ORDERED, EXTERNAL, the metamodel versions it belongs to) is
  kept in the metadata of the field, put there by the field factories `attribute`, `structure`, `reference`, `role`

Logic on the core only concerns one element: defaults of MANDATORY values, values derived from the element itself,
invariants (an ABSTRACT class has no objects). Navigation and queries across elements belong to the layer built on top.

## The IMD layer

How an IMD encodes the core is computed from the core by `ili2py.formats.interlis.interlis_24.ilismeta16.imd`. It
builds the classes reading and writing the XML with the same runtime machinery the XTF of the models is read with
(`RuntimeClasses` of `readers.xtf.runtime`). The core does not know this layer.

```mermaid
flowchart LR
    core["core<br/>interfaces.interlis.interlis_24.ilismeta16.ili<br/>metamodel, model_data, model_translation"]
    encoding["ImdEncoding<br/>formats...imd.encoding"]
    specs["CoreSpecBuilder per metamodel version<br/>formats...imd.spec_builder"]
    runtime["ImdRuntime<br/>RuntimeClasses of readers.xtf.runtime"]
    reader["ImdReader<br/>formats...imd.reader"]
    writer["ImdWriter<br/>formats...imd.writer"]
    imd[/"IMD"/]
    core --> encoding --> specs --> runtime
    runtime --> reader
    runtime --> writer
    imd --> reader -->|"Imd of core objects"| core
    core -->|"Imd of core objects"| writer --> imd
```

| Part         | Where                                                  | What it does                                                                                       |
|--------------|--------------------------------------------------------|----------------------------------------------------------------------------------------------------|
| Encoding     | `formats.interlis.interlis_24.ilismeta16.imd.encoding` | Applies the transfer rules of INTERLIS 2.4 (refman 2.4, 4.3.7 and 4.3.9) to the core: which association is written inside the object of a role, the order of the elements, which objects have a tid. Computed once per class. |
| Spec builder | `...imd.spec_builder`                                  | Describes the classes of the IMD of a metamodel version as specs, the same way the XTF of the models is described. |
| Runtime      | `...imd.runtime`                                       | Builds the classes of the specs once per metamodel version and process, shared by reader and writer. |
| Transfer     | `...imd.transfer`                                      | The IMD as the reader gives it and the writer takes it: header with sender, baskets of core objects, metamodel version. |
| Reader       | `...imd.reader`                                        | Checks the header (IlisMeta16, ili2c 5.6.9 or newer), decides the metamodel version, reads strictly and turns each object into the core object of its class. |
| Writer       | `...imd.writer`                                        | Turns the core objects into the objects of the IMD classes, computing tid, `order_pos` and the associations written inside an object, and writes the XML. |

How to use the reader and the writer is shown in [IMD (IlisMeta16)](../user_guide/imd.md).

## Metamodel versions

The IMD names the model only (`IlisMeta16`), not its version, the reader decides it:

| Version          | What it is                                                 | Read when                                                               |
|------------------|------------------------------------------------------------|-------------------------------------------------------------------------|
| `2022-10-10`     | The published IlisMeta16, the baseline of the core         | The IMD is not written by ili2c and holds nothing of ili2c's additions |
| `2024-01-10ceis` | ili2c's variant of it, the one ili2c writes its IMDs after | The IMD is written by ili2c, or holds ili2c's additions                |

ili2c's variant holds `ExistenceDef` as structure of the existence constraint instead of the association, so each
class of `REQUIRED IN` has its own attribute path, and adds `SetConstraint.PerBasket` and the operations `Nested`,
`Add` and `Sub` of expressions. A class or field of the core names the versions it belongs to, the core itself does not
split; a new version of the metamodel is a new `MetamodelVersion` with its additions marked and a spec builder of its
own.

IMDs written by ili2c before 5.6.9 are wrong in places and are refused, the model has to be compiled again. The
differences between the versions and where ili2c writes differently from both models are kept in the
[README of the core](https://github.com/rudert-geoinformatik/ili2py/tree/master/src/ili2py/interfaces/interlis/interlis_24/ilismeta16/ili/README.md).

## Status

- all 126 classes, structures and associations of IlisMeta16 are in the core, in both metamodel versions
- the core and its encoding are checked against the IMD ili2c compiles of IlisMeta16 itself, per version: classes,
  inheritance, attributes with MANDATORY, roles with ORDERED and cardinality, enumerations, which associations are
  written inside an object, the order of the elements in the transfer
- all test IMDs written by ili2c 5.6.9 are read strictly and written again with the same core objects; the XML only
  differs where ili2c leaves out MANDATORY values and in whitespace
- the reader and writer are not used by the index and the renderers yet
